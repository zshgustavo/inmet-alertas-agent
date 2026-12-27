#!/usr/bin/env python3
"""Hook SessionStart para lembrar o fluxo do repositório inmet-alertas-agent."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    branch = "desconhecida"
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "branch", "--show-current"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            branch = proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass

    msg = (
        f"[inmet-alertas-agent] Branch atual: '{branch}'. "
        "Política ativa: use apenas a branch 'staging' para commits e Pull Requests para 'main'. "
        "Antes de abrir PR, valide com: PYTHONDONTWRITEBYTECODE=1 python3 "
        ".agents/skills/inmet-validacao-pr/scripts/validate_repo.py."
    )
    print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
