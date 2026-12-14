"""mark-deleted: only rows Salesforce no longer returns are marked, and a bad pull marks nothing."""

from unittest.mock import MagicMock, patch

import pytest

from lht.exceptions import SalesforceAPIError
from lht.salesforce import deletes

ACCESS = {'access_token': 't', 'instance_url': 'https://example.my.salesforce.com'}
JOB = {'id': '750x', 'createdDate': '2026-01-02T03:04:05.000+0000'}


def session(live_rows, missing):
    s = MagicMock()
    s.statements = []

    def sql(text):
        s.statements.append(text)
        out = MagicMock()
        count = missing if 'NOT EXISTS' in text else live_rows
        out.collect.return_value = [[count]]
        return out

    s.sql.side_effect = sql
    return s


def run(s, processed=2, **kwargs):
    response = MagicMock(status_code=200, headers={'Sforce-Locator': 'null'},
                         content=b'"Id"\n"001A"\n"001B"\n')
    with patch.object(deletes.query_bapi20, 'create_batch_query', return_value=JOB) as create, \
            patch.object(deletes.query_bapi20, 'query_status',
                         return_value=[{'state': 'JobComplete', 'numberRecordsProcessed': processed}]), \
            patch.object(deletes.query_bapi20, 'delete_query'), \
            patch.object(deletes.requests, 'get', return_value=response):
        result = deletes.mark_deleted(s, ACCESS, 'Contact', 'RAW', 'CONTACT', **kwargs)
    assert create.call_args.kwargs['operation'] == 'query'
    return result


def updates(s):
    return [t for t in s.statements if t.startswith('UPDATE')]


def test_marks_missing_rows_older_than_the_query():
    s = session(live_rows=100, missing=3)
    assert run(s) == {'salesforce_ids': 2, 'live_rows': 100, 'missing': 3, 'marked': 3}
    assert "LASTMODIFIEDDATE < '2026-01-02 03:04:05'" in updates(s)[0]


def test_dry_run_marks_nothing():
    s = session(live_rows=100, missing=3)
    assert run(s, dry_run=True)['marked'] == 0
    assert not updates(s)


def test_too_many_missing_marks_nothing():
    s = session(live_rows=100, missing=50)
    with pytest.raises(ValueError):
        run(s)
    assert not updates(s)


def test_short_read_marks_nothing():
    s = session(live_rows=100, missing=3)
    with pytest.raises(SalesforceAPIError):
        run(s, processed=5)
    assert not updates(s)
