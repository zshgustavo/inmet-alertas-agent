# inmet-alertas-agent

Agente e skill do [Antigravity](.agents/skills/inmet-alertas/SKILL.md) para consultar, validar e consumir avisos meteorológicos oficiais do **Instituto Nacional de Meteorologia (INMET)** — fonte oficial: <https://avisos.inmet.gov.br/> — e orientar o design e a implementação de aplicações multidispositivo (**iOS**, **Android**, **Apple Watch** e **Web**). @inmet 

> **Estado atual:** este repositório contém a skill `inmet-alertas`, suas referências técnicas e um inspetor CLI em Python (stdlib). O backend/BFF e os aplicativos clientes (iOS, Android, Apple Watch e Web) ainda não estão implementados neste repositório.

## Estrutura do repositório

```text
.
├── .agents/
│   └── skills/
│       └── inmet-alertas/
│           ├── SKILL.md                              # Instruções principais e regras da skill
│           ├── references/
│           │   ├── fontes-inmet.md                   # Endpoints, severidades, fenômenos e cuidados
│           │   └── arquitetura-multidevice.md        # Modelo canônico, BFF e diretrizes por plataforma
│           └── scripts/
│               └── check_inmet.py                    # Inspetor CLI em Python (apenas stdlib)
├── LICENSE                                           # Licença MIT
└── README.md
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

Detalhes completos em [`references/fontes-inmet.md`](.agents/skills/inmet-alertas/references/fontes-inmet.md).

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

Os dados meteorológicos pertencem ao **INMET — Instituto Nacional de Meteorologia** (<https://avisos.inmet.gov.br/>), com reprodução sujeita à citação da fonte. Este projeto é independente e não substitui comunicações oficiais.

Em situações de emergência:
- **Defesa Civil:** ligue **199** (para alertas por SMS, envie o CEP para **40199**).
- **Corpo de Bombeiros:** ligue **193**.

## Licença

Distribuído sob a licença **MIT** — Copyright (c) 2026 Gustavo Santos. Veja [LICENSE](LICENSE).