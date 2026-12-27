# inmet-alertas-agent

Agente e skills do [Antigravity](.agents/skills/inmet-alertas/SKILL.md) para consultar, validar e consumir avisos meteorológicos oficiais do **Instituto Nacional de Meteorologia (INMET)**, vinculado ao **Ministério da Agricultura e Pecuária (MAPA)** — fonte oficial: <https://avisos.inmet.gov.br/> — e orientar o design e a implementação de aplicações multidispositivo (**iOS**, **Android**, **Apple Watch** e **Web**).

> **Estado atual:** este repositório reúne as regras do projeto ([`AGENTS.md`](AGENTS.md)), as skills `inmet-alertas` e `inmet-validacao-pr`, hooks de ciclo de vida, o plugin MCP `inmet-alertas-kit` (opt-in), scripts CLI em Python (stdlib) e a documentação de referências ([`REFERENCES.md`](REFERENCES.md)). O backend/BFF e os aplicativos clientes (iOS, Android, Apple Watch e Web) ainda não estão implementados neste repositório.

## Estrutura do repositório

```text
.
├── .agents/
│   ├── hooks.json                                    # Registro dos hooks do workspace
│   ├── hooks/
│   │   ├── guard_main_branch.py                      # Bloqueia commits/pushes diretos em main/master
│   │   └── session_context.py                        # Lembrete da branch e validação no início da sessão
│   ├── plugins/
│   │   └── inmet-alertas-kit/
│   │       ├── plugin.json                           # Manifesto nativo (opt-in: disabled: true)
│   │       ├── mcp_config.json                       # Configuração do servidor MCP stdio
│   │       ├── mcp/
│   │       │   └── inmet_mcp_server.py               # Servidor MCP mínimo em Python (stdlib)
│   │       └── README.md                             # Como ativar e exportar o plugin
│   └── skills/
│       ├── inmet-alertas/
│       │   ├── SKILL.md                              # Instruções principais e regras da skill
│       │   ├── references/
│       │   │   ├── fontes-inmet.md                   # Endpoints, severidades, fenômenos e cuidados
│       │   │   └── arquitetura-multidevice.md        # Modelo canônico, BFF e diretrizes por plataforma
│       │   └── scripts/
│       │       └── check_inmet.py                    # Inspetor CLI em Python (apenas stdlib)
│       └── inmet-validacao-pr/
│           ├── SKILL.md                              # Fluxo de validação e PR (staging → main)
│           └── scripts/
│               └── validate_repo.py                  # Validador de JSONs, Python, links e self-tests
├── AGENTS.md                                         # Regras permanentes do repositório
├── LICENSE                                           # Licença MIT
├── README.md
└── REFERENCES.md                                     # Fontes oficiais, APIs e repositórios de referência
```

## Customizações do Antigravity e fluxo Git

- **Regras ([`AGENTS.md`](AGENTS.md)):** define o uso obrigatório apenas da branch **`staging`** para commits e Pull Requests direcionados a `main`, integridade dos alertas, idioma pt-BR e validação mínima antes de PR.
- **Skills:**
  - [`inmet-alertas`](.agents/skills/inmet-alertas/SKILL.md): consulta, validação e consumo de avisos do INMET e design de apps multidispositivo (Web, iOS, Android e Apple Watch).
  - [`inmet-validacao-pr`](.agents/skills/inmet-validacao-pr/SKILL.md): checklist de revisão e execução do validador automático ([`validate_repo.py`](.agents/skills/inmet-validacao-pr/scripts/validate_repo.py)) antes de enviar PR de `staging` → `main`.
- **Hooks ([`.agents/hooks.json`](.agents/hooks.json)):**
  - `protect-main-branch` ([`guard_main_branch.py`](.agents/hooks/guard_main_branch.py)): bloqueia commits e pushes diretos em `main`/`master`.
  - `session-context` ([`session_context.py`](.agents/hooks/session_context.py)): informa a branch atual e lembra a política do repositório ao iniciar a sessão.
