"""Safely repair RTPS deemed approvals that were missed while cron was broken.

Run without arguments first to inspect the affected count.  Only ``--apply``
invokes the normal deemed-approval job and changes production records.
"""

import argparse
from datetime import datetime, timedelta

import deemed_approval


def overdue_pending_count(now=None):
    """Return the number of pending applications past the statutory SLA."""
    now = now or datetime.now()
    cutoff = now - timedelta(days=deemed_approval.SLA_DAYS)
    conn = deemed_approval.psycopg2.connect(
        host=deemed_approval.config.get("database", "host"),
        port=deemed_approval.config.get("database", "port"),
        dbname=deemed_approval.config.get("database", "name"),
        user=deemed_approval.config.get("database", "user"),
        password=deemed_approval.config.get("database", "password"),
    )
    cur = conn.cursor()
    try:
        cur.execute(
            """SELECT count(*) FROM applications
               WHERE status = 'PENDING' AND submitted_at <= %s""",
            (cutoff,),
        )
        return cur.fetchone()[0]
    finally:
        cur.close()
        conn.close()


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Repair RTPS deemed approvals missed while the scheduler was unavailable."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="apply the legally required approvals; without this flag the command is a dry run",
    )
    args = parser.parse_args(argv)

    if args.apply:
        print("Applying RTPS deemed approvals for all currently overdue pending applications.")
        deemed_approval.main()
        return 0

    count = overdue_pending_count()
    print(
        "Dry run: %d pending applications are overdue under the RTPS SLA. "
        "Review this count, take a database backup, then re-run with --apply." % count
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
