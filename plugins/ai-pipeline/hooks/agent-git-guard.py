#!/usr/bin/env python3
"""Inside the pipeline's own agents, git may read but not change anything.

Claude Code runs this before every shell command (see hooks.json) and passes the call as JSON. Exit
code 2 refuses the command and shows the agent the message; anything else lets it run. Commands of
the main conversation, and of other agents, pass untouched.

Why: an agent once undid its own edit with `git checkout -- <file>`, which also discards uncommitted
work that is not the agent's, for good. This stops mistakes, not a determined agent: a git command
inside a script file is not seen.
"""
import json
import os
import re
import shlex
import sys

AGENTS = "ai-pipeline:"
READS = set("""annotate blame cat-file check-attr check-ignore cherry count-objects describe diff diff-files
    diff-index diff-tree for-each-ref grep help log ls-files ls-remote ls-tree merge-base merge-tree name-rev
    range-diff rev-list rev-parse shortlog show show-ref status var version whatchanged""".split())
# Commands that read or change depending on the first word after them; None is the command alone.
READS_WITH = {"config": {"get", "list"}, "notes": {None, "list", "show"}, "reflog": {None, "show"},
              "remote": {None, "show", "get-url"}, "stash": {"list", "show"}, "submodule": {None, "status"},
              "worktree": {"list"}}
CONFIG_READS = ("--get", "--list", "-l")
# `git branch` and `git tag` only list when nothing is named, or when one of these is given.
LISTS = ("-l", "--list", "--contains", "--no-contains", "--merged", "--no-merged", "--points-at")
CHANGES = re.compile(r"-[a-zA-Z]{0,2}[dDmMcCfu][a-zA-Z]{0,2}$|--(delete|move|copy|force|edit-description|set-upstream|unset-upstream)")
GLOBAL_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
# Words that run the command after them.
RUNNERS = {"!", "{", "builtin", "command", "do", "elif", "else", "env", "exec", "find", "if", "nice", "nohup", "sudo",
           "then", "time", "timeout", "until", "while", "xargs"}
SHELLS = {"bash", "dash", "sh", "zsh"}
TEMPORARY = ("/tmp/", "/private/", "/var/folders/", "/dev/")

MESSAGE = """Blocked by the ai-pipeline plugin: `{0}`. Inside a pipeline agent, git may only read, because \
other git commands can discard uncommitted work that is not yours. To undo your own edit, edit the file back. \
To move or delete a file the plan names, use `mv` or `rm`. Do not look for another way to run this: if the \
work cannot go on without it, say so in your report."""


def commands(text):
    """The simple commands in a shell line, each as a list of words."""
    # The body of a here-document is text, not commands.
    text = re.sub(r"(<<-?\s*(['\"]?)(\w+)\2[^\n]*\n).*?^\s*\3\s*$", r"\1", text, flags=re.S | re.M)
    text = text.replace("\\\n", " ")
    lexer = shlex.shlex(text, posix=True, punctuation_chars=";&|()<>`\n")
    lexer.whitespace, lexer.commenters, lexer.whitespace_split = " \t\r", "", True
    try:
        words = list(lexer)
    except ValueError:  # an unclosed quote: split it roughly rather than not at all
        words = re.findall(r"[;&|()`\n]+|[^\s;&|()`]+", text)
    current = []
    for word in words:
        if re.fullmatch(r"[;&|()<>`\n]+", word) and (re.search(r"[;|()`\n]", word) or word in ("&", "&&")):
            yield current
            current = []
        else:
            current.append(word)
    yield current


def changes(args):
    """Whether `git <args>` could change files, history, branches or settings."""
    while args and args[0].startswith("-"):
        if args[0] in ("--version", "--help"):
            return False
        args = args[2:] if args[0] in GLOBAL_WITH_VALUE else args[1:]
    if not args:
        return False
    name, rest = args[0], args[1:]
    named = [a for a in rest if not a.startswith("-")]
    if any(a == "--output" or a.startswith("--output=") for a in rest):
        return True
    if name in READS:
        return False
    if name == "fetch":  # moves only origin's branches, unless told to write a local one or to force it
        return any(":" in a or a.startswith("+") or a in ("-f", "--force", "-u", "--update-head-ok") for a in rest)
    if name in ("branch", "tag"):
        if any(CHANGES.match(a) for a in rest):
            return True
        return bool(named) and not any(a.split("=")[0] in LISTS for a in rest)
    if name == "config" and (any(a.startswith(CONFIG_READS) for a in rest) or len(rest) == len(named) == 1):
        return False
    return (named[0] if named else None) not in READS_WITH.get(name, ())


def overwrites(words, cwd):
    """Whether git's output is written over an existing file: `git show HEAD:a.kt > a.kt` is a
    `git checkout -- a.kt` by another name."""
    for sign, target in zip(words, words[1:]):
        path = os.path.join(cwd, os.path.expanduser(target))
        if sign in (">", "&>") and os.path.isfile(path) and not path.startswith(TEMPORARY):
            return True
    return False


def refused(text, cwd="."):
    """The first git command in a shell line that is not a plain read, or None."""
    for words in commands(text):
        for word in words:  # a command inside double quotes still runs
            for inner in re.findall(r"\$\((.*?)\)|`(.*?)`", word, re.S):
                found = refused("".join(inner), cwd)
                if found:
                    return found
        while words and re.match(r"\w+=", words[0]):
            words = words[1:]
        if words and words[0] in RUNNERS:
            start = next((n for n, w in enumerate(words) if os.path.basename(w) in SHELLS | {"git", "eval"}), len(words))
            words = words[start:]
        if not words:
            continue
        program = os.path.basename(words[0])
        if program == "eval" or program in SHELLS and any(re.match(r"-\w*c\w*$", w) for w in words[1:]):
            found = refused(" ".join(words[1:]) if program == "eval" else
                            next((w for w in words[1:] if not w.startswith("-")), ""), cwd)
            if found:
                return found
        elif program == "git":
            cut = next((n for n, w in enumerate(words) if re.fullmatch(r"[<>&]+", w)), len(words))
            if cut < len(words) and words[cut - 1].isdigit():  # the 2 of `2>/dev/null`
                cut -= 1
            if changes(words[1:cut]) or overwrites(words, cwd):
                return " ".join(words)[:120]
    return None


def main():
    call = json.load(sys.stdin)
    if not (call.get("agent_type") or "").startswith(AGENTS):
        return 0
    found = refused(call.get("tool_input", {}).get("command", ""), call.get("cwd") or ".")
    if not found:
        return 0
    print(MESSAGE.format(found), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
