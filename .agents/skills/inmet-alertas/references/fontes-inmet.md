# Fontes Oficiais e Contratos do INMET

Referência verificada para consulta e consumo de avisos meteorológicos do Instituto Nacional de Meteorologia (INMET).

## Endpoints e Páginas Oficiais

| Recurso | URL | Formato / Padrão | Autenticação | Observações |
| :--- | :--- | :--- | :--- | :--- |
| Portal oficial de avisos | `https://avisos.inmet.gov.br/` | SPA web (Leaflet + OpenStreetMap) | Nenhuma | Atualizado em 09/06/2026: exibe avisos separados por dia em horizonte de **até 5 dias** (`Hoje` + próximos 4 dias). |
| Página individual do aviso | `https://avisos.inmet.gov.br/{id}` | Web | Nenhuma | Exibir como link "Ver aviso oficial" sempre que o ID estiver disponível. |
| Feed de avisos (RSS / CAP 1.2) | `https://apiprevmet3.inmet.gov.br/avisos/rss` | XML (RSS + Common Alerting Protocol 1.2) | Nenhuma | Padrão aberto adotado pela OMM/OASIS; preferível para interoperabilidade e estabilidade de esquema. |
| Avisos ativos (JSON) | `https://apiprevmet3.inmet.gov.br/avisos/ativos` | JSON | Nenhuma | **Não documentada oficialmente**: valide chaves em tempo de execução (`check_inmet.py --source ativos --inspect`) e falhe explicitamente se o contrato mudar. |
| Previsão por município | `https://apiprevmet3.inmet.gov.br/previsao/{codigo_ibge}` | JSON | Nenhuma | Complemento opcional (ex.: `3304557` para Rio de Janeiro). |
| Estações automáticas | `https://apitempo.inmet.gov.br/estacoes/T` | JSON | Token por e-mail (para observações) | Manual oficial: `https://portal.inmet.gov.br/manual/manual-de-uso-da-api-estações`. |

## Fontes Oficiais Complementares (Brasil)

- **Defesa Civil Nacional (IDAP)**: feed Atom com CAP 1.2 em `https://idapfile.mdr.gov.br/idap/api/rss/cap` (atenção: payload grande, retenção curta — colete e armazene no backend).
- **Canais de emergência para exibir no app**:
  - Defesa Civil: telefone **199** (e cadastro por SMS enviando o CEP para **40199**).
  - Corpo de Bombeiros: telefone **193**.

## Escala de Severidade (Alert-AS / INMET)

| Nível Oficial | Cor | Significado | Prioridade sugerida no app |
| :--- | :--- | :--- | :--- |
| `Perigo Potencial` | Amarelo | Situação potencialmente perigosa; atenção e acompanhamento. | Normal / informativa |
| `Perigo` | Laranja | Situação perigosa; maior vigilância e riscos inevitáveis. | Alta |
| `Grande Perigo` | Vermelho | Fenômenos de intensidade excepcional; grande probabilidade de danos e risco à vida. | Crítica / Time-Sensitive |

> Sempre apresente a severidade com **cor + rótulo textual + ícone** (acessibilidade para daltonismo e leitura rápida em wearables). Nunca use apenas a cor.

## Fenômenos Listados em `avisos.inmet.gov.br`

- `Ventos Costeiros`
- `Ressaca`
- `Onda de Frio`
- `Tornados`
- `Tempestade de Raios`
- `Granizo`
- `Chuvas Intensas`
- `Vendaval`
- `Onda de Calor`
- `Friagem`
- `Geada`
- `Estiagem`
- `Seca`
- `Incêndios`
- `Baixa Umidade`
- `Neve`
- `Declínio de Temperatura`
- `Acumulado de Chuva`
- `Tempestade`

## Cuidados Operacionais e Pegadinhas

1. **`User-Agent` obrigatório**: `apiprevmet3.inmet.gov.br` pode encerrar conexões enviadas com o `User-Agent` padrão do `curl` (`curl/...`). Configure sempre um identificador próprio da aplicação (ex.: `inmet-alertas-agent/1.0 (+contato-ou-repo)`).
2. **Sem esquema fixo inventado no JSON**: `/avisos/ativos` não possui especificação OpenAPI pública garantida. Não assuma nomes de chaves sem inspecionar o payload real atual. Faça parsing estrito e alerte sobre campos desconhecidos ou ausentes.
3. **Fuso horário**: dados meteorológicos e APIs do INMET frequentemente trafegam em **UTC**. Converta para o fuso da localidade (padrão `America/Sao_Paulo`, UTC−3; respeite outros fusos brasileiros como `America/Manaus`, `America/Cuiaba`, `America/Rio_Branco` e `America/Noronha` quando mapear por município).
4. **Estações automáticas (caso usadas)**: valores brutos sem consistência prévia; falhas de sensor/ausência aparecem como `9999`, `Null` ou vazio.
5. **Reprodução e licença**: segundo `avisos.inmet.gov.br`, o conteúdo pode ser reproduzido **desde que citada a fonte**, exceto conteúdos de terceiros/especificados em contrário. O INMET não se responsabiliza por danos decorrentes de conteúdo hospedado por terceiros.
6. **Taxa de consulta e cache**: faça polling apenas no backend/BFF (ex.: a cada 5–15 minutos, com backoff exponencial em falha e cache HTTP `ETag`/`Last-Modified` quando disponível). Evite chamadas diretas de milhares de apps clientes à infraestrutura do INMET.
7. **Sem uso de wrappers de terceiros como fonte primária**: APIs de terceiros que republicam dados do INMET podem servir para comparação, mas a ingestão oficial deve apontar para `*.inmet.gov.br` (ou ser explicitamente rotulada como proxy de terceiros).
