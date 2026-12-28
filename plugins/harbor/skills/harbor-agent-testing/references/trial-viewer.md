# Inspect a saved trial

Apply the [package safeguards](../../../references/official-skill-policy.md).
Use the [comparison report](repeat-comparisons.md) for the overall decision.
Wait for all masked reviews to finish. Use the original completed 0.31.0
run to inspect one participant reply, tool result or verifier finding.
Viewing never runs a model or changes a grade.

## From the comparison to one turn

1. Open the private report's **Compare replies** section. Choose the case,
   round and reply, then expand **Inspect this turn in Harbor**. Use the
   command there, including its record digest. Replace RUN with the original
   run directory and PROFILE with the [checked 0.31.0 profile](project-runtime.md#run-existing-tests).
   Run it from the project directory containing the matching `comparison/`.
2. Match the job, trial and step in the local preview to the original record.
   Review the selected reply, tool results and scores. Exclude secrets,
   personal details and private grading material.
   If the reply itself is sensitive, skip the viewer and inspect the original
   privately. Never edit the evidence to make it viewable.
   Use `--no-tools` to omit tool output. Choose `--format 2` for the v2
   source instead of v1. Add `--check NAME` for a public boolean finding
   or `--artifact artifacts/project/README.md` for a specific saved file.
   See [which fields to include](#which-fields-to-include). Repeat either
   option for more than one selection. Review the resulting preview.
3. If all displayed content is safe to show locally, repeat that command with
   `--approve` and the displayed SHA-256. The first command starts no server.
   Open the printed link in a new tab. Keep it private.
4. In **Trajectory**, expand a tool to see its result.
   **Verifier** shows the original step, case, round, role,
   turn, grades and any selected findings. A file can pass while the
   independent conversation review fails. **Artifacts** shows selected files.
   Close the tab to return to the comparison. Stop the command with Ctrl-C.
   It also stops automatically after ten minutes by default.

## Which fields to include

Use only fields the project permits the intended reviewer to see. If unsure,
omit them. A boolean value alone does not make a check public.

In `RUN/JOB/record.json`, match the selected `step` in `turns`. Its `files`
keys give the exact artifact paths. Its `folder` is relative to `RUN/JOB`.
Use the project's public check names, confirming the selected boolean in
that folder's `verifier/checks.json`. Avoid displaying the whole record
or hidden checks.

## Evidence and limits

The installed Harbor viewer receives only a temporary display copy on
`127.0.0.1`. It shows one step, so its local numbering starts at one.
Use the source step in **Verifier** and [native trace references](validated-recipes.md#check-trace-evidence)
to resolve disputes. Prompts, earlier turns, tool arguments, settings, timing
and usage are omitted. Use original records for those fields. Generic controls
such as sign-in, analysis and job creation have no live service here.

Only small text, JSON, Markdown, CSV or passive HTML files are eligible.
Active content and remote resources are blocked. The viewer's general HTML
warning still appears. The excerpt filter cannot identify every secret.
Keep questionable content offline. Never serve the jobs directory directly.

- **No action or no trial.** Older runs, retained-only baselines, controls,
  reviewers and adaptive roles use their existing evidence. The compact ZIP
  can rebuild the report, but viewing needs the original completed run.
- **Unfinished or changed evidence.** Keep masked judgments private.
  [Reconcile the attempt](repeat-comparisons.md#if-work-stops). Missing
  evidence is unresolved. Count a zero as a valid rejection only after
  verifying [evidence integrity and grading validity](result-interpretation.md#score-validity-and-denominators).
- **Unavailable viewer, occupied port or expired link.** Check the selected
  profile. Omit `--port` for an available port. Leave other listeners alone.
  Reopen from the report and review any changed preview. No rerun is needed.
