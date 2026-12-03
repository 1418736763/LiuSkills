---
name: orca-worker-dispatch
description: >-
  Start and supervise visible Orca workers through the Orca CLI, including
  named cross-agent tasks, isolated parallel work, questions, reports, and
  follow-up fixes. Use for supervised work in Orca or a worker responding to
  an Orca Task / Dispatch preamble.
---

# Orca Worker Dispatch

Coordinate Orca-managed workers from any supported assistant. Orca owns the
runtime, messages, task state, and wake-ups; this skill supplies the task and
acceptance workflow. It requires a working Orca installation and an enabled
agent on the selected execution host. Installing the skill does not install
either dependency.

## Choose the workflow

- **Supervised work:** use this skill when a worker should report back, answer
  questions, or receive follow-up fixes. Do not substitute raw `codex exec`,
  `claude -p`, or an internal subagent for a requested Orca worker.
- **One-way handoff:** when ownership moves to another agent with nothing
  expected back, load `ORCA skills get orca-cli` and follow its handoff recipe.
- **Ordinary research:** a request to inspect a project does not itself ask
  for visible Orca workers. Use the tools appropriate to the current task.
- **Dispatched worker:** a Task / Dispatch preamble makes you a worker, not a
  coordinator. Follow that preamble and the worker section below.

## Resolve the CLI and load its guide

Select one executable for this session:

1. Use `ORCA_CLI_COMMAND` when set; treat it as one executable path, not shell
   code. Do not split or evaluate its contents.
2. In an Orca development session with `ORCA_DEV_REPO_ROOT`, use `orca-dev`.
3. On Linux outside a known Orca-managed session, use `orca-ide`; bare `orca`
   may be the GNOME screen reader.
4. Otherwise resolve `orca` on `PATH`. On Windows, select `orca.exe` from
   `PATH` or `%LOCALAPPDATA%/Programs/orca/resources/bin/orca.exe`.
   The Windows `orca.cmd` launcher refuses `send` and `reply`. On macOS, use the
   installed CLI on `PATH` or an explicit `ORCA_CLI_COMMAND`.

The optional helper `python scripts/orca_cli.py --print-path` resolves the
executable; `--doctor` performs read-only environment checks. Resolve bundled
script paths relative to this `SKILL.md`, not the user's project directory.
Run the helper by absolute path with Python 3.9+ to keep the project as the
working directory. When Python is unavailable, follow the manual steps above.

In the examples, **replace `ORCA` with that executable**. In PowerShell invoke
a quoted path as `& '<resolved-path>' ...`; in POSIX shells use
`'<resolved-path>' ...`. Never run the placeholder literally.

```text
ORCA skills get orchestration
```

Load this guide once, without `--json`, before orchestration commands. Its
version-matched rules and returned recovery instructions take precedence over
examples here. Use the same executable's `--help` for unlisted options. If
`--reference` is unavailable, try `skills get orchestration --full` and read the
named reference. If guides are unsupported, report the compatibility limit and
use read-only help rather than guessing mutation commands. If the selected
executable fails, report the error; do not silently target a different build.

## Prepare the task and placement

Write a UTF-8 task file using [examples/spec-template.md](examples/spec-template.md),
then pass its absolute path through `--spec-file`. This avoids shell expansion
of multiline requirements. Keep multiline follow-up messages in files for
`--body-file` as well.

Explicitly include the Chinese-response requirement below in every task spec
and follow-up task. Do not assume the worker has loaded this skill.

Specify deliverables, editable and forbidden files, acceptance commands, and
whether commits or integration are authorized. Paths in a child worktree must
refer to the worker's dispatched checkout, not redirect it into the
coordinator's checkout. File restrictions in a task are instructions, not an
OS sandbox.

Use the user's requested agent. Otherwise follow the matched guide's agent
selection rules. Add a model only when requested; `--effort` requires a supported
agent and `--model`. Do not invent a model to satisfy an effort-only request:
resolve that missing selection before starting.

- For the current project on this machine, pin starts with
  `--environment local`. Use the same host selection for Run/Task creation
  and Task/worker listing. Record a truthful placement reason; do not claim the
  user requested local execution unless they did.
- If the user named a machine, the task targets another project, or the
  workspace has no project, first load
  `ORCA skills get orchestration --reference references/placement-and-remote.md`.
  Discover that host's project selectors and agents. A paired Orca server takes
  `--on <server>` and an exact server-side workspace selector. For a new Git
  worktree on that server, include its `--repo`. `current` is local to the
  caller. For SSH or WSL execution, follow the guide for that workspace's host.
  The CLI reads `--spec-file` on the coordinator's machine.
- Add the final `Placement: <machine> (<kind/id>), <actual reason>.` line when
  placement was selected or requested. Include remote prerequisites without
  copying secrets or assuming local-only artifacts exist there.

