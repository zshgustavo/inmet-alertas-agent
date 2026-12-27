# Referências, Fontes e Links

Este documento reúne as fontes oficiais, APIs, repositórios, issues e referências técnicas consultados na criação da skill [`inmet-alertas`](.agents/skills/inmet-alertas/SKILL.md) e na documentação do repositório [`inmet-alertas-agent`](https://github.com/zshgustavo/inmet-alertas-agent).

> **Data de consolidação:** 27/12/2026.  
> **Nota de transparência:** alguns endpoints do INMET (`apiprevmet3.inmet.gov.br/avisos/*`) foram validados a partir de documentação pública e projetos de referência, não por chamada HTTP direta do ambiente de automação. Endpoints marcados como **não documentados** ou **de terceiros** exigem validação em tempo de execução.

---

## 1. Fontes Oficiais e Órgãos Públicos

| Fonte | URL | Contexto de uso |
| :--- | :--- | :--- |
| **INMET — Portal de Avisos Meteorológicos (Alert-AS)** | <https://avisos.inmet.gov.br/> | Fonte oficial primária de avisos severos (horizonte de até 5 dias, níveis de severidade, fenômenos e termos de reprodução). Páginas individuais seguem o padrão `https://avisos.inmet.gov.br/{id}`. |
| **INMET — Portal Institucional** | <https://portal.inmet.gov.br/> | Portal oficial do Instituto Nacional de Meteorologia (vinculado ao Ministério da Agricultura e Pecuária — MAPA). |
| **INMET — Notícia: aprimoramento da interface de avisos (09/06/2026)** | <https://portal.inmet.gov.br/noticias/inmet-aprimora-interface-de-avisos-meteorol%C3%B3gicos> | Confirma a organização dos avisos por dia em um horizonte de até 5 dias. |
| **INMET — Como acessar dados meteorológicos (26/06/2024)** | <https://portal.inmet.gov.br/noticias/saiba-como-acessar-os-dados-meteorol%C3%B3gicos-dispon%C3%ADveis-no-site-do-inmet> | Orientações sobre fuso UTC, falhas/ausência em estações (`9999`, `Null`, vazio) e natureza bruta das observações automáticas. |
| **INMET — Manuais** | <https://portal.inmet.gov.br/manual> | Índice de manuais oficiais do portal. |
| **INMET — Manual de uso da API de estações** | <https://portal.inmet.gov.br/manual/manual-de-uso-da-api-esta%C3%A7%C3%B5es> | Referenciado na issue #1296 do `WeatherMaster` para acesso às estações. |
| **INMET — BDMEP / Dados Históricos** | <https://bdmep.inmet.gov.br/> e <https://portal.inmet.gov.br/dadoshistoricos> | Séries históricas de estações meteorológicas. |
| **Defesa Civil Nacional — Alertas de Desastres** | <https://www.gov.br/mdr/pt-br/assuntos/protecao-e-defesa-civil/alertas-de-desastres-1> | Referência oficial sobre alertas por SMS (`CEP → 40199`), WhatsApp e Telegram. |
| **Defesa Civil Nacional — Perguntas Frequentes** | <https://www.gov.br/mdr/pt-br/acesso-a-informacao/perguntas-frequentes/perguntas-frequentes-defesa-civil/alertas> | Informações complementares sobre alertas de desastre e emergência (`199`). |
| **MGI (`@gestaogovbr`) no GitHub** | <https://github.com/gestaogovbr> | Organização oficial do Ministério da Gestão e da Inovação em Serviços Públicos do Brasil (verificada via API do GitHub). Não há vínculo oficial entre este repositório e o MGI ou o MAPA/INMET. |

> **Observação sobre perfis no GitHub:** não foram encontradas organizações oficiais verificadas para `@inmet`, `@mapabr` ou `@agriculturagovbr` no GitHub (retornaram HTTP 404 na consulta via API).

---

## 2. APIs e Endpoints

### 2.1. Endpoints do INMET (oficiais)

| Endpoint | Formato | Autenticação | Status / Observações |
| :--- | :--- | :--- | :--- |
| `https://apiprevmet3.inmet.gov.br/avisos/rss` | XML (RSS + CAP 1.2) | Nenhuma | Padrão aberto recomendado (OMM/OASIS) para interoperabilidade e estabilidade de esquema. |
| `https://apiprevmet3.inmet.gov.br/avisos/ativos` | JSON | Nenhuma | **API não documentada oficialmente.** Requer `User-Agent` próprio (evitar `curl/...`) e validação estrita de esquema. |
| `https://apiprevmet3.inmet.gov.br/previsao/{codigo_ibge}` | JSON | Nenhuma | Previsão por município (ex. citado: `https://apiprevmet3.inmet.gov.br/previsao/3304557`). |
| `https://apitempo.inmet.gov.br/estacoes/T` | JSON | Token por e-mail (para observações) | Catálogo/dados de estações automáticas. |

### 2.2. Outras fontes oficiais complementares

| Fonte | URL / Endpoint | Formato | Observações |
| :--- | :--- | :--- | :--- |
| **Defesa Civil Nacional (IDAP)** | `https://idapfile.mdr.gov.br/idap/api/rss/cap` | Atom com CAP 1.2 | Citado em [`piabrota/alerts`](https://github.com/piabrota/alerts/blob/main/README.pt-BR.md). Atenção ao tamanho do payload e retenção curta (~12 h). |

### 2.3. API de terceiros (apenas referência — não é fonte oficial primária)

| Serviço | URL | Observações |
| :--- | :--- | :--- |
| **RadarMeteorológico — API Pública** | <https://radarmeteorologico.com.br/api-publica> | Wrapper JSON público com CORS (`GET /api/v1/alertas`, `/api/v1/temperaturas`, `/api/v1/cidades`) que republica avisos do INMET. Consultada apenas como referência de design de API; a ingestão recomendada na skill aponta diretamente para `*.inmet.gov.br`. |

---

## 3. Repositórios e Issues no GitHub

| Repositório / Referência | URL | Contribuição / Por que foi citado |
| :--- | :--- | :--- |
| **`zshgustavo/inmet-alertas-agent`** | <https://github.com/zshgustavo/inmet-alertas-agent> | Este repositório. Histórico: [PR #1 (MIT License)](https://github.com/zshgustavo/inmet-alertas-agent/pull/1), [PR #2 (skill `inmet-alertas`)](https://github.com/zshgustavo/inmet-alertas-agent/pull/2) e [PR #3 (README)](https://github.com/zshgustavo/inmet-alertas-agent/pull/3). |
| **`piabrota/alerts`** (`README.pt-BR.md`) | <https://github.com/piabrota/alerts/blob/main/README.pt-BR.md> | Mapeamento de fontes brasileiras (INMET RSS/CAP 1.2, IDAP, CEMADEN), aviso sobre bloqueio do `User-Agent` padrão do `curl` em `apiprevmet3.inmet.gov.br` e princípio de nunca inventar alertas ou mascarar falhas. |
| **`ManoelVictorD/chuvas-alerta-api`** (`README.md`) | <https://github.com/ManoelVictorD/chuvas-alerta-api/blob/main/README.md> | Boas práticas de API de alertas: uso de `apiprevmet3.inmet.gov.br/avisos/ativos`, sinalização de `stale`/`degradado` e idade do snapshot, rotulagem explícita de dados de exemplo, proteção anti-SSRF/HMAC para webhooks e contatos de emergência (`199`, `40199`, `193`). |
| **`PranshulGG/WeatherMaster` — Issue #1296** | <https://github.com/PranshulGG/WeatherMaster/issues/1296> | Levantamento de endpoints públicos do INMET (`portal.inmet.gov.br`, `apitempo`, `apiprevmet3/previsao`, `apiprevmet3/avisos/ativos`, `alertas2.inmet.gov.br`). |
| **`ckan/ckan`** (`doc/api/index.rst`, commit `8970ed6`) | <https://github.com/ckan/ckan/blob/8970ed6153f2b1e9be9a16cc55a66815e9a56705/doc/api/index.rst> | Guia da **Action API** (v3, estilo RPC/JSON) do CKAN: consulta e busca de datasets, grupos, tags e recursos (`package_list`, `package_show`, `package_search`, `resource_search`, `group_list`, `tag_list`, `recently_changed_packages_activity_list`), além de referências às APIs de FileStore e DataStore para consumo de portais de dados abertos baseados em CKAN. |

---

## 4. Leituras e Referências Complementares

| Referência | URL | Conteúdo utilizado |
| :--- | :--- | :--- |
| **SonarQube Cloud — Análise com GitHub Actions** | <https://docs.sonarsource.com/sonarqube-cloud/advanced-setup/ci-based-analysis/github-actions/> | Documentação do SonarQube Cloud (serviço de terceiros, anteriormente SonarCloud) para análise de código em workflows do GitHub Actions. |
| **SonarSource — SonarQube Scan Action** | <https://github.com/SonarSource/sonarqube-scan-action> | Action de terceiros mantida pela SonarSource para executar o scanner no GitHub Actions. |
| **GitHub — Sobre rulesets** | <https://docs.github.com/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets> | Documentação oficial sobre rulesets, checks obrigatórios e regras de atualização de branches. |
| **Wikipédia — Instituto Nacional de Meteorologia** | <https://pt.wikipedia.org/wiki/Instituto_Nacional_de_Meteorologia> | Contexto institucional sobre o INMET (vinculação ao MAPA), sistema Alert-AS, uso do formato CAP (OMM) e descrições gerais dos níveis de severidade. |
| **Milton Ribeiro — Dados e código** | <https://miltonribeiro.eng.br/dados-e-codigo/> ([EN](https://miltonribeiro.eng.br/en/data-and-code/)) | Citação pública de `apiprevmet3.inmet.gov.br/avisos/ativos` e `portal.inmet.gov.br/dadoshistoricos`, além da ressalva sobre dados brutos de estações automáticas. |
| **Antigravity — Guia interno de customizações (`agy-customizations`)** | Documentação embutida do Antigravity | Estrutura de diretórios e boas práticas de `SKILL.md` (frontmatter, progressive disclosure, `references/` e `scripts/`) usadas para construir [`.agents/skills/inmet-alertas/`](.agents/skills/inmet-alertas/SKILL.md). |

---

## 5. Termos de Uso e Emergência

- **Reprodução de avisos do INMET:** conforme <https://avisos.inmet.gov.br/>, o conteúdo pode ser reproduzido desde que citada a fonte, excetuando casos especificados em contrário e conteúdos replicados de terceiros. O INMET não se responsabiliza por danos decorrentes de conteúdo hospedado por terceiros.
- **Canais oficiais em emergência:**
  - **Defesa Civil:** `199` (alertas por SMS enviando o CEP para `40199`).
  - **Corpo de Bombeiros:** `193`.
