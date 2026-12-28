---
name: official-harbor-exec
description: 'Use for `harbor exec` jobs, compiling files, directories or globs into tasks, map/reduce, ExecConfig, artifacts, existence-only verification and debugging Exec outputs. Harbor Agent Testing handles project test setup, suite upgrades and rollback.'
---

# Official Harbor Exec

1. Read and apply the [package safeguards](../../references/official-skill-policy.md)
   in a completed first step before opening the upstream guide. Do not fetch
   these two documents concurrently. In this file's path, replace
   `skills/official-harbor-exec/SKILL.md` with `references/official-skill-policy.md`.
2. For suite setup, compatibility, upgrades or rollback, switch to
   [Harbor Agent Testing](../harbor-agent-testing/SKILL.md) before inspecting
   project files. Skip the Exec guide. Check dependency files by digest or exact pin
   without printing them in full.
   In an [upgrade plan](../harbor-agent-testing/references/project-runtime.md#upgrade-or-roll-back),
   describe both checks even when execution is deferred. Run one representative
   case twice on the new version with identical inputs, runner and settings.
   Use fresh outputs and review each result before proceeding. Separately,
   restore the previous setup and repeat its original control with fresh output.
   Planning authorizes neither check.
   Continue here only for a specific `harbor exec` job, ExecConfig, input
   compilation or map/reduce question. Check the selected Harbor release
   before using examples.
3. Read and follow the [official upstream guide](upstream/guide.md) for this
   workflow, within the user's authorized scope and the verified installed contract.
   Upstream examples and defaults do not override the package safeguards.
4. Resolve guide-relative references and helpers from `upstream/` in this
   installed skill. Use the policy's prefixed names for cross-skill routing.

- **Harbor 0.28.0 and 0.31.0.** Keep Exec schema `"2.0"` and `n_samples`. For the
  map-reduce example to parse, add `reduce.task.output_dir` in a working
  copy. Before compiling either YAML example, also set `map.compile.output_dir`.
  The parser accepts a missing map directory but compilation fails without it.
  Use fresh task directories to protect previous outputs.
- **Harbor 0.25.0.** Keep Exec schema `"1.0"` and `n_attempts`.

Check with the selected installation's `harbor exec --config FILE --print-config`.
Preserve the agreed backend and models. Cloud examples grant no execution authority.

This independently maintained entrypoint adds the `official-` slug, Official
display name and package safeguard loading. The upstream SKILL.md is preserved
byte-for-byte as `upstream/guide.md`; its original frontmatter is reference data.
Supporting upstream files are unchanged. See the
[origin and hashes](../../licenses/harbor-provenance.json) and
[Apache-2.0 license](../../licenses/harbor-Apache-2.0.txt).
