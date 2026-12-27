---
name: inmet-alertas
description: >-
  Consulta, valida e consome alertas meteorológicos oficiais do INMET
  (https://avisos.inmet.gov.br/) e orienta o design e a implementação de
  aplicações multidispositivo (iOS, Android, Apple Watch e Web) para exibição e
  notificação desses alertas. Use esta skill quando o usuário pedir para
  integrar, consultar, resumir, parsear ou monitorar avisos do INMET, ou para
  projetar/construir um app de alertas climáticos para iOS, Android, Apple Watch
  ou Web.
---

# INMET Alertas (Consulta e App Multidispositivo)

Skill para consumir os avisos meteorológicos oficiais do Instituto Nacional de Meteorologia (INMET) — fonte oficial: <https://avisos.inmet.gov.br/> — e construir aplicações confiáveis para **iOS, Android, Apple Watch e Web**.

## Regras Inegociáveis

1. **Nunca invente alertas**: áreas afetadas, severidades, horários, riscos ou instruções de segurança devem vir estritamente da resposta oficial do INMET (ou ser explicitamente rotulados como `exemplo`/`mock` em desenvolvimento e testes).
2. **Falha ≠ "Sem alertas"**: erros de rede, HTTP, timeout ou mudança de esquema devem ser propagados como erro ou estado `stale`/`degradado` com a idade real do último snapshot válido — nunca exiba "nenhum alerta ativo" quando a coleta falhar.
3. **Respeite a origem**: envie um `User-Agent` próprio (clientes com padrão `curl/...` podem ter a conexão encerrada por `apiprevmet3.inmet.gov.br`), faça cache centralizado e não consulte o INMET diretamente a partir de cada dispositivo cliente em produção.
4. **Atribuição obrigatória**: exiba crédito à fonte oficial (`INMET — Instituto Nacional de Meteorologia`, `avisos.inmet.gov.br`) e inclua o aviso de que em emergência prevalecem as orientações oficiais do INMET, Defesa Civil (`199` / SMS com CEP para `40199`) e Corpo de Bombeiros (`193`).
5. **Nunca confie apenas em cor**: toda severidade deve combinar cor, rótulo textual e ícone acessível (`Perigo Potencial`, `Perigo`, `Grande Perigo`).

## Fluxo de Trabalho

### 1. Consultar ou Inspecionar Alertas do INMET

Antes de codificar parsers ou assumir campos de resposta, consulte os contratos em [references/fontes-inmet.md](./references/fontes-inmet.md) e inspecione os dados ao vivo com o script auxiliar (stdlib Python, sem dependências externas):

```bash
python3 scripts/check_inmet.py --source rss
python3 scripts/check_inmet.py --source ativos --inspect
```

- Prefira **RSS / CAP 1.2** (`https://apiprevmet3.inmet.gov.br/avisos/rss`) como base estável de interoperabilidade (padrão aberto da OMM/OASIS) e use o endpoint JSON `https://apiprevmet3.inmet.gov.br/avisos/ativos` como complemento/enriquecimento, tratando-o como **API não documentada** (valide o esquema de forma estrita).
- Converta horários UTC para o fuso do usuário (padrão `America/Sao_Paulo`, UTC−3) preservando o timestamp original ISO 8601.
- Para cada aviso, preserve link direto oficial (`https://avisos.inmet.gov.br/{id}` quando houver ID numérico), período de vigência (horizonte de até 5 dias desde junho/2026), severidade, fenômeno, municípios/códigos IBGE/polígonos, riscos potenciais e instruções.

### 2. Projetar ou Construir o App Multidispositivo

Ao desenhar arquitetura, backend, modelo de dados ou clientes, consulte [references/arquitetura-multidevice.md](./references/arquitetura-multidevice.md) e defina:

1. **BFF / Backend coletor e cache**: faz polling com `User-Agent` próprio e intervalo respeitoso, normaliza avisos em um modelo canônico compatível com CAP 1.2, resolve CORS para Web, deduplica e gerencia ciclo de vida (`novo`, `atualizado`, `encerrado`/`cancelado`), mantém metadados `fetched_at`, `stale`, `degradado`, e dispara notificações push (APNs, FCM, Web Push).
2. **Estratégia por plataforma**:
   - **Web**: PWA responsivo, mapa com polígonos (Leaflet ou MapLibre), filtros por UF/município/severidade, Service Worker + Web Push e cache offline explícito.
   - **iOS**: SwiftUI (ou app cross-platform + extensão nativa), APNs (Time-Sensitive para `Grande Perigo` conforme permissão), localização opcional para casar município/polígono, Widgets e cache local com horário da última atualização.
   - **Android**: Kotlin/Jetpack Compose (ou Flutter/KMP), FCM com canais separados por severidade, WorkManager, Glance widgets e cache local com horário da última atualização.
   - **Apple Watch**: target nativo **watchOS (SwiftUI)** (companheiro via WatchConnectivity e/ou leitura direta do BFF), cards ultracurtos, Complications/Smart Stack com status da localidade, hápticos graduados por severidade e atalho visual de emergência (`199` / `193`).

### 3. Validar Antes de Concluir

- **Parser / Coleta**: teste cenários de aviso válido, atualização, cancelamento/expiração, resposta vazia legítima, falha de rede/HTTP 5xx e campo inesperado (sem descarte silencioso).
- **Script auxiliar**: valide sintaxe com `python3 -m py_compile scripts/check_inmet.py` e execute os autotestes embutidos com `python3 scripts/check_inmet.py --self-test`.
- **Apps / UI**: confirme que cada tela mostra fonte (`INMET`), vigência no fuso local, severidade por texto+ícone+cor, instruções oficiais íntegras e aviso claro quando o dado estiver desatualizado ou indisponível.

## Recursos Bundled

- [references/fontes-inmet.md](./references/fontes-inmet.md): endpoints oficiais, severidades, fenômenos, cuidados operacionais, licença e fontes complementares.
- [references/arquitetura-multidevice.md](./references/arquitetura-multidevice.md): modelo canônico de alerta, arquitetura do BFF, push notifications e diretrizes específicas para iOS, Android, Apple Watch e Web.
- [scripts/check_inmet.py](./scripts/check_inmet.py): inspetor CLI em Python stdlib para consultar/validar RSS/CAP ou JSON de avisos do INMET e executar `--self-test` offline.
