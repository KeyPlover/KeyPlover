# Security of the experimental lab

No release is supported for real secrets. Use only a disposable local Docker environment you control. Docker administrators, the host, the image supply chain and the controller are trusted. A compromised host can access both services. The launcher controls all containers. Separate Docker namespaces do not protect against a malicious host administrator. No independent audit has been performed.

## Boundaries

|Component|Access and limitations|
|---|---|
|Vaultwarden and optional browser|Dedicated loopback, ephemeral certificate and data. Registration enabled only on the source in the web test. A generated password survives teardown in a separate host tmpfs directory. Chromium accepts the lab certificate and the test disables breach lookup. A visible lock screen does not prove memory erasure.|
|OpenBao|Plain HTTP on loopback shared with the administrator and, during workload tests, the broker. Single unseal share. Temporary single-node Raft and file audit. No external listener.|
|Administrator|Runs as UID 1001 in a dedicated container. Holds the root token, unseal material, synthetic fixtures and recovery journal. Uses a private temporary filesystem. It can read all machine values.|
|Broker|Separate process, mount and PID namespaces. Receives only a narrow AppRole login and expected digest. Its private token is inaccessible to the child. Runs as container root with only UID/GID switching capabilities. No administrative code or storage is mounted.|
|Consumer|Fixed process under UID 65534, no supplementary groups, closed stdin, minimal environment. Shares the broker network. A child can copy any plaintext delivered to it. Revocation does not stop existing processes.|
|Custody|Separate loopback with no OpenBao listener. Uses fresh per-record recipient keys. The launcher handles plaintext, including the SQLite backup and synthetic bootstrap material, in memory. It separates temporary ciphertext from keys and the matching receipt. Both locations trust the same OS user. Host privileged users are inside this trust boundary.|

The lab has no offline credential fallback. The administrator refuses an initialized target. It replays only the synthetic recovery records described in [recovery](RECOVERY.md). The Docker socket is never mounted into a container. Lab containers use the Docker none logging driver. Host swap, diagnostics and crash behavior are outside these protections.

## Review and VM boundaries

The [team workflow](CONFIGURATION.md#synthetic-accounts-and-teams) authenticates a generated 32-byte bearer credential against a SHA-256 verifier in the selected database. Credentials last one hour. The CLI requires a private regular file owned by the current user, refuses symlinks and never passes the credential to Docker. Anyone who can copy a valid file can act as that identity. The local OS owner, bootstrap process and administrator remain trusted. An administrator can issue new test identities. This lab cannot establish independent humans, organizational identity or MFA.

Keep the private database, plaintext synthetic templates and credential files outside Git. Only open workspaces you created. A workspace covers one environment for edits and admission. Its checkout includes the full synthetic fixture for validation. No real data belongs in either environment. The local review database is separate from the service recovery set. Expiration of the bootstrap administrator requires a fresh lab.

The audit stores ordered UTC timestamps, actor, action, result and applicable revision or subject. Rejected unknown credentials use an unknown actor. SQLite triggers prevent ordinary audit updates and deletes. The database owner can replace the file or change its schema. Audit reads exclude the read currently in progress. Argument errors and database failures before authorization may leave no entry. Revocation prevents future access through the team CLI. It cannot stop a running demo or recall files already exported. Standalone demos remain separate.

The [VM drill](RECOVERY.md#two-host-drill-with-disposable-virtual-machines) additionally trusts the local kernel, system tools, hypervisor and user who holds all three media. It transfers synthetic recipient keys and the temporary owner password on separate unencrypted tmpfs-backed disks. Never attach these disks to other machines or publish them. The VM build uses no host Docker socket inside the guests.

## Browser lab

The [interactive lab](WEB.md) starts a separate HTTPS listener on an ephemeral loopback port in a network namespace. The launcher checks for loopback only, drops namespace capabilities and uses temporary Chromium profiles with a per-run certificate key pin. Static files are allowlisted. API calls require the expected host, origin and JSON media type. Responses use a restrictive content security policy and disable caching.

The workspace checks a salted scrypt password verifier. It sends a name and a submitted six-digit code to a separate authenticator container over a private Unix socket. The socket supports verification only. The custodian stores seeds in its own tmpfs and keeps replay and attempt state in memory. It accepts a step only once and limits verification to five attempts per account per minute. Workspace sign-in additionally blocks an account for 60 seconds after five failures. There is no fallback if the custodian stops. Existing sessions retain their normal expiry. This MFA protects KeyPlover sign-in. It does not configure native Vaultwarden two-step login.

The personal client and Vaultwarden share a second loopback-only namespace. A separate Unix socket carries session-scoped operations. The personal container creates a separate synthetic Vaultwarden account per lab user. The stock CLI uses a fresh temporary profile per unlock and trusts only a fixed lab destination with its generated certificate. A name-scoped one-time grant is issued out of band and stored as a digest until consumed or expired. No personal master password, CLI session key or TOTP seed enters the workspace database. CLI profiles and generated master passwords live in the personal container's private tmpfs. The web workflow does not mount OpenBao credentials, workload code into the client or a Docker socket into any container.

Vaultwarden receives client-encrypted login fields. The personal client, HTTPS handler and browser are trusted with decrypted values during use. This is server-assisted decryption inside the lab. The workspace broker relays plaintext in memory. Personal item values are excluded from workspace storage and audit messages. Lock removes the session's CLI profile and clears the UI. Logout, expiry and revocation also request client cleanup. Already delivered values cannot be recalled. Session cookies use Secure, HttpOnly and SameSite Strict. The server checks ownership, active membership and expiry on each request.

The custody boundary separates processes, mounts and credentials on one trusted host. The same Docker administrator can issue both types of code and inspect containers. This does not establish independent people or hardware authenticators. Clipboard history, terminal scrollback, host swap and diagnostics can retain synthetic material. No real credentials or existing Bitwarden profiles belong in the lab.

## Cleanup

For UI runs, inspect only `docker ps -a --filter label=keyplover.ui=RUN_NAME` and the matching kp-web-* and kp-links-* directories in /dev/shm after abnormal termination. Confirm ownership and stop the affected processes before removing remnants.

Normal exits, test failures and handled interrupts trigger cleanup by random run label. A host failure or SIGKILL can prevent cleanup. Inspect only the affected run using the printed name, for example `docker ps -a --filter label=keyplover.lab=RUN_NAME`. Stop and remove only the listed lab containers after checking their identities. An interrupted parent may also leave a kp-archive-* directory in the temporary directory or kp-custodians-* and kp-owner-* directories in /dev/shm. Confirm ownership and the affected run before removing any remnants. No persistent database or host port is required.

## Reporting

Use [private vulnerability reporting](https://github.com/KeyPlover/KeyPlover/security/advisories/new) for KeyPlover issues. If unavailable, request a private contact channel from a maintainer without disclosing details publicly. Include the commit, platform and a minimal synthetic reproducer. Do not send live credentials, raw service logs or account data. Follow the relevant upstream security process for upstream issues.
