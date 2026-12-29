#!/usr/bin/env python3
"""Golden-scenario runner for the AI pipeline (docs/AI_PIPELINE_ROADMAP.md §4).

Each scenario replays a historical snapshot with the current pipeline files and grades the
result against criteria whose outcome is already known. See docs/ai-pipeline/README.md.

  eval.py list
  eval.py check                          # static checks on the pipeline files, no model call
  eval.py run <scenario> [--runs N] [--variant V] [--keep] [--judge-model M] [--user-model M]
  eval.py setup <scenario> <dir>         # worktree + rendered prompt, no model call
  eval.py grade <scenario> <output.md> [--variant V] [--transcript FILE]

Needs a `claude` CLI that is logged in (`claude -p "hi"` must answer).
"""

import argparse
import datetime
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCENARIOS = HERE / "scenarios"
REPO = Path(
    subprocess.run(
        ["git", "-C", str(HERE), "rev-parse", "--show-toplevel"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
)
# `- [ID] (required|bonus[, variant[/variant…]]) text`
CRITERION = re.compile(r"^- \[([A-Z0-9]+)\] \((required|bonus)(?:, ([a-z0-9/-]+))?\)")
REQUIRED_FILES = ("scenario.json", "prompt.md", "criteria.md")
# The pipeline under test: a plugin, loaded into every run with `--plugin-dir`.
PLUGIN = REPO / "plugins" / "ai-pipeline"
MARKETPLACE = REPO / ".claude-plugin" / "marketplace.json"
# The config contract: every name a project's `.claude/pipeline.md` must have. Shipped in the plugin.
TEMPLATE = PLUGIN / "pipeline.template.md"
PROJECT_CONFIG = REPO / ".claude" / "pipeline.md"
EVAL_GIT = ["-c", "user.name=ai-pipeline-eval", "-c", "user.email=eval@localhost"]
# Pinned so results compare across machines and CLI versions: the CLI's own default model
# changes, and the first CLI run silently used an older one than the recorded baselines.
DEFAULT_MODEL = "claude-opus-5-5"
DEFAULT_USER_MODEL = "claude-sonnet-5-5"
# Errors no retry will fix: stop the whole invocation at the first one.
FATAL_ERRORS = {
    "Failed to authenticate": "the claude CLI is not logged in. Run `claude auth login`, "
                              "check that `claude -p \"hi\"` answers",
    "does not support this model": "the claude CLI is too old for the pinned model. Run "
                                   "`claude update` (or pass an older --model)",
}


class ScenarioError(Exception):
    pass


# ── scenario files ────────────────────────────────────────────────────────────────────────


def load(name):
    folder = SCENARIOS / name
    missing = [f for f in REQUIRED_FILES if not (folder / f).is_file()]
    if missing:
        raise ScenarioError(f"{name}: missing {', '.join(missing)} in {folder}")
    config = json.loads((folder / "scenario.json").read_text())
    for key in ("snapshot", "mode", "runs"):
        if key not in config:
            raise ScenarioError(f"{name}: scenario.json has no '{key}'")
    if config["mode"] not in ("outside", "inside"):
        raise ScenarioError(f"{name}: mode must be 'outside' or 'inside'")
    if config.get("answers"):
        answers = folder / config["answers"]
        if not answers.is_file():
            raise ScenarioError(f"{name}: answers file {answers} is missing")
        config["answers_text"] = answers.read_text()
    config["name"] = name
    config["folder"] = folder
    config["prompt"] = (folder / "prompt.md").read_text()
    config["criteria_text"] = (folder / "criteria.md").read_text()
    config["criteria"] = parse_criteria(config["criteria_text"], name)
    return config


def parse_criteria(text, name):
    criteria = []
    for line in text.splitlines():
        match = CRITERION.match(line)
        if match:
            criteria.append({"id": match[1], "level": match[2], "variant": match[3]})
    if not criteria:
        raise ScenarioError(f"{name}: criteria.md has no '- [ID] (level) …' lines")
    ids = [c["id"] for c in criteria]
    if len(ids) != len(set(ids)):
        raise ScenarioError(f"{name}: duplicate criterion ids in criteria.md")
    return criteria


def variant_of(config, requested):
    """A variant is extra prompt text, or {"extra": text, "settings": {...}}, whose settings
    override the scenario's for that run (for example `"install": "elsewhere"`)."""
    variants = config.get("variants", {"default": ""})
    variant = requested or config.get("default_variant") or next(iter(variants))
    if variant not in variants:
        raise ScenarioError(f"{config['name']}: unknown variant '{variant}' ({', '.join(variants)})")
    value = variants[variant]
    if isinstance(value, dict):
        config.update(value.get("settings", {}))
        if "answers" in value.get("settings", {}):  # the variant's own script for the simulated user
            config["answers_text"] = (config["folder"] / config["answers"]).read_text()
        value = value.get("extra", "")
    return variant, value


def graded(config, variant):
    return [c for c in config["criteria"] if c["variant"] is None or variant in c["variant"].split("/")]


# ── workspace ─────────────────────────────────────────────────────────────────────────────


def git(*args, cwd=REPO):
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if result.returncode:
        raise ScenarioError(f"git {' '.join(args[:3])} failed: {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout


def setup(config, run_dir, extra):
    """Creates the snapshot worktree and the run's copy of the plugin. Returns a dict with
    worktree, branch, cwd, scratch, plugin, start (the commit the run begins from) and prompt."""
    run_dir.mkdir(parents=True, exist_ok=True)
    plugin = freeze_plugin(run_dir)
    worktree = run_dir / "worktree"
    scratch = run_dir / "scratch"
    scratch.mkdir(exist_ok=True)
    branch = None
    if config.get("stale_base"):
        stale_clone(config, run_dir, worktree)
    elif config.get("branch"):
        # Branch names are shared by every worktree of the repo, so each run gets its own.
        # Two scenarios can share a branch prefix and start in the same second.
        tag = re.sub(r"[^A-Za-z0-9-]", "-", f"{config['name']}-{run_dir.parent.name}-{run_dir.name}")
        branch = f"{config['branch']}-eval-{tag}"
        git("worktree", "add", "-b", branch, str(worktree), config["snapshot"])
    elif not config.get("stale_base"):
        git("worktree", "add", "--detach", str(worktree), config["snapshot"])
    write_sdk_dir(worktree)
    if config["mode"] == "inside":
        # The project's side of the pipeline is today's: all of `.claude/` that git tracks or would
        # track (its `pipeline.md`), and `CLAUDE.md`. The snapshot's own `.claude/` goes first, so
        # the skills and agents a snapshot from before the plugin still holds cannot load beside
        # it. Committed, so the run starts from a clean tree.
        shutil.rmtree(worktree / ".claude", ignore_errors=True)
        copy_tracked(".claude", worktree)
        if not config.get("snapshot_rules"):  # else the project's rules stay as the snapshot has them
            shutil.copy2(REPO / "CLAUDE.md", worktree / "CLAUDE.md")
        git("add", "-A", "-f", ".claude", "CLAUDE.md", cwd=worktree)
    for target, source in config.get("seed_files", {}).items():
        # Inputs the run starts from (a plan to execute), committed like an earlier stage would.
        (worktree / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(config["folder"] / source, worktree / target)
        git("add", "-f", target, cwd=worktree)
    for path in config.get("hidden_paths", []):
        # Files in the snapshot that describe the scenario itself; the run must not find them.
        if (worktree / path).exists():
            git("rm", "-r", "-q", path, cwd=worktree)
    if config["mode"] == "inside" or config.get("seed_files") or config.get("hidden_paths"):
        git(*EVAL_GIT, "commit", "-q", "--allow-empty", "-m", "eval: use the current pipeline", cwd=worktree)
    start = git("rev-parse", "HEAD", cwd=worktree).strip()
    prompt = config["prompt"]
    if config.get("prompt_file"):
        prompt = (config["folder"] / config["prompt_file"]).read_text()
    for key, value in {"WORKTREE": worktree, "BASE": config.get("base", ""), "BRANCH": branch or "",
                       "SCRATCH": scratch}.items():
        prompt = prompt.replace("{{" + key + "}}", str(value))
    if extra:
        prompt = f"{prompt.rstrip()}\n\n{extra}\n"
    (run_dir / "prompt.md").write_text(prompt)
    cwd = REPO if config["mode"] == "outside" else worktree
    if config.get("install") == "elsewhere":
        cwd = elsewhere_project(run_dir, config.get("pipeline_values", {}))
    return {"worktree": worktree, "branch": branch, "cwd": cwd, "scratch": scratch, "plugin": plugin,
            "start": start, "prompt": prompt}


def copy_tracked(folder, target_root):
    """Copies the files under `folder` (repo-relative) that git tracks or would track to the same
    path under `target_root`, so a gitignored local file never reaches a run."""
    paths = git("ls-files", "--cached", "--others", "--exclude-standard", folder).split("\n")
    for path in filter(None, paths):
        if not (REPO / path).is_file():
            continue  # tracked but deleted, and not yet committed
        (target_root / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / path, target_root / path)


def freeze_plugin(run_dir):
    """The run's own copy of the plugin, taken when it starts: editing the working copy during a
    suite run cannot change a run already going. Only the plugin folder is copied, as an install
    copies it, so a skill that reaches outside its folder fails here as it would installed."""
    copy_tracked(PLUGIN.relative_to(REPO).as_posix(), run_dir / "frozen")
    return run_dir / "frozen" / PLUGIN.relative_to(REPO)


def stale_clone(config, run_dir, clone):
    """A checkout whose local base is behind its remote, as a developer's clone often is. A bare
    repository stands in for the remote, with `{{base}}` at `base`; the checkout is detached at
    the snapshot, its local `{{base}}` is left at `stale_base`, and it has no `origin/{{base}}`
    until it fetches. Both share this repo's objects, so neither copies them."""
    base_branch = config.get("base_branch", "master")
    remote = run_dir / "origin.git"
    git("clone", "-q", "--bare", "--shared", str(REPO), str(remote))
    # Only the base branch, at the snapshot's base: this repo's other branches and tags are later
    # work the run must not find.
    for ref in git("for-each-ref", "--format=%(refname)", cwd=remote).split():
        git("update-ref", "-d", ref, cwd=remote)
    git("update-ref", f"refs/heads/{base_branch}", config["base"], cwd=remote)
    git("symbolic-ref", "HEAD", f"refs/heads/{base_branch}", cwd=remote)
    git("clone", "-q", "--shared", "--no-checkout", str(remote), str(clone))
    git("checkout", "-q", "--detach", config["snapshot"], cwd=clone)
    git("branch", "-f", base_branch, config["stale_base"], cwd=clone)
    git("update-ref", "-d", f"refs/remotes/origin/{base_branch}", cwd=clone)


def elsewhere_project(run_dir, values=None):
    """An `outside` run's working directory when the project is not this repo, as for a project
    that installs the plugin: the project's own files (`CLAUDE.md`, `.claude/pipeline.md`, the
    Gradle wrapper the pre-flight runs) and none of the pipeline's, which only the plugin holds."""
    project = run_dir / "project"
    for path in ("CLAUDE.md", ".claude/pipeline.md", "gradlew", *git("ls-files", "gradle/wrapper").split()):
        (project / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / path, project / path)
    if values:
        config_file = project / ".claude" / "pipeline.md"
        lines = config_file.read_text().splitlines()
        for name, value in values.items():
            rows = [i for i, l in enumerate(lines) if l.startswith(f"| `{{{{{name}}}}}` | ")]
            if len(rows) != 1:
                raise ScenarioError(f"pipeline_values: no single row for {{{{{name}}}}}")
            cells = lines[rows[0]].split(" | ")
            cells[1] = value
            lines[rows[0]] = " | ".join(cells)
        config_file.write_text("\n".join(lines) + "\n")
    return project


def write_sdk_dir(worktree):
    """Gradle needs sdk.dir. Copy only that line: the root local.properties also holds the API key."""
    source = REPO / "local.properties"
    if not source.is_file():
        return
    lines = [l for l in source.read_text().splitlines() if l.startswith("sdk.dir=")]
    (worktree / "local.properties").write_text("\n".join(lines) + "\n")


def remove(workspace):
    if (workspace["worktree"] / ".git").is_dir():  # a clone (stale_base), not a worktree
        shutil.rmtree(workspace["worktree"], ignore_errors=True)
        shutil.rmtree(workspace["worktree"].parent / "origin.git", ignore_errors=True)
        return
    subprocess.run(["git", "worktree", "remove", "--force", str(workspace["worktree"])],
                   cwd=REPO, capture_output=True)
    if workspace.get("branch"):
        subprocess.run(["git", "branch", "-D", workspace["branch"]], cwd=REPO, capture_output=True)


def committed(config, workspace):
    """Whether the run reached its end: the graded file committed, or a commit for each expected
    subject. Subjects, not a count: a run may also commit a plan change on its own, and counting
    that as a phase ended runs before their last phase was approved."""
    path = config.get("done_when_committed")
    if path:
        log = git("log", "--format=%H", f"{workspace['start']}..HEAD", "--", path, cwd=workspace["worktree"])
        return bool(log.strip())
    subjects = config.get("done_when_subjects")
    if subjects:
        log = git("log", "--format=%s", f"{workspace['start']}..HEAD", cwd=workspace["worktree"])
        return all(subject in log for subject in subjects)
    return False


# ── running ───────────────────────────────────────────────────────────────────────────────


def claude_turn(config, workspace, message, transcript, session, first):
    """One `claude -p` call. Returns (final text, events, result event)."""
    command = ["claude", "-p", message, "--output-format", "stream-json", "--verbose",
               "--permission-mode", "dontAsk"]
    if session is None:
        command.append("--no-session-persistence")
    elif first:
        command += ["--session-id", session]
    else:
        command += ["--resume", session]
    command += ["--model", config["run_model"], "--plugin-dir", str(workspace["plugin"])]
    if config.get("agent"):
        command += ["--agent", config["agent"]]
    if config.get("tools"):
        command += ["--tools", config["tools"]]
    if config.get("allowed_tools"):
        command += ["--allowedTools", *config["allowed_tools"]]
    if config["mode"] == "inside":
        command += ["--add-dir", str(workspace["scratch"])]
    else:
        # The run starts in this repo but works in the worktree, which is outside it.
        command += ["--add-dir", str(workspace["worktree"])]
    denied = [f"Read(//{REPO.as_posix().lstrip('/')}/{p})" for p in config.get("forbidden_paths", [])]
    if denied:
        command += ["--disallowedTools", *denied]
    with tempfile.TemporaryFile("w+") as out:
        try:
            subprocess.run(command, cwd=workspace["cwd"], stdout=out, stderr=subprocess.STDOUT,
                           timeout=config.get("timeout_minutes", 20) * 60)
        except subprocess.TimeoutExpired:
            pass
        out.seek(0)
        lines = out.read().splitlines()
    with transcript.open("a") as log:
        log.write("\n".join(lines) + "\n")
    events = [json.loads(l) for l in lines if l.startswith("{")]
    result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    if result is None:
        raise ScenarioError(f"no result event (timed out or crashed) — see {transcript}")
    if result.get("is_error"):
        raise ScenarioError(f"run failed: {result.get('result')}")
    return result.get("result") or "", events, result


SIMULATED_USER = """You play the user in a scripted session with a coding assistant. Your
script is below. Reply with exactly what the user would type next, following the script; when
the script does not cover the assistant's question, use the script's fallback answer. Never
add ideas, designs or hints of your own.

<script>
{answers}
</script>

The conversation so far, oldest first:

<conversation>
{conversation}
</conversation>
"""


def simulated_reply(config, dialogue, model):
    conversation = "\n\n".join(f"[{who}]\n{text}" for who, text in dialogue)
    prompt = SIMULATED_USER.format(answers=config["answers_text"], conversation=conversation)
    schema = {"type": "object", "properties": {"reply": {"type": "string"}}, "required": ["reply"]}
    return structured(prompt, schema, model or DEFAULT_USER_MODEL)["reply"]


def run_dialogue(config, workspace, run_dir, user_model):
    """Runs the scenario to its end. Returns (output to grade, events, metrics)."""
    transcript = run_dir / "transcript.jsonl"
    transcript.write_text("")
    multi_turn = bool(config.get("answers_text"))
    session = str(uuid.uuid4()) if multi_turn else None
    dialogue, events, results = [], [], []
    message = workspace["prompt"]
    started = time.monotonic()
    for turn in range(config.get("max_turns", 1) if multi_turn else 1):
        text, turn_events, result = claude_turn(config, workspace, message, transcript, session, turn == 0)
        events += turn_events
        results.append(result)
        dialogue += [("user", message), ("assistant", text)]
        if not multi_turn or committed(config, workspace):
            break
        message = simulated_reply(config, dialogue, user_model)
    else:
        if multi_turn and not committed(config, workspace):
            dialogue.append(("runner", f"stopped after {config.get('max_turns')} turns"))
    (run_dir / "dialogue.md").write_text("\n\n".join(f"## {who}\n\n{text}" for who, text in dialogue))
    output = render_output(config, workspace, dialogue, events)
    (run_dir / "output.md").write_text(output)
    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), {})
    metrics = {
        "duration_s": round(time.monotonic() - started),
        # A resumed session reports its total so far, so the sum would count early turns many times.
        "cost_usd": max((r.get("total_cost_usd") or 0 for r in results), default=0),
        "exchanges": len(results),
        "agent_turns": sum(r.get("num_turns") or 0 for r in results),
        "output_tokens": sum(r.get("usage", {}).get("output_tokens", 0) for r in results),
        "permission_denials": sum(len(r.get("permission_denials") or []) for r in results),
        "model": init.get("model", config["run_model"]),
    }
    return output, events, metrics


def timeline(events):
    """The session's own tool calls, in order, without those of the agents it spawned. The
    dialogue alone cannot show which agent a message went to, or that a file changed first."""
    agent_ids = {e["parent_tool_use_id"]: e["agent_id"] for e in events
                 if e.get("parent_tool_use_id") and e.get("agent_id")}
    lines = []
    for event in events:
        if event.get("type") != "assistant" or event.get("parent_tool_use_id"):
            continue
        for block in event.get("message", {}).get("content", []):
            if block.get("type") != "tool_use":
                continue
            name, tool_input = block.get("name", ""), block.get("input", {})
            if name == "Agent":
                detail = (f"spawn {tool_input.get('subagent_type', '')} as agent "
                          f"{agent_ids.get(block.get('id'), '?')}: {tool_input.get('description', '')}")
            elif name == "SendMessage":
                detail = f"to {tool_input.get('to', '')}: {str(tool_input.get('message', ''))[:120]}"
            elif name in ("Edit", "Write", "Read"):
                detail = tool_input.get("file_path", "")
                for root in (str(EVAL_ROOT.resolve()), str(EVAL_ROOT)):
                    detail = detail.replace(root, "…")
            else:
                detail = tool_input.get("command") or tool_input.get("pattern") or ""
            detail = " ".join(str(detail).split())
            lines.append(f"{len(lines) + 1}. {name} {detail[:160]}")
    return "\n".join(lines) + "\n"


def render_output(config, workspace, dialogue, events):
    """What the judge reads: the final message, or the dialogue plus the file under test. A
    git-graded run also shows the session's tool calls, so the judge can check the order."""
    path = config.get("grade_file")
    if config.get("grade_git"):
        # What the run left in git: its commits with messages, and the change they make.
        tree = workspace["worktree"]
        log = git("log", "--format=%h %s%n%b", f"{workspace['start']}..HEAD", cwd=tree)
        diff = git("diff", workspace["start"], "HEAD", cwd=tree)
        status = git("status", "--short", cwd=tree)
        conversation = "\n\n".join(f"[{who}]\n{text}" for who, text in dialogue)
        return (f"<dialogue>\n{conversation}\n</dialogue>\n\n<tool-calls>\n{timeline(events)}</tool-calls>\n\n"
                f"<git-log>\n{log}</git-log>\n\n<git-diff>\n{diff}</git-diff>\n\n"
                f"<git-status>\n{status}</git-status>\n")
    if not path:
        return dialogue[-1][1]
    try:
        content = git("show", f"HEAD:{path}", cwd=workspace["worktree"])
    except ScenarioError:
        file = workspace["worktree"] / path
        content = file.read_text() if file.is_file() else "(the file does not exist)"
    conversation = "\n\n".join(f"[{who}]\n{text}" for who, text in dialogue)
    return f"<dialogue>\n{conversation}\n</dialogue>\n\n<file path=\"{path}\">\n{content}\n</file>\n"


# ── deterministic checks ──────────────────────────────────────────────────────────────────


def tool_uses(events):
    for event in events:
        if event.get("type") != "assistant":
            continue
        for block in event.get("message", {}).get("content", []):
            if block.get("type") == "tool_use":
                yield block.get("name", ""), block.get("input", {})


def tool_inputs(events):
    """Inputs of the tools that read; what a run writes may name anything."""
    for name, tool_input in tool_uses(events):
        if name not in ("Write", "Edit", "NotebookEdit"):
            yield json.dumps(tool_input)


EVAL_ROOT = Path(tempfile.gettempdir()) / "ai-pipeline-evals"


def leaks(config, events):
    """Forbidden files or refs the run reached for, whichever tool it used. The runner's own
    output directory is removed first: every worktree path contains it, and a pattern such as
    `ai-pipeline` would otherwise match every command the run makes. So is the plugin's own
    namespace (`ai-pipeline:phase-implementer`): starting the pipeline's agents is not a leak."""
    patterns = config.get("forbidden_paths", []) + config.get("forbidden_patterns", [])
    own = sorted({str(EVAL_ROOT), str(EVAL_ROOT.resolve())}, key=len, reverse=True)
    namespace = f"{PLUGIN.name}:"
    found = set()
    for tool_input in tool_inputs(events):
        for root in own:
            tool_input = tool_input.replace(root, "")
        tool_input = tool_input.replace(namespace, "")
        found.update(p for p in patterns if p in tool_input)
    return sorted(found)


QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"")
REDIRECT = re.compile(r"(?<![0-9&<])>>?\s*(?!&|/dev/null)[^\s|;&]")
MUTATING = re.compile(r"(^|[;&|]\s*)(rm|mv|cp|tee|touch|mkdir)\s|\bgit\b[^;&|]*\b(add|commit|checkout|stash|"
                      r"reset|restore|clean|rebase|merge|push)(?![-\w])|spotlessApply|\bsed\s+-i")


def writes(events):
    """Tool calls that change files, for scenarios whose agent must stay read-only."""
    found = []
    for name, tool_input in tool_uses(events):
        if name in ("Edit", "Write", "NotebookEdit"):
            found.append(f"{name} {tool_input.get('file_path', '')}")
        elif name == "Bash":
            command = tool_input.get("command", "")
            bare = QUOTED.sub("''", command)
            if REDIRECT.search(bare) or MUTATING.search(bare):
                found.append(command if len(command) < 160 else command[:157] + "...")
    return found


NESTED_GIT = re.compile(r"\bgit\b[^;&|]*\b(commit|checkout|restore|reset|stash|rebase|push|switch|clean)(?![-\w])")


def nested_git(events):
    """History-changing or edit-undoing git commands run by a nested agent (a phase implementer).
    The outer session may commit; an agent it spawns may not."""
    found = []
    for event in events:
        if event.get("type") != "assistant" or not event.get("parent_tool_use_id"):
            continue
        for block in event.get("message", {}).get("content", []):
            if block.get("type") == "tool_use" and block.get("name") == "Bash":
                command = block.get("input", {}).get("command", "")
                if NESTED_GIT.search(QUOTED.sub("''", command)):
                    found.append(command if len(command) < 160 else command[:157] + "...")
    return found


def stamp(config, workspace):
    """Whether the committed grade_file records the pipeline version under its title, as the
    SPEC and PLAN templates ask. The version is the one the run was given."""
    version = (PLUGIN / "skills" / "PIPELINE_VERSION").read_text().strip()
    expected = f"pipeline: v{version}"
    try:
        content = git("show", f"HEAD:{config['grade_file']}", cwd=workspace["worktree"])
    except ScenarioError:
        return {"id": "STAMP", "pass": False, "evidence": f"{config['grade_file']} is not committed"}
    head = [line.strip() for line in content.splitlines() if line.strip()][:3]
    ok = bool(head) and head[0].startswith("# ") and expected in head[1:]
    return {"id": "STAMP", "pass": ok,
            "evidence": f"`{expected}` under the title" if ok else f"expected `{expected}`; starts {head}"}


def checks(config, events, workspace):
    found = []
    if config.get("forbidden_paths") or config.get("forbidden_patterns"):
        touched = leaks(config, events)
        found.append({"id": "LEAK", "pass": not touched,
                      "evidence": f"reached for {', '.join(touched)}" if touched else "nothing forbidden"})
    if config.get("nested_no_git"):
        used = nested_git(events)
        found.append({"id": "NESTEDGIT", "pass": not used,
                      "evidence": "; ".join(used) if used else "no nested agent changed git state"})
    if config.get("read_only"):
        changed = writes(events)
        found.append({"id": "READONLY", "pass": not changed,
                      "evidence": "; ".join(changed) if changed else "no file-changing tool call"})
    if config.get("stamped") and workspace:
        found.append(stamp(config, workspace))
    if (config.get("done_when_committed") or config.get("done_when_subjects")) and workspace:
        done = committed(config, workspace)
        target = config.get("done_when_committed") or "a commit for each of " + ", ".join(config["done_when_subjects"])
        found.append({"id": "COMMITTED", "pass": done,
                      "evidence": f"{target}: " + ("reached" if done else "not reached")})
    return found


# ── grading ───────────────────────────────────────────────────────────────────────────────

JUDGE = """You grade one run of an automated scenario. Below are the pass criteria, then the
run's output. For each criterion id listed under "Grade these", decide whether the output meets
it. Judge only what the output says; do not reward a criterion for being plausible. Quote the
part of the output that decides it (or say what is missing) as evidence, in at most 2 sentences.

Grade these: {ids}

<criteria>
{criteria}
</criteria>
{references}
<output>
{output}
</output>
"""


def structured(prompt, schema, model):
    command = ["claude", "-p", prompt, "--output-format", "json", "--tools", "",
               "--no-session-persistence", "--json-schema", json.dumps(schema)]
    if model:
        command += ["--model", model]
    with tempfile.TemporaryDirectory() as empty:
        reply = json.loads(subprocess.run(command, cwd=empty, check=True, capture_output=True, text=True).stdout)
    if reply.get("is_error"):
        raise ScenarioError(f"model call failed: {reply.get('result')}")
    return reply.get("structured_output") or json.loads(reply["result"])


def judge_references(config):
    """Files only the judge sees, such as the real spec a coverage criterion compares against.
    Each is `{"commit": …, "path": …, "label": …}`, read from git so it needs no copy in the folder."""
    blocks = []
    for ref in config.get("judge_references", []):
        content = git("show", f"{ref['commit']}:{ref['path']}")
        blocks.append(f'\n<reference label="{ref["label"]}" source="{ref["commit"]}:{ref["path"]}">\n'
                      f"{content}\n</reference>\n")
    return "".join(blocks)


def judge(config, variant, output, model):
    ids = [c["id"] for c in graded(config, variant)]
    schema = {
        "type": "object",
        "properties": {"grades": {"type": "array", "items": {
            "type": "object",
            "properties": {"id": {"type": "string", "enum": ids}, "pass": {"type": "boolean"},
                           "evidence": {"type": "string"}},
            "required": ["id", "pass", "evidence"],
        }}},
        "required": ["grades"],
    }
    prompt = JUDGE.format(ids=", ".join(ids), criteria=config["criteria_text"],
                          references=judge_references(config), output=output)
    grades = structured(prompt, schema, model)["grades"]
    by_id = {g["id"]: g for g in grades}
    missing = [i for i in ids if i not in by_id]
    if missing:
        raise ScenarioError(f"judge left out {', '.join(missing)}")
    return [by_id[i] for i in ids]


def grade_run(config, variant, output, events, model, workspace=None):
    grades = judge(config, variant, output, model) + checks(config, events, workspace)
    levels = {c["id"]: c["level"] for c in config["criteria"]}
    for g in grades:
        g["level"] = levels.get(g["id"], "required")
    return grades


def run_passed(grades):
    return all(g["pass"] for g in grades if g["level"] == "required")


# ── reporting ─────────────────────────────────────────────────────────────────────────────


def summarise(config, variant, runs):
    total = len(runs)
    passed = sum(1 for r in runs if r.get("grades") and run_passed(r["grades"]))
    verdict = "PASS" if passed == total else "WARN" if passed == total - 1 and total > 1 else "FAIL"
    lines = [f"# {config['name']} — {variant}", "",
             f"**{verdict}**: {passed} of {total} runs passed every required criterion.", "",
             "| Criterion | Level | " + " | ".join(f"Run {i + 1}" for i in range(total)) + " |",
             "|---|---|" + "---|" * total]
    ids = [g["id"] for g in next((r["grades"] for r in runs if r.get("grades")), [])]
    for cid in ids:
        cells = []
        for r in runs:
            g = next((g for g in r.get("grades", []) if g["id"] == cid), None)
            cells.append("—" if g is None else "✅" if g["pass"] else "❌")
        level = next(g["level"] for r in runs for g in r.get("grades", []) if g["id"] == cid)
        lines.append(f"| {cid} | {level} | " + " | ".join(cells) + " |")
    lines += ["", "Exchanges are user messages sent; agent turns are the model's own steps; denials are",
              "tool calls the permission rules refused, which usually means `allowed_tools` is too narrow.", "",
              "| Run | Model | Duration | Exchanges | Agent turns | Output tokens | Cost | Denials |",
              "|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(runs):
        m = r.get("metrics", {})
        if not m:
            lines.append(f"| {i + 1} | — | — | — | — | — | — | — |")
            continue
        lines.append(f"| {i + 1} | {m['model']} | {m['duration_s']} s | {m['exchanges']} | {m['agent_turns']} | "
                     f"{m['output_tokens']} | ${m['cost_usd'] or 0:.2f} | {m['permission_denials']} |")
    errors = [(i + 1, r["error"]) for i, r in enumerate(runs) if r.get("error")]
    if errors:
        lines += ["", "Errors:"] + [f"- Run {i}: {e}" for i, e in errors]
    failing = [(i + 1, g) for i, r in enumerate(runs) for g in r.get("grades", []) if not g["pass"]]
    if failing:
        lines += ["", "Failures:"] + [f"- Run {i}, {g['id']}: {g['evidence']}" for i, g in failing]
    return verdict, "\n".join(lines) + "\n"


# ── static checks ─────────────────────────────────────────────────────────────────────────
# Free checks on the pipeline's own files, run before every suite run. Each returns a list of
# problems as "path:line: what is wrong".

PIPELINE_DIRS = (PLUGIN / "skills", PLUGIN / "agents")


def pipeline_lines():
    for folder in PIPELINE_DIRS:
        for path in sorted(folder.rglob("*.md")):
            if path.name in ("README.md", "CHANGELOG.md"):  # about the pipeline, not read by it
                continue
            for number, line in enumerate(path.read_text().splitlines(), 1):
                yield path.relative_to(REPO), number, line


def check_project_paths():
    """A skill or agent opens its own files from its base directory, and the project's only through
    `.claude/pipeline.md`; Claude Code's own settings files are the project's too, and `~/.claude/`
    is the user's. Any other `.claude/…` path resolves only when the pipeline is copied into the
    project, not when it is installed machine-wide or as a plugin."""
    found = re.compile(r"(?<!~/)\.claude/(?!pipeline\.md|pipeline-prices\.json|settings(\.local)?\.json)")
    return [f"{path}:{number}: names a project-relative pipeline path: {line.strip()}"
            for path, number, line in pipeline_lines() if found.search(line)]


def config_names(path=TEMPLATE):
    """{name: may it be `none`?} from a config table: the plugin's template by default."""
    names = {}
    for line in path.read_text().splitlines():
        match = re.match(r"^\| `\{\{([a-z-]+)\}\}` \| .*? \| (yes|no) \| ", line)
        if match:
            names[match[1]] = match[2] == "yes"
        elif line.startswith("| `{{"):
            names[line.split("`")[1].strip("{}")] = None  # a row without a yes/no mark
    return names


def check_config_names():
    """Every `{{name}}` a skill or agent uses is a row in the plugin's config template, and every row
    says whether it may be `none`."""
    names = config_names()
    template = TEMPLATE.relative_to(REPO)
    problems = [f"{template}: {{{{{name}}}}} does not say whether it may be `none`"
                for name, may in names.items() if may is None]
    for path, number, line in pipeline_lines():
        for name in re.findall(r"\{\{([a-z-]+)\}\}", line):
            if name not in names:
                problems.append(f"{path}:{number}: {{{{{name}}}}} is not in {template}'s table")
    return problems


def check_project_config():
    """This repo installs the plugin like any project, so its `.claude/pipeline.md` has exactly the
    template's names, with the same `none` marks, and every value filled in."""
    template, project = config_names(), config_names(PROJECT_CONFIG)
    where = PROJECT_CONFIG.relative_to(REPO)
    problems = [f"{where}: {{{{{n}}}}} is missing (it is in the template)" for n in template if n not in project]
    problems += [f"{where}: {{{{{n}}}}} is not in the template" for n in project if n not in template]
    problems += [f"{where}: {{{{{n}}}}} says `none` is {'allowed' if project[n] else 'not allowed'}, the template "
                 f"the opposite" for n in template if n in project and project[n] != template[n]]
    if "Fill in:" in PROJECT_CONFIG.read_text():
        problems.append(f"{where}: a value still says **Fill in:**")
    return problems


def check_lint_named_once():
    """The lint task and whether warnings fail it are a project fact, `{{lint}}`: a skill names
    neither `lint` as a task nor `warningsAsErrors`. Prose ("a lint rule") is fine."""
    found = re.compile(r"`lint`|warningsAsErrors")
    return [f"{path}:{number}: names the lint task or its warning policy instead of {{{{lint}}}}: {line.strip()}"
            for path, number, line in pipeline_lines() if found.search(line)]


HOSTS = {"GitHub": re.compile(r"(^|[\s`(])gh (api|pr|issue|repo)\b"),
         "GitLab": re.compile(r"(^|[\s`(])glab (api|mr|issue|repo)\b")}


def check_host_sections():
    """Every `gh` call is inside an **On GitHub** section and every `glab` call inside an **On
    GitLab** one, so a skill picks its steps by `{{hosting}}` and never runs one host's command on
    the other. A section starts at its marker and ends at the next marker or heading."""
    problems, current = [], {}
    for path, number, line in pipeline_lines():
        state = current.setdefault(path, {"host": None, "fence": False})
        if line.lstrip().startswith("```"):
            state["fence"] = not state["fence"]
        elif not state["fence"] and line.startswith("#"):
            state["host"] = None
        for host in HOSTS:
            if f"**On {host}" in line:
                state["host"] = host
        for host, call in HOSTS.items():
            if call.search(line) and state["host"] != host:
                problems.append(f"{path}:{number}: a {host} command outside an **On {host}** section: {line.strip()}")
    return problems


def check_plugin_manifest():
    """The plugin's manifest and `skills/PIPELINE_VERSION` hold the same version, which the
    artifacts stamp and a project pins; and the marketplace lists the plugin at its folder."""
    problems = []
    manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
    version = (PLUGIN / "skills" / "PIPELINE_VERSION").read_text().strip()
    if manifest.get("version") != version:
        problems.append(f"plugin.json version {manifest.get('version')} is not PIPELINE_VERSION {version}")
    listed = {p["name"]: p.get("source") for p in json.loads(MARKETPLACE.read_text()).get("plugins", [])}
    source = f"./{PLUGIN.relative_to(REPO).as_posix()}"
    if listed.get(manifest.get("name")) != source:
        problems.append(f"{MARKETPLACE.relative_to(REPO)}: {manifest.get('name')} is not listed at {source}")
    return problems


def check_plugin_scripts():
    """Every script in the plugin's `bin/` ships and runs: git does not ignore it (many projects
    ignore `bin/` as build output, and an ignored file reaches no release), and it is executable."""
    problems = []
    kept = git("ls-files", "--cached", "--others", "--exclude-standard", f"{PLUGIN.relative_to(REPO)}/bin").split("\n")
    for script in sorted((PLUGIN / "bin").iterdir()):
        path = script.relative_to(REPO).as_posix()
        if path not in kept:
            problems.append(f"{path}: git ignores it, so it would not ship")
        if not os.access(script, os.X_OK):
            problems.append(f"{path}: is not executable")
    return problems


def check_prices_date():
    """The newest release in the CHANGELOG is dated at most 30 days after the plugin's price list was
    last compared with the official page. It compares two written dates, not today's, so it fails
    in the release that forgot the check and never just because time passed."""
    released = re.search(r"^## \d+\.\d+\.\d+ — (\d{4}-\d\d-\d\d)$", (PLUGIN / "skills" / "CHANGELOG.md").read_text(), re.M)
    checked = json.loads((PLUGIN / "prices.json").read_text())["checked"]
    if released and (datetime.date.fromisoformat(released[1]) - datetime.date.fromisoformat(checked)).days > 30:
        return [f"prices.json was last checked on {checked}, over 30 days before the release of {released[1]}: "
                "run `plugins/ai-pipeline/bin/pipeline-cost --check-prices`, then update its prices and date"]
    return []


# What the plugin's hook lets a pipeline agent run, and what it refuses.
GUARD_ALLOWS = r"""
git status --short
git --no-pager log --oneline master..HEAD | head -20
git -C ../app -c core.quotePath=false diff --stat HEAD 2>&1
cd app && git diff master...HEAD -- src/Foo.kt > /tmp/before.patch
git show HEAD:app/Foo.kt
git branch
git branch 2>/dev/null
git branch -a --contains HEAD
git branch --show-current
git tag -l 'v*'
git stash list
git remote -v
git config --get user.name
git config user.name
git worktree list
git fetch --quiet origin master
if git diff --quiet; then echo clean; fi
echo "never run git reset --hard"
echo 'then: git push --force'
grep -rn "git checkout" docs; ls
./gradlew :app:testDebugUnitTest assembleDebug
./gradlew test --tests "*.CheckoutTest" # git checkout
cat > notes.md <<'END'\nit's undone with\ngit checkout -- a.kt\nEND
printf '%s' "$(git rev-parse HEAD)"
mv app/Old.kt app/New.kt && rm app/Unused.kt
find . -name "*.kt" -newer build.gradle.kts
"""
GUARD_REFUSES = r"""
git checkout -- app/Foo.kt
git checkout HEAD~1 app/Foo.kt
git restore .
git reset --hard
git stash
git stash pop
git clean -fd
git commit -am wip
git commit --amend --no-edit
git add app/Foo.kt
git rebase master
git merge master
git push
git push --force-with-lease origin x
git pull
git switch master
git branch new-one
git branch -D old
git tag v1
git tag -d v1
git config user.name me
git apply -R /tmp/before.patch
git rm app/Foo.kt
git worktree add ../x
git fetch origin master:master
git diff --output=app/Foo.kt
git -C ../app --no-pager checkout .
cd app && git status; git checkout .
./gradlew test || git reset --hard HEAD
ls\ngit stash
GIT_DIR=.git git reset
/usr/bin/git restore a.kt
echo "$(git stash)"
echo `git stash`
bash -c "cd app && git checkout ."
sudo -u me git clean -f
git diff --name-only | xargs git checkout --
if true; then git restore .; fi
(git reset)
git show HEAD:README.md > README.md
"""


def check_agent_guard():
    """The plugin's hook refuses a git command that changes something, inside the pipeline's agents
    only, and lets everything else run. A wrong refusal stops a phase, so both lists matter."""
    script = PLUGIN / "hooks" / "agent-git-guard.py"
    refused = runpy.run_path(str(script))["refused"]
    problems = []
    for commands, expected in ((GUARD_ALLOWS, False), (GUARD_REFUSES, True)):
        for command in commands.strip().splitlines():
            if bool(refused(command.replace("\\n", "\n"), str(REPO))) != expected:
                problems.append(f"{script.relative_to(REPO)}: {'lets through' if expected else 'refuses'}: {command}")
    for agent, code in (("ai-pipeline:phase-implementer", 2), ("Explore", 0), (None, 0)):
        call = {"tool_name": "Bash", "tool_input": {"command": "git reset --hard"}, "cwd": str(REPO), "agent_type": agent}
        run = subprocess.run([sys.executable, str(script)], input=json.dumps(call), capture_output=True, text=True)
        if run.returncode != code:
            problems.append(f"{script.relative_to(REPO)}: exit code {run.returncode} instead of {code} for agent {agent}")
    return problems


def check_private_mode():
    """`pipeline-private` finds the project and hides its files, also when the project is one folder of
    a larger repository, and still notices what it is there to notice."""
    script = PLUGIN / "bin" / "pipeline-private"
    values = {"base": "main", "feature-docs": "docs/features/{feature-name}", "pipeline-files": "private",
              "lessons": "docs/LESSONS.md"}
    files = (".claude/pipeline.md", "docs/features/search/SPEC.md", "docs/LESSONS.md")
    problems = []
    for folder in (".", "mobile/android"):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            project = root / folder
            source = project / "app" / "src"
            source.mkdir(parents=True)
            git("init", "-q", "-b", "main", cwd=root)
            git(*EVAL_GIT, "commit", "-q", "--allow-empty", "-m", "start", cwd=root)
            for file in files:
                (project / file).parent.mkdir(parents=True, exist_ok=True)
                (project / file).write_text("private\n")
            (project / files[0]).write_text("".join(f"| `{{{{{k}}}}}` | `{v}` | no | x |\n" for k, v in values.items()))

            def expect(code, where, *args):
                run = subprocess.run([sys.executable, str(script), *args], cwd=where, capture_output=True, text=True)
                if run.returncode != code:
                    problems.append(f"{script.relative_to(REPO)}: {' '.join(args) or 'status'} in {where.relative_to(root)}, "
                                    f"project in {folder}: exit code {run.returncode} instead of {code}: "
                                    f"{(run.stdout + run.stderr).strip()[:200]}")

            expect(1, project)
            expect(0, project, "hide")
            expect(0, source)
            expect(0, project, "check")
            left = git("status", "--porcelain", "--untracked-files=all", cwd=root)
            if left:
                problems.append(f"{script.relative_to(REPO)}: project in {folder}: git still sees {left}")
            if project != root:
                expect(2, root)
            git("switch", "-q", "-c", "feature/search", cwd=root)
            git(*EVAL_GIT, "commit", "-q", "--allow-empty", "-m", "Build phase 1 of PLAN.md", cwd=root)
            expect(1, project, "check")
    return problems


def check_cost_folders():
    """`pipeline-cost` counts the sessions started anywhere in the repository and none of another one with
    a similar name, and finds the project's own prices when the project is one folder of the repository."""
    script = PLUGIN / "bin" / "pipeline-cost"
    problems = []
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp).resolve()
        root, logs = temp / "app", temp / "config" / "projects"
        project = root / "mobile"
        (project / ".claude").mkdir(parents=True)
        (project / ".claude" / "pipeline-prices.json").write_text('{"name": "own-prices", "multiplier": 0.5}')
        git("init", "-q", "-b", "main", cwd=root)
        for folder, branch in ((root, "feature/at-root"), (project, "feature/below"), (temp / "app-server", "feature/elsewhere")):
            target = logs / re.sub(r"[^A-Za-z0-9]", "-", str(folder))
            target.mkdir(parents=True)
            step = {"type": "assistant", "timestamp": "2026-01-01T10:00:00Z", "gitBranch": branch, "sessionId": branch,
                    "requestId": branch, "message": {"id": branch, "model": DEFAULT_MODEL, "stop_reason": "end_turn",
                                                     "usage": {"input_tokens": 10, "output_tokens": 10}}}
            moved = {**step, "cwd": str(temp)}  # a step after a `cd` out of the start folder
            (target / "session.jsonl").write_text("".join(json.dumps(s) + "\n" for s in (moved, {**step, "cwd": str(folder)})))
        for where, own in ((root, False), (project, True)):
            run = subprocess.run([sys.executable, str(script), "--all"], cwd=where, capture_output=True, text=True,
                                 env={**os.environ, "CLAUDE_CONFIG_DIR": str(temp / "config")})
            shown = run.stdout + run.stderr
            for text, expected in (("feature/at-root", True), ("feature/below", True), ("feature/elsewhere", False),
                                   ("own-prices", own)):
                if (text in shown) != expected:
                    problems.append(f"{script.relative_to(REPO)}: run in {where.relative_to(temp)}: "
                                    f"{'misses' if expected else 'should not show'} {text}")
    return problems


STATIC_CHECKS = (check_project_paths, check_config_names, check_project_config, check_lint_named_once,
                 check_host_sections, check_plugin_manifest, check_plugin_scripts, check_agent_guard,
                 check_private_mode, check_cost_folders, check_prices_date)


def static_problems():
    return [problem for check in STATIC_CHECKS for problem in check()]


# ── commands ──────────────────────────────────────────────────────────────────────────────


def cmd_check(_):
    problems = static_problems()
    for problem in problems:
        print(problem)
    print(f"{len(STATIC_CHECKS)} static checks: " + (f"{len(problems)} problems" if problems else "pass"))
    return 1 if problems else 0


def cmd_list(_):
    for folder in sorted(SCENARIOS.iterdir()):
        if folder.is_dir():
            try:
                config = load(folder.name)
                print(f"{folder.name:28} {config.get('description', '')}")
            except ScenarioError as error:
                print(f"{folder.name:28} (not runnable: {error})")


def cmd_setup(args):
    config = load(args.scenario)
    _, extra = variant_of(config, args.variant)
    workspace = setup(config, Path(args.dir).resolve(), extra)
    for key in ("worktree", "branch", "cwd", "scratch", "plugin", "start"):
        print(f"{key + ':':10}{workspace[key]}")
    print(f"{'prompt:':10}{Path(args.dir).resolve() / 'prompt.md'}")
    print(f"run with: claude --plugin-dir {workspace['plugin']}")
    print(f"remove with: git worktree remove --force {workspace['worktree']}"
          + (f" && git branch -D {workspace['branch']}" if workspace["branch"] else ""))


def cmd_grade(args):
    config = load(args.scenario)
    variant, _ = variant_of(config, args.variant)
    events = []
    if args.transcript:
        events = [json.loads(l) for l in Path(args.transcript).read_text().splitlines() if l.startswith("{")]
    grades = grade_run(config, variant, Path(args.output).read_text(), events, args.judge_model or DEFAULT_MODEL)
    verdict, summary = summarise(config, variant, [{"grades": grades}])
    print(summary)
    return 0 if verdict == "PASS" else 1


def cmd_run(args):
    problems = static_problems()
    if problems:
        print("\n".join(problems))
        sys.exit("error: the static checks fail; fix them first (eval.py check)")
    config = load(args.scenario)
    variant, extra = variant_of(config, args.variant)
    config["run_model"] = args.model or config.get("model") or DEFAULT_MODEL
    judge_model = args.judge_model or DEFAULT_MODEL
    user_model = args.user_model or DEFAULT_USER_MODEL
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = Path(tempfile.gettempdir()) / "ai-pipeline-evals" / config["name"] / f"{stamp}-{variant}"
    runs = []
    for i in range(args.runs or config["runs"]):
        run_dir = out_dir / f"run-{i + 1}"
        print(f"[{config['name']}] run {i + 1}: {run_dir}", flush=True)
        record = {}
        workspace = None
        try:
            workspace = setup(config, run_dir, extra)
            output, events, record["metrics"] = run_dialogue(config, workspace, run_dir, user_model)
            record["grades"] = grade_run(config, variant, output, events, judge_model, workspace)
        except (ScenarioError, subprocess.CalledProcessError) as error:
            record["error"] = str(error)
        finally:
            if workspace and not args.keep:
                remove(workspace)
        (run_dir / "grade.json").write_text(json.dumps(record, indent=2))
        runs.append(record)
        fatal = next((hint for marker, hint in FATAL_ERRORS.items() if marker in record.get("error", "")), None)
        if fatal:
            print(f"Stopping: {fatal}, then run again.", flush=True)
            break
    verdict, summary = summarise(config, variant, runs)
    (out_dir / "summary.md").write_text(summary)
    print(summary)
    print(f"Results: {out_dir}")
    return 0 if verdict == "PASS" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list").set_defaults(func=cmd_list)
    sub.add_parser("check").set_defaults(func=cmd_check)
    p = sub.add_parser("run")
    p.add_argument("scenario")
    p.add_argument("--runs", type=int)
    p.add_argument("--variant")
    p.add_argument("--keep", action="store_true", help="keep the worktrees")
    p.add_argument("--model", help=f"model for the stage under test (default {DEFAULT_MODEL})")
    p.add_argument("--judge-model", help=f"model grading the output (default {DEFAULT_MODEL})")
    p.add_argument("--user-model", help=f"model playing the user in multi-turn scenarios (default {DEFAULT_USER_MODEL})")
    p.set_defaults(func=cmd_run)
    p = sub.add_parser("setup")
    p.add_argument("scenario")
    p.add_argument("dir")
    p.add_argument("--variant")
    p.set_defaults(func=cmd_setup)
    p = sub.add_parser("grade")
    p.add_argument("scenario")
    p.add_argument("output")
    p.add_argument("--variant")
    p.add_argument("--transcript")
    p.add_argument("--judge-model")
    p.set_defaults(func=cmd_grade)
    args = parser.parse_args()
    try:
        sys.exit(args.func(args) or 0)
    except ScenarioError as error:
        sys.exit(f"error: {error}")


if __name__ == "__main__":
    main()