- **Plugin MCP ([`inmet-alertas-kit`](.agents/plugins/inmet-alertas-kit/README.md)):** empacota o servidor MCP stdio [`inmet_mcp_server.py`](.agents/plugins/inmet-alertas-kit/mcp/inmet_mcp_server.py) (`inmet_list_sources`, `inmet_check_feed` e `inmet_self_test`). Vem desativado por padrão (`"disabled": true` em [`plugin.json`](.agents/plugins/inmet-alertas-kit/plugin.json)) e pode ser ativado pela UI de **Plugins** ou com `agy plugin enable inmet-alertas-kit`.

### CI/CD: validação, SonarCloud e proteção de `main`

O workflow [`.github/workflows/ci-review.yml`](.github/workflows/ci-review.yml) valida cada push em `staging` e cada Pull Request destinado a `main`. Ele executa o validador existente do repositório — sintaxe Python/JSON, links Markdown, autotestes offline e ausência de `__pycache__` — e analisa os arquivos em `.agents` no SonarCloud. O Quality Gate precisa passar antes do merge. Não há aprovação humana obrigatória; o SonarCloud verifica defeitos, vulnerabilidades e manutenibilidade, não substituindo uma revisão semântica humana.

Para ativar a análise:

1. Vincule este repositório a um projeto no SonarCloud.
2. Em **Settings → Secrets and variables → Actions**, crie o secret `SONAR_TOKEN` e as variáveis `SONAR_ORGANIZATION` e `SONAR_PROJECT_KEY` com os valores do projeto.
3. Em **Settings → Rules → Rulesets**, crie um ruleset ativo para a branch `main`, exija Pull Requests e os checks `Branch policy`, `Repository validation` e `SonarCloud Quality Gate`. Não exija aprovações humanas, não adicione exceções de bypass e aplique também a administradores.

O job `Branch policy` falha se um PR para `main` não vier da branch `staging` deste repositório. O workflow, sozinho, não impede push direto: o ruleset é necessário para tornar obrigatório o fluxo por Pull Request e bloquear atualizações diretas em `main`. A configuração do ruleset requer permissão administrativa no GitHub.

### Validação rápida

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B .agents/skills/inmet-validacao-pr/scripts/validate_repo.py
```

## Usando a skill `inmet-alertas`

A skill está registrada em [`.agents/skills/inmet-alertas/`](.agents/skills/inmet-alertas/SKILL.md), então o Antigravity a descobre automaticamente ao trabalhar neste repositório. Ela é ativada para tarefas como:

- Consultar, resumir, parsear ou monitorar avisos meteorológicos do INMET.
- Validar esquemas de resposta (RSS/CAP 1.2 e JSON não documentado).
- Projetar ou implementar serviços de coleta, cache, notificações push e interfaces para Web, iOS, Android e Apple Watch.

## Inspetor CLI (`check_inmet.py`)

O script [`.agents/skills/inmet-alertas/scripts/check_inmet.py`](.agents/skills/inmet-alertas/scripts/check_inmet.py) usa apenas a biblioteca padrão do Python 3 (sem dependências externas) e envia um `User-Agent` próprio ao consultar os endpoints do INMET:

```bash
# Inspecionar o feed RSS / CAP 1.2
python3 .agents/skills/inmet-alertas/scripts/check_inmet.py --source rss

# Inspecionar chaves e amostras do JSON de avisos ativos
python3 .agents/skills/inmet-alertas/scripts/check_inmet.py --source ativos --inspect

