"""Files for AI agents: size, equal copies for Claude and Gemini, hooks."""

import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import agents_hook
import agents_sync
import pytest
from agents_sync import limits, sync

ROOT = Path(__file__).resolve().parents[1]
RULE = '---\ndescription: "Test"\npaths: "src/*.py, tests/**"\n---\n# Text\n'


@pytest.fixture
def copy(tmp_path):
    """Agent files of the project in a temporary folder."""
    for name in (".claude", ".agents", ".gemini"):
        shutil.copytree(ROOT / name, tmp_path / name)
    for name in (*agents_sync.GUIDES, "MEMORY.md"):
        shutil.copy(ROOT / name, tmp_path)
    return tmp_path


def text(root, name):
    return (root / name).read_text(encoding="utf-8")


def put(root, name, value):
    file = root / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(value, encoding="utf-8")


# ---------- the files of this project ----------
def test_files_are_short_equal_and_valid():
    assert sync(dry=True) + limits() == []


def test_main_file_has_every_rule_and_no_imports():
    guide = text(ROOT, "CLAUDE.md")
    assert [int(n) for n in re.findall(r"^(\d+)\. \*\*", guide, re.M)] == list(range(1, 21))
    assert not re.search(r"^@", guide, re.M)
    for file in (ROOT / ".claude/rules").glob("*.md"):
        assert f"`{file.name}`" in guide, "every rules file is listed in the table"


def test_versions_agree():
    project = tomllib.loads(text(ROOT, "pyproject.toml"))
    python = text(ROOT, ".python-version").strip()
    assert project["project"]["requires-python"] == f">={python}"
    assert project["tool"]["ruff"]["target-version"] == "py" + "".join(python.split(".")[:2])
    assert re.search(r"^## (\S+)", text(ROOT, "CHANGELOG.md"), re.M)[1] == project["project"]["version"]


def test_clean_computer_names_the_current_versions():
    """The instruction in README must not fall behind the project (rule 20)."""
    section = re.search(r"^## Clean computer\n(.+?)^## ", text(ROOT, "README.md"), re.M | re.S)[1]
    python = text(ROOT, ".python-version").strip()
    packages = json.loads(text(ROOT, "worker/package-lock.json"))["packages"]
    node = packages["node_modules/wrangler"]["engines"]["node"].removeprefix(">=")
    assert f"| {python} |" in section and f"| {node} or newer |" in section


def test_board_has_whole_epics():
    """У каждого эпика есть номер, цель, список работ и признак готовности, а номер последнего верный."""
    board = text(ROOT, "TASKS.md")
    epics = re.split(r"^### ", board, flags=re.M)[1:]
    ids = [re.match(r"AKT-(\d+) · P[1-3] · \S", epic)[1] for epic in epics]
    assert ids and len(ids) == len(set(ids))
    for epic in epics:
        assert all(part in epic for part in ("**Goal.**", "**To do", "**Done when")), epic.splitlines()[0]
    last = int(re.search(r"Last used: \*\*AKT-(\d+)\*\*", board)[1])
    assert max(map(int, ids)) <= last


@pytest.mark.parametrize("name", [".claude/settings.json", ".gemini/settings.json", ".agents/hooks.json"])
def test_hook_settings_call_the_script(name):
    settings = text(ROOT, name)
    json.loads(settings)
    for step in ("start", "guard", "edited", "stop"):
        assert re.search(rf'agents_hook\.py.*\b{step}"', settings), step


# ---------- copying between the tools ----------
@pytest.mark.parametrize("edited", agents_sync.GUIDES)
def test_edit_of_a_main_file_reaches_the_others(copy, edited):
    put(copy, edited, text(copy, edited) + "\nNew line.\n")
    assert sync(copy) == []
    assert len({text(copy, name) for name in agents_sync.GUIDES}) == 1
    assert "New line." in text(copy, "CLAUDE.md")


def test_new_rule_from_claude_gets_the_antigravity_format(copy):
    put(copy, ".claude/rules/new.md", RULE)
    assert sync(copy) == []
    assert text(copy, ".agents/rules/new.md") == (
        '---\ndescription: "Test"\ntrigger: glob\nglobs: "src/*.py, tests/**"\n---\n# Text\n'
    )


def test_new_rule_from_gemini_gets_the_claude_format(copy):
    put(copy, ".agents/rules/new.md", "---\ntrigger: glob\nglobs: a/**\ndescription: Test\n---\nText\n")
    assert sync(copy) == []
    assert text(copy, ".claude/rules/new.md") == '---\ndescription: "Test"\npaths: "a/**"\n---\nText\n'


