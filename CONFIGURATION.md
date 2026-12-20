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

## Editing and reviewing a shared draft

Run `python3 tests/review_demo.py` after image preparation for the complete automated example. For a manual run, use a temporary private directory and two copies of revision 1. This local lab simulates contributors under one OS account. Names select synthetic roles and provide no identity verification.

```sh
work=$(mktemp -d)
db="$work/review.db"
./kplo team "$db" init --environment dev --spec examples/project.json
./kplo team "$db" checkout --revision 1 --out "$work/alice.json"
./kplo team "$db" checkout --revision 1 --out "$work/bob.json"
```

In Alice's file, change only `environments.dev.preview.LABEL`. In Bob's file, change only `environments.dev.preview.SUFFIX`. Use invented text. Then run the commands below in order so Bob creates revision 3.

```sh
./kplo team "$db" edit --revision 1 --actor alice --spec "$work/alice.json"
./kplo team "$db" edit --revision 1 --actor bob --spec "$work/bob.json"
./kplo team "$db" submit --revision 3 --actor bob
./kplo team "$db" review --revision 3 --actor casey --out "$work/review.json"
./kplo team "$db" history
```

The review prints a field-level plan and the template changes since revision 2. Inspect the complete merged fixture in the private review file. Confirm both edits and the environment. The token remains a generation instruction. File outputs refuse to overwrite existing files.

If a correction is needed, run `./kplo team "$db" request-changes --revision 3 --actor casey`. This closes the review. An editor checks out revision 3, makes a correction and submits the new revision for another review. Otherwise approve and run the reviewed snapshot.

```sh
./kplo team "$db" approve --revision 3 --actor casey
./kplo demo --approved "$db" --revision 3 --environment dev
rm "$work/alice.json" "$work/bob.json" "$work/review.json" "$db"
rmdir "$work"
```

### How races and decisions work

- SQLite serializes short transactions. Each edit supplies the revision it started from. Only the selected preview can change. Independent template edits merge. Conflicting edits to a field fail without a write. Check out the newest revision, reconcile the field manually and retry against that revision. The merged configuration must still validate, including reference cycles.
- Alice and Bob are editors. Alice owns the initial draft. Only the author of the latest edit can submit that revision. Casey and Drew are reviewers. A reviewer must first review that same revision to approve or request changes. The first terminal decision closes review.
- Every edit creates a new draft. Approvals never carry over. The approved demo checks the environment, current revision, stored content digest and approval events in one transaction. An admitted run uses that snapshot through completion. Later edits affect future admission.
- This is a local review simulation. Anyone controlling the workspace can choose any actor or rewrite the file. The database holds synthetic text and event history, never generated credentials. Use only a database you created. Ordinary standalone demos remain available independently. Each demo has a single publisher and disposable backend.
