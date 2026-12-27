# Run Harbor from a project

Apply the [package safeguards](../../../references/official-skill-policy.md)
first. Use the same project command in a terminal and with the global skill.
The plugin helps set up and maintain tests. Each project keeps a **profile**,
its recorded selection of runtime, dependencies and matching recipes.

## Inspect dependencies

Start with the launcher and its version record. Set `LOCK` to the project's
dependency file, which may be named `requirements.txt` or `requirements.lock`.
Compare the digest with `requirements_sha256` in `runtime.json`. To inspect
one pin, select just the package name and version.

```sh
shasum -a 256 "$LOCK" &&
awk '/^harbor==/ {print $1}' "$LOCK"
```

A matching Harbor pin alone cannot establish that the full lock matches.
For a recipe ZIP, compare its checksum with `archive_sha256` first. If it
matches and you need the manifest digest, set `ARCHIVE` to that ZIP and
compare this result with `manifest_sha256`. Skip the full archive listing
and manifest contents.

```sh
python -IB - "$ARCHIVE" <<'PY'
import hashlib, sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as archive:
    print(hashlib.sha256(archive.read("manifest.json")).hexdigest())
PY
```

These checks describe the files. Verify the active runtime separately.

## Run existing tests

Find the project's launcher and its documented checks. Keep its recorded
versions. Verify the selected Python, Harbor, recipes, image IDs, guest Codex,
grading dependencies and any skill being tested before expensive work. For a
project using the helper below, set `PROFILE` to its existing profile directory
and run `python -IB "$PROFILE/project_runtime.py" check`. For an alternate
cache, put `--cache DIR` before `check`, as for every action.
This checks the recipe archive, manifest, extracted files and isolated
package versions offline.
It checks imports but does not hash every installed Python module. If you
suspect the environment was modified, rebuild from trusted locked inputs in
a fresh cache. The check prints the interpreter and recipe directory.
Check Docker and other external prerequisites separately. For subscription runs use the
agreed sign-in and verify `codex login status` without inspecting credentials.

Run the project's command with fresh output. Preserve prior trials. Report
what passed, failed or remains inconclusive and the next project action.
No setup, latest-release lookup or plugin installation is needed for a
prepared, independent project.

