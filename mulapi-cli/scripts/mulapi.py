"""Invoke the installed MulAPI CLI without changing the caller's directory."""
import json
import os
from pathlib import Path
import subprocess
import sys


def executable():
    override = os.environ.get("MULAPI_CLI_EXE")
    path = (Path(override) if override else
            Path.home() / "Desktop" / "MulAPI-monitor" / "dist" /
            "gpui-main-unpacked" / "mulapi.exe")
    if not path.is_absolute() or path.name.lower() != "mulapi.exe" or not path.is_file():
        raise FileNotFoundError("Set MULAPI_CLI_EXE to the absolute path of the installed mulapi.exe.")
    return str(path)


def failure(command, code, message, exit_code=3):
    print(json.dumps({"ok": False, "command": command,
                      "error": {"code": code, "message": message, "exitCode": exit_code}}))
    return exit_code


def overview(exe):
    # A successful batch can contain personal details even when the host masks logins.
    # Print only the selected counters, never raw steps or their error messages.
    plan = {"steps": [
        {"id": "host", "command": "status"},
        {"id": "wallet", "command": "review.list", "args": {"filter": "wallet", "limit": 1}},
        {"id": "paused", "command": "review.list", "args": {"filter": "paused", "limit": 1}},
        {"id": "unread", "command": "alert.list", "args": {"unread": True, "limit": 1}},
        {"id": "schedule", "command": "schedule.get"},
    ]}
    result = subprocess.run([exe, "batch", "--input", "-", "--no-start", "--timeout", "10"],
                            input=json.dumps(plan).encode(), stdout=subprocess.PIPE)
    try:
        reply = json.loads(result.stdout)
        steps = (reply.get("data") or {}).get("steps", [])
        if result.returncode or not reply["ok"]:
            failed = next((step for step in steps if not step["ok"]), reply)
            return failure("overview", failed["error"]["code"],
                           "Check status and the failed step: " + failed.get("id", "batch"),
                           result.returncode or 1)
        data = {s["id"]: s["data"] for s in steps if s["ok"]}
        host = data["host"]
        summary = host.get("summary") or {}
        activity = host.get("activity") or {}
        out = {k: host.get(k) for k in ("version", "mode", "smoke", "visible")}
        out.update({k: summary.get(k) for k in
                    ("sites", "mainGroups", "attention", "review", "partialCount")})
        out.update(walletIssues=data["wallet"]["total"], migrationPaused=data["paused"]["total"],
                   unread=data["unread"]["total"])
        out["activity"] = {k: activity.get(k) for k in
                           ("active", "waiting", "succeeded", "failed", "cancelled", "offline")}
        out["scheduleMinutes"] = {k: data["schedule"].get(k) for k in
                                  ("minutes", "main", "recent", "sites", "wallet")}
    except (KeyError, TypeError, ValueError, AttributeError):
        return failure("overview", "UNEXPECTED_RESPONSE", "Inspect status and CLI version.", 1)
    print(json.dumps({"ok": True, "command": "overview", "data": out}))
    return 0


def main(args):
    if not args:
        args = ["status"]
    if args[0] == "overview":
        if len(args) != 1:
            return failure("overview", "INVALID_ARGUMENT", "overview takes no options.", 2)
        return overview(executable())
    allow_start = args[0] == "--allow-start"
    if allow_start:
        args = args[1:]
        if not args or args[0] == "overview" or "--no-start" in args:
            return failure("launcher", "INVALID_ARGUMENT", "Specify a command to start.", 2)
    elif "--no-start" not in args:
        # Prepend so a missing option value can never consume the guard.
        args = ["--no-start", *args]
    # Let the native client parse every flag, read stdin and own its timeout.
    return subprocess.run([executable(), *args]).returncode


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except OSError as exc:
        sys.exit(failure("launcher", "CLI_UNAVAILABLE", str(exc)))
