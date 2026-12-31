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

For a new project with the current plugin, go to [choose a profile](#choose-a-profile).
For an existing project, check its recovery inputs first. Before proposing a
change, [assess the existing cases](#choose-an-image) with the current skill.

### Restore the recorded setup

**If plugin 0.5.0 is installed**, leave it in place. It has no export helper.
For a 0.25.0 restoration, use the reviewed [0.6.1 package](https://github.com/shpoont/codex-marketplace/tree/efa793cfa2d93e4a663854a0031444001aa12343/plugins/harbor).
Check the [release receipt](https://github.com/shpoont/codex-marketplace/blob/efa793cfa2d93e4a663854a0031444001aa12343/.releases/harbor/0.6.1.json)
and the manifest in `plugins/harbor` at that same commit.
Set `SKILL_DIR` from that package without
installing or enabling it. For another version, verify that the selected
package includes the requested profile. Maintainers can use a reviewed
source package before publication.

**Before restoring an existing project**, match the saved helper if present,
archive, manifest, Python, Harbor and dependency pins to the intended profile.
For 0.5.0 recipes, check the [0.25.0 profile](../assets/profiles/0.25.0/runtime.json)
and [dependency lock](../assets/profiles/0.25.0/requirements.lock).
A matching archive alone cannot establish equivalence. If a pin differs
or cannot be verified, use the project's verified restoration procedure.
If you cannot restore the original inputs, keep the working installation
and defer the update. Treat a dependency change as a separate upgrade.

### Choose a profile

Choose **one** profile. Plugin versions and Harbor runtime versions are
independent. Keep an existing project on its recorded version. Exporting
creates recoverable inputs in a new directory. It does not install software
or switch the project.

**New project or approved upgrade to Harbor 0.31.0**

```sh
python -IB "$SKILL_DIR/scripts/project_runtime.py" export --harbor 0.31.0 --output "$PROFILE"
```

For a new checked profile on 0.25.0 or 0.28.0, substitute that version in
the first command. All three default exports verify the actual network controller
for each restricted role. `prepare` records the verifier pin in
`harbor-controller.json` beside the task. For tasks prepared outside these
helpers, use `examples/docker-codex-i09-network/pin_controller.py` from the selected recipes at setup
and supply its `--egress-image` ID to the runner. Freeze the same ID as
`egress_image` in each restricted comparison job, including verifier-only cases.
Initial preparation saves one private backup per full controller ID in the
user data directory for `harbor-agent-testing/controllers-v1`. Keep that
directory with the frozen inputs when reclaiming Docker space. The regular
run and comparison commands reuse, relink or restore the exact image before
dispatch. Check `controller.json` and the comparison events for the action.
Recovery checks the selected installation, build context, source, platform,
archive and image. It needs a Docker image store that supports name-free OCI
exports. It never rebuilds a frozen controller or changes a conflicting tag.

If the pin cannot be verified, keep the trial unscored. Restore the original
image and trusted backup, or qualify a new profile separately. Keep the
original evidence. Do not repair a mismatch by editing a pin.

Use `--historical` only for exact restoration. These earlier recipes lack the
new controller checks. Keep the original inputs and results when qualifying a
new export in a separate directory.

**Restore Harbor 0.28.0 with its original recipes**

```sh
python -IB "$SKILL_DIR/scripts/project_runtime.py" export --harbor 0.28.0 --historical --output "$PROFILE"
```

**Restore Harbor 0.25.0 with the 0.5.0 recipes**

```sh
python -IB "$SKILL_DIR/scripts/project_runtime.py" export --harbor 0.25.0 --historical --output "$PROFILE"
```

Keep the exported helper, runtime record, lock, license and supplied ZIP together.
Preserve these inputs independently of the plugin under the [license](../../../LICENSE).
Do not redistribute original plugin material without permission.
[Third-party materials](../../../THIRD_PARTY_NOTICES.md) retain their own terms.

The historical 0.25.0 profile retrieves its ZIP from a fixed public commit during
setup or accepts a matching local ZIP
with `setup --archive FILE`. The other profiles include their ZIPs.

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

### Choose an image

**On repeats**, keep the project's prepared task, launcher, profile and image
IDs. For setup or migration, assess each existing native case before suggesting
a switch. Set `CASE` to its directory and `HARBOR_VERSION` to the recorded
runtime. This offline check needs no setup and runs no project code.

```sh
python -IB "$SKILL_DIR/scripts/project_runtime.py" assess --harbor "$HARBOR_VERSION" --task "$CASE"
```

**For compatible new cases**, current 0.25.0, 0.28.0 and 0.31.0 exports default to the
pinned private base `ghcr.io/shpoont/harbor-codex`. Only the base is shared.
Project inputs and separate graders stay local. Use Linux ARM64 Docker with
the containerd image store and Buildx OCI support.

- `compatible` means the files match a supported layout. Use a clean, unpinned
  case with the I01–I06 Dockerfiles, `environment/project`, the `node` agent,
  `/app/project` transfer and a separate offline verifier per step.
- For `pinned` or `shared`, retain the original selection. For `unsupported`
  or `changed`, keep the working setup and resolve the reported difference.
  Compose services and custom dependencies need their own preparation.

With a checked export, set `CASE` to the compatible source and
`WORK` to disposable storage outside Git. Choose a new output directory.
Use the recipe's own preparation command for its named variants.

```sh
python -IB "$PROFILE/project_runtime.py" prepare --task "$CASE" --output "$WORK/prepared"
```

Preparation reuses the exact cached base or checks access by pulling its
digest. To check access without pulling, run `python -IB "$PROFILE/project_runtime.py" check --registry`.
If denied, explain that Docker needs GHCR package read permission on the host.
ChatGPT sign-in is separate. Keep credentials out of cases, images and logs.
Never switch sources on failure. Explicit alternatives are `--base-archive FILE`
for the reviewed archive and `--local-build` for the original Dockerfiles.

**For an authorized migration**, prepare the original unpinned source separately.
Set `STAGED` and `FROZEN` to the new and original task directories containing
`task.toml`. Keep the original launcher and results.

```sh
python -IB "$PROFILE/project_runtime.py" assess --task "$STAGED" --baseline "$FROZEN"
```

Require `settings_match` and `files_match`. Review image and preparation
changes separately. This checks files only. Verify the launcher, grading,
repeat and [rollback](#upgrade-or-roll-back) before adopting a change.

### Connect the project command

Pass the `interpreter` and `recipes` paths from `check` to the project's launcher.
A Python launcher that imports the trusted exported [helper](../scripts/project_runtime.py)
as `project_runtime` can use `python, recipes = project_runtime.checked()`
for the default cache. With no existing launcher, start with the control
below and use the selected recipe's README for the project command.

Use `-B` even for help commands. Cached Python bytecode in the recipe directory
causes the next integrity check to fail. Record the command, profile and image
identities with the project. Preserve cases, fixtures, weights, pass rules and
skill inputs. Supply any intentionally tested skill explicitly and verify
its actual delivery.

For a separate smoke test on a current export, set `WORK` to a fresh
directory outside Git.
In the recipe directory printed by `check`, inspect `examples/docker-codex-i01/`,
including `solution/solve.sh`, the Dockerfiles and the verifier. The following
control uses Docker without a model. Each output directory must be new.

```sh
python -IB "$PROFILE/project_runtime.py" prepare --output "$WORK/prepared" &&
python -IB "$PROFILE/project_runtime.py" run --agent oracle \
  --task "$WORK/prepared/docker-codex-i01" --output "$WORK/control"
```

Without `--task`, `prepare` selects I01. Repeat `run` with the original
prepared directory and fresh output. For shared cases it restores missing
images from the recorded source and stops if a rebuilt ID differs. Keep the
private controller backup. Historical exports retain their original behavior.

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
requires no project change.

### Moving to Harbor 0.31.0

Check the [release notes](https://github.com/harbor-framework/harbor/releases/tag/v0.31.0)
and the [tested combinations](validated-recipes.md#what-was-tested-on-harbor-0310).
For a direct upgrade from 0.25.0, also check the [schema, retries and reducer changes](#moving-from-harbor-0250-to-0280).
You can check those changes without installing 0.28.0.

Keep each profile's own helper and recipes. For authorized changes, follow
[upgrade or rollback](#upgrade-or-roll-back).

- Check dependency pins in custom launchers, graders and report readers.
  Check [usage counters](result-interpretation.md#score-validity-and-denominators)
  and [trace evidence](validated-recipes.md#check-trace-evidence) separately
  against the producing version. Recheck the project's independent verifier.
- Check artifact receipts, exclusions, protected Worker checks and actual network
  routes. Old DNS and ping expectations can misclassify the newer restrictions.
  A raw reward cannot establish successful collection or isolation.
- Reviewing a [saved trial](trial-viewer.md) is optional. Do not start a
  general viewer over a jobs directory or enable recording for this purpose.

### Moving from Harbor 0.25.0 to 0.28.0

Check these differences for 0.25.0 to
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
  SSH transport and the 0.28.0 viewer remain unqualified. Review privacy, retention
  and transport before any separate recording trial.

## Upgrade or roll back

With explicit upgrade scope, capture the working command, dependencies,
image IDs, cases, graders and representative result. If the launcher still
depends on the plugin cache or system Harbor, first [restore its existing profile](#set-up-a-project).
Point the launcher at the verified project paths. Verify that it runs
independently of both the cache and system Harbor. Review that result
separately before upgrading.

Review the applicable version changes for [0.31.0](#moving-to-harbor-0310)
or [0.28.0](#moving-from-harbor-0250-to-0280).
Set up the requested version alongside the old one. Change only the selected
dependencies and necessary adapter code.

Keep each profile's own helper and recipes. When upgrading a project that uses
the optional comparison runner, stage the entire new `comparison/` directory
alongside the old one. Preserve the old lock and attempts. Freeze a new plan
for the selected runtime. Never resume an old attempt under a different profile.

Compare canonical inputs and grading,
including fixtures, weights and pass rules. Run affected positive, negative
and error controls. For an authorized live check, run a representative case
and repeat it with the same inputs, runner and settings in a fresh output
directory. Review each result before the next run. Distinguish genuine
behavioral differences from harness defects. Keep historical results intact.

Test rollback on an isolated fixture by selecting the saved launcher,
profile and image IDs and repeating the original control with fresh output.
Verify prior evidence and inputs remain unchanged. Adopt the new selection
only within the project's authorization. Leave other projects alone.
