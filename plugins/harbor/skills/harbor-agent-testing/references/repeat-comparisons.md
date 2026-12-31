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

## Create ordinary cases

For a project that grades a final JSON object, use `cases` with the checked
0.31.0 profile. Keep the project's rule and criteria explicit. Write one
input file such as `cases.json`. Only the public `brief`, user `turns` and
selected skill belong in participant inputs.

```json
{"brief":"Return the revised quantity as a JSON object with a count field.",
 "cases":[{"id":"revision","criterion":"Use the corrected quantity.",
 "turns":["Count five items.","Remove two."],
 "expected":{"count":3},"wrong":{"count":5}}]}
```

Add top-level `"rule":"all-pass"` only when every final artifact must pass
and those grades fully determine readiness. Otherwise leave it out.
Use one turn for a single request. Add a shorter case ending at the incident
for a required intermediate check. The separate verifier compares the final
`answer.json` exactly, ignoring object key order. It checks isolation on
every turn. Review the conversation separately when wording or prior turns
matter. Keep custom graders, services and pinned cases on their native path.

To evaluate a skill, add `"skill":{"path":"skills/counter","version":"1.0"}`
at the top level, relative to the input. Supply the actual version and only
the intended skill directory. Use the exported command from
[first-time preparation](#first-time-preparation). With approved Sol / High
settings and ChatGPT sign-in, generate tasks without dispatching anything.

```sh
python -IB "$PRIVATE/harbor.pyz" cases cases.json --profile "$PROFILE" --output "$PRIVATE/tasks" --model openai/gpt-6.1-sol --effort high
python -IB "$PRIVATE/harbor.pyz" suite "$PRIVATE/tasks/controls.json" --profile "$PROFILE" --state "$PRIVATE/calibration"
```

Omit both model flags to generate controls alone. Use the final `suite`
summary. `calibration` shows expected and actual grades. `verified_participants`
shows each eligible new unpaired result, the turn and session counts and
whether a supplied skill was verified. Both lists show up to eight records.
For authorized `finding` checks, use the row's `id`, `record` and
`final_step` or a listed step from `steps` (first eight). Keep replies private.

Once both controls for each generated case match and the run is authorized,
pass their original run directory to the participants.

```sh
python -IB "$PRIVATE/harbor.pyz" suite "$PRIVATE/tasks/participants.json" --profile "$PROFILE" --state "$PRIVATE/participants" --calibration "$PRIVATE/calibration/run" --live
```

Include the same `--calibration` on resume, `status` and `decision`. For
`compare`, supply each version’s run with `--old-calibration` and
`--new-calibration`. A completed run can still be unresolved. Restore the
original evidence when missing. A summary cannot establish calibration.
Keep prior runs intact and use fresh output for repeats or added cases.

## First-time preparation

Only when needed and authorized, extend the existing launcher. Edit canonical
sources. Keep custom masking, grading and reporting with the project. If the
project already implements these steps, skip setup.

For a new suite, use the [project profile](project-runtime.md#choose-a-profile)
and native separate-verifier tasks. Keep the profile, command and state in
durable private storage outside the checkout. Set `PROFILE` to the checked profile, `PRIVATE` to that directory
and `SKILL_DIR` to Harbor Agent Testing. Use the checked Python 3.14
interpreter for `python` below. Record its path with the exported command
digest so a new shell uses the same interpreter. No installed plugin is needed for repeats.

```sh
python -IB "$SKILL_DIR/scripts/comparison" install "$PRIVATE/harbor.pyz"
python -IB "$PRIVATE/harbor.pyz" --help
python -IB "$PRIVATE/harbor.pyz" suite spec.json --profile "$PRIVATE/profile" --state "$PRIVATE/run-01"
```

Use the help example for the spec. Give each case a native task directory
and link it to its requirement in the rubric. Calibrate correct and plausible
incorrect outputs. Each separate verifier must [record its isolation check](validated-recipes.md#start-or-migrate-a-project)
in `checks.json`, including on an expected failure. Use a fresh state for an added incident or repeat. Keep
the original state and add `--resume` for interrupted work. Only include
`--live` when the configured model roles are authorized. The suite prepares
compatible new tasks, preserves prepared pins and checks recorded inputs
before resuming. For other tasks retain the verified project launcher.

For a read-only check, use `status "$PRIVATE/run-01/frozen.json" --output "$PRIVATE/run-01/run"`
with the same command. Check the original profile before launching work.
A storage location alone cannot enforce permissions. Preserve access controls
for the entire private directory.

For existing prepared comparisons keep the commands below. Use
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

## Inspect a project result

Run the following actions with the same exported command. RUN means the
original state's `run` subdirectory. Share only the permitted summary.

- For an ordinary participant, `"session": "auto"` chooses one fresh turn
  or a continuous multi-step session. Specify `fresh` for a new reader.
  Use `"skill": {"path":"subjects/release-notes","version":"1.0"}` to
  bind a single supplied participant skill by name, version and content.
  Preserve the selected files for every historical run.
- Read `decision` in the final `suite` or `status` output. Execution exit
  codes still describe the run. Only a complete, explicit project rule
  can yield `proceed`. For an ordinary native selection this may be
  `"decision":{"rule":"all-pass"}`. Paired thresholds apply only to their
  reviewed cases. Participant counts include both arms. Missed wins are
  separate from failed attempts. Failure references select records for
  authorized inspection. The summary shows at most eight examples per list.
- `decision RUN` lists eligible records. Supply `--grades FILE` for independent
  project grades (also available on `status`). The private file has `plan` (the plan SHA-256), `rule`
  (`"all-pass"` only when that is the project's rule, otherwise `null`) and
  `judgments` keyed by participant job ID. Each entry contains `record`
  (SHA-256 of that job's record.json), `valid` and `critical` booleans and
  `state` (passed, failed, excluded or pending). Leave missing reviews pending.
  Keep specialized decisions with their project grader. Explain remaining
  work, changed criteria and the next action. Never turn a recording into a
  correctness grade.
- `compare OLD_RUN NEW_RUN` checks equivalent inputs for a version change.
  Supply both `--old-grades FILE` and `--new-grades FILE` when the project
  owns independent grades. Withhold noncomparable results.
- Only for an authorized dispute use `finding RUN --job ID --record SHA256
  --step NAME --field reply --limit 600`. Select `grade` for the attempt
  grade. Respect withheld reviews and the [viewer rules](trial-viewer.md).
  The project controls access to originals.
- For a project-managed transfer, `workspace TREE --receipt FILE` records
  types, modes and file hashes. Verify the copy with the same receipt and
  `--verify SHA256 --read-only`, adding `--mounts FILE --destination /handoff`
  for the isolated reader's Docker Mounts array. Extend only the scan with
  `--scan-seconds 300` if required. The project still supplies isolation,
  transport and independent grading. A failed transfer blocks that grade.
