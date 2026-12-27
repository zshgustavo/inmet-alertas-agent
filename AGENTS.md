---
summary: Regras permanentes do repositório inmet-alertas-agent (fluxo Git em staging, integridade INMET e validação).
---

# Regras do Projeto — `inmet-alertas-agent`

Estas regras se aplicam a todo o repositório e subdiretórios.

## 1. Fluxo Git e Pull Requests (Obrigatório)

- **Use apenas a branch `staging`** como branch de origem para commits e Pull Requests direcionados a `main`.
- **Nunca faça commit ou push direto em `main`** (nem em `master`) e não crie novas branches paralelas (`feature/*`, `add-*`, etc.) para PRs neste repositório.
- **Escritas no GitHub exigem pedido explícito:** nunca rode `git push`, `gh pr create`, `gh pr merge`, `gh repo edit` ou comandos equivalentes sem solicitação clara do usuário, e informe o que fará antes de executar.
- Após um merge de `staging` → `main` no GitHub, sincronize as branches locais (`main` e `staging`) antes de novas alterações.

## 2. Integridade e Segurança dos Alertas do INMET

- **Fonte oficial primária:** <https://avisos.inmet.gov.br/> (`INMET — Instituto Nacional de Meteorologia`, vinculado ao Ministério da Agricultura e Pecuária — MAPA).
- **Nunca invente alertas:** áreas, severidades, horários, riscos e instruções devem vir estritamente da fonte oficial (ou estar explicitamente rotulados como `exemplo`/`mock` em desenvolvimento e testes).
- **Falha ≠ "Sem alertas":** erros de rede, HTTP, timeout ou mudança de esquema devem ser reportados como erro ou estado `stale`/`degradado` sem renovar o timestamp do último snapshot válido.
- **Respeite a origem:** envie um `User-Agent` próprio (evite `curl/...` em `apiprevmet3.inmet.gov.br`) e centralize polling/cache no backend/BFF em produção.
- **Acessibilidade além da cor:** toda severidade (`Perigo Potencial`, `Perigo`, `Grande Perigo`) deve combinar cor, rótulo textual e ícone.
- **Atribuição e emergência:** mantenha crédito ao INMET e exiba os canais oficiais em situações de emergência — Defesa Civil (**199** / SMS com CEP para **40199**) e Corpo de Bombeiros (**193**).

## 3. Transparência de Referências e Idioma

- Escreva documentação, mensagens de aviso e respostas ao usuário em **português brasileiro (pt-BR)**, preservando identificadores técnicos em inglês quando convencional.
- Registre novas fontes, APIs e repositórios de referência em [REFERENCES.md](REFERENCES.md), deixando claro quando um endpoint não é documentado ou pertence a terceiros.
- Não atribua vínculo oficial inexistente com órgãos públicos (ex.: MAPA/INMET ou [`@gestaogovbr`](https://github.com/gestaogovbr)/MGI).

## 4. Validação Mínima Antes de PR

Antes de propor commit/PR em `staging`, execute:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 .agents/skills/inmet-validacao-pr/scripts/validate_repo.py
```

Não versione diretórios `__pycache__/` nem arquivos `.pyc`.
