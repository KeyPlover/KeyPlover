# Roadmap

The [research repository](https://github.com/KeyPlover/research) records the product comparison and initial recovery trial. All results below concern disposable synthetic fixtures.

|Stage|Status and evidence|
|---|---|
|First prototype|Verified a locked Vaultwarden web session alongside scoped launches, denial, revocation, sealing and cleanup.|
|Separate authorities|Verified separate admin, broker and custody containers. The broker receives no root material. The child cannot stat the broker lease. Docker administrators remain trusted.|
|Configuration publication|Verified explicit dev and staging selection, JSON validation, field-only preview, interrupted stage and resume, stale writer denial, retry and message rollback without reverting the token. Single writer only.|
|Recovery|Verified [fresh Raft restoration](RECOVERY.md), archive truncation rejection, post-snapshot replacement and revocation replay, old AppRole denial and an audit checkpoint. The admin and custody containers must survive.|
|Next · independent recovery|Test loss of the administrator and host using isolated restore infrastructure, independently held recovery material, a durable change ledger and remotely retained audit evidence. Define measurable recovery objectives.|
|Next · developer workflow|Compare upstream tools before adding file imports, richer configuration or shared navigation. Require explicit mapping, reversible dry runs, drift and conflict reports, and authorization for every reference.|
|Hardening|Exercise additional platforms and service upgrades. Review incident procedures and obtain an independent security assessment before considering real data.|

No production deployment or migration is scheduled.
