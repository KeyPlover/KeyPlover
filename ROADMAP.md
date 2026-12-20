# Roadmap

The [research repository](https://github.com/KeyPlover/research) records the product comparison and initial recovery trial. All results below concern disposable synthetic fixtures.

|Stage|Status and evidence|
|---|---|
|First prototype|Verified a locked Vaultwarden web session alongside scoped launches, denial, revocation, sealing and cleanup.|
|Separate authorities|Verified separate admin, broker and custody containers. The broker receives no root material. The child cannot stat the broker lease. Docker administrators remain trusted.|
|Configuration publication|Verified explicit dev and staging selection, JSON validation, field-only preview, interrupted stage and resume, stale writer denial, retry and message rollback without reverting the token. Single writer only.|
|Independent recovery drill|Verified [recovery after complete source teardown](RECOVERY.md), stale snapshot replay, old grant denial, audit linkage and a fresh web login with item verification on one host.|
|Developer workflow|Verified [offline validation and three-way planning](CONFIGURATION.md), scoped inheritance, references, explicit mapping, conflict detection and credential-safe rollback in the synthetic lab.|
|Next · separate failure domains|Rehearse physical host loss on disposable hosts with independent key holders, durable replay records and remotely retained audit evidence. Measure recovery time and data loss across interruptions.|
|Next · configuration collaboration|Evaluate concurrent publication and revision review with explicit conflict resolution. Preserve a restricted child environment and reference permissions.|
|Hardening|Exercise additional platforms and service upgrades. Review incident procedures and obtain an independent security assessment before considering real data.|

No production deployment or migration is scheduled.
