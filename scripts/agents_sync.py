"""Keep the Claude and Gemini copies of the agent files identical.

Claude Code reads CLAUDE.md and .claude/. Gemini CLI reads GEMINI.md, .gemini/ and .agents/skills/.
Antigravity reads AGENTS.md, GEMINI.md and .agents/. Edit any copy: the hooks run this script and the
other copies follow. Deleting works the same way.

    uv run python scripts/agents_sync.py            copy the edits everywhere, then check the files
    uv run python scripts/agents_sync.py --check    change nothing, exit 1 on any problem
"""

import json
import sys
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = ".agents/sync.json"  # what every item looked like when the copies last matched
GUIDES = ("CLAUDE.md", "GEMINI.md", "AGENTS.md")
HOMES = {
    "rules": (".claude", ".agents"),
    "skills": (".claude", ".agents"),
    "agents": (".claude", ".agents", ".gemini"),
}
MAX_LINES, GOOD_LINES = 400, 200
MAX_BYTES = 24_000  # Antigravity cuts longer files
MAX_MEMORY_LINES = 200


def places(item: str) -> tuple[str, ...]:
    """Every copy of an item: 'guide', 'rules/data.md', 'skills/finish-task/SKILL.md'..."""
    if item == "guide":
        return GUIDES
    kind, name = item.split("/", 1)
    return tuple(f"{home}/{kind}/{name}" for home in HOMES[kind])


def find_items(root: Path, state: dict) -> list[str]:
    found = {"guide", *state}
    for kind, homes in HOMES.items():
        for home in homes:
            folder = root / home / kind
            for file in folder.rglob("*"):
                name = file.relative_to(folder)
                if file.is_file() and not any(part.startswith((".", "__")) for part in name.parts):
                    found.add(f"{kind}/{name.as_posix()}")
    return sorted(found)


# ---------- frontmatter ----------
def split(text: str) -> tuple[dict[str, str], str]:
    """Simple 'key: value' frontmatter and the text below it."""
    if not text.startswith("---\n") or "\n---\n" not in text[3:]:
        return {}, text
    head, body = text[4:].split("\n---\n", 1)
    pairs = (line.split(":", 1) for line in head.splitlines() if ":" in line and line[0] not in " -#")
    return {key.strip(): value.strip().strip("\"'") for key, value in pairs}, body


def rule(description: str, globs: str, body: str, *, claude: bool) -> str:
    """A path rule in the format of one tool. Claude: 'paths'. Antigravity: 'trigger' and 'globs'."""
    scope = f'paths: "{globs}"' if claude else f'trigger: glob\nglobs: "{globs}"'
    return f'---\ndescription: "{description}"\n{scope}\n---\n{body}'


def convert(text: str, *, claude: bool) -> str:
    head, body = split(text)
    globs = head.get("paths") or (head.get("globs") if head.get("trigger") == "glob" else "")
    if not globs or not head.get("description"):
        raise ValueError(
            'needs one-line frontmatter: description: "..." and paths: "a/**, b/*.py" (Claude)'
            ' or trigger: glob with globs: "a/**, b/*.py" (Antigravity)'
        )
    return rule(head["description"].replace('"', "'"), globs, body, claude=claude)


# ---------- copies ----------
def read(root: Path, place: str) -> bytes | None:
    """Content in the common form: LF line ends, rules in the Claude format. None: no such file."""
    file = root / place
    if not file.is_file():
        return None
    data = file.read_bytes()
    if b"\0" not in data:  # leave pictures and other binary files as they are
        data = data.replace(b"\r\n", b"\n")
    if "/rules/" in place:
        data = convert(data.decode(), claude=True).encode()
    return data


def write(root: Path, place: str, data: bytes | None) -> None:
    file = root / place
    if data is None:
        file.unlink(missing_ok=True)
        if file.parent.is_dir() and not any(file.parent.iterdir()):
            file.parent.rmdir()
        return
    if place.startswith(".agents/rules/"):
        data = convert(data.decode(), claude=False).encode()
    if not file.is_file() or file.read_bytes() != data:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)


def digest(data: bytes | None) -> str:
    return "" if data is None else sha256(data).hexdigest()[:16]


def sync(root: Path = ROOT, *, dry: bool = False) -> list[str]:
    """Copies every edited file to its other places. Returns the problems it could not solve."""
    state_file = root / STATE
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.is_file() else {}
    fresh, problems = dict(state), []
    for item in find_items(root, state):
        try:
            copies = {place: read(root, place) for place in places(item)}
        except ValueError as error:
            problems.append(f"{item}: {error}")
            continue
        edited = {place: data for place, data in copies.items() if digest(data) != state.get(item, "")}
        if not edited:
            continue
        if len(set(edited.values())) > 1:
            problems.append(f"{item}: edited differently in {', '.join(edited)}. Merge them by hand")
        elif dry:
            problems.append(f"{item}: copies differ, run: uv run python scripts/agents_sync.py")
        else:
            data = next(iter(edited.values()))
            for place in copies:
                write(root, place, data)
            fresh[item] = digest(data)
    if not dry and fresh != state:
        fresh = {item: mark for item, mark in sorted(fresh.items()) if mark}
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps(fresh, indent=2) + "\n", encoding="utf-8", newline="\n")
    return problems


# ---------- limits ----------
def too_big(root: Path, place: str, lines: int) -> list[str]:
    file = root / place
    if not file.is_file():
        return [f"{place}: missing"]
    text = file.read_text(encoding="utf-8")
    problems = []
    if (count := len(text.splitlines())) > lines:
        problems.append(f"{place}: {count} lines, the limit is {lines}. Move details to .claude/rules/")
    if (size := len(text.encode())) > MAX_BYTES:
        problems.append(f"{place}: {size} bytes, the limit is {MAX_BYTES}")
    return problems


def limits(root: Path = ROOT) -> list[str]:
    """Size and frontmatter of every file the agents load."""
    problems = [text for guide in GUIDES for text in too_big(root, guide, MAX_LINES)]
    problems += too_big(root, "MEMORY.md", MAX_MEMORY_LINES)
    for file in sorted((root / ".claude/rules").glob("*.md")):
        problems += too_big(root, f".claude/rules/{file.name}", MAX_LINES)
    for file in sorted((root / ".claude/skills").glob("*/SKILL.md")):
        head, _ = split(file.read_text(encoding="utf-8"))
        if head.get("name") != file.parent.name or not head.get("description"):
            problems.append(f"skills/{file.parent.name}: name must match the folder, description is required")
    for file in sorted((root / ".claude/agents").glob("*.md")):
        head, _ = split(file.read_text(encoding="utf-8"))
        if head.get("name") != file.stem or not head.get("description"):
            problems.append(f"agents/{file.name}: name must match the file, description is required")
        if head.get("model") != "inherit" or "effort" in head:
            problems.append(f"agents/{file.name}: use 'model: inherit' and no 'effort' (rule 13)")
    return problems


def main() -> int:
    problems = sync(dry="--check" in sys.argv) + limits()
    for text in problems:
        print(f"ERROR {text}")
    if (count := len((ROOT / GUIDES[0]).read_text(encoding="utf-8").splitlines())) > GOOD_LINES:
        print(f"NOTE {GUIDES[0]}: {count} lines, aim for {GOOD_LINES}")
    if not problems:
        print("Agent files: OK")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
