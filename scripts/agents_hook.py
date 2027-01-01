"""One hook script for Claude Code, Gemini CLI and Antigravity. The event arrives as JSON on stdin.

    agents_hook.py <claude|gemini|antigravity> <start|guard|edited|stop>

start    copies the agent files both ways and gives the agent the shared MEMORY.md
guard    stops the few shell commands that destroy data or history
edited   formats the edited Python file, copies agent files to the other tool
stop     lint, file limits and, if the code changed, tests: the agent fixes problems before it finishes

Connected in .claude/settings.json, .gemini/settings.json and .agents/hooks.json.
"""

import json
import re
import subprocess
import sys

from agents_sync import ROOT, limits, sync

GREEN = ROOT / ".pytest_cache" / "green"  # its time is the time of the last successful test run
CODE = ("src", "tests", "scripts", "pyproject.toml", "uv.lock")
FORBIDDEN = {
    r"\bgit\b.*\bpush\b.*\s(-f\b|--force|\+\w)": "a force push rewrites the shared history",
    r"\bgit\b.*\badd\b.*\s(-f\b|--force)": "it can commit .env or instance/, which hold secrets and phones",
    r"\bgit\b.*\bclean\b.*\s-\w*[xX]": "it deletes .env and instance/ with the bookings",
    r"\b(rm|rmdir|rd|del|erase|shred|remove-item)\b.*(\binstance|\.aktivup)\b": "it holds the real bookings",
}


def forbidden(command: str) -> str:
    """The reason to stop a command, or an empty string."""
    for part in re.split(r"[;&|\n]+", command):
        for pattern, reason in FORBIDDEN.items():
            if re.search(pattern, part, re.IGNORECASE):
                return f"Blocked: {reason}."
    return ""


def run(*command: str) -> str:
    """Runs a project tool. Returns its output if it failed, otherwise an empty string."""
    done = subprocess.run(
        ["uv", "run", "--quiet", *command], cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace"
    )
    return "" if done.returncode == 0 else (done.stdout + done.stderr).strip()[-3000:]


def code_changed() -> bool:
    last = GREEN.stat().st_mtime if GREEN.is_file() else 0
    files = (file for name in CODE for file in [ROOT / name, *(ROOT / name).rglob("*")])
    return any(f.is_file() and "__pycache__" not in f.parts and f.stat().st_mtime > last for f in files)


def mark_green() -> None:
    GREEN.parent.mkdir(exist_ok=True)
    GREEN.touch()


def start() -> str:
    problems = sync() + limits()
    if not GREEN.is_file():
        mark_green()
    memory = ROOT / "MEMORY.md"
    notes = memory.read_text(encoding="utf-8") if memory.is_file() else ""
    return "\n".join([notes, "Next work: TASKS.md.", *problems])


def edited(file: str) -> str:
    path = (ROOT / file).resolve()
    if path.suffix == ".py" and path.is_relative_to(ROOT) and path.is_file():
        run("ruff", "format", "--quiet", str(path))
    return "\n".join(sync() + limits())


def stop() -> str:
    problems = [*sync(), *limits(), run("ruff", "check", "--quiet", ".")]
    if not any(problems) and code_changed():
        if failed := run("pytest", "-q", "-x"):
            problems.append(failed)
        else:
            mark_green()
    return "\n".join(filter(None, problems))


def answer(tool: str, step: str, text: str) -> int:
    """Says it in the language of the tool: exit code 2, JSON or plain text."""
    if tool == "antigravity":
        reply = {}
        if step == "guard":
            reply = {"decision": "deny", "reason": text} if text else {"decision": "allow"}
        elif step == "stop" and text:
            reply = {"decision": "continue", "reason": text}
        print(json.dumps(reply))
        return 0
    if not text:
        return 0
    if step == "guard" or (step == "stop" and tool == "gemini") or (step == "edited" and tool == "claude"):
        print(text, file=sys.stderr)
        return 2
    if step == "stop":
        print(json.dumps({"decision": "block", "reason": text}))
    elif tool == "gemini":
        print(json.dumps({"hookSpecificOutput": {"additionalContext": text}}))
    else:
        print(text)
    return 0


def main() -> int:
    tool, step = sys.argv[1:]
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    event = json.loads(sys.stdin.buffer.read() or b"{}")
    args = event.get("tool_input") or (event.get("toolCall") or {}).get("args") or {}
    match step:
        case "start":
            text = start()
        case "guard":
            text = forbidden(args.get("command") or args.get("CommandLine") or "")
        case "edited":
            text = edited(args.get("file_path") or args.get("Path") or "")
        case "stop":
            again = event.get("stop_hook_active") or event.get("continuationActive")
            text = "" if again else stop()
    return answer(tool, step, text)


if __name__ == "__main__":
    sys.exit(main())
