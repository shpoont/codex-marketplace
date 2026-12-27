---
name: harbor-agent-testing
description: Create, run and review repeatable Harbor tests of agent behavior. Use for project test setup, compatibility checks, suite upgrades and rollback. Preserve project criteria and reuse validated recipes.
---

# Harbor Agent Testing

**Read and apply the [Harbor package safeguards](../../references/official-skill-policy.md)
first, in a separate step.** Resolve links from this skill's directory.
If the read fails, correct the path and read the policy successfully before
opening other references.
The policy governs installed-version authority, model, effort, authentication,
user limits, execution, evidence and external writes.

**For suite setup, compatibility, upgrades or rollback**, read
[project runtime](references/project-runtime.md) next. A mention of Exec
alone doesn't require a handoff. Consult Exec only for a specific
`harbor exec` job, input compilation or map/reduce configuration.

**When inspecting an existing suite**, start with the launcher and version record.
Do not print `requirements.txt`, `requirements.lock` or other lockfiles in full,
even on the first read. Use [checksums and exact pins](references/project-runtime.md#inspect-dependencies).
Searching for `sha256` can print every wheel hash.

## Start with the current decision

The project and its acceptance criteria are the source of truth. This skill
owns evaluation methodology and qualified project recipes. The packaged
official skills supply the operational mechanics.

1. Identify the user's decision, current stage, success rule, existing evidence,
   next necessary action and stopping condition. For resumed work, reconcile the
   [working record](references/evaluation-workflow.md#working-record-and-resumption)
   before repeating work. A small review can keep its record in the response.
2. Inspect the existing harness before proposing changes.
   Preserve canonical generators, cases, fixtures, graders, results and
   customizations. Edit canonical sources when needed. Check the project
   command and selected runtime for setup, execution or a conclusion that depends on them.
   For [routine tests](references/project-runtime.md#run-existing-tests),
   verify and use the project's command with its existing versions.

Carry authorized work to a usable result, including ordinary harness corrections
and affected checks. Apply the [recovery rules](references/evaluation-workflow.md#constraints-and-recovery)
when something fails; preserve actual user limits and valid failures.

## Load the methodology that answers the question

For missing dependencies, check [the project setup](references/project-runtime.md#run-existing-tests).
A plugin update can break older launchers.
For new Docker, Codex and ChatGPT subscription cases, reuse the closest
[validated recipe](references/validated-recipes.md). Review one project's
migration before the next and reuse applicable evidence.

Read the relevant sections, rather than every reference on every invocation.
Complete a relevant prerequisite before relying on the evidence it qualifies.

| Question or stage | Reference |
| --- | --- |
| Claim, realistic cases, incident reproduction or a fair skill/context comparison | [Experiment design](references/experiment-design.md#claim-and-cases) |
| Required capabilities/access, state, session resume or simulated users | Relevant section of [experiment design](references/experiment-design.md#effective-capabilities-and-access) |
| Evidence choice, criteria, protected grading, collection, aggregation, judge calibration or preflight | Relevant section of [verifier assurance](references/verifier-assurance.md#evidence-choice-and-calibration) |
| Scores, errors, denominators or usage | [Result interpretation](references/result-interpretation.md#score-validity-and-denominators) |
| Reuse, reruns or regrading | [Choose the right evidence](references/result-interpretation.md#reruns-regrading-and-reuse) |
| Resumption, cumulative effort, next action or closeout/reporting | Relevant section of [evaluation workflow](references/evaluation-workflow.md) |

Keep Analyze as optional interpretation of recorded evidence. It does not
replace verification or change earned rewards. Read its
[protocol](references/result-interpretation.md#analyze-protocol) before using it.

## Hand operational work to the packaged official skill

Pass the claim, acceptance criteria and required evidence, relevant calibration
results, agreed execution limits and model settings, and any current blocker
to the selected skill.
Follow its policy-first entrypoint and check the selected installed runtime;
an upstream example does not establish compatibility or verifier correctness.

| Requested mechanics | Skill |
| --- | --- |
| Task scaffold, environment/configuration and task README | [$official-create-task](../official-create-task/SKILL.md) |
| Reward Kit criteria, judges and aggregation implementation | [$official-rewardkit](../official-rewardkit/SKILL.md) |
| Input compilation, map/reduce execution and artifacts | [$official-harbor-exec](../official-harbor-exec/SKILL.md) |
| Benchmark adapter scaffold in a compatible checkout | [$official-create-adapter](../official-create-adapter/SKILL.md) |
| Separately authorized Harbor Hub publication | [$official-publish](../official-publish/SKILL.md) |
| Separately authorized Hugging Face parity PR/upload | [$official-upload-parity-experiments](../official-upload-parity-experiments/SKILL.md) |

Design or review does not automatically authorize execution or publication.
Operational-only requests can start directly with the appropriate official skill.

## Return a disposition

Explain what the evidence supports, what remains uncertain, and the next action
or reason to stop. State the usable result and unfinished work separately from
component-test totals. Distinguish preparation, calibration, agent behavior and
demonstrated repair. Follow [results and closeout](references/evaluation-workflow.md#results-and-closeout)
for reproducible reporting; do not extend the investigation after its decision
or stopping condition is met. Report unavailable prerequisites explicitly.
