# Security of the experimental lab

No release is supported for real secrets. Use only a disposable local Docker environment you control. Docker administrators, the host, the image supply chain and the controller are trusted. A compromised host can access both services. The controller holds root and unseal material in memory and also exercises the workload login. This is a functional policy test, not independent administrative custody. No external audit has been performed.

## Boundaries

|Component|Access and limitations|
|---|---|
|Vaultwarden|Ephemeral local certificate and data. Registration enabled only for the optional web test. The browser accepts the lab certificate in an isolated context and disables the password breach lookup.|
|OpenBao|Plain HTTP on its own loopback shared with the controller. Single unseal share. Temporary Raft and audit storage. No external log or backup.|
|Controller|Creates synthetic credentials and handles both administrative and machine operations. Uses the machine token for reads, with no offline fallback. It can see plaintext.|
|Consumer|Separate UID, no supplementary groups, fixed executable, closed stdin, minimal environment. Shares the controller's network. Processes receiving plaintext can copy it. Revocation cannot recall data already fetched or stop an existing job.|

The browser checks that the lock screen is visible. This does not independently prove cryptographic erasure. The worker refuses to initialize an already initialized server. Docker's socket is never mounted into a container. Lab logs use Docker's none driver and service state is temporary. Host swap, system diagnostics and crash behavior are outside this guarantee.

## Cleanup

Normal exits, test failures and handled interrupts trigger cleanup by random run label. A host failure or SIGKILL can prevent cleanup. Inspect only the affected run using the printed name, for example `docker ps -a --filter label=keyplover.lab=RUN_NAME`. Stop and remove only the listed lab containers after checking their identities. No persistent lab database or host port is required.

## Reporting

Use [private vulnerability reporting](https://github.com/KeyPlover/KeyPlover/security/advisories/new) for KeyPlover issues. If unavailable, request a private contact channel from a maintainer without disclosing details publicly. Include the commit, platform and a minimal synthetic reproducer. Do not send live credentials, raw service logs or account data. Follow the relevant upstream security process for upstream issues.
