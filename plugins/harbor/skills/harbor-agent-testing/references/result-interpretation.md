# Result interpretation

Read the relevant section when interpreting recorded evaluations. Apply the
[shared package safeguards](../../../references/official-skill-policy.md).

## Score validity and denominators

Use trial and verifier evidence, not process exit status alone. Separate valid
acceptance, valid rejection, infrastructure/authentication error, incomplete or
cancelled work, and descriptive ungated measurements. Do not generalize beyond
observed cases, attempts, environment and verifier. Historical results support
their recorded conditions; they do not prove current behavior.

Build an outcome ledger before summarizing performance. Account for planned,
completed, valid scored, invalid, cancelled, and unattempted trials; distinguish
retries from independent evaluation attempts. Identify the case and attempt
behind every counted outcome, including errors recorded on individual steps.

Use the producing version and native records. Count usage by role and
session before aggregating. Separate participants, reviewers, simulated users,
judges and regrades where applicable. Keep unknown usage distinct from zero.
These rules cover normalized `agent_result` token counts in the tested Codex
recipes. For other agents or raw logs, check how the adapter counts usage.

- **Harbor 0.25.0.** Continued Codex sessions report cumulative counters.
  The last reliable snapshot is the session total. With loaded history, report
  new usage only if you can subtract a verified, comparable pre-run baseline.
  For example, 1,400 total input tokens minus 1,000 at the start means 400
  new input tokens. Label that calculation separately. If the baseline or
  counter semantics are uncertain, leave new usage unknown.
- **Harbor 0.28.0 and 0.31.0.** Sum the recorded step deltas. Do not
  subtract the history baseline again. For example, steps with 400 and 300
  new input tokens used 700. Where available, reconcile with unique native
  response IDs. A resumed history may include earlier responses. Count each
  new response once, excluding verified seed history. Never add ATIF usage
  to the same native counts.

Flag missing or inconsistent fields and label partial totals. Cost estimates
do not establish subscription charges.

Count one independent sample per original trial, excluding replacements and
regrades. Report attempts, retries, steps, judge calls, actual judge sessions
and regrades separately. A retry can replace a result while its usage remains
in the job total. Exclude the affected trial or attempt from the project's
valid-scored denominator when transfer, custody, required grading or the
cause of an error remains unverified, even if Harbor aggregated a number.
Use the unit defined by the metric. Retain the native result and explain
each exclusion.

Apply the error policy of the release that produced the result, including
recorded overrides. If it cannot be verified, flag the affected score for
review. Label a recalculation under a later policy separately and retain the
original denominator. An agent exhausting its agreed budget can still have a valid
verifier result; a provider or verifier failure is a different outcome. A
numeric reward alone does not establish validity. Inspect criterion-level
errors too: a judge or check may encode an error as zero without raising a
trial-level exception. Keep unknown causes unresolved rather than guessing.

For each reported metric:

- state the success rule, unit of analysis, denominator, missing-value policy,
  and exclusions;
- check which outcomes the release that produced the metric actually aggregated;
- retain Harbor's original metric and label any separately calculated metric
  with its definition and provenance;
- report invalid-trial coverage alongside performance. A valid subset can be
  systematically easier or harder than the missing cases;
- preserve a common case/attempt basis for comparisons, or explain the mismatch
  and limit the claim. Do not silently drop different failures for each agent.

For example, an agent timeout followed by a valid rejection may count as a
scored failure. A provider outage followed by a zero reward remains invalid
evidence under a policy that invalidates provider errors. A judge timeout
recorded as a criterion zero requires an explicit validity decision; it is not
automatically evidence of poor agent output. Preserve the raw records in each
case.

Consult the current [error classification](https://docs.harborframework.com/jobs/error-classification)
and [metrics](https://docs.harborframework.com/datasets/metrics) documentation.
Check error validity and metric inclusion separately. The filters can differ.
Use the installed package for the selected run and the producing version for
historical results. Label any recalculation with its version and policy.

## Reruns, regrading, and reuse

Classify the actual change before choosing the next experiment:

| Change | Appropriate evidence |
| --- | --- |
| Agent-facing instructions, context, tools, environment, or execution settings | New agent attempts under the changed conditions. |
| Verifier, rubric, judge protocol, or scoring only | Regrade the same recorded outputs when sufficient compatible evidence exists. |
| Metadata or presentation only | Reuse after confirming agent behavior and grading inputs are unaffected. |

Content identity and behavioral scope matter more than a task name or version
label alone. Preserve task, verifier, and source-result revisions or digests.
Regrading changes how existing outputs are scored; it does not show how an
agent would behave under changed instructions or environments.

Before regrading, confirm the installed release's requirements, source
completion, readable result and collection records, and availability of every
input needed by the updated verifier. Check artifact exclusions, task matching,
and step compatibility. If required evidence is absent, explain why regrading
cannot support the claim; get agreement before substituting another experiment.

Write derived results separately and retain original scores and provenance.
Apply the intended verifier consistently across compared conditions. Compare
old and new classifications, investigate unexpected changes, and distinguish
intended grading corrections from verifier errors or instability. Report
unregradeable cases and any resulting comparison gaps.

Regrading avoids new evaluated-agent attempts but can still consume sandbox
resources and judge usage. Apply the existing model-setting agreements to any
new model-backed grading or analysis. Label regraded evidence separately from
new attempts and from model-generated interpretation.

Use the current [regrade guide](https://docs.harborframework.com/jobs/regrade)
for mechanics and validate compatibility against the installed release.

## Analyze protocol

Harbor Analyze is an optional model-backed run over recorded jobs or trials to
summarize patterns, explain failures, compare evidence or identify follow-up
questions. Its interpretation is not a verifier, does not change earned rewards
and must not replace the raw trial/verifier record.

Before running Analyze:

- state the question the analysis should answer and what decision it may inform;
- confirm the installed Harbor version and the exact Analyze capabilities it
  exposes;
- record the agreed analyzer agent, model, reasoning effort, environment, and
  authentication route separately from those used by the evaluated agent;
- treat UI model suggestions as conveniences, not proof that an agent-model
  pairing is supported; validate the intended pairing against the installed
  runtime and do not silently substitute another model;
- preserve the source evaluation record. If the installed implementation writes
  analysis artifacts into the job directory, use a copy when testing Analyze
  itself or comparing alternative analyzer configurations;
- hold the analyzer configuration constant when comparing jobs. A changed
  analyzer model, reasoning effort, prompt, or environment is a material
  experimental variable.

After Analyze finishes:

- verify that the source trials were complete enough to support interpretation;
- compare material claims with the underlying artifacts and label unsupported
  inference, contradictions, and omissions;
- classify analyzer authentication, runtime, or artifact-collection failures
  separately from the outcome of the source evaluation;
- retain the analysis artifact with enough provenance to identify the source
  job or trial, Harbor version, analyzer configuration, and run time.