- **Missing or changed input.** Identify the specific mismatch. Restore the
  reviewed input from a trusted record. If only a derived cache is damaged,
  [rebuild in a fresh location](#set-up-a-project) using the same profile.
  Keep the old copy until verified. Stop the affected path if recovery is unavailable.
- **Launcher still reads the plugin cache or global Harbor.** Check the exact
  dependency before running. A global update can break it. Preserve its working
  setup until a one-time [transition](#upgrade-or-roll-back) is authorized.
  Never replace a pinned hash just to accept a different file.

## Set up a project

For new cases, choose a [validated recipe](validated-recipes.md#choose-the-case-form).
Use an existing project equivalent when available. Otherwise, export a
reviewed profile once. Set `PROFILE` to a new project directory outside the
plugin. Set `SKILL_DIR` to the package's `skills/harbor-agent-testing` directory.

**If 0.5.0 is installed**, leave it in place. It has no export helper.
Use the reviewed 0.6.1 package files without installing or enabling them.
After publication, get the [marketplace snapshot](https://github.com/shpoont/codex-marketplace)
at the verified commit publishing 0.6.1. Check the release record in
`.releases/harbor/0.6.1.json` and the manifest in `plugins/harbor`.
Use that package's `skills/harbor-agent-testing` directory for `SKILL_DIR`.
Before publication, maintainers can use the verified source package in
`plugin/`. Keep the working setup if the package or original inputs are
unavailable or cannot be verified.

Choose **one** export command.

**Existing 0.5.0 recipes with Harbor 0.25.0.** Compare the saved archive,
manifest, Python, Harbor and dependency pins with the
[qualified legacy profile](../assets/profiles/0.25.0/runtime.json) and its
[dependency lock](../assets/profiles/0.25.0/requirements.lock). Compare
hashes or relevant pins. Matching recipe hashes alone cannot establish
an exact restoration. The helper supports only the two supplied profiles.
If any pin differs, use the project's own restore procedure with its original
dependencies and verified recipes. If you cannot restore them independently,
keep the working installation and defer the plugin update. Treat any
dependency change as a separate upgrade.

Use this command only for a matching 0.25.0 profile.

```sh
python -IB "$SKILL_DIR/scripts/project_runtime.py" export --harbor 0.25.0 --output "$PROFILE"
```

**New project with Harbor 0.28.0**

```sh
python -IB "$SKILL_DIR/scripts/project_runtime.py" export --harbor 0.28.0 --output "$PROFILE"
```

Keep the exported bootstrap, profile, hash-locked requirements, license and
any supplied ZIP together.
Preserve these inputs independently of the plugin under the [license](../../../LICENSE).
Do not distribute copies without permission. The old profile retrieves its
ZIP from a fixed public commit during setup or accepts a matching local ZIP
with `setup --archive FILE`. The new profile includes its ZIP.

Setup requires a POSIX host, Python **3.14** and `uv`. The tested host was
Apple silicon macOS with Linux ARM64 Docker. Check other platforms before use.
This step may fetch pinned packages.
It creates a private, ignored `.harbor-runtime` under the profile and refuses
an occupied cache. To select a different cache, pass `--cache DIR` before
each action. Never commit the environment, credentials, test outputs or logs.

```sh
python -IB "$PROFILE/project_runtime.py" setup
python -IB "$PROFILE/project_runtime.py" check
```

Pass the reported interpreter and recipes to the existing launcher, or call
`checked()` from the trusted project copy before launch. Run scripts with
`-B` even for help commands. Cached Python bytecode inside the recipe
directory causes the next integrity check to fail. Record the command,
profile and image identities with the project. Preserve cases, fixtures,
weights, pass rules and skill inputs. Supply any intentionally tested skill
explicitly and verify its actual delivery.

For a first 0.28.0 smoke test, set `WORK` to disposable storage outside Git.
In the recipe directory printed by `check`, inspect `examples/docker-codex-i01/`,
including `solution/solve.sh`, the Dockerfiles and the verifier. The following
control uses Docker without a model. Each output directory must be new.

```sh
python -IB "$PROFILE/project_runtime.py" prepare --output "$WORK/prepared" &&
python -IB "$PROFILE/project_runtime.py" run --agent oracle \
  --task "$WORK/prepared/docker-codex-i01" --output "$WORK/control"
```

Check the exports, protected verifier, grade and cleanup. For an authorized
live case, reuse the prepared task with a fresh output and the agreed settings,
for example `--agent codex --model openai/gpt-6.1-sol --effort high`. An
Oracle pass establishes the control path only. Other recipes have their own
preparation and run commands. Legacy image builders can reuse shared tags,
so preserve the working image IDs before a rebuild.

## Check compatibility without changing the project

When asked, compare the plugin version, the host's `harbor --version` if
available and the project's recorded and effective versions. Use the project's
read-only check and its own CLI help or installed API. Inspect relevant
[stable releases](https://github.com/harbor-framework/harbor/releases)
and versioned documentation. If unavailable, identify the gap. Do not install,
rebuild, run cases or change files for this inspection.

Report the versions, relevant changes, affected recipes, evidence still
applicable and smallest necessary project action. A newer release alone
requires no project change. Check these differences for 0.25.0 to
[0.28.0](https://github.com/harbor-framework/harbor/releases/tag/v0.28.0).

- Keep the archive and framework paired. Job configuration moves from
  `n_attempts` to schema 2 with `n_samples`. Inspect the saved retry policy.
  For projects using [Exec](../../official-harbor-exec/SKILL.md), check
  reducer output paths separately.
- Resumed usage, error policies and score eligibility affect
  [reporting](result-interpretation.md#score-validity-and-denominators).
  Retain collection checks, non-root log access, protected grading and judge
  input limits. [Reward Kit](../../official-rewardkit/SKILL.md) 0.2.4 lacks
  the newer judge error option. Keep the subscription ACP adapter opt-in.
- Leave [Record & Replay](https://docs.harborframework.com/jobs/record-and-replay)
  off by default. The 0.28.0 file observer retained deleted text and missed
  a pipe and symlink in a transfer control. Revisions add storage and can
  retain sensitive content. Use receipts and logs for transfer integrity.
  SSH transport and the viewer remain unqualified. Review privacy, retention
  and transport before any separate recording trial.

## Upgrade or roll back

With explicit upgrade scope, capture the working command, dependencies,
image IDs, cases, graders and representative result. If the launcher still
depends on the plugin, first [restore its existing profile](#set-up-a-project)
and point the launcher at the verified project paths. Verify it runs without
the plugin. Review that result separately.

Set up the requested version alongside the old one. Change only the selected
dependencies and necessary adapter code. Compare canonical inputs and grading,
including fixtures, weights and pass rules. Run affected positive, negative
and error controls. For an authorized live check, run a representative case
and repeat it with the same inputs, runner and settings in a fresh output
directory. Review each result before the next run. Distinguish genuine
behavioral differences from harness defects. Keep historical results intact.

Test rollback on an isolated fixture by selecting the saved launcher,
profile and image IDs and repeating the original control with fresh output.
Verify prior evidence and inputs remain unchanged. Adopt the new selection
only within the project's authorization. Leave other projects alone.
