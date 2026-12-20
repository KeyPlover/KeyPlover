# Rehearsing a stale snapshot restore

Run `./kplo demo --web --environment staging` after the [image preparation step](README.md#try-it). This rehearses a failure of one disposable OpenBao node. Vaultwarden, the administrator and the offline custody container survive. The demo never restores a real instance.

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
2. Encrypt the snapshot using OpenSSL CMS with AES-256-GCM and a fresh recipient key in the offline container. The launcher retains the encrypted bytes in memory. The administrator keeps its initialization material and recovery records in separate temporary storage.
3. Revoke the test grant and publish C. Capture the source audit segment. Delete the original server and its temporary state. Start a new empty node with the same lab configuration.
4. Require the truncated archive to fail decryption. Authenticate the intact archive before forwarding bytes. Initialize the target separately and force-restore only into this newly created lab node. Wait for the restored barrier to seal. Unseal with the source material and check the journal, current values and policy.
5. Replay the test grant revocation and verify denial. Recreate the isolated AppRole mount to retire old login material. Reject the old login, restore C, and compare the other three configurations. Any failure terminates the run before the new broker starts.
6. Write a checkpoint containing the source audit digest in its path. Run the new broker, repeat access and revocation tests, then inspect the target audit segment for that checkpoint. Both samples must include matching request and response IDs for login, the current path and revocation. Seal OpenBao and require the broker to reject another launch.

## Limits

The single-node restore uses surviving administrative state and an independent temporary encryption key. Losing either container, losing the host or losing the post-snapshot replacement is outside the recovery model. The lab does not offer a portable backup, durable revocation ledger, independent operators, a recovery time guarantee or tamper-proof logs. The audit checkpoint connects captured segments but cannot detect every missing event. No Vaultwarden database is restored. Review [security limitations](SECURITY.md) before extending this workflow.
