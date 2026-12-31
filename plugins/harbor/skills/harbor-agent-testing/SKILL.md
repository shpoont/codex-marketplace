---
name: harbor-agent-testing
description: Run, resume or review a project's Harbor comparison. Use this skill to finish interrupted tests, repeat existing suites, investigate results, inspect a saved trial or ATIF trace, create agent tests, check compatibility, upgrade or roll back. Reserve Official Harbor Exec for specific harbor exec jobs.
---

# Harbor Agent Testing

**Read and apply the [package safeguards](../../references/official-skill-policy.md)
first, in a separate step.** In this file's path, replace
`skills/harbor-agent-testing/SKILL.md` with `references/official-skill-policy.md`.
If the read fails, correct the path and read the policy successfully before
opening other references. Design or review alone authorizes neither execution nor publication.

Identify the user's decision, project criteria, current stage, existing evidence,
next necessary action and stopping condition. On resumption, reconcile the
[working record](references/evaluation-workflow.md#working-record-and-resumption)
and original inputs before repeating work. For setup, compatibility, upgrades
or rollback, read [project runtime](references/project-runtime.md) next.
Default to the pinned private GHCR base for compatible new Docker cases.
For setup or migration, inspect the harness and [assess existing cases](references/project-runtime.md#choose-an-image)
before proposing a switch. On repeats, keep the project's command and image pins.
Route specific mechanics to the [relevant official skill](#operational-work).

For new tests of structured JSON answers, use the [case templates](references/repeat-comparisons.md#create-ordinary-cases) before writing scaffolding. Keep the project’s grading criteria.

## Existing suite

1. Start with the documented status or preflight. Use its verified summary.
   Inspect the launcher and recorded runtime only for gaps. Use [checksums and exact pins](references/project-runtime.md#inspect-dependencies).
   Never print entire dependency files such as `requirements.txt` or lockfiles,
   even on first read. Searching for `sha256` can print every hash.
   Verify the [selected installation](references/project-runtime.md#run-existing-tests)
   and effective settings before relying on them.
2. **Use existing evidence.** Match the project summary or preflight to the
   question, frozen inputs, roles, rounds, rubric and evidence requirements.
   Keep valid failures. Never retry to improve a score. Skip raw logs and
   individual records unless a required check, specific gap or dispute needs
   them. Read only the relevant excerpt. [Check trace evidence](references/validated-recipes.md#check-trace-evidence)
   for a disputed ATIF record or [inspect a saved trial](references/trial-viewer.md)
   for one reply.
3. **For authorized execution, use the project's verified command by default.**
   Let the runner verify, wait, recover and report. Review its summary as above.
   For a new suite use the [project command](references/repeat-comparisons.md#first-time-preparation).
   For a version change, grade or dispute use [scoped results](references/repeat-comparisons.md#inspect-a-project-result).

Apply the [recovery rules](references/evaluation-workflow.md#constraints-and-recovery)
for blockers. Correct ordinary harness problems in canonical sources and rerun
affected checks within the user's limits. Preserve cases, fixtures, generators,
graders, customizations and results.

## Design and interpretation

Load only relevant sections. Complete prerequisites before relying on results.

- [Experiment design](references/experiment-design.md) covers claims, cases, incident reproduction, fair comparisons, access, sessions and simulated users.
- [Verifier assurance](references/verifier-assurance.md) covers evidence, grading, calibration, collection and preflight.
- [Result interpretation](references/result-interpretation.md) covers scores, errors, usage, reuse, reruns and regrading. Optional model-backed [Harbor Analyze](references/result-interpretation.md#analyze-protocol) requires its protocol and cannot verify evidence or change rewards.
- For new Docker, Codex and ChatGPT subscription cases, reuse the closest [validated recipe](references/validated-recipes.md). Review each project migration before starting another. Reuse applicable evidence.

## Operational work

Pass the claim, criteria, evidence needs, calibration, agreed settings and
limits, and any blocker. Follow the selected skill's policy-first entrypoint.
Check installed support and grader correctness independently of upstream examples.

| Mechanics | Skill |
| --- | --- |
| Task scaffold, environment, configuration and README | [$official-create-task](../official-create-task/SKILL.md) |
| Reward Kit criteria, judges and aggregation | [$official-rewardkit](../official-rewardkit/SKILL.md) |
| Specific `harbor exec` job, inputs or map/reduce configuration and artifacts | [$official-harbor-exec](../official-harbor-exec/SKILL.md) |
| Adapter scaffold in a compatible checkout | [$official-create-adapter](../official-create-adapter/SKILL.md) |
| Separately authorized Harbor Hub publication | [$official-publish](../official-publish/SKILL.md) |
| Separately authorized Hugging Face parity PR or upload | [$official-upload-parity-experiments](../official-upload-parity-experiments/SKILL.md) |

A mention of Exec alone needs no handoff.

## Closeout

Stop when the decision or stopping condition is met. Lead with the decision
or blocker, evidence links and next action or reason to stop. For comparisons,
include frozen inputs and protocol, selected runtime version, effective role
settings, progress and exceptions. Fill gaps from the relevant record or state
what is missing or uncertain. Separate setup, calibration and component
checks from observed behavior and demonstrated repair. Follow [results and closeout](references/evaluation-workflow.md#results-and-closeout)
and state unfinished work.
