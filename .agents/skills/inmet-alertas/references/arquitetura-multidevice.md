# Arquitetura Multidispositivo (iOS, Android, Apple Watch e Web)

Guia de referência para projetar e implementar um aplicativo de alertas meteorológicos do INMET multiplataforma com alta confiabilidade.

## Visão Geral da Arquitetura

Não conecte clientes diretamente ao INMET em produção: isso causa problemas de CORS na Web, sobrecarga nos servidores oficiais, ausência de push em background e quebra simultânea de todos os dispositivos se o JSON mudar.

```text
INMET (avisos/rss CAP 1.2 + avisos/ativos)
                │
                ▼  polling respeitoso + User-Agent próprio + backoff
     ┌──────────────────────┐
     │  Backend / BFF       │
     │  - Normalizador      │
     │  - Cache + Histórico │
     │  - Match IBGE/Geo    │
     │  - Motor de Push     │
     └──────────┬───────────┘
                │  REST JSON estável + CORS (Web) + Push
   ┌────────────┼────────────┬──────────────┐
   ▼            ▼            ▼              ▼
  Web          iOS        Android      Apple Watch
 (PWA)      (SwiftUI /   (Compose /    (watchOS /
            Cross-plat)  Cross-plat)    SwiftUI)
```

## Modelo Canônico de Alerta (alinhado ao CAP 1.2)

Normalize qualquer fonte no BFF para um contrato interno versionado (ex.: `GET /v1/alertas`):

```json
{
  "meta": {
    "source": "inmet",
    "source_url": "https://avisos.inmet.gov.br/",
    "fetched_at": "2026-12-27T21:40:00Z",
    "age_seconds": 42,
    "stale": false,
    "degraded": false,
    "schema_version": 1
  },
  "alerts": [
    {
      "id": "inmet:56881",
      "external_id": "56881",
      "status": "active",
      "message_type": "alert",
      "event": "Baixa Umidade",
      "severity": "perigo_potencial",
      "severity_label": "Perigo Potencial",
      "starts_at": "2026-12-27T12:05:00Z",
      "ends_at": "2026-12-27T22:00:00Z",
      "official_url": "https://avisos.inmet.gov.br/56881",
      "areas": {
        "ufs": ["SP"],
        "ibge_codes": [],
        "geometry": null
      },
      "risks": "Texto literal retornado pela fonte oficial.",
      "instructions": "Texto literal retornado pela fonte oficial.",
      "attribution": "INMET — Instituto Nacional de Meteorologia"
    }
  ]
}
```

### Regras do BFF

- **Estados explícitos**: se a coleta falhar, mantenha o último snapshot válido marcando `stale: true` (e `degraded: true` após o limite de idade) sem renovar `fetched_at`. Se não houver snapshot válido, retorne erro HTTP apropriado (ex.: `503`), nunca `alerts: []`.
- **Ciclo de vida**: trate `Alert`, `Update` e `Cancel` (e expiração por `ends_at`) sem duplicar notificações push — use chave idempotente por `(alert_id, revision/hash)`.
- **Geolocalização e privacidade**: prefira armazenar assinaturas por **UF / código IBGE do município** em vez de coordenadas exatas contínuas do usuário sempre que possível. Quando usar ponto-em-polígono, execute o match com polígonos GeoJSON cacheados.
- **Horizonte de até 5 dias**: permita filtrar por data (`Hoje`, +1, +2, +3, +4 dias), seguindo a organização oficial do `avisos.inmet.gov.br`.
- **Segurança em webhooks/assinaturas (se houver)**: valide destinos contra SSRF (HTTPS público, sem IPs privados/loopback/link-local/metadata), assine payloads com HMAC-SHA256 + timestamp anti-replay e imponha rate limiting.

## Diretrizes por Plataforma

### Web (Desktop e Mobile)
- **Stack sugerida**: PWA (React/Next.js ou Vite/TypeScript ou Leptos/Wasm), CSS responsivo.
- **Recursos essenciais**:
  - Mapa interativo com polígonos/camadas por severidade (Leaflet ou MapLibre GL + tiles abertos).
  - Filtros por dia (horizonte de 5 dias), UF, município e severidade mínima.
  - Service Worker para shell offline + exibição clara da idade do último snapshot (`stale`).
  - Web Push (VAPID) opt-in para localidades favoritas.
  - Atribuição visível ao INMET e números `199` / `193` no detalhe do alerta.

