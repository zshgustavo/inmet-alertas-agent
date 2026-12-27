---
name: inmet-validacao-pr
description: >-
  Valida alterações no repositório inmet-alertas-agent (JSONs de customização,
  sintaxe e autotestes dos scripts Python, links Markdown relativos e presença
  de __pycache__) e conduz o fluxo padronizado de commit/push na branch staging
  e abertura de Pull Request para main. Use esta skill antes de commitar, abrir
  PR, revisar customizações ou preparar releases deste repositório.
---

# Validação e PR (`staging` → `main`)

Skill para garantir consistência técnica e cumprimento da política de branches de `inmet-alertas-agent` antes de enviar alterações ao GitHub.

## Passos

### 1. Conferir a branch ativa

```bash
git status -s && git branch --show-current
```

- A branch ativa **deve ser `staging`**.
- Se estiver em `main`, mude para `staging` antes de commitar (sem fazer commit em `main`).

### 2. Executar o validador do repositório

```bash
PYTHONDONTWRITEBYTECODE=1 python3 .agents/skills/inmet-validacao-pr/scripts/validate_repo.py
```

O script verifica:
1. Sintaxe de todos os arquivos JSON em `.agents/` (`hooks.json`, `plugin.json`, `mcp_config.json`, etc.).
2. Sintaxe Python via `ast.parse` (sem gerar `.pyc`).
3. Links relativos em arquivos Markdown (raiz e `.agents/`), ignorando blocos de código e URLs externas.
4. Autotestes offline (`--self-test`) de `check_inmet.py`, `guard_main_branch.py` e `inmet_mcp_server.py`.
5. Ausência de diretórios `__pycache__/` ou arquivos `.pyc`.
6. Branch Git atual (`warning` caso não esteja em `staging`).

Se qualquer verificação falhar (código de saída ≠ `0`), corrija o problema antes de prosseguir.

### 3. Checklist editorial e de segurança

- [ ] Nenhum dado fictício está apresentado como alerta real do INMET.
- [ ] Erros de coleta/parse continuam distintos de "sem alertas".
- [ ] Novas fontes, APIs ou repositórios foram registrados em `REFERENCES.md`.
- [ ] Nenhum token, chave ou arquivo `.pyc`/`__pycache__` será versionado.

### 4. Commit, push e Pull Request (somente quando o usuário pedir)

1. Confirme `git diff` e `git status`.
2. Faça stage seletivo dos arquivos modificados e commit descritivo em `staging`.
3. Envie com `git push origin staging`.
4. Abra o PR de `staging` para `main`:

```bash
gh pr create -R zshgustavo/inmet-alertas-agent --base main --head staging --title "..." --body "..."
```

5. Informe o link do PR criado ao usuário.

## Recursos

- [scripts/validate_repo.py](./scripts/validate_repo.py): validador automático em Python stdlib.