def test_skill_and_subagent_edited_by_gemini_reach_claude(copy):
    put(copy, ".agents/skills/new/SKILL.md", "---\nname: new\ndescription: Test\n---\nText\n")
    put(copy, ".gemini/agents/code-reviewer.md", text(copy, ".gemini/agents/code-reviewer.md") + "More.\n")
    assert sync(copy) == []
    assert (copy / ".claude/skills/new/SKILL.md").is_file()
    assert text(copy, ".claude/agents/code-reviewer.md").endswith("More.\n")
    assert text(copy, ".agents/agents/code-reviewer.md").endswith("More.\n")
    assert limits(copy) == []


def test_deleted_skill_disappears_everywhere(copy):
    shutil.rmtree(copy / ".claude/skills/check-site")
    assert sync(copy) == []
    assert not (copy / ".agents/skills/check-site").exists()


def test_two_different_edits_are_not_lost(copy):
    put(copy, "CLAUDE.md", "one\n")
    put(copy, "GEMINI.md", "two\n")
    assert "edited differently" in sync(copy)[0]
    assert (text(copy, "CLAUDE.md"), text(copy, "GEMINI.md")) == ("one\n", "two\n")


def test_windows_line_ends_are_not_an_edit(copy):
    (copy / "CLAUDE.md").write_bytes((copy / "CLAUDE.md").read_bytes().replace(b"\n", b"\r\n"))
    assert sync(copy, dry=True) == []


# ---------- limits ----------
def test_long_main_file_is_an_error(copy):
    put(copy, "CLAUDE.md", "line\n" * 400)
    assert sync(copy) + limits(copy) == []
    put(copy, "CLAUDE.md", "line\n" * 401)
    sync(copy)
    assert len([problem for problem in limits(copy) if "the limit is 400" in problem]) == 3


def test_rule_without_paths_is_an_error(copy):
    put(copy, ".claude/rules/new.md", "# No frontmatter\n")
    assert "rules/new.md" in sync(copy)[0]


def test_subagent_with_its_own_model_is_an_error(copy):
    name = ".claude/agents/ui-reviewer.md"
    put(copy, name, text(copy, name).replace("model: inherit", "model: haiku"))
    assert "rule 13" in limits(copy)[0]


# ---------- hooks ----------
@pytest.mark.parametrize(
    "command",
    [
        "git push --force",
        "git push -f origin main",
        "git push origin +main",
        "git add -f .env",
        "git clean -fdx",
        "cd site && rm -rf instance",
        "Remove-Item -Recurse .\\instance",
        "rm -rf ~/.aktivup/",
        "Remove-Item -Recurse $HOME\\.aktivup",
    ],
)
def test_guard_stops_dangerous_commands(command):
    assert agents_hook.forbidden(command)


@pytest.mark.parametrize(
    "command",
    [
        "git push",
        "git push -u origin main && rm -f tmp.txt",
        "git add -A",
        "rm -rf dist",
        "rm -rf C:/temp/aktivup",
        "uv run pytest",
    ],
)
def test_guard_allows_normal_work(command):
    assert not agents_hook.forbidden(command)


def hook(tool, step, event):
    command = [sys.executable, str(ROOT / "scripts/agents_hook.py"), tool, step]
    return subprocess.run(command, input=json.dumps(event).encode(), capture_output=True)


def test_guard_answers_each_tool_in_its_format():
    bad = "git push --force"
    for tool in ("claude", "gemini"):
        done = hook(tool, "guard", {"tool_input": {"command": bad}})
        assert done.returncode == 2 and b"Blocked" in done.stderr
    done = hook("antigravity", "guard", {"toolCall": {"name": "run_command", "args": {"CommandLine": bad}}})
    assert done.returncode == 0 and json.loads(done.stdout)["decision"] == "deny"


def test_start_gives_the_shared_memory():
    assert b"# Shared memory" in hook("claude", "start", {}).stdout
    answer = json.loads(hook("gemini", "start", {}).stdout)
    assert "# Shared memory" in answer["hookSpecificOutput"]["additionalContext"]
    assert json.loads(hook("antigravity", "start", {}).stdout) == {}


def test_stop_does_not_repeat_itself():
    for tool in ("claude", "gemini"):
        done = hook(tool, "stop", {"stop_hook_active": True})
        assert (done.returncode, done.stdout) == (0, b"")
    assert json.loads(hook("antigravity", "stop", {"continuationActive": True}).stdout) == {}