### iOS (iPhone e iPad)
- **Stack sugerida**: SwiftUI nativo (recomendado para melhor integração com Apple Watch/Widgets) ou Flutter/React Native + camada Swift nativa.
- **Recursos essenciais**:
  - Push via **APNs** com níveis de interrupção adequados (`active` para `Perigo Potencial`/`Perigo`; avaliar `timeSensitive` para `Grande Perigo` respeitando permissões do usuário e regras da App Store).
  - Localidades salvas por município (IBGE) + localização atual opcional (`When In Use` primeiro).
  - Widgets na tela inicial/bloqueio (WidgetKit) e eventual Live Activity para `Grande Perigo` em curso.
  - Persistência local do último snapshot válido com indicador de atualização.
  - Suporte a VoiceOver, Dynamic Type e alto contraste.

### Android (Celular e Tablet)
- **Stack sugerida**: Kotlin + Jetpack Compose (ou Flutter/React Native/KMP compartilhando lógica de domínio).
- **Recursos essenciais**:
  - Push via **FCM** com **3 Notification Channels** distintos (`Perigo Potencial`, `Perigo`, `Grande Perigo`) para o usuário configurar som/vibração por gravidade.
  - Background sync leve via WorkManager como fallback, nunca em polling agressivo.
  - Widgets (Jetpack Glance) e app shortcuts para ver rapidamente alertas da cidade principal.
  - Persistência local (Room/DataStore) com timestamp e aviso de `stale`/`degradado`.
  - Suporte a TalkBack, escalonamento de fonte e tema claro/escuro.

### Apple Watch (watchOS)
- **Requisito técnico**: mesmo que iPhone/Android usem Flutter ou React Native, o app de relógio exige um **target nativo watchOS em SwiftUI**.
- **Design e UX de pulso**:
  - Tela inicial com no máximo 1 status consolidado da localidade ativa + lista compacta ordenada por severidade (`Grande Perigo` → `Perigo` → `Perigo Potencial`).
  - Sem mapas pesados na tela principal; priorize ícone, fenômeno, nível, janela horária (`até 22h`) e botão rápido para instruções resumidas e `199` / `193`.
  - **Complications / Smart Stack (WidgetKit)** mostrando contagem e severidade máxima (sempre com ícone/sigla além da cor).
  - Comunicação via `WatchConnectivity` (com fallback direto via HTTPS para o BFF em Apple Watch celular/Wi-Fi).
  - Hápticos diferenciados por severidade (sem disparar alertas repetitivos para o mesmo ID/revisão).

## Opções de Stack Multiplataforma

| Abordagem | Quando escolher | Observação sobre Apple Watch |
| :--- | :--- | :--- |
| **Nativo (SwiftUI + Kotlin/Compose)** | Melhor UX nativa, menor consumo de bateria e máximo suporte a widgets/Live Activities. | Compartilha modelos/contratos via OpenAPI e lógica Swift direta entre iOS e watchOS. |
| **Flutter ou React Native + Companion watchOS** | Equipe menor que quer compartilhar UI entre iOS, Android e (opcionalmente) Web. | Requer target SwiftUI separado no Xcode para o Apple Watch comunicando via `WatchConnectivity`/BFF. |
| **Kotlin Multiplatform (KMP) + UI nativa** | Compartilhar rede, cache, validação de esquema e filtros sem abrir mão de SwiftUI/Compose. | Exporta framework para iOS/watchOS mantendo UI nativa em todas as telas. |

## Checklist de Qualidade e Segurança

- [ ] Nenhum cliente acessa `apiprevmet3.inmet.gov.br` diretamente em produção.
- [ ] Nenhum erro de rede ou parse é renderizado como "Sem alertas".
- [ ] Severidade comunicada por cor + texto + ícone em Web, iOS, Android e Watch.
- [ ] Vigência exibida no fuso local correto com data/hora de início e fim.
- [ ] Idade do dado (`fetched_at`) visível e banner claro quando `stale` ou `degraded`.
- [ ] Crédito ao INMET, link oficial (`avisos.inmet.gov.br`) e telefones `199` / `193` presentes.
- [ ] Testes automatizados cobrem parser RSS/CAP, schema drift do JSON, expiração, `Update`/`Cancel` e deduplicação de push.
