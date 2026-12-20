# Working with synthetic profiles

Use the [sample project](examples/project.json) as the starting point. Work only with invented data. Ordinary text fields cannot tell a real secret from a test string. The commands below need Python 3.10+ and no Docker daemon.

```sh
./kplo validate
./kplo plan --environment dev
./kplo plan --environment staging
```

## Edit and compare

This example simulates another developer changing the dev label after your baseline was recorded. The preview also changes the label, so both the label and the message that references it conflict.

```sh
work=$(mktemp -d)
cp examples/project.json "$work/proposed.json"
python3 - "$work" <<'PY'
import json, pathlib, sys
work = pathlib.Path(sys.argv[1])
project = json.loads((work / 'proposed.json').read_text())
project['environments']['dev']['base']['LABEL'] = 'Alternate'
(work / 'observed.json').write_text(json.dumps(project))
PY
./kplo validate --spec "$work/proposed.json"
./kplo plan --environment dev --spec "$work/proposed.json" --observed "$work/observed.json"
```

Expect exit 3 and `blocked: true`. The output contains field names, states, mapping and the layer defining each preview template. It omits resolved values. Exit 2 means invalid input. Exit 0 means the comparison passed. No command reads a live environment. Without an observed file the baseline is assumed unchanged.

Review divergent changes manually. To keep the other developer's label, update the proposed base to match the observed base and remove the preview label override. Re-run the comparison before exercising the resulting proposal. A successful plan never writes to a service. A demo always starts from scratch and cannot apply to the observed file or an existing server.

```sh
# After editing and reviewing the synthetic proposal
./kplo plan --environment dev --spec "$work/proposed.json" --observed "$work/observed.json" &&
  ./kplo demo --environment dev --spec "$work/proposed.json"
rm "$work/proposed.json" "$work/observed.json"
rmdir "$work"
```

## Resolution rules

- Version 1 accepts only project `demo` and both `dev` and `staging`. Custom plans and demos require an explicit environment. Validation checks both environments and the defaults.
- Each base inherits defaults. Preview inherits its own base. Empty strings override inherited text. Whitespace, newlines and Unicode survive import.
- Resolve `${LABEL}`, `${SUFFIX}` and `${MESSAGE}` after merging each layer. References stay inside the selected configuration. Unknown fields, cycles, token references, shell expressions, duplicate keys and NUL fail validation. Input is limited to 128 KiB and each resolved field to 64 KiB in UTF-8.
- Only `MESSAGE` maps to `DEMO_MESSAGE`. The administrator generates `DEMO_TOKEN` separately. The consumer receives these two fields. A preview rotates the token even if text is unchanged. Rollback restores only the previous message.
- The three-way comparison uses the proposed base, observed base and proposed preview. An observed-only edit is drift. Different edits to the same field conflict. Matching edits converge. Reconcile drift and conflicts before proceeding.

The [upstream trial](https://github.com/KeyPlover/research/blob/main/docs/research/trial.md) motivated keeping explicit child environment filtering. This lab has no arbitrary shell runner, dotenv importer, external provider or automatic merge.