# Executar os autotestes offline de parsing
python3 .agents/skills/inmet-alertas/scripts/check_inmet.py --self-test
```

Em caso de erro HTTP, falha de rede ou mudança inesperada no formato da resposta, o script retorna código de saída diferente de zero e imprime o erro em JSON — nunca reporta "nenhum alerta" silenciosamente.

## Fontes oficiais e severidade

Detalhes completos em [`references/fontes-inmet.md`](.agents/skills/inmet-alertas/references/fontes-inmet.md) e no catálogo geral de fontes, APIs e repositórios em [`REFERENCES.md`](REFERENCES.md).

| Recurso | Endpoint | Formato | Observação |
| :--- | :--- | :--- | :--- |
| Portal oficial | `https://avisos.inmet.gov.br/` | Web | Horizonte de até 5 dias (`Hoje` + 4 dias) |
| Feed de avisos | `https://apiprevmet3.inmet.gov.br/avisos/rss` | RSS / CAP 1.2 | Preferido para estabilidade e interoperabilidade |
| Avisos ativos | `https://apiprevmet3.inmet.gov.br/avisos/ativos` | JSON | API não documentada; valide o esquema em execução |

| Severidade | Cor | Significado |
| :--- | :--- | :--- |
| `Perigo Potencial` | Amarelo | Situação potencialmente perigosa; atenção e acompanhamento |
| `Perigo` | Laranja | Situação perigosa; vigilância redobrada |
| `Grande Perigo` | Vermelho | Intensidade excepcional; alto risco de danos e à vida |

## Arquitetura multidispositivo

O guia completo está em [`references/arquitetura-multidevice.md`](.agents/skills/inmet-alertas/references/arquitetura-multidevice.md). A arquitetura recomendada evita acesso direto dos clientes aos servidores do INMET:

- **Backend / BFF:** polling centralizado com `User-Agent` próprio, normalização para um modelo canônico alinhado ao **CAP 1.2**, cache com sinalização explícita de `stale`/`degradado`, deduplicação de atualizações/cancelamentos e envio de notificações push.
- **Web (PWA):** mapa interativo (Leaflet ou MapLibre), filtros por dia/UF/município/severidade, Web Push e suporte offline com idade do snapshot.
- **iOS:** SwiftUI (ou cross-platform com extensão nativa), APNs, widgets (WidgetKit) e suporte a VoiceOver/Dynamic Type.
- **Android:** Kotlin/Jetpack Compose (ou Flutter/React Native/KMP), FCM com 3 canais de notificação (um por severidade) e widgets (Glance).
- **Apple Watch:** target nativo **watchOS (SwiftUI)** com cards compactos, Complications/Smart Stack, hápticos graduados e atalho para telefones de emergência.

## Princípios de integridade e segurança

- **Nunca invente alertas:** áreas, severidades, horários, riscos e instruções devem vir exclusivamente da fonte oficial (ou estar rotulados como `exemplo`/`mock` em desenvolvimento).
- **Falha ≠ "Sem alertas":** erros de coleta ou parse devem aparecer como erro ou estado desatualizado (`stale`/`degradado`), sem renovar o timestamp do último snapshot válido.
- **Acessibilidade além da cor:** toda severidade combina cor, rótulo textual e ícone.
- **Respeito à origem:** use `User-Agent` próprio e cache centralizado no BFF.

## Atribuição e emergência

Os dados meteorológicos pertencem ao **INMET — Instituto Nacional de Meteorologia**, vinculado ao **Ministério da Agricultura e Pecuária (MAPA)** (<https://avisos.inmet.gov.br/>), com reprodução sujeita à citação da fonte. Este projeto é independente e **não possui vínculo oficial** com o INMET/MAPA nem com o Ministério da Gestão e da Inovação em Serviços Públicos (MGI — [`@gestaogovbr`](https://github.com/gestaogovbr)), e não substitui comunicações oficiais.

Para todas as fontes, APIs e repositórios consultados, veja [`REFERENCES.md`](REFERENCES.md).

Em situações de emergência:
- **Defesa Civil:** ligue **199** (para alertas por SMS, envie o CEP para **40199**).
- **Corpo de Bombeiros:** ligue **193**.

## Licença

Distribuído sob a licença **MIT** — Copyright (c) 2026 Gustavo Santos. Veja [LICENSE](LICENSE).