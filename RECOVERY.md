# Rehearsing a stale snapshot restore

Run `./kplo demo --web --environment staging` after the [image preparation step](README.md#try-it). This simulates loss of both services, their administrator, broker, custody container and source process. A parent launcher, temporary recovery records, local images and one trusted Linux host survive. No existing instance is a restore target.

The drill aims to recover revision 4 and the saved web item with no loss through the completed export. The timer starts before launching the fresh recovery process and ends after verification and target cleanup. It excludes image setup, source backup and teardown. A local staging run with Chromium took 33.0 seconds for this phase. This is a measurement on one machine.

## Configuration lifecycle

The selected environment and its three neighbors are generated afresh. Only the administrator writes. It serializes publications, and the broker sees a whole document at one path. For example, staging uses `current/demo/staging` for publication and `history/data/demo/staging` for the journal.

|Revision|Message|Credential|What the run checks|
|---|---|---|---|
|1|Original|A|JSON round trip and a successful child launch|
|2 staged|Updated|B|Revision 1 is still live after the staging process exits. A stale base is rejected.|
|2 published|Updated|B|A new process resumes publication. Repeating it makes no additional write.|
|3|Original|B|Only the non-credential field rolls back. The snapshot contains this revision.|
|4|Original|C|The source rotates after backup. Recovery must reapply the replacement before granting access.|

A, B and C denote distinct generated values. The test does not rotate credentials at an external provider. The importer allows two string fields, rejects duplicates, unknown or missing fields, NUL and oversize values, and preserves whitespace and Unicode. Dry runs show field names only. A pending change or unexpected drift blocks the next stage. Compare-and-set protects the journal. KV v1 has no corresponding compare-and-set, so competing writers to the publication path are unsupported. There is no cross-mount transaction.

## Recovery order

1. Remove the broker. Keep a test grant valid at backup time and save an unused AppRole login for the later denial check. Capture a [Raft snapshot](https://openbao.org/docs/commands/operator/raft/) and record a comparison digest of revisions 1–3.
2. Encrypt the snapshot using OpenSSL CMS with AES-256-GCM in the offline custody container. Revoke the grant, publish C and export a replay ledger. It contains the synthetic bootstrap material, test grant records, replacement, expected history and neighbor digests. Check that the exported head matches revision 4.
3. Save the source audit segment. Run Vaultwarden's built-in SQLite backup while the browser is locked. Encrypt each of the four artifacts with a different temporary recipient. Store ciphertext in a private temporary directory. Store recipient keys and a receipt binding the run, environment and file digests under a separate directory in /dev/shm. The browser test has its own temporary owner password there.
4. Remove all labeled source containers and volumes, verify none remain and exit the source process. Start a fresh process with new containers. Require an exact receipt match and reject a truncated copy of each encrypted record before releasing its authenticated contents. A missing file, stale run, altered part or swapped key stops the drill.
5. Install the SQLite backup before the Vaultwarden listener starts. Disable signups. With `--web`, sign in from a new Chromium session, open the saved item, check the note and lock again.
6. Validate the ledger scope and replacement digest. Initialize an empty OpenBao node and force-restore the older snapshot only into that disposable node. Wait for sealing, unseal with recovered material and check history, current values and policy.
7. Replay the grant revocation and verify denial. Recreate the isolated AppRole mount to retire old login material. Reject the old login, restore C and compare three neighboring configurations. Only then start a new broker.
8. Write a checkpoint containing the source audit digest. Repeat access and revocation tests and check the target audit for that checkpoint. Both samples must include matching request and response IDs for login, the current path and revocation. Seal OpenBao, require a denied launch and verify Vaultwarden availability.

## Limits

This tests independence from source processes on one host. The keys, receipt and archive remain under the same OS identity. A host failure could destroy them together. The ledger covers one known post-snapshot change and revocation. Writes after export, general point-in-time replay, independent operators and remote immutable audit storage remain untested. The checkpoint cannot detect every missing event.

Only the SQLite-backed account and item are exercised. Attachments, Sends, signing key continuity and active sessions are outside this drill. Each target generates fresh server keys. Nothing is retained for later recovery. See [security limitations](SECURITY.md).
