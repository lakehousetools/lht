"""
`lht mark-deleted`: mark rows of a synced table that Salesforce no longer has.
"""

import logging
import sys
from typing import Optional

from lht.user.auth import create_session
from lht.user.connections import get_primary_connection, load_connection
from lht.user.salesforce_auth import get_salesforce_access_info


def mark_deleted(sobject: str, table: str, schema: Optional[str] = None,
                 database: Optional[str] = None, snowflake_connection: Optional[str] = None,
                 salesforce_connection: Optional[str] = None, max_fraction: float = 0.05,
                 dry_run: bool = False) -> int:
    """Runs lht.salesforce.deletes.mark_deleted from the command line. Returns the exit code."""
    logging.basicConfig(level=logging.INFO, format='%(message)s', stream=sys.stdout, force=True)

    # Imported here for the same reason as in sync_sobject: Snowpark is an optional extra.
    from lht.salesforce.deletes import mark_deleted as run

    snowflake_connection = snowflake_connection or get_primary_connection('snowflake')
    salesforce_connection = salesforce_connection or get_primary_connection('salesforce')
    if not snowflake_connection or not salesforce_connection:
        print("Error: specify --snowflake and --salesforce, or set primary connections.")
        return 1
    credentials = load_connection(snowflake_connection)
    if credentials is None:
        print(f"Error: Snowflake connection '{snowflake_connection}' not found")
        return 1
    schema = schema or credentials.get('schema')
    if not schema:
        print("Error: Schema is required. Please specify --schema.")
        return 1

    try:
        result = run(
            create_session(connection_name=snowflake_connection),
            get_salesforce_access_info(salesforce_connection),
            sobject, schema, table, database=database or credentials.get('database'),
            max_fraction=max_fraction, dry_run=dry_run)
    except Exception as e:
        print(f"✗ {e}")
        return 1

    print(f"Salesforce Ids: {result['salesforce_ids']:,}")
    print(f"Live rows: {result['live_rows']:,}")
    print(f"No longer in Salesforce: {result['missing']:,}")
    print(f"Marked deleted: {result['marked']:,}" + (" (dry run)" if dry_run else ""))
    return 0
