#!/usr/bin/env python3
"""Validador leve (apenas stdlib) do repositório inmet-alertas-agent.

Verifica JSONs de customização, sintaxe Python (sem gerar .pyc), links Markdown
relativos, ausência de __pycache__, autotestes offline dos scripts e branch Git.
"""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "file://", "#")

SELF_TEST_SCRIPTS = [
    ".agents/skills/inmet-alertas/scripts/check_inmet.py",
    ".agents/hooks/guard_main_branch.py",
    ".agents/plugins/inmet-alertas-kit/mcp/inmet_mcp_server.py",
    "apps/coletor-calor/coletor_calor.py",
]


def check_json_files(root: Path, errors: list[str]) -> int:
    agents_dir = root / ".agents"
    count = 0
    if not agents_dir.exists():
        return 0
    for path in sorted(agents_dir.rglob("*.json")):
        count += 1
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"JSON inválido em {path.relative_to(root)}: {exc}")
    return count


def check_python_files(root: Path, errors: list[str]) -> int:
    agents_dir = root / ".agents"
    count = 0
    if not agents_dir.exists():
        return 0
    for path in sorted(agents_dir.rglob("*.py")):
        count += 1
        try:
            source = path.read_text(encoding="utf-8")
            ast.parse(source, filename=str(path))
        except (OSError, SyntaxError) as exc:
            errors.append(f"Erro de sintaxe Python em {path.relative_to(root)}: {exc}")
    return count


def check_pycache(root: Path, errors: list[str]) -> None:
    for path in sorted(root.rglob("*")):
        if ".git" in path.parts:
            continue
        if path.name == "__pycache__" or path.suffix == ".pyc":
            errors.append(f"Artefato Python não desejado encontrado: {path.relative_to(root)}")


def strip_fenced_code_blocks(text: str) -> str:
    lines: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            lines.append(line)
    return "\n".join(lines)


def check_markdown_links(root: Path, errors: list[str]) -> int:
    md_files = list(sorted(root.glob("*.md")))
    agents_dir = root / ".agents"
    if agents_dir.exists():
        md_files.extend(sorted(agents_dir.rglob("*.md")))

    checked = 0
    for md_path in md_files:
        try:
            content = strip_fenced_code_blocks(md_path.read_text(encoding="utf-8"))
        except OSError as exc:
            errors.append(f"Falha ao ler {md_path.relative_to(root)}: {exc}")
            continue

        for match in LINK_RE.finditer(content):
            raw_target = match.group(1).strip("<>")
            if not raw_target or raw_target.startswith(EXTERNAL_PREFIXES):
                continue
            target_path = raw_target.split("#", 1)[0]
            if not target_path:
                continue
            checked += 1
            resolved = (md_path.parent / target_path).resolve()
            if not resolved.exists():
                errors.append(
                    f"Link quebrado em {md_path.relative_to(root)}: '{raw_target}'"
                )
    return checked


def run_self_tests(root: Path, errors: list[str]) -> list[str]:
    passed: list[str] = []
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for rel in SELF_TEST_SCRIPTS:
        script = root / rel
        if not script.exists():
            continue
        proc = subprocess.run(
            [sys.executable, str(script), "--self-test"],
            cwd=str(root),
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip()[:300]
            errors.append(f"Self-test falhou em {rel} (exit {proc.returncode}): {detail}")
        else:
            passed.append(rel)
    return passed


def check_git_branch(root: Path, warnings: list[str]) -> str:
    proc = subprocess.run(
        ["git", "-C", str(root), "branch", "--show-current"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    if proc.returncode != 0:
        warnings.append("Não foi possível verificar a branch Git atual.")
        return "unknown"
    branch = proc.stdout.strip()
    if branch != "staging":
        warnings.append(
            f"Branch atual é '{branch}'. Lembrete: use apenas 'staging' para commits e PRs para 'main'."
        )
    return branch


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    json_count = check_json_files(REPO_ROOT, errors)
    py_count = check_python_files(REPO_ROOT, errors)
    check_pycache(REPO_ROOT, errors)
    link_count = check_markdown_links(REPO_ROOT, errors)
    self_tests_ok = run_self_tests(REPO_ROOT, errors)
    branch = check_git_branch(REPO_ROOT, warnings)

    report = {
        "ok": len(errors) == 0,
        "branch": branch,
        "checked": {
            "json_files": json_count,
            "python_files": py_count,
            "markdown_relative_links": link_count,
            "self_tests_passed": self_tests_ok,
        },
        "warnings": warnings,
        "errors": errors,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
