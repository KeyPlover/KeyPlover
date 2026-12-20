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

The optional team database and checkout files contain plaintext synthetic templates. Keep them in a private local directory outside Git. Actor names simulate roles. Workspace owners can impersonate actors or change history. The approval check applies to `demo --approved` at admission. It provides no access control over standalone demos.

The [VM drill](RECOVERY.md#two-host-drill-with-disposable-virtual-machines) additionally trusts the local kernel, system tools, hypervisor and user who holds all three media. It transfers synthetic recipient keys and the temporary owner password on separate unencrypted tmpfs-backed disks. Never attach these disks to other machines or publish them. The VM build uses no host Docker socket inside the guests.

## Cleanup

Normal exits, test failures and handled interrupts trigger cleanup by random run label. A host failure or SIGKILL can prevent cleanup. Inspect only the affected run using the printed name, for example `docker ps -a --filter label=keyplover.lab=RUN_NAME`. Stop and remove only the listed lab containers after checking their identities. An interrupted parent may also leave a kp-archive-* directory in the temporary directory or kp-custodians-* and kp-owner-* directories in /dev/shm. Confirm ownership and the affected run before removing any remnants. No persistent database or host port is required.

## Reporting

Use [private vulnerability reporting](https://github.com/KeyPlover/KeyPlover/security/advisories/new) for KeyPlover issues. If unavailable, request a private contact channel from a maintainer without disclosing details publicly. Include the commit, platform and a minimal synthetic reproducer. Do not send live credentials, raw service logs or account data. Follow the relevant upstream security process for upstream issues.
