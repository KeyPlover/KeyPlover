# KeyPlover

[![Synthetic lab](https://github.com/KeyPlover/KeyPlover/actions/workflows/lab.yml/badge.svg)](https://github.com/KeyPlover/KeyPlover/actions/workflows/lab.yml)

**Experimental · synthetic credentials only.** KeyPlover tests whether an application can start with just its own secrets while a person's password vault stays locked. It runs stock Vaultwarden and OpenBao side by side. There is no shared session, password copy or custom server.

## Try it

Use Linux AMD64 with Python 3.10+ and a local Docker Engine on a Unix socket. Run as a user who can access Docker. No Python packages are needed on the host.

```sh
git clone https://github.com/KeyPlover/KeyPlover.git
cd KeyPlover
./kplo pull --web
./kplo demo --web
```

The first command after entering the directory downloads pinned images and builds a Chromium test image with hash-checked dependencies. The demo itself runs offline. It creates a disposable test account in the web vault, locks it, and checks the lock throughout the workload run. No browser window or host port opens. A successful run prints ten PASS lines, a cleanup message and exits zero.

For a smaller run, omit `--web` from both commands. This checks Vaultwarden's configuration endpoint before and after the exercise without creating an account. It does not test the lock screen.

## What happens during a run

1. The launcher creates two separate loopback networks with no external interfaces. Vaultwarden 1.37.5 and OpenBao 2.7.4 use temporary storage. The optional browser joins only the password side.
2. A trusted controller initializes single-node Raft and seeds two projects with two environments each. A single-use [AppRole](https://openbao.org/docs/auth/approle/) SecretID produces a token with a maximum lifetime of 60 seconds. A second login with the same SecretID must fail.
3. The workload may read only `current/demo/dev`. The current publication is KV v1. A separate KV v2 mount holds a synthetic historical record. The demo checks that other scopes, history, listing and writes are denied. See [why we separate history](https://github.com/KeyPlover/research/blob/main/docs/research/trial.md).
4. A fixed process runs as UID 65534. It receives two explicitly selected variables, including Unicode and a trailing newline. The controller checks a digest through a private pipe. Values, tokens and digests stay out of terminal output.
5. The controller revokes the workload token and verifies that the next launch stops at authorization. It issues a fresh grant, repeats the successful launch, seals OpenBao and checks that another launch fails. Vaultwarden remains available.
6. Containers and temporary state are removed. Docker images and the optional build cache remain for reuse.

## Limits

This is a test harness, with no arbitrary command execution, persistent data, interactive dashboard, synchronization, external integrations or migration. It does not take a server URL or accept your credentials. Do not point it at real systems. Review the [trust boundaries](SECURITY.md) before running it.

## Contribute

See [contributing](CONTRIBUTING.md), the [roadmap](ROADMAP.md) and [research](https://github.com/KeyPlover/research). Original KeyPlover code is licensed under [AGPL-3.0-only](LICENSE). Upstream images are fetched independently and retain their own licenses. KeyPlover is unaffiliated with Bitwarden, Vaultwarden and OpenBao.
