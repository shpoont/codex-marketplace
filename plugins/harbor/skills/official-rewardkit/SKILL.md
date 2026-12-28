---
name: official-rewardkit
description: Official Harbor Reward Kit workflow, packaged with local safeguards. Write Harbor task verifiers using Reward Kit. Use when creating or editing a task's tests/ directory, adding grading criteria, setting up LLM/agent judges, or designing verifiers that produce a reward score.
---

# Official Harbor Reward Kit

1. Read and apply the [package safeguards](../../references/official-skill-policy.md)
   in a completed first step before opening the upstream guide. Do not fetch
   these two documents concurrently. In this file's path, replace
   `skills/official-rewardkit/SKILL.md` with `references/official-skill-policy.md`.
2. Then read and follow the [official upstream guide](upstream/guide.md) for this
   workflow, within the user's authorized scope and the verified installed contract.
   Upstream examples and defaults do not override the package safeguards.
3. Before applying any examples, check the installed Reward Kit version
   inside the verifier and the judge error limitation below.
4. Resolve guide-relative references and helpers from `upstream/` in this
   installed skill. Use the policy's prefixed names for cross-skill routing.

In `harbor-rewardkit==0.2.4`,
TOML rejects the guide's `on-error` option and Python's `AgentJudge` silently
ignores `on_error`. Omit both. Inspect errors and warnings even when the SDK
returns a numeric score. Keep invalid judge results out of the scored total
and preserve genuine graded zeros. For the subscription route use the
[validated judge recipe](../harbor-agent-testing/references/validated-recipes.md#choose-the-case-form).

This independently maintained entrypoint adds the `official-` slug, Official
display name and package safeguard loading. The upstream SKILL.md is preserved
byte-for-byte as `upstream/guide.md`; its original frontmatter is reference data.
Supporting upstream files are unchanged. See the
[origin and hashes](../../licenses/harbor-provenance.json) and
[Apache-2.0 license](../../licenses/harbor-Apache-2.0.txt).
