# Worker Task: <specific outcome>

You are the dispatched `<agent-id>` worker. Follow the Task / Dispatch preamble
and the project's applicable rules. This task does not make you a coordinator.
Replace the template fields and remove inapplicable sections before dispatch.

## Response language

Use Simplified Chinese for all natural-language responses, including progress
updates, clarification questions, follow-up replies, and the `worker_done`
completion report. Preserve commands, code, paths, identifiers, and verbatim
logs in their original form. Keep required protocol labels such as `Placement:`
unchanged and write their explanations in Chinese.

## Workspace and scope

- Project: `<project identity and source context>`.
- Execution host: `<selected local or remote host>`.
- Work in the actual workspace named by the dispatch. For a new child worktree,
  use its checkout; do not change into the coordinator's source checkout.
- Paths below are relative to that checkout unless explicitly stated otherwise.
- Allowed files/directories: `<editable scope>`.
- Read-only references: `<reference files or accessible artifacts>`.
- Forbidden changes: `<unrelated modules, preset tests, coordinator state, etc.>`.
- Existing changes to preserve: `<known changes, or none>`.
- Do not spawn other workers or move execution to another host unless this
  task expressly authorizes it.

## Deliverable

Describe the concrete behavior or artifact to produce, including its intended
destination and format. For a read-only review, specify the report instead of
requesting repository edits.

1. `<requirement and observable acceptance criterion>`.
2. `<requirement and observable acceptance criterion>`.

## Coordination

Use the resolved Orca executable in place of `ORCA` below. In PowerShell,
invoke a quoted executable path using `& '<path>' ...`.

For a blocking ambiguity, ask the coordinator:

```text
ORCA orchestration ask --question "<blocking question>" --json
```

End the turn after the question is accepted. Read the answer when Orca wakes
you. If the wake names a `check` command, run it once in this worker session.
If asking fails, follow the recovery instructions on its receipt.

## Verification

Run from `<directory relative to the dispatched checkout>`:

```text
<exact acceptance command, including required environment/setup>
```

Record the complete command, exit code and relevant output. If a command fails
or cannot run, report the failure and its effect on acceptance. Do not change
tests or weaken acceptance just to obtain a passing result.

## Integration and external actions

- Baseline: `<immutable Git branch/commit, or a file snapshot for a folder
  project; use not applicable when no baseline is needed>`.
- Handoff format: `<report only / uncommitted changes in this checkout /
  patch artifact / authorized local commits>`.
- Integration owner and target: `<coordinator/worker, destination branch or artifact>`.
- Explicitly authorized actions: `<commit, merge, push, publish, cleanup, or none>`.
- Preserve unrelated work. Do not commit, merge, push, publish or remove a
  worktree beyond the authorization above and applicable project instructions.

## Completion report

Use the `worker_done` mechanism specified in the dispatch preamble. Include:

- Outcome against each acceptance criterion, including incomplete work.
- Modified files, artifact paths, workspace/branch, baseline and any commits.
- Committed and uncommitted changes needed by the integration owner; identify
  any local-only artifact that must be transferred from a remote host.
- Verification commands, exit codes and concise results.
- Remaining blockers, risks, and actions needed for integration.

The final placement line must name the actual selected machine and a truthful
reason. Examples of reasons are "the user named it", "set up on this machine",
or the reason selected by the matched placement guide. Do not claim the user
requested local execution unless they did. Replace the following line; omit it
only when the matched guide does not require a placement record.

Placement: <machine name> (<kind/id>), <actual placement reason>.
