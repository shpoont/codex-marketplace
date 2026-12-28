# Repeat a comparison

Apply the [package safeguards](../../../references/official-skill-policy.md).
The project owns its commands, criteria, grading and any migration.

## A prepared project

Use the documented project command, even when the plugin includes newer
tooling. Check its launcher, recorded versions and [active runtime](project-runtime.md#run-existing-tests).
A project preflight can cover those checks. Confirm the frozen cases, roles,
rounds, rubric, settings and evidence requirements still answer the question.
For this plugin's 0.31.0 runner, confirm [both ATIF v1 and v2](validated-recipes.md#check-trace-evidence)
including the v2 events file for native Codex participants and reviewers.
Use verified summaries when they cover these checks.
Resolve any mismatch before spending on the affected work. Keep live execution
within the agreed models, effort, authentication, backend and user limits.

Run once into fresh output, or resume the original attempt after reconciliation.
Let the runner wait, verify evidence, checkpoint and clean up its own resources.
Check milestones or an actionable exception. Avoid repeated calls for status,
full logs or unchanged inputs. A quiet job alone gives no reason to relaunch it.

Use the existing project record or the response for a short handoff.

- State the decision, success rule and identifiers or digests covering both
  the frozen inputs and the protocol.
- Identify effective versions, role settings, isolation and session mode.
- Give completed and planned counts, valid failures, exclusions, uncertainty,
  outstanding checks and links to the report and exact supporting evidence.
- Explain the next decision or why work stops. Separate adaptation from repeat
  costs. Report usage by role with the measurement window, retries and unknowns.
  Distinguish recorded tokens from estimated charges.

Keep required independent checks. Use judgment to design the rubric, interpret
differences and resolve disputes. When checking a behavioral judgment,
inspect the relevant reply, action, grade and criterion together. For other
questions use only the record that answers them.
For a specific reply in a completed 0.31.0 comparison, you can
[inspect one trial in Harbor](trial-viewer.md) after the masked reviews finish.
Record unresolved disagreements and withhold affected conclusions. Keep original grades distinct from regrades and diagnostics.

## If work stops

- **Interrupted.** Check the saved plan, existing owner and ledger. Resume in
  the same output when supported. Wait for an active owner. Reconcile uncertain
  dispatch before any retry. Preserve completed attempts.
- **Invalid configuration or evidence.** Name the failed prerequisite.
  Follow [runtime recovery](project-runtime.md#run-existing-tests) or
  [harness recovery](evaluation-workflow.md#constraints-and-recovery).
  Preserve original records. An invalid transfer cannot support a grade.
- **Valid rejection.** Keep it in the denominator. Explain its effect under
  the rule, even when the process exited nonzero. A completed batch can still
  miss its target. Never rerun to improve the score.

Ordinary authorized repairs need no new approval, chat or fixed request budget.
Stop at actual limits. Ask before a material change to the agreed route or scope.

## First-time preparation

Only when needed and authorized, extend the existing launcher. Edit canonical
sources. Keep custom masking, grading and reporting with the project. If the
project already implements these steps, skip setup.

For compatible separate-verifier tasks, copy the entire `scripts/comparison/`
directory containing [this entrypoint](../scripts/comparison/__main__.py)
beside the project's reviewed profile once. Use `python -IB comparison --help` for the spec and
`python -IB comparison report --help` for the binary review and usage formats.
Use those formats only when they preserve the project's meaning. A workspace
integrity score alone cannot serve as a behavioral baseline.

Set the spec’s `harbor` field to the selected runtime, including for a
new 0.31.0 project. The installed help may show an older example.
Use the [required evidence formats](#a-prepared-project) for comparisons.
Single-format output is for standalone cases.
Freeze once per workload and protocol. For approved changes, preserve the
previous lock and results and use a new lock and fresh output. From the project
directory, place the lock beside the spec. Keep inputs and output outside the
installed plugin and runtime cache.

```sh
python -IB comparison freeze spec.json --profile profile --lock frozen.json
```

## Using the comparison runner

For each authorized repeat with this runner, use fresh output and report
directories. Its brief lists the planned and recorded jobs, new participant
rejections, paired rules, usage estimate and evidence links. Look up omitted
settings or cases when they affect coverage, a required check, interpretation
or a dispute.

While judgments are missing, the report command returns progress counts and
a masked report. Check the project record for the reason. Wait for an active
reviewer or reconcile interrupted work. If the project owes a judgment,
identify the missing review and who can supply it. Preserve masking and use
the project's grading procedure. Never edit a stored verdict to unblock a report.

```sh
python -IB comparison run frozen.json --profile profile --output run-01 --report review-01
```

For model jobs append `--live` only after authorization for every configured
role. For an alternate cache add `--cache DIR` to freeze, run and resume.
For recovery replace `run` with `resume`, keep `run-01` and choose a new report
directory. Exit 1 indicates a new participant rejection. Exit 2 requires
attention. Inspect the evidence before interpreting either.

Rebuild a report offline with `python -IB comparison report run-01 --output review-02`.
Keep the original records and separately retain the archive digest. A report,
archive or zero exit alone establishes neither improvement nor adoption readiness.
