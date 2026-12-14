"""
Mark the rows of a synced table that Salesforce no longer has.

An incremental sync learns of a deletion from the deleted record itself. A record that is
hard-deleted, or purged from the Recycle Bin before the next sync, leaves nothing to query, so
its row stays live in the target table. This compares the table with every Id the object holds
now, and sets IsDeleted on the rows that have no match. It writes nothing to Salesforce.
"""

import io
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import pandas as pd
import requests

from lht.exceptions import SalesforceAPIError
from lht.util.csv import bulk_csv_text
from lht.util.http import DEFAULT_TIMEOUT
from lht.util.sql import identifier, literal

from . import query_bapi20

logger = logging.getLogger(__name__)

IDS_TABLE = 'LHT_LIVE_IDS'


def _created_utc(job: Dict[str, Any]) -> str:
    """The job's creation time as a UTC TIMESTAMP_NTZ literal value."""
    created = datetime.strptime(job['createdDate'], '%Y-%m-%dT%H:%M:%S.%f%z')
    return created.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')


def _wait(access_info, job_id: str, poll_seconds: float, timeout_seconds: float) -> Dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    while True:
        job = query_bapi20.query_status(access_info, 'V2Query', job_id)[0]
        if job['state'] == 'JobComplete':
            return job
        if job['state'] in ('Failed', 'Aborted'):
            raise SalesforceAPIError(f"Id query job {job_id} ended {job['state']}: {job.get('errorMessage', '')}")
        if time.monotonic() > deadline:
            raise SalesforceAPIError(f"Id query job {job_id} did not finish in {timeout_seconds:.0f}s")
        time.sleep(poll_seconds)


def _load_ids(session, access_info, job_id: str, schema: str) -> int:
    """Loads every Id the job returned into a temporary table. Returns the number read."""
    headers = {'Authorization': 'Bearer {}'.format(access_info['access_token'])}
    base = access_info['instance_url'] + f"/services/data/v58.0/jobs/query/{job_id}/results"
    url, total, first = base, 0, True
    while url:
        response = requests.get(url, headers=headers, timeout=DEFAULT_TIMEOUT)
        if response.status_code != 200:
            raise SalesforceAPIError(f"Reading results of job {job_id} failed with HTTP {response.status_code}")
        ids = pd.read_csv(io.StringIO(bulk_csv_text(response)), dtype=str)
        ids.columns = ['ID']
        if first or len(ids):
            session.write_pandas(ids, schema=schema, table_name=IDS_TABLE, auto_create_table=True,
                                 overwrite=first, quote_identifiers=False, table_type='temporary')
        total += len(ids)
        first = False
        locator = response.headers.get('Sforce-Locator')
        url = f"{base}?locator={locator}" if locator and locator != 'null' else None
    return total


def mark_deleted(session, access_info, sobject: str, schema: str, table: str,
                 database: Optional[str] = None, max_fraction: float = 0.05,
                 dry_run: bool = False, poll_seconds: float = 5.0,
                 timeout_seconds: float = 3600.0) -> Dict[str, Any]:
    """
    Sets IsDeleted on the rows of a synced table whose Id Salesforce no longer returns.

    The Ids are queried with no filter, so a record that only fell outside the sync's
    --where clause is not mistaken for a deleted one. Rows modified after the Id query
    started are left alone: the query could not have seen them.

    Args:
        session: Snowpark session.
        access_info (dict): Salesforce 'access_token' and 'instance_url'.
        sobject: Salesforce object name.
        schema, table, database: the synced table.
        max_fraction: refuse to mark anything if more than this share of the live rows
            has no match, which points to a bad pull and not to deletions.
        dry_run: count the rows without marking them.

    Returns:
        dict with 'salesforce_ids', 'live_rows', 'missing' and 'marked'.

    Raises:
        SalesforceAPIError: if the Id query fails or its results are incomplete.
        ValueError: if a name is invalid or max_fraction is exceeded.
    """
    schema = identifier(schema).upper()
    target = f"{schema}.{identifier(table).upper()}"
    if database is not None:
        session.sql(f"USE DATABASE {identifier(database)}").collect()
    session.sql(f"USE SCHEMA {schema}").collect()

    created = query_bapi20.create_batch_query(
        access_info, f"SELECT Id FROM {identifier(sobject)}", operation='query')
    if not isinstance(created, dict) or 'id' not in created:
        raise SalesforceAPIError(f"Could not create the Id query for {sobject}: {created}")
    job_id = created['id']
    try:
        job = _wait(access_info, job_id, poll_seconds, timeout_seconds)
        read = _load_ids(session, access_info, job_id, schema)
        expected = int(job['numberRecordsProcessed'])
        if read != expected:
            raise SalesforceAPIError(f"Read {read} Ids of {expected} from job {job_id}; nothing marked")
    finally:
        query_bapi20.delete_query(access_info, job_id)

    live = "NOT COALESCE(t.ISDELETED, FALSE)"
    missing_where = (
        f"{live} AND t.LASTMODIFIEDDATE < {literal(_created_utc(created))}::TIMESTAMP_NTZ "
        f"AND NOT EXISTS (SELECT 1 FROM {schema}.{IDS_TABLE} i WHERE i.ID = t.ID)"
    )
    live_rows = session.sql(f"SELECT COUNT(*) FROM {target} t WHERE {live}").collect()[0][0]
    missing = session.sql(f"SELECT COUNT(*) FROM {target} t WHERE {missing_where}").collect()[0][0]
    result = {'salesforce_ids': read, 'live_rows': live_rows, 'missing': missing, 'marked': 0}

    if missing > live_rows * max_fraction:
        raise ValueError(
            f"{missing} of {live_rows} live rows in {target} have no Salesforce record, more than "
            f"the {max_fraction:.0%} limit; nothing marked")
    if missing and not dry_run:
        session.sql(f"UPDATE {target} t SET ISDELETED = TRUE WHERE {missing_where}").collect()
        result['marked'] = missing
    logger.info(f"{sobject}: {missing} row(s) in {target} no longer in Salesforce, {result['marked']} marked")
    return result