## Start and inspect the receipt

Use a shared workspace serially for changes:

```text
ORCA orchestration worker-start --environment local --worktree current --agent <agent> --spec-file "<absolute-spec-path>" --json
```

Use separate Git worktrees when simultaneous edits could conflict:

```text
ORCA orchestration worker-start --environment local --worktree new-child --name <name> --agent <agent> --spec-file "<absolute-spec-path>" --json
```

Folder projects support `current` or an existing workspace. New child worktrees
require Git; from a multi-repository folder select the intended Git repository
using the matched placement guide. Do not initialize a repository to make the
command work. Reuse a live worker already owning the intended workspace.

For several independent starts, load
`ORCA skills get orchestration --reference references/parallel-start.md`.
Use its shell-specific grouped start recipe, separate spec and receipt files,
and inspect every exit status and receipt. Dependent tasks need a completion
gate, not merely parallel launch. For DAGs load the matched coordinator-loop
reference; a successful report can still contain failing checks.

For each start:

1. Record the Run, Task, Dispatch, host, workspace, branch/base when relevant,
   and the receipt's launch/liveness information.
2. Read `next`, warnings, stage/failedStage, effects and recovery instructions.
   Exit code 0 alone does not prove the worker's turn started or finished.
3. On failure, a missing receipt or an unknown outcome, load the matched
   recovery reference. Never start another worker or replay a mutation blindly;
   use a retry ID only when the CLI explicitly instructs that replay.
4. Follow any immediate `next` action, then end the turn and let Orca wake you.
   Do not sleep, poll `check`, or run a watcher that consumes the mailbox.

Use `--keep-open` when the user wants to keep using the worker. Follow the
receipt for automatic closing and defaults; new workspaces may stay open.

## Handle wakes and accept results

In a chat, act on a delivered message directly. When a terminal wake or an
oversized chat message names a `check` command, execute that exact command once
in the receiving session to read the message. If context was lost after delivery,
recover handled mail with `ORCA orchestration inbox --terminal run:<run-id> --limit 50`.

- **Question:** answer from the task and existing authorization with
  `ORCA orchestration reply --id <message-id> --body-file "<answer-file>" --json`.
  If required information is unavailable, ask the user. After replying, follow
  the receipt and end the turn when waiting.
- **Worker report:** distinguish Task settlement from acceptance. Inspect
  reported changes and verification evidence. A report of failures is useful
  evidence, not proof that a requested implementation is complete. Recheck a
  material gap or contradiction; avoid repeating already sufficient checks.
- **Follow-up:** reuse the Dispatch, including a finished worker:
  `ORCA orchestration send --to dispatch:<dispatch-id> --subject "<topic>" --body-file "<follow-up-file>" --json`.
  A finished worker may receive a new follow-up Task. Do not add `--on` to a
  Dispatch follow-up or bypass mail by typing into the worker's terminal.
- **Progress evidence:** use
  `ORCA orchestration worker-read --dispatch <dispatch-id> --json` for recent
  output and `worker-show` for state. A worker can be a chat without a terminal.
- **Escalation or cancellation:** load
  `ORCA skills get orchestration --reference references/recovery-and-cleanup.md`.
  For `lost`, inspect `worker-show` before acting. Silence, timeouts and
  `unverifiable` liveness do not prove exit or authorize a replacement. A
  confirmed `exited` worker follows the guide's recovery path. A stop request
  does not by itself prove the process stopped.

For code in separate worktrees, follow
[references/integration.md](references/integration.md) before declaring the
user's implementation complete. Report per Task: accepted outcome, relevant
evidence, Dispatch ID, integration state and unresolved blockers. Do not leave
the user with a worker's success claim when the requested final artifact has
not reached its intended destination.

## Dispatched worker obligations

Workers must use Simplified Chinese for all natural-language responses,
including progress updates, clarification questions, follow-up replies, and
completion reports sent through `worker_done`. Preserve commands, code, paths,
identifiers, and verbatim logs in their original form; keep required protocol
labels such as `Placement:` unchanged and write their explanations in Chinese.

Work in the checkout selected by the dispatch and obey its scope. Load the
same host's matched guide. For a blocking ambiguity, run
`ORCA orchestration ask --question "<question>" --json`, then end the turn;
Orca wakes you with the answer. Do not become a coordinator, move the task to
another host, or spawn workers unless the task explicitly authorizes it.

Report using the preamble's `worker_done` mechanism. Include changed files,
deliverable location, branch/base and commits when relevant, exact verification
commands with exit codes, and failures or incomplete work. An inability to run
a check must remain visible. Do not infer permission to commit, merge, push,
publish or remove worktrees merely from being dispatched.
