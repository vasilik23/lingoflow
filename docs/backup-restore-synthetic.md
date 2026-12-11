# Synthetic backup/restore drill and recurring-capture rollout

## Local smoke test

Run without production access. Requires PostgreSQL 17 server/client on PATH,
Bash, Node, Python 3 and OpenSSL with CMS AES-GCM support. Run as a non-root
local user:

```sh
node --test ops/backup-drill.test.mjs
bash ops/backup-drill-synthetic.sh
```

The runner creates two temporary loopback-only clusters with an ephemeral
password, generates source rows and takes a schema/data dump, seals and
encrypts the three-file synthetic archive, then decrypts and verifies it in
a separate directory. It restores through the existing operator CLI and
checks the restored rows, grants, RLS visibility, foreign-key cascade and
nonempty-target guard. Temporary clusters, archives and test keys are
removed on exit. Only synthetic data and local connections are used.

### Receipt — 11 December 2026

PostgreSQL 17.12; backup tooling baseline `5073823`. All 13 Node boundary
tests passed. The runner used the repository's actual
`20261210190302_checkpoint_completions.sql` migration and a minimal locally
created `auth.users` and `auth.uid()`. Two synthetic accounts and two
PL/ES receipts survived the encrypted round trip with their exact values.
The restored policy showed each owner only their own receipt. Restored
grants deny anonymous reading and learner inserts and preserve the writer's
insert grant. Deleting the first synthetic account removed only its receipt.
A second restore was refused because the target was no longer empty.

This is not acceptance of a current production restore. It covers neither
Supabase-managed Auth/Storage nor an off-machine copy, recurring captures,
expiry, external alerts or production RPO/RTO. The dated October acceptance
still covers only the archive verified at that time.

## Suggested operational rollout (not enabled or verified)

1. **Authorize the capture setting and destination.** Confirm a permitted
   always-on operator/runner with a protected source credential and a
   separately permissioned, encrypted off-machine destination. Keep the
   recipient's decryption key separate; the capture runner needs only the
   encryption recipient. Do not copy DB credentials, archives or keys to
   the repository or a CI artifact.
2. **Prepare the capture on synthetic inputs first.** Serialize runs; stage
   files privately and abort on a failed dump before sealing. Record source
   version, snapshot/capture times and release commit. If using the existing
   three separate dumps, prevent overlapping schema migrations and document
   that the files do not share one database snapshot. Encrypt, upload to a
   restricted dedicated prefix and read back and validate the uploaded
   object before recording a successful capture. Keep receipts and alerts
   metadata-only (no SQL, names, credentials or plaintext).
3. **Prove one new capture before scheduling.** Use the existing
   [production restore runbook](backup-restore-drill.md) and an isolated,
   compatible Supabase with outbound integrations disabled. Reconcile
   manifests, Auth, grants/RLS, learner workflows and Storage coverage;
   record observed capture and restoration duration. Choose the schedule
   and failure alert threshold from the approved acceptable data-loss and
   recovery windows. Alert on stale last verified capture, not just on a
   failed command, and confirm the operator actually receives an alert.
4. **Stage expiry independently.** Start by reporting which encrypted
   objects would expire under the approved retention policy and review that
   list. Only then enable retention rules scoped to the backup prefix and
   ensure cleanup does not remove the last known restorable copy. Confirm
   expiry with disposable objects first. Repeat timed restore tests from
   downloaded encrypted copies; creating an archive alone is not a restore.
