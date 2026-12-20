# Roadmap

The [research repository](https://github.com/KeyPlover/research) records the product comparison and initial recovery trial.

|Stage|Exit evidence|
|---|---|
|First prototype|Reproduce an isolated lock and scoped launch, denial, revocation, sealed state and cleanup with fresh fixtures.|
|Separate authorities|Move the administrative bootstrap and workload broker into separate execution contexts. Demonstrate that a broker cannot retrieve root material and that a child cannot reuse bootstrap authority.|
|Publication and recovery|Publish versioned changes safely to the current store. Test interrupted publication, rollback without restoring revoked values, encrypted restore and audit continuity.|
|Developer workflow|Compare upstream tools before adding commands. Demonstrate lossless synthetic imports, unsupported-field reporting and explicit environment selection.|
|Hardening|Document independent key custody, review upgrade and incident procedures, test additional platforms, and obtain independent security review before considering real data.|

No production deployment or migration is scheduled.
