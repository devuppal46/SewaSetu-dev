# RTPS deemed-approval recovery runbook

Use this runbook only after deploying the release that contains
`backfill_deemed_approvals.py`. The recovery tool is intentionally safe by
default: it reports the number of overdue pending applications unless the
operator explicitly supplies `--apply`.

## Before the recovery

1. Confirm the deployment is running the intended commit and that the
   scheduler container has been rebuilt:

   ```sh
   docker compose up -d --build
   docker compose ps
   ```

2. Create a restricted database backup before changing any records. Store it
   outside the repository and do not upload it with the submission.

   ```sh
   docker compose exec -T db pg_dump -U sewasetu -Fc sewasetu > pre-rtps-backfill.dump
   ```

3. Run the dry run and record only the aggregate count and timestamp.

   ```sh
   docker compose exec scheduler python /app/scripts/backfill_deemed_approvals.py
   ```

4. Compare the dry-run count with the overdue-pending count in the admin
   dashboard. Investigate any unexpected mismatch before applying the repair.

## Apply the legally required approvals

After the dry-run count is understood and the backup is complete, run:

```sh
docker compose exec scheduler python /app/scripts/backfill_deemed_approvals.py --apply
```

The command delegates to the normal deemed-approval job. It changes only rows
whose status is `PENDING` and whose `submitted_at` timestamp is at least 15
days old. It records `DEEMED_APPROVED`, the decision time, and `RTPS-AUTO` as
the decision source. Re-running it is safe: already decided applications are
not selected again.

## Verify the recovery

Confirm no overdue pending applications remain:

```sh
docker compose exec -T db psql -U sewasetu -d sewasetu -c \
  "SELECT count(*) FROM applications WHERE status = 'PENDING' AND submitted_at <= NOW() - INTERVAL '15 days';"
```

Then verify all of the following:

- The scheduler log records the completed job and its approved count.
- A controlled test account displays **Approved under RTPS deemed approval**
  in the citizen status portal.
- A second dry run reports no historical backlog, apart from files that become
  overdue after the first run.

If the count or result is unexpected, stop and investigate. Do not manually
delete applications or reverse an RTPS decision without an authorised legal
and operational review.
