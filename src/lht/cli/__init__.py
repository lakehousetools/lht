"""
Command Line Interface for LHT.

This module provides argument parsing and command routing for the LHT CLI.
"""

import argparse
from typing import List, Optional
from lht.cli.commands.create_connection import snowflake
from lht.cli.commands.list_connections import list_connections as list_connections_cmd
from lht.cli.commands.edit_connection import edit_connection


def create_parser() -> argparse.ArgumentParser:
    """
    Create and configure the argument parser.
    
    Returns:
        Configured ArgumentParser instance
    """
    parser = argparse.ArgumentParser(
        prog='lht',
        description='Lakehouse Tools: Salesforce sync and reverse ETL for Snowflake and Databricks',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  lht create-connection --snowflake    Create a new Snowflake connection
  lht create-connection --salesforce   Create a new Salesforce connection
  lht list-connections                 List all saved connections
  lht connect CONNECTION                Verify a connection works
  lht edit-connection                  Edit an existing connection
  lht set-primary CONNECTION           Set a connection as primary
  lht sync --sobject Account --table ACCOUNT  Sync Salesforce Account to Snowflake
  lht mark-deleted --sobject Contact --table CONTACT     Mark rows Salesforce no longer has
  lht retl upsert --sobject Account --match-field External_Id__c --sql "SELECT ..."  Push warehouse query results into Salesforce
  lht retl upsert --databricks --sobject Account --match-field External_Id__c --sql "SELECT ..."  ... from Databricks instead
  lht merge --sobject Account --sql-file pairs.sql --dry-run                       Merge Salesforce records (MasterId, LoserId)
  lht list-jobs                        List Bulk API 2.0 jobs from Salesforce
  lht show-job <JOB_ID>                Show details about a specific Bulk API 2.0 job
  lht delete-job <JOB_ID>              Delete a specific Bulk API 2.0 job
  lht get-job-results <JOB_ID>         Download ingest job results as CSV files
        """
    )
    
    # Subcommands
    subparsers = parser.add_subparsers(
        dest='command',
        help='Available commands',
        metavar='COMMAND'
    )
    
    # create-connection command
    create_conn_parser = subparsers.add_parser(
        'create-connection',
        help='Create a new connection configuration',
        description='Create and save a new connection configuration'
    )
    
    # Connection type flags (mutually exclusive group)
    conn_type_group = create_conn_parser.add_mutually_exclusive_group(required=True)
    conn_type_group.add_argument(
        '--snowflake',
        action='store_true',
        help='Create a Snowflake connection'
    )
    conn_type_group.add_argument(
        '--salesforce',
        action='store_true',
        help='Create a Salesforce connection'
    )
    
    # list-connections command
    subparsers.add_parser(
        'list-connections',
        help='List all saved connections',
        description='Display all saved connection configurations'
    )
    
    # edit-connection command
    subparsers.add_parser(
        'edit-connection',
        help='Edit an existing connection',
        description='Edit an existing connection configuration'
    )
    
    # set-primary command
    set_primary_parser = subparsers.add_parser(
        'set-primary',
        help='Set a connection as the primary connection for its type',
        description='Set a connection as the primary/default connection for Snowflake or Salesforce'
    )
    set_primary_parser.add_argument(
        'connection_name',
        help='Name of the connection to set as primary'
    )
    
    # connect command
    connect_parser = subparsers.add_parser(
        'connect',
        help='Verify a connection works',
        description='Verify a saved connection by attempting to connect and perform a basic operation'
    )
    connect_parser.add_argument(
        'connection_name',
        help='Name of the connection to verify'
    )
    
    # sync command
    sync_parser = subparsers.add_parser(
        'sync',
        help='Sync a Salesforce object to Snowflake',
        description='Synchronize a Salesforce SObject to a Snowflake table'
    )
    
    # Required arguments
    sync_parser.add_argument(
        '--sobject',
        required=True,
        help='Salesforce object name (e.g., Account, Contact)'
    )
    sync_parser.add_argument(
        '--table',
        required=True,
        help='Snowflake table name'
    )
    
    # Optional arguments with defaults from connection
    sync_parser.add_argument(
        '--schema',
        help='Snowflake schema (defaults to connection if available)'
    )
    sync_parser.add_argument(
        '--database',
        help='Snowflake database (defaults to connection if available)'
    )
    
    # Connection arguments
    sync_parser.add_argument(
        '--snowflake',
        metavar='NAME',
        help='Snowflake connection name (defaults to primary connection)'
    )
    sync_parser.add_argument(
        '--salesforce',
        metavar='NAME',
        help='Salesforce connection name (defaults to primary connection)'
    )
    
    # Sync options
    sync_parser.add_argument(
        '--match-field',
        default='ID',
        help='Field to use for matching records (default: ID)'
    )
    sync_parser.add_argument(
        '--use-stage',
        action='store_true',
        help='Use Snowflake stage for large datasets'
    )
    sync_parser.add_argument(
        '--stage-name',
        help='Snowflake stage name (required if --use-stage is specified)'
    )
    sync_parser.add_argument(
        '--force-full-sync',
        action='store_true',
        help='Force a full sync regardless of previous sync status'
    )
    sync_parser.add_argument(
        '--force-bulk-api',
        action='store_true',
        help='Force use of Bulk API 2.0 instead of regular API'
    )
    sync_parser.add_argument(
        '--existing-job-id',
        help='Optional existing Bulk API job ID to use'
    )
    sync_parser.add_argument(
        '--no-delete-job',
        action='store_true',
        help='Do not delete the Bulk API job after completion'
    )
    sync_parser.add_argument(
        '--where',
        help='Optional SOQL WHERE clause to append to the Salesforce query (e.g., "IsPersonAccount = False")'
    )

    # retl command
    deleted_parser = subparsers.add_parser(
        'mark-deleted',
        help='Mark synced rows that Salesforce no longer has',
        description='Compare a synced table with every Id the object holds, and set IsDeleted on '
                    'rows with no match (records hard-deleted or purged between syncs). '
                    'Writes nothing to Salesforce.'
    )
    deleted_parser.add_argument('--sobject', required=True, help='Salesforce object name')
    deleted_parser.add_argument('--table', required=True, help='Snowflake table name')
    deleted_parser.add_argument('--schema', help='Snowflake schema')
    deleted_parser.add_argument('--database', help='Snowflake database')
    deleted_parser.add_argument('--snowflake', metavar='NAME', help='Snowflake connection name')
    deleted_parser.add_argument('--salesforce', metavar='NAME', help='Salesforce connection name')
    deleted_parser.add_argument('--max-fraction', type=float, default=0.05,
                                help='Mark nothing if more than this share of live rows is missing (default 0.05)')
    deleted_parser.add_argument('--dry-run', action='store_true', help='Count the rows without marking them')

    retl_parser = subparsers.add_parser(
        'retl',
        help='Reverse ETL: push data from Snowflake or Databricks into Salesforce using Bulk API ingest',
        description='Push rows from a warehouse SQL query into a Salesforce SObject using Bulk API 2.0 ingest'
    )

    retl_parser.add_argument(
        'operation',
        choices=['upsert', 'insert', 'update', 'delete'],
        help='Operation to perform in Salesforce'
    )
    retl_parser.add_argument(
        '--sobject',
        required=True,
        help='Salesforce object name (e.g., Account)'
    )

    # SQL source (one of)
    retl_sql_group = retl_parser.add_mutually_exclusive_group(required=True)
    retl_sql_group.add_argument(
        '--sql',
        help='SQL SELECT that outputs Salesforce field columns'
    )
    retl_sql_group.add_argument(
        '--sql-file',
        help='Path to a file containing the SQL SELECT'
    )

    retl_parser.add_argument(
        '--match-field',
        help='External ID field for matching records (required for upsert)'
    )
    retl_parser.add_argument(
        '--batch-size',
        type=int,
        default=25000,
        help='Upsert batch size (default: 25000)'
    )
    # One warehouse per run: --snowflake names an lht connection, --databricks a
    # ~/.databrickscfg profile, and passing both is a mistake worth reporting.
    retl_parser_warehouse = retl_parser.add_mutually_exclusive_group()
    retl_parser_warehouse.add_argument(
        '--snowflake',
        metavar='NAME',
        help='Snowflake connection name (defaults to primary connection)'
    )
    retl_parser_warehouse.add_argument(
        '--databricks',
        nargs='?',
        const='',
        metavar='PROFILE',
        help='Read from Databricks instead of Snowflake, via Databricks Connect. '
             'PROFILE is a ~/.databrickscfg profile; omit it to use DATABRICKS_* '
             'environment variables or the DEFAULT profile'
    )
    retl_parser.add_argument(
        '--salesforce',
        metavar='NAME',
        help='Salesforce connection name (defaults to primary connection)'
    )
    retl_parser.add_argument(
        '--clear-nulls',
        action='store_true',
        help="Send NULL as #N/A so Salesforce clears the field (upsert/update). Without it a NULL "
             "is an empty cell, which Salesforce treats as 'leave unchanged'"
    )
    retl_parser.add_argument(
        '--log-results',
        action='store_true',
        help='(Best-effort) Log ingest results into LOGS schema tables in the warehouse'
    )
    retl_parser.add_argument(
        '--log-schema',
        metavar='SCHEMA',
        default='LOGS',
        help="Schema for the log tables (default: LOGS): the job history written on "
             "every run, and the per-record results from --log-results. Qualify it "
             "(e.g. main.lht_logs) rather than relying on the session's current "
             "database or catalog"
    )
    retl_parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Show detailed progress and debug output'
    )
    
    # merge command
    merge_parser = subparsers.add_parser(
        'merge',
        help='Merge Salesforce records in Salesforce, with master/loser pairs from a warehouse query',
        description='Merge Salesforce records inside Salesforce using the SOAP API merge() call. The '
                    'query returns one row per record to merge away: MasterId survives, LoserId is '
                    'merged into it. The master keeps its field values; the loser\'s related records '
                    'move to it. Exits non-zero if any merge fails. Salesforce refuses to merge accounts '
                    'that both relate to the same contact: remove the loser\'s redundant '
                    'AccountContactRelation first.'
    )
    merge_parser.add_argument(
        '--sobject',
        required=True,
        help='Salesforce object whose records are merged (Account, Contact or Lead)'
    )
    merge_sql_group = merge_parser.add_mutually_exclusive_group(required=True)
    merge_sql_group.add_argument(
        '--sql',
        help='SQL SELECT returning MasterId and LoserId columns'
    )
    merge_sql_group.add_argument(
        '--sql-file',
        help='Path to a file containing the SQL SELECT'
    )
    # One warehouse per run: --snowflake names an lht connection, --databricks a
    # ~/.databrickscfg profile, and passing both is a mistake worth reporting.
    merge_parser_warehouse = merge_parser.add_mutually_exclusive_group()
    merge_parser_warehouse.add_argument(
        '--snowflake',
        metavar='NAME',
        help='Snowflake connection name (defaults to primary connection)'
    )
    merge_parser_warehouse.add_argument(
        '--databricks',
        nargs='?',
        const='',
        metavar='PROFILE',
        help='Read from Databricks instead of Snowflake, via Databricks Connect. '
             'PROFILE is a ~/.databrickscfg profile; omit it to use DATABRICKS_* '
             'environment variables or the DEFAULT profile'
    )
    merge_parser.add_argument(
        '--salesforce',
        metavar='NAME',
        help='Salesforce connection name (defaults to primary connection)'
    )
    merge_parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Validate the pairs and report the merge requests without sending anything to Salesforce'
    )
    merge_parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Show detailed progress and debug output'
    )

    # list-jobs command
    list_jobs_parser = subparsers.add_parser(
        'list-jobs',
        help='List Bulk API 2.0 jobs from Salesforce',
        description='List all Bulk API 2.0 query jobs from Salesforce'
    )
    list_jobs_parser.add_argument(
        '--salesforce',
        metavar='NAME',
        help='Salesforce connection name (defaults to primary connection)'
    )
    list_jobs_parser.add_argument(
        '--api-version',
        default='v58.0',
        help='Salesforce API version (default: v58.0)'
    )
    
    # show-job command
    show_job_parser = subparsers.add_parser(
        'show-job',
        help='Show details about a specific Bulk API 2.0 job',
        description='Show detailed information about a specific Bulk API 2.0 query job from Salesforce'
    )
    show_job_parser.add_argument(
        'job_id',
        help='The ID of the Bulk API 2.0 job to retrieve'
    )
    show_job_parser.add_argument(
        '--salesforce',
        metavar='NAME',
        help='Salesforce connection name (defaults to primary connection)'
    )
    show_job_parser.add_argument(
        '--api-version',
        default='v58.0',
        help='Salesforce API version (default: v58.0)'
    )
    
    # get-job-results command
    get_job_results_parser = subparsers.add_parser(
        'get-job-results',
        help='Download ingest job result CSVs (successful, failed, unprocessed)',
        description='Download successfulResults, failedResults, and unprocessedrecords for a Bulk API 2.0 ingest job'
    )
    get_job_results_parser.add_argument(
        'job_id',
        help='The ID of the Bulk API 2.0 ingest job'
    )
    get_job_results_parser.add_argument(
        '--salesforce',
        metavar='NAME',
        help='Salesforce connection name (defaults to primary connection)'
    )
    get_job_results_parser.add_argument(
        '--api-version',
        default='v58.0',
        help='Salesforce API version (default: v58.0)'
    )

    # delete-job command
    delete_job_parser = subparsers.add_parser(
        'delete-job',
        help='Delete a specific Bulk API 2.0 job',
        description='Delete a specific Bulk API 2.0 query job from Salesforce'
    )
    delete_job_parser.add_argument(
        'job_id',
        help='The ID of the Bulk API 2.0 job to delete'
    )
    delete_job_parser.add_argument(
        '--salesforce',
        metavar='NAME',
        help='Salesforce connection name (defaults to primary connection)'
    )
    delete_job_parser.add_argument(
        '--api-version',
        default='v58.0',
        help='Salesforce API version (default: v58.0)'
    )
    
    return parser


def main(args: Optional[List[str]] = None) -> int:
    """
    Main entry point for CLI.
    
    Args:
        args: Optional command line arguments (for testing). If None, uses sys.argv.
        
    Returns:
        Exit code (0 for success, non-zero for error)
    """
    parser = create_parser()
    parsed_args = parser.parse_args(args)
    
    # Route to appropriate command handler
    if parsed_args.command == 'create-connection':
        if parsed_args.snowflake:
            return snowflake()
        elif parsed_args.salesforce:
            from lht.cli.commands.create_connection import salesforce
            return salesforce()
        else:
            parser.error("Connection type required. Use --snowflake or --salesforce")
    elif parsed_args.command == 'list-connections':
        return list_connections_cmd()
    elif parsed_args.command == 'edit-connection':
        return edit_connection()
    elif parsed_args.command == 'set-primary':
        from lht.cli.commands.set_primary import set_primary
        return set_primary(parsed_args.connection_name)
    elif parsed_args.command == 'connect':
        from lht.cli.commands.connect import connect
        return connect(parsed_args.connection_name)
    elif parsed_args.command == 'sync':
        from lht.cli.commands.sync_sobject import sync_sobject
        return sync_sobject(
            sobject=parsed_args.sobject,
            table=parsed_args.table,
            schema=parsed_args.schema,
            database=parsed_args.database,
            snowflake_connection=parsed_args.snowflake,
            salesforce_connection=parsed_args.salesforce,
            match_field=parsed_args.match_field,
            use_stage=parsed_args.use_stage,
            stage_name=parsed_args.stage_name,
            force_full_sync=parsed_args.force_full_sync,
            force_bulk_api=parsed_args.force_bulk_api,
            existing_job_id=parsed_args.existing_job_id,
            delete_job=not parsed_args.no_delete_job,
            where_clause=parsed_args.where
        )
    elif parsed_args.command == 'mark-deleted':
        from lht.cli.commands.mark_deleted import mark_deleted
        return mark_deleted(
            sobject=parsed_args.sobject,
            table=parsed_args.table,
            schema=parsed_args.schema,
            database=parsed_args.database,
            snowflake_connection=parsed_args.snowflake,
            salesforce_connection=parsed_args.salesforce,
            max_fraction=parsed_args.max_fraction,
            dry_run=parsed_args.dry_run
        )
    elif parsed_args.command == 'list-jobs':
        from lht.cli.commands.list_jobs import list_jobs
        return list_jobs(
            salesforce_connection=parsed_args.salesforce,
            api_version=parsed_args.api_version
        )
    elif parsed_args.command == 'show-job':
        from lht.cli.commands.show_job import show_job
        return show_job(
            job_id=parsed_args.job_id,
            salesforce_connection=parsed_args.salesforce,
            api_version=parsed_args.api_version
        )
    elif parsed_args.command == 'get-job-results':
        from lht.cli.commands.get_job_results import get_job_results
        return get_job_results(
            job_id=parsed_args.job_id,
            salesforce_connection=parsed_args.salesforce,
            api_version=parsed_args.api_version
        )
    elif parsed_args.command == 'delete-job':
        from lht.cli.commands.delete_job import delete_job
        return delete_job(
            job_id=parsed_args.job_id,
            salesforce_connection=parsed_args.salesforce,
            api_version=parsed_args.api_version
        )
    elif parsed_args.command == 'retl':
        from lht.cli.commands.retl import retl
        return retl(
            operation=parsed_args.operation,
            sobject=parsed_args.sobject,
            sql=parsed_args.sql,
            sql_file=parsed_args.sql_file,
            match_field=parsed_args.match_field,
            batch_size=parsed_args.batch_size,
            snowflake_connection=parsed_args.snowflake,
            salesforce_connection=parsed_args.salesforce,
            databricks=parsed_args.databricks,
            log_results=parsed_args.log_results,
            log_schema=parsed_args.log_schema,
            clear_nulls=parsed_args.clear_nulls,
            verbose=parsed_args.verbose
        )
    elif parsed_args.command == 'merge':
        from lht.cli.commands.merge import merge
        return merge(
            sobject=parsed_args.sobject,
            sql=parsed_args.sql,
            sql_file=parsed_args.sql_file,
            snowflake_connection=parsed_args.snowflake,
            salesforce_connection=parsed_args.salesforce,
            databricks=parsed_args.databricks,
            dry_run=parsed_args.dry_run,
            verbose=parsed_args.verbose
        )
    
    # No command provided
    parser.print_help()
    return 1

