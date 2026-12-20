# KeyPlover

[![Synthetic lab](https://github.com/KeyPlover/KeyPlover/actions/workflows/lab.yml/badge.svg)](https://github.com/KeyPlover/KeyPlover/actions/workflows/lab.yml)

**Experimental · synthetic credentials only.** KeyPlover runs stock Vaultwarden and OpenBao side by side. A workload receives one configuration while the personal vault stays locked. The lab tests changes, revocation and recovery by destroying the temporary OpenBao server and restoring an older snapshot into a new one.

## Try it

Use Linux AMD64 with Python 3.10+ and local Docker Engine on a Unix socket. The host needs no additional Python packages.

```sh
git clone https://github.com/KeyPlover/KeyPlover.git
cd KeyPlover
./kplo plan --environment staging
./kplo pull --web
./kplo demo --web --environment staging
```

- **Plan** uses generated fixtures in memory. It prints a JSON preview of changed field names for import, update and rollback without contacting Docker. Only the message changes on rollback.
- **Pull** downloads pinned images and builds the optional Chromium test image with hash-checked dependencies. This is the only step of the lab requiring external network access.
- **Demo** runs offline with no published ports. Choose `dev` (default) or `staging`. With `--web`, a headless browser creates a disposable account, locks the web vault and observes the lock during publication and restore. Omit `--web` from both pull and demo for a lighter endpoint-only Vaultwarden check.

A successful run ends with a sealed-backend denial, an available Vaultwarden endpoint, a cleanup message and exit code zero. No backup, key or live service is retained. Images and build cache remain available for reuse.

## What the checks prove

1. **Separate authority.** A privileged container initializes OpenBao 2.7.4. A separate broker receives a one-use [AppRole](https://openbao.org/docs/auth/approle/) grant through stdin. Its token lasts at most 60 seconds. Reads of adjacent configurations, history, role information, policy and snapshots fail. A fixed process under UID 65534 checks two exact values and cannot access the broker's token file.
2. **Safe publication.** A restricted KV v2 journal stages revisions using compare-and-set. A single KV v1 record publishes the complete current configuration. The lab pauses between stage and publish, tests a stale writer and retries a completed operation. Rolling back a message preserves the new credential. See [the original history finding](https://github.com/KeyPlover/research/blob/main/docs/research/trial.md).
3. **Recovery before readmission.** A separate container encrypts a Raft snapshot. The lab then revokes access and replaces a credential. It removes the original server and restores from the older archive. The administrator checks the recovered data, replays the revocation and replacement, and invalidates old AppRole credentials before starting another broker. A checkpoint links the source and recovery audit samples.
4. **Failure behavior.** Revocation and sealing prevent new launches. Vaultwarden 1.37.5 remains independent throughout. Previously delivered plaintext cannot be recalled.

See the [recovery walkthrough](RECOVERY.md), [trust boundaries](SECURITY.md) and [roadmap](ROADMAP.md). This is a disposable single-writer exercise. It accepts no user credentials, real configuration files, external service URLs or arbitrary commands.

## Contribute

Read [contributing](CONTRIBUTING.md) and the [research](https://github.com/KeyPlover/research). Original KeyPlover code is licensed under [AGPL-3.0-only](LICENSE). Upstream images are fetched independently and retain their own licenses. KeyPlover is unaffiliated with Bitwarden, Vaultwarden and OpenBao.
