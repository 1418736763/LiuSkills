#!/usr/bin/env python3
"""Locate Orca and run read-only capability checks, using Python 3.9+ only."""

import argparse
import json
import math
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import subprocess
import sys
from typing import Callable, Mapping, Optional


class ResolutionError(RuntimeError):
    """The executable selected by the current session cannot be resolved."""


def resolve_orca(
    environ: Optional[Mapping[str, str]] = None,
    platform: Optional[str] = None,
    which: Optional[Callable[[str], Optional[str]]] = None,
) -> str:
    """Return one executable; never fall through an explicit session selection.

    ``ORCA_CLI_COMMAND`` is one executable name or path, not a shell command.
    ``which`` can be injected for tests or a caller's executable inventory.
    """
    env = os.environ if environ is None else environ
    host = sys.platform if platform is None else platform.lower()
    windows = host.startswith("win")
    locate = which if which is not None else lambda name: shutil.which(
        name, path=env.get("PATH", os.defpath)
    )

    explicit = env.get("ORCA_CLI_COMMAND", "")
    if explicit.strip():
        found = locate(explicit)
        if found:
            if windows and PureWindowsPath(found).name.lower() == "orca.cmd":
                raise ResolutionError("ORCA_CLI_COMMAND selects orca.cmd, which refuses send and reply. Set it to orca.exe.")
            return found
        raise ResolutionError(
            "ORCA_CLI_COMMAND does not resolve to an executable: {!r}. "
            "Set it to one executable path or name, without shell arguments; "
            "no alternative Orca build was selected.".format(explicit)
        )

    if env.get("ORCA_DEV_REPO_ROOT"):
        found = locate("orca-dev")
        if found:
            return found
        raise ResolutionError(
            "This is an Orca development session, but orca-dev is not on PATH. "
            "Set ORCA_CLI_COMMAND to its executable; production Orca was not substituted."
        )

    if host.startswith("linux") and not env.get("ORCA_TERMINAL_HANDLE"):
        found = locate("orca-ide")
        if found:
            return found
        raise ResolutionError(
            "orca-ide is not on PATH. Outside an Orca-managed Linux terminal, "
            "bare orca may be the GNOME screen reader and is never selected. "
            "Set ORCA_CLI_COMMAND to the Orca IDE executable."
        )

    found = locate("orca.exe" if windows else "orca")
    if found:
        return found

    if windows and env.get("LOCALAPPDATA"):
        candidate = Path(env["LOCALAPPDATA"]) / "Programs" / "orca" / "resources" / "bin" / "orca.exe"
        if candidate.is_file():
            return str(candidate)

    raise ResolutionError(
        "Orca CLI was not found. Add its executable to PATH or set "
        "ORCA_CLI_COMMAND; this helper does not install or start Orca."
    )


def _text(value: object) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return "" if value is None else str(value)


# These are the actual commands and options used in the skill's basic lifecycle.
HELP_OPTIONS = {
    "worker-start": ("--spec-file", "--agent", "--worktree", "--environment", "--name"),
    "ask": ("--question",),
    "reply": ("--id", "--body-file"),
    "send": ("--to", "--subject", "--body-file"),
    "worker-show": ("--dispatch",),
    "worker-read": ("--dispatch",),
}


def _probe(executable: str, name: str, args: list, timeout: float) -> dict:
    command = [executable] + args
    result = {"name": name, "command": command, "ok": False}
    try:
        completed = subprocess.run(
            command,
            shell=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        result.update(error="timeout", message="Read-only probe exceeded {} seconds.".format(timeout))
        output = (_text(exc.stdout) + "\n" + _text(exc.stderr)).strip()
        if output:
            result["output"] = output[-4096:]
        return result
    except OSError as exc:
        result.update(error="execution_failed", message=str(exc))
        return result

    stdout = _text(completed.stdout).strip()
    stderr = _text(completed.stderr).strip()
    result["returncode"] = completed.returncode
    if completed.returncode != 0:
        result.update(error="nonzero_exit", message="Orca returned a nonzero exit code.")
    elif name == "version" and not stdout:
        result.update(error="empty_version", message="Orca did not report its version.")
    elif name == "orchestration_guide" and not (
        "worker-start" in stdout
        and ("name: orchestration" in stdout or "# Orca orchestration" in stdout or "# Orca Orchestration" in stdout)
    ):
        result.update(error="guide_unavailable", message="The version-matched orchestration guide was not returned.")
    elif args[-1] == "--help":
        options = set(re.findall(r"--[a-z][a-z0-9-]*", stdout))
        required = (*HELP_OPTIONS[args[1]], "--json")
        missing = [flag for flag in required if flag not in options]
        if missing:
            result.update(error="unsupported_spec_file" if "--spec-file" in missing else "unsupported_options",
                          message="{} help is missing {}.".format(args[1], ", ".join(missing)))
        else:
            result.update(ok=True, message="{} supports {}.".format(args[1], ", ".join(required)))
    else:
        message = {
            "version": stdout,
            "orchestration_guide": "Version-matched orchestration guide is available.",
        }[name]
        result.update(ok=True, message=message)

    if not result["ok"]:
        output = (stdout + "\n" + stderr).strip()
        if output:
            result["output"] = output[-4096:]
    elif stderr:
        result["stderr"] = stderr[-4096:]
    return result


def doctor(executable: str, timeout: float = 10.0) -> dict:
    """Probe CLI capabilities only; do not test by starting an app or worker."""
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be a positive finite number")
    checks = [
        _probe(executable, "version", ["--version"], timeout),
        _probe(executable, "orchestration_guide", ["skills", "get", "orchestration"], timeout),
    ]
    for verb in HELP_OPTIONS:
        checks.append(_probe(executable, verb.replace("-", "_") + "_help",
                             ["orchestration", verb, "--help"], timeout))
    return {
        "ok": all(check["ok"] for check in checks),
        "executable": executable,
        "checks": checks,
        "scope": "Read-only CLI capability checks; agent installation, live runtime connectivity, and worker readiness are not verified.",
    }


def _positive_timeout(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("timeout must be a positive finite number") from exc
    if not math.isfinite(parsed) or parsed <= 0:
        raise argparse.ArgumentTypeError("timeout must be a positive finite number")
    return parsed


def main(argv: Optional[list] = None) -> int:
    # Windows console/redirected streams may otherwise use a legacy code page.
    # Embedded clients and unittest StringIO streams need not support reconfigure.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="backslashreplace")
            except (OSError, ValueError):
                pass
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--print-path", action="store_true", help="Print the selected Orca executable without running it.")
    modes.add_argument("--doctor", action="store_true", help="Run only version, orchestration-guide, and command-help probes.")
    parser.add_argument("--json", action="store_true", help="Emit a structured doctor report.")
    parser.add_argument("--timeout", type=_positive_timeout, default=10.0, help="Maximum seconds per read-only probe (default: 10).")
    args = parser.parse_args(argv)
    if args.json and not args.doctor:
        parser.error("--json is available with --doctor only")

    try:
        executable = resolve_orca()
    except ResolutionError as exc:
        report = {"ok": False, "error": "resolution_failed", "message": str(exc), "checks": []}
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print("Orca resolution failed: " + str(exc), file=sys.stderr)
        return 1

    if args.print_path:
        print(executable)
        return 0

    report = doctor(executable, args.timeout)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("Orca: " + executable)
        for check in report["checks"]:
            print("{} {}: {}".format("OK" if check["ok"] else "FAIL", check["name"], check["message"]))
            if not check["ok"] and check.get("output"):
                print(check["output"])
        print(report["scope"])
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
