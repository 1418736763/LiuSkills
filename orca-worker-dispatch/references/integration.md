# Accepting and integrating worker results

Use this when a worker creates code or artifacts outside the final destination,
especially in child Git worktrees or on another host. Read the installed Orca
guide for lifecycle and placement commands; Git and artifact integration remain
the coordinator's responsibility unless the task assigns another owner.

## Plan before dispatch

Record the intended destination, initial branch/base commit, known local
changes, editable scope, dependencies, verification and integration owner.
Decide whether the result will be uncommitted changes, a patch, an artifact or
authorized local commits. Do not ask every worker to merge into the same target.

A new worktree is a separate checkout. Do not assume it includes uncommitted
changes in the coordinator's checkout. Supply the required base or scoped patch
explicitly. For a remote worker, make the required commit and inputs available
there without assuming shared paths or credentials.

Parallelize independent edits with separate worktrees. Where tasks depend on
one another, accept and integrate the prerequisite before starting dependent
work, or supply its accepted commit/patch explicitly. Orca Task success alone
does not establish that a quality gate passed.

## Inspect the actual deliverable

1. Match the report to its Dispatch, execution host and exact workspace. Use
   `worker-read` or ask that Dispatch for missing evidence; do not infer a
   terminal or open an unrelated workspace.
2. Compare changed files with the allowed scope and baseline. In Git, account
   for both committed and uncommitted work: a branch diff alone omits staged,
   unstaged and untracked files. Check for required artifacts outside Git too.
3. Check acceptance evidence. A read-only audit may successfully report
   defects, while an implementation with required failing tests remains
   unaccepted. Report this distinction rather than rewriting Task status to
   hide the result.
4. Send scoped fixes back to the same Dispatch. Preserve its context and any
   accepted work. Follow the returned receipt, then yield when waiting.

## Integrate under existing authorization

Use the repository's established integration procedure. Review the target's
status before applying changes and preserve user edits. Import only the
accepted commit range, reviewed patch or requested artifacts; do not copy an
entire checkout or accidentally include coordinator state and generated files.

Keep integration serial when several results target the same branch. For
overlapping changes, resolve the conflict in an identified integration workspace
and verify the resulting behavior. A conflict is not permission to discard
either side, reset the target or overwrite unrelated changes. If an unresolved
design decision blocks integration, ask with the concrete conflict and options.

When authorized commits are the handoff, record their immutable hashes. For
uncommitted changes, produce a complete scoped transfer that includes relevant
new files; a plain `git diff` can omit untracked files. For remote results,
transfer through the project's authorized mechanism and verify the received
artifact or commit identity. Do not publish or push merely to simplify transfer.

If the user requested only review or separate worker deliverables, report those
results without merging them. If the user requested a completed implementation,
do not claim completion while accepted changes still exist only in a worker's
checkout. Prepare a reviewable result and identify any actual remaining
authorization requirement.

## Verify the final state and close out

Run the checks appropriate to the combined change in its final destination.
Individual worker tests cannot prove that the assembled result works together.
Repeat a sufficient check only after a relevant change, failure or evidence gap.

Report what reached the destination, the verification result, contributing
Dispatch IDs and any remaining gaps. Follow the receipt's lifecycle and
`next` instructions. Keep a worker open when the user requested continued use.
Before explicit cleanup or cancellation, read the runtime guide using
`ORCA skills get orchestration --reference references/recovery-and-cleanup.md`.
Retain unintegrated work and never
equate a requested stop or uncertain liveness with confirmed process exit.
