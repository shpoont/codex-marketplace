---
name: official-create-task
description: Official Harbor Create Task workflow, packaged with local safeguards. Create a new Harbor task for evaluating agents. Use when the user wants to scaffold, build, or design a new task, benchmark problem, or eval. Guides through instruction writing, environment setup, verifier design (pytest vs Reward Kit vs custom), and solution scripting.
---

# Official Harbor Create Task

1. Read and apply the [package safeguards](../../references/official-skill-policy.md)
   in a completed first step before opening the upstream guide. Do not fetch
   these two documents concurrently. In this file's path, replace
   `skills/official-create-task/SKILL.md` with `references/official-skill-policy.md`.
2. Then read and follow the [official upstream guide](upstream/guide.md) for this
   workflow, within the user's authorized scope and the verified installed contract.
   Upstream examples and defaults do not override the package safeguards.
3. Resolve guide-relative references and helpers from `upstream/` in this
   installed skill. Use the policy's prefixed names for cross-skill routing.

## Generated job instructions

In generated files, including README validation notes, use project-relative
paths and the CLI name and version. Omit local usernames and host paths.
If model, effort or sign-in is undecided, leave those choices open and omit
the launch command.

For a Harbor 0.28.0 or 0.31.0 job file, edit the existing Codex entry in
`agents` in place. Preserve all other fields. This example includes an existing pin.

```json
{"name":"codex","model_name":"<approved-model>",
 "kwargs":{"reasoning_effort":"<approved-effort>","version":"<existing-pin>"}}
```

With `--config`, adding `--model` alone can leave the model unset. Repeating
`--agent` can replace the entry and lose the pin. Before recommending a run,
check a nonsecret copy with the selected `harbor run --config FILE --print-config`
and compare the effective agent, model, effort and pin against the intended
settings. If inspection is out of scope, leave that check pending. Parsing
does not verify sign-in or authorize execution.

This independently maintained entrypoint adds the `official-` slug, Official
display name and package safeguard loading. The upstream SKILL.md is preserved
byte-for-byte as `upstream/guide.md`; its original frontmatter is reference data.
Supporting upstream files are unchanged. See the
[origin and hashes](../../licenses/harbor-provenance.json) and
[Apache-2.0 license](../../licenses/harbor-Apache-2.0.txt).
