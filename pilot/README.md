# School Pilot Release

This rehearsal is limited to fictional records. Keep the existing public showcase and this authenticated service on different databases. The public showcase continues to use the demo entry point. Never use its credentials here.

## Installation

1. Create an empty PostgreSQL database. As its operator run the repository migration runner through 005. On that database apply pilot/schema.sql, pilot/audit.sql, pilot/setup.sql, pilot/enrol.sql, pilot/classroom.sql, pilot/learning.sql, pilot/contact.sql and pilot/services.sql once, after provisioning the runtime role.
2. Provision a dedicated login named school_pilot_runtime with no elevated privileges, no role memberships and no schema creation rights. Apply pilot/runtime.sql and pilot/grants.sql as the owner. Never configure an owner DSN in the web service.
3. Choose either pilot/fictional.sql for the 20-family class rehearsal or the operator setup command for a fresh fictional school. The command accepts a UTF-8 CSV exported by Excel. A mixed roster initially assigns only the first section to the teacher. Staff usernames are globally unique. Parent names are scoped by school code.
4. Set SCHOOL_ENV=fictional-pilot, SCHOOL_PILOT=fictional-v1, SCHOOL_DATABASE_BACKEND=postgres, SCHOOL_DEMO_MODE=0, SCHOOL_POSTGRES_DSN with sslmode=verify-full and a trusted CA, and an exact SCHOOL_PILOT_HOST if Render does not supply RENDER_EXTERNAL_HOSTNAME. Install requirements.txt and psycopg[binary] 3.x. Serve app.school_pilot:app via uvicorn behind the trusted HTTPS proxy. Keep access logs free of credentials. Probe /api/live for process health and /api/ready for database checks.
5. Use the operator command only from a protected environment with PILOT_OWNER_DSN. Never place secrets on the command line or in a URL. Verify the recipient separately before providing their individual one-time code. Store codes privately and delete unused copies. An operator can replace an expired invitation or recover an account with the second command. Expiry is 24 hours. Successful redemption revokes previous sessions.

```sh
python -m scripts.pilot_setup sunrise ./private-codes.json --name "Sunrise Academy" --director director --teacher teacher --csv pilot/sample.csv
python -m scripts.pilot_setup sunrise ./private-replacement.json --recover parent/family
```

## Acceptance

- Test a teacher draft in 5A and an administrator's approval. Deny publication by teachers and requests for unassigned sections.
- Verify class delivery and class-specific marks. Sign out and back in to confirm progress. Check an unrelated school and an unrelated family see no matching records.
- Use Ask AI for saved family tasks and approved FAQ topics. The policy lookup is a school-scoped keyword match. Local structured suggestions stay in the browser. Do not dictate confidential information. Speech processing depends on the browser.
- Preview reminder channels and test local browser notifications only. No background sender, provider credentials, or real recipients are configured.
- Run the PostgreSQL integration workflow with the Chromium flag. Run a restore to a clean disposable database. Revoke PUBLIC access to pilot functions and reapply role grants before connecting to a restored copy because the restore test omits ACLs. Invalidate restored sessions and invites before service. The audit table records school, time, table and operation only.
- For rollback suspend the pilot service, revoke its login, invalidate sessions and return to the last verified build after checking schema compatibility. Preserve source records for the agreed retention period. Never redirect pilot traffic to the public demo.

## Before enrolling a real class

Obtain school authorization, define guardian verification and appropriate consent, review data processing and retention, agree on removal and incident procedures, and test audit access, backups, restore and revocation with the school. Complete production infrastructure checks, malware scanning, monitoring, identity lifecycle and privacy review. Verify delivery consent and provider configuration independently for each outbound channel. The existing production gate remains in force. No real-class enrolment is approved by this release.

## Phase 4 rehearsal

On an existing M30 installation apply setup.sql, enrol.sql, classroom.sql, learning.sql and contact.sql in order, once, as the operator. Back up before applying. Start the new build only after the migration transaction succeeds. Probe /api/ready before opening access. On failure route back to the previous build and preserve the additive tables.

Use an Excel selection with a header or a UTF-8 CSV. Each parent username must be new for the new-family import. Keep codes out of screenshots. The administrator chooses a built-in emblem. Families can submit text homework and save study plans. All teachers assigned to the class can read its family conversations. Do not enter personal information.

Keep email and WhatsApp in preview mode. No remote push worker is installed. Rehearse uncertain sends with a fake provider only. Before enabling real deliveries, verify recipient ownership, consent, provider configuration and an opt-out path. Reconcile ambiguous outcomes before deciding whether to retry.

Before using real records, agree retention windows for attendance, messages, homework and backups with the school. Test school-specific export and erasure, including restored backups. Disable real onboarding until this review and an operational recovery exercise are complete.
