#!/usr/bin/env python3
"""Hook PreToolUse para impedir commits e pushes diretos na branch main/master.

Lê o payload JSON (camelCase) em stdin e retorna JSON estrito em stdout:
  {"decision": "allow"}
ou
  {"decision": "deny", "reason": "..."}
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Optional

PROTECTED_BRANCHES = {"main", "master"}
SEGMENT_SPLIT_RE = re.compile(r"(?:&&|\|\||;|\||\n)")


def get_current_branch(repo_dir: str) -> Optional[str]:
    try:
        proc = subprocess.run(
            ["git", "-C", repo_dir, "branch", "--show-current"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode != 0:
            return None
        return proc.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def parse_git_invocation(segment: str) -> tuple[Optional[str], list[str], Optional[str]]:
    """Retorna (subcommand, args, git_dir_override) se o segmento invocar git."""
    try:
        tokens = shlex.split(segment.strip())
    except ValueError:
        return None, [], None

    if not tokens:
        return None, [], None

    # Pula atribuições de variáveis de ambiente iniciais (FOO=bar git ...)
    idx = 0
    while idx < len(tokens) and "=" in tokens[idx] and not tokens[idx].startswith("-"):
        key = tokens[idx].split("=", 1)[0]
        if key.isidentifier():
            idx += 1
        else:
            break

    if idx >= len(tokens) or Path(tokens[idx]).name != "git":
        return None, [], None

    idx += 1
    git_dir_override: Optional[str] = None
    while idx < len(tokens) and tokens[idx].startswith("-"):
        tok = tokens[idx]
        if tok == "-C" and idx + 1 < len(tokens):
            git_dir_override = tokens[idx + 1]
            idx += 2
        elif tok in {"-c", "--git-dir", "--work-tree"} and idx + 1 < len(tokens):
            idx += 2
        else:
            idx += 1

    if idx >= len(tokens):
        return None, [], git_dir_override

    return tokens[idx], tokens[idx + 1 :], git_dir_override


def target_ref_is_protected(ref_arg: str, current_branch: Optional[str]) -> bool:
    ref = ref_arg.lstrip("+")
    if ":" in ref:
        dst = ref.split(":", 1)[1]
    elif ref == "HEAD":
        dst = current_branch or ""
    else:
        dst = ref
    if dst.startswith("refs/heads/"):
        dst = dst[len("refs/heads/") :]
    return dst in PROTECTED_BRANCHES


def evaluate_command(command_line: str, cwd: str, branch_lookup=get_current_branch) -> tuple[str, str]:
    effective_branch = branch_lookup(cwd) if cwd else None

    for raw_seg in SEGMENT_SPLIT_RE.split(command_line):
        subcmd, args, dir_override = parse_git_invocation(raw_seg)
        if not subcmd:
            continue

        seg_dir = dir_override or cwd
        if dir_override and not Path(dir_override).is_absolute() and cwd:
            seg_dir = str(Path(cwd) / dir_override)

        # Atualiza branch simulada caso um segmento anterior faça checkout -b/switch
        if subcmd in {"checkout", "switch"}:
            if "-b" in args:
                b_idx = args.index("-b")
                if b_idx + 1 < len(args):
                    effective_branch = args[b_idx + 1]
            elif "-c" in args:
                c_idx = args.index("-c")
                if c_idx + 1 < len(args):
                    effective_branch = args[c_idx + 1]
            else:
                positional = [a for a in args if not a.startswith("-")]
                if positional:
                    effective_branch = positional[0]
            continue

        branch = effective_branch if not dir_override else branch_lookup(seg_dir)

        if subcmd == "commit":
            if any(a in {"--help", "-h", "--dry-run"} for a in args):
                continue
            if branch in PROTECTED_BRANCHES:
                return (
                    "deny",
                    f"Bloqueado pela política do repositório: não faça commit direto em '{branch}'. Use a branch 'staging' para commits e Pull Requests para 'main'.",
                )

        elif subcmd == "push":
            if any(a in {"--help", "-h", "--dry-run", "-n", "--delete", "-d"} for a in args):
                continue
            positional = [a for a in args if not a.startswith("-")]
            if len(positional) >= 2:
                # git push <remote> <refspec...>
                if any(target_ref_is_protected(ref, branch) for ref in positional[1:]):
                    return (
                        "deny",
                        "Bloqueado pela política do repositório: não faça push direto para 'main'/'master'. Envie para 'staging' e abra um Pull Request.",
                    )
            else:
                # git push ou git push <remote>
                if branch in PROTECTED_BRANCHES:
                    return (
                        "deny",
                        f"Bloqueado pela política do repositório: não faça push direto estando em '{branch}'. Use a branch 'staging' para PRs para 'main'.",
                    )

    return "allow", ""


def run_self_test() -> int:
    def on_main(_dir: str) -> str:
        return "main"

    def on_staging(_dir: str) -> str:
        return "staging"

    cases = [
        ("git commit -m 'test'", on_main, "deny"),
        ("git add . && git commit -m 'test'", on_main, "deny"),
        ("git checkout -b staging && git commit -m 'test'", on_main, "allow"),
        ("git commit -m 'test'", on_staging, "allow"),
        ("git push origin main", on_staging, "deny"),
        ("git push origin HEAD:main", on_staging, "deny"),
        ("git push origin refs/heads/main", on_staging, "deny"),
        ("git push origin staging", on_staging, "allow"),
        ("git push origin main --dry-run", on_staging, "allow"),
        ("git push", on_main, "deny"),
        ("git push", on_staging, "allow"),
        ("git commit --help", on_main, "allow"),
        ("gh pr create --base main --head staging", on_staging, "allow"),
        ("git status", on_main, "allow"),
    ]
    for cmd, lookup, expected in cases:
        decision, reason = evaluate_command(cmd, "/tmp", branch_lookup=lookup)
        assert decision == expected, f"Falhou em {cmd!r}: esperado {expected}, obtido {decision} ({reason})"

    print(json.dumps({"self_test": "ok", "cases_passed": len(cases)}, ensure_ascii=False))
    return 0


def main() -> int:
    if "--self-test" in sys.argv[1:]:
        return run_self_test()

    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        print(json.dumps({"decision": "allow"}))
        return 0

    tool_call = payload.get("toolCall") or {}
    if tool_call.get("name") != "run_command":
        print(json.dumps({"decision": "allow"}))
        return 0

    args = tool_call.get("args") or {}
    command_line = str(args.get("CommandLine") or "")
    cwd = str(args.get("Cwd") or payload.get("cwd") or "")

    decision, reason = evaluate_command(command_line, cwd)
    result = {"decision": decision}
    if reason:
        result["reason"] = reason
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
