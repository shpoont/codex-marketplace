# Changelog

## Purpose

Record changes that affect Harbor users and any required update actions.

## Rationale

Users should understand evaluation capabilities, prerequisites and safe use
from the installed package.

## 0.9.0 — 2026-12-31

- [Export one project command](skills/harbor-agent-testing/references/repeat-comparisons.md#first-time-preparation)
  to prepare supported cases, resume interrupted runs and compare evaluated
  skill versions. Keep existing launchers, profiles and project grading.
  Updating the plugin leaves previously exported commands unchanged.
- For [generated JSON cases](skills/harbor-agent-testing/references/repeat-comparisons.md#create-ordinary-cases),
  verify that the grader accepts the correct answer and rejects the wrong one
  for each case. Pass the original control run directory with `--calibration`
  when starting, resuming or checking a participant run.
- [Check progress and findings](skills/harbor-agent-testing/references/repeat-comparisons.md#inspect-a-project-result)
  without opening complete evidence. Private storage still needs host access controls.
- Compatible new Linux ARM64 cases use the pinned private Codex base.
  [Check Docker access](skills/harbor-agent-testing/references/project-runtime.md#choose-an-image)
  separately from ChatGPT sign-in. Preserve the controller backup for recovery.

## 0.8.0 — 2026-12-28

- For new projects, select the [Harbor 0.31.0 profile](skills/harbor-agent-testing/references/project-runtime.md).
  Keep working 0.25.0 and 0.28.0 setups. Upgrades are optional. Check
  custom launchers, verifiers and usage calculations before switching.
- Check [ATIF v2 and v1 evidence](skills/harbor-agent-testing/references/validated-recipes.md#check-trace-evidence)
  against native Codex records. Compare continued runs using the accounting
  rules of the version that produced them.
- [Inspect one participant turn](skills/harbor-agent-testing/references/trial-viewer.md)
  from a completed 0.31.0 comparison. Review the excerpt before opening
  Harbor's local viewer. Keep the offline report for cross-trial decisions.

## 0.7.0 — 2026-12-27

- Use the existing project command to [repeat a comparison](skills/harbor-agent-testing/references/repeat-comparisons.md)
  with its recorded cases, grading and runtime. Existing projects need no
  migration to keep using their commands.
- For compatible projects, the optional comparison runner freezes inputs,
  checks progress and resumes interrupted work while preserving valid results.
  Projects retain their own masking and grading rules.
- Rebuild private reports from saved evidence. Review paired replies, original
  grades, new judgments and estimated usage by role. Pending reviews expose
  progress counts while keeping the comparison masked.
- The six official workflows, runtime profiles and Docker recipes are unchanged.

## 0.6.1 — 2026-12-13

- Keep the selected Codex model, reasoning effort and version pin together
  in generated Harbor 0.28.0 job files. Check the effective settings before
  recommending a run.
- Include two comparable runs on the new version and a separate check of the
  restored original setup when planning a suite upgrade through Exec.
- Set a fresh map output directory before compiling either Exec YAML example
  on Harbor 0.28.0. The map-reduce example also needs a reducer directory
  to pass configuration validation.
- The recipe archive and runtime profiles are unchanged from the 0.6.0
  preview. Follow the [update guidance](README.md#before-updating-an-existing-project)
  before replacing a working 0.5.0 installation.

## 0.6.0 — 2026-12-13

- Prepare a project with Harbor 0.28.0 or restore the previous 0.25.0
  setup. A prepared project can run without the Harbor plugin. Routine
  checks use its recorded dependencies and leave versions alone.
- For 0.28.0 use the new job schema, resumed usage deltas and separate
  counts for samples, retries, judge calls and regrades. Preserve raw
  rewards and flag incomplete transfers or unreliable grades.
- Update the official Exec examples and Reward Kit guide to their 0.28.0
  snapshots. Check the installed APIs. Reward Kit 0.2.4 lacks the new
  judge error option. Recording remains off by default.
- **Before updating**, check whether existing launchers depend on the plugin
  cache or system Harbor. Preserve those inputs and
  [transition each affected project](skills/harbor-agent-testing/references/project-runtime.md#upgrade-or-roll-back)
  independently. Keep the cases and grading unchanged.

## 0.5.0 — 2026-11-12

- Clarify authorized recovery, current user limits, early complete-path testing
  and usable-result reporting. Internal estimates do not create approval gates.
- Guard the qualified Codex judge's fully rendered input before backend startup;
  preserve SDK retry defaults and audit optional case-specific attempt bounds.
  Run the separate judge as UID 1000, with transient subscription credentials.
- Correct judge summaries for project grading flags and later workflow steps.
  Label SDK-normalized usage separately from observed native counters.
- **Update action:** generators that pin the recipe archive must review and adopt
  the new archive and manifest identities and explicitly select verifier UID
  1000. Preserve project cases and grading. Updating the plugin does not migrate
  project launchers or authorize changing their requirements. Keep the selected
  installed Harbor runtime; the qualified profile remains Harbor 0.25.0, guest
  Codex 0.167.0 and RewardKit 0.2.4.
- Selected operator comparisons were appropriate in both versions. Improved
  completion, lower owner effort and broad behavioral prevention remain unproven.
  Start a fresh conversation after updating when testing discovery or routing.

## 0.4.0 — 2026-11-08

- Rename the main skill to **Harbor Agent Testing**, slug `harbor-agent-testing`.
  Replace saved `$harbor-evaluate-agent-behavior` invocations and resource paths;
  older `$harbor-agent-tests` invocations also migrate to the new slug. Open a
  fresh conversation after updating. The plugin ID and six Official skills
  remain unchanged; retired slugs are not aliases.
- Remove mandatory numerical budget approvals for authorized testing and routine
  debugging. Model, reasoning and authentication agreements, explicit user limits,
  installed-version checks and execution safeguards remain authoritative.
- Route repeatable Docker/Codex/ChatGPT subscription evaluations to a packaged
  archive of validated recipes, with explicit qualification and unsupported
  combinations. Preserve canonical project cases and grading, installed-version
  authority and safeguards. Recover a failed policy read before other references.
- Add optional native developer-instruction delivery with exact UTF-8 input
  hashes, including mixed line endings. Keep project migration evidence separate
  from installed-package or production claims.

## 0.3.2 — 2026-10-29

### Changed

- Require the complete adapter contributing tutorial before branch creation,
  scaffolding or adapter-file changes. Read-only prerequisite checks remain
  allowed; an unavailable checkout or tutorial blocks adapter changes.
- Preserve shared safeguards, installed-version checks and pinned official
  guides. Start a fresh conversation after updating.

## 0.3.1 — 2026-10-28

### Changed

- Require the shared safeguards read to finish before opening an official
  upstream guide. Read the two documents in separate steps, without overlap.
- Preserve all existing safeguards, installed-version authority, official
  snapshots, skill names and artwork. Start a fresh conversation after updating.

## 0.3.0 — 2026-10-28

### Changed

- Rename our methodology skill to **Harbor Evaluate Agent Behavior**, slug
  `harbor-evaluate-agent-behavior`. Update saved `$harbor-agent-tests` invocations
  and old resource paths; the retired slug has no alias. Start a fresh conversation
  after updating. Plugin ID `harbor` and the six official slugs are unchanged.
- Shorten its entrypoint and load detailed methodology only for the current
  concern. Keep incident reproduction, controlled comparisons, calibration,
  isolation, score validity, Analyze and bounded-investigation guidance in refs.
- Maintain shared safeguards as one authority, preserving installed-version
  checks, model-role agreements and budgets, execution/authentication boundaries
  and reviewed external writes. Route operational work to the bundled official
  skills. Their pinned guides, helper, logo and license remain unchanged.

## 0.2.0 — 2026-10-28

### Added

- Six officially sourced Harbor skills with `official-` slugs and Official
  display names, preserving their upstream guides and supporting files.
- Shared safeguards for installed versions, bounded execution, isolated grading,
  reviewed external writes and ambiguous-result reconciliation.
- Optional parity PR helper, with explicit external Python dependency setup.
  Installation and ordinary skill loading create no PRs or uploads.
- Pinned upstream revision, per-file hashes and Apache-2.0 notices. Our existing
  methodology skill and its six files remain unchanged.

### Changed

- Use Harbor Framework's official logo, preserved without modification,
  with pinned provenance and the upstream Apache-2.0 license.

## 0.1.0 — 2026-10-28

### Added

- Harbor agent-evaluation methodology, including realistic cases, verifier
  calibration, isolation, installed-version checks and honest result reporting.
- Focused investigation guidance with incident reproduction, evidence reuse,
  cumulative effort limits and explicit stopping conditions.
- Plugin installation, update, removal and support documentation.
