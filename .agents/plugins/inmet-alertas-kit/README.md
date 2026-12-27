# Plugin `inmet-alertas-kit`

Pacote de plugin nativo do Antigravity para o repositório `inmet-alertas-agent`, concentrando a configuração do servidor MCP local `inmet-alertas` (stdio, apenas Python stdlib).

> **Por que não há cópias de `skills/`, `rules/` ou `hooks.json` aqui?**  
> Neste repositório, `AGENTS.md`, `.agents/skills/` e `.agents/hooks.json` já são carregados diretamente pela descoberta do workspace. Duplicá-los dentro do plugin causaria execução em dobro dos hooks e duplicação das skills. Se você exportar este plugin para outro projeto, copie `AGENTS.md` para `rules/AGENTS.md`, `.agents/hooks.json` (e `hooks/`) para a raiz do plugin e `.agents/skills/*` para `skills/`.

## Como ativar

O manifesto [`plugin.json`](./plugin.json) vem com `"disabled": true` por padrão (opt-in) para não iniciar processos stdio automaticamente sem confirmação.

- **Pela UI do Antigravity:** abra **Plugins** e ative `inmet-alertas-kit`.
- **Pela CLI:** `agy plugin enable inmet-alertas-kit`.

A configuração de ativação fica gravada no `config.json` do usuário (sem modificar o repositório).

## Ferramentas MCP expostas

Configuradas em [`mcp_config.json`](./mcp_config.json) e implementadas em [`mcp/inmet_mcp_server.py`](./mcp/inmet_mcp_server.py):

- `inmet_list_sources`: catálogo estático de endpoints oficiais do INMET, severidades e telefones de emergência (`199`, `40199`, `193`).
- `inmet_check_feed`: consulta/inspeciona `rss` (CAP 1.2) ou `ativos` (JSON) reutilizando `check_inmet.py` com `User-Agent` próprio (falhas retornam erro explícito, nunca "sem alertas").
- `inmet_self_test`: executa o autoteste offline de parsing.

> **Compatibilidade:** o `mcp_config.json` usa `sh` e `python3`. No Windows, ajuste o comando para `python` e um caminho explícito (ou execute via WSL).

## Teste local do servidor MCP

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B .agents/plugins/inmet-alertas-kit/mcp/inmet_mcp_server.py --self-test
```
