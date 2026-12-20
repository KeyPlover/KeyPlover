# Roadmap

The [research repository](https://github.com/KeyPlover/research) records the product comparison and initial recovery trial. All results below concern disposable synthetic fixtures.

|Stage|Status and evidence|
|---|---|
|First prototype|Verified a locked Vaultwarden web session alongside scoped launches, denial, revocation, sealing and cleanup.|
|Separate authorities|Verified separate admin, broker and custody containers. The broker receives no root material. The child cannot stat the broker lease. Docker administrators remain trusted.|
|Configuration publication|Verified explicit dev and staging selection, JSON validation, field-only preview, interrupted stage and resume, stale writer denial, retry and message rollback without reverting the token. Single writer only.|
|Independent recovery drill|Verified [recovery after complete source teardown](RECOVERY.md), stale snapshot replay, old grant denial, audit linkage and a fresh web login with item verification on one host.|
|Developer workflow|Verified [offline validation and three-way planning](CONFIGURATION.md), scoped inheritance, references, explicit mapping, conflict detection and credential-safe rollback in the synthetic lab.|
|Two virtual hosts|Verified [cold recovery](RECOVERY.md#two-host-drill-with-disposable-virtual-machines) after source VM shutdown, including decrypted item contents and machine access checks. One physical host remains trusted.|
|Configuration collaboration|Verified [concurrent editing and revision review](CONFIGURATION.md#editing-and-reviewing-a-shared-draft), conflict handling, change requests, approval invalidation and approved execution.|
|Next · recovery resilience|Test interrupted exports and independent physical infrastructure with externally retained recovery records and audit evidence.|
|Authenticated team workflow|Verified generated workspace credentials, five permission sets, distinct reviewer thresholds, withdrawal, access revocation and recorded admission decisions. [Walkthrough](CONFIGURATION.md#synthetic-accounts-and-teams)|
|Web sessions and MFA|Verified [private Chromium sessions](WEB.md), password and TOTP checks, replay rejection, timeouts, user-scoped items and session termination. Browser profiles share one trusted lab operator.|
|Web interface|Verified search, favorites, generated logins, configuration review, team revocation and audit views in isolated Chromium. Personal items now use a disposable stock Vaultwarden service.|
|Encrypted personal integration|Verified CLI writes and sync, protected backup fields, lock and fresh stock web-client readback. A separate grant gates personal access. [Run the lab](WEB.md)|
|MFA custody|Isolated verification and seed storage from the workspace. Tested replay rejection and loss of the offline custodian. Docker administration is trusted.|
|Next · trust boundaries|Evaluate independent device custody, client-only decryption and external audit retention. Exercise simultaneous personal edits without silent overwrites.|
|Hardening|Exercise additional platforms and service upgrades. Review incident procedures and obtain an independent security assessment before considering real data.|

No production deployment or migration is scheduled.
