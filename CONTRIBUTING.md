# Contributing to KeyPlover

Start with a small issue describing the behavior, versions and expected result. Fork the repository, work on a branch and open a pull request. Never use live credentials, real account screenshots or production URLs. See [security reporting](SECURITY.md) for sensitive findings.

Run from the root of a clean checkout.

```sh
python3 -m unittest discover -s tests -v
./kplo validate
./kplo plan --environment staging
./kplo pull --web
./tests/web.sh
python3 tests/review_demo.py
python3 tests/review_demo.py --staging-web
```

The offline suite uses local fixtures, CLI subprocesses and mocks. Try the [conflict walkthrough](CONFIGURATION.md) when changing profile handling. The browser run exercises both upstream services. Keep network-dependent installation in image preparation. Do not add host networking, port mappings, persistent data, user-supplied commands or secret-bearing logs. Include a negative test for each new permission. Verify teardown after a failure. Changes to credentials, policy, storage or image pins need a maintainer's security review.

The [interface](WEB.md) lives in `web/`. The custom item editor in `web/items/` has distinct live and preview stores. Keep `lab/preview.py` static and loopback-only. The workspace has its HTTPS launcher in `lab/web.py` and its workspace sessions in `lab/sessions.py`. The isolated launcher lives in `lab/isolated.py`, opaque TLS relay in `lab/tunnel.py`, WebAuthn and recovery in `lab/security_keys.py` and authenticator in `lab/factor.py`. Browser tests run on the isolated browser image with no external network.

The optional [two-VM drill](RECOVERY.md#two-host-drill-with-disposable-virtual-machines) needs a compatible local KVM host. Authentication, team permissions and audit records live in `lab/access.py`. Review state and merging live in `lab/team.py`. The launcher lives in `kplo`, bootstrap and policy in `lab/admin.py`, configuration resolution in `lab/profiles.py`, publication in `lab/configuration.py`, archive checks in `lab/custody.py` and `lab/recovery.py`, workload access in `lab/worker.py`, the fixed child in `lab/consumer.py`, and the headless lock test in `tests/browser/`. Keep findings and release evidence distinct from proposed features. Contributions must be original or appropriately licensed for distribution under AGPL-3.0-only.
