# Coletor de Alertas de Calor — INMET

Aplicativo em Python (apenas biblioteca padrão, sem dependências externas) para registrar periodicamente os alertas meteorológicos de calor do **INMET** (`Onda de Calor` e `Baixa Umidade` por padrão, em todas as severidades: `Perigo Potencial`, `Perigo` e `Grande Perigo`) em todos os estados brasileiros (27 UFs).

## Integridade e transparência

- **Fonte oficial:** [avisos.inmet.gov.br](https://avisos.inmet.gov.br/), via endpoint JSON `https://apiprevmet3.inmet.gov.br/avisos/ativos` (não documentado — validação estrita de esquema).
- **Falha ≠ "Sem alertas":** erros de rede, HTTP, timeout ou mudança de esquema são registrados em `execucoes/AAAA-MM.jsonl`, marcam `estado.json` como `stale` (`dados_desatualizados: true`) e **não** sobrescrevem nem renovam o timestamp de `ultimo_snapshot.json`.
- **Acessibilidade além da cor:** toda severidade combina cor (`amarelo`, `laranja`, `vermelho`), rótulo textual e ícone (`🟡⚠`, `🟠⚠`, `🔴⛔`).
- **Projeto independente:** sem vínculo oficial com INMET ou MAPA.
- **Emergência:** Defesa Civil **199** (ou SMS com o CEP para **40199**) · Corpo de Bombeiros **193**.

## Arquivos gerados em `--data-dir`

| Arquivo | Descrição |
| --- | --- |
| `alertas_calor.jsonl` | Histórico append-only de cada revisão de aviso. |
| `indice.json` | Primeiro/último avistamento, hash e número de revisões por aviso. |
| `alertas_calor_por_uf.csv` | Uma linha por `aviso × UF` (última revisão). |
| `ultimo_snapshot.json` | Último snapshot **válido** (não renovado em falhas). |
| `estado.json` | Status da última tentativa (`ok` ou `erro`/`stale`). |
| `execucoes/AAAA-MM.jsonl` | Log de todas as execuções, inclusive falhas. |

## Uso local

```bash
# Uma coleta
PYTHONDONTWRITEBYTECODE=1 python3 -B apps/coletor-calor/coletor_calor.py --once --data-dir dados-alertas-calor

# Execução contínua a cada 30 minutos
PYTHONDONTWRITEBYTECODE=1 python3 -B apps/coletor-calor/coletor_calor.py --loop --intervalo-min 30 --data-dir dados-alertas-calor

# Exibir resumo do último snapshot registrado
PYTHONDONTWRITEBYTECODE=1 python3 -B apps/coletor-calor/coletor_calor.py --resumo --data-dir dados-alertas-calor

# Autoteste offline (usa apenas dados fictícios rotulados como "exemplo")
PYTHONDONTWRITEBYTECODE=1 python3 -B apps/coletor-calor/coletor_calor.py --self-test
```

Opções úteis: `--eventos "Onda de Calor,Baixa Umidade"`, `--severidades "Perigo,Grande Perigo"`, `--timeout 30`, `--tentativas 3`.

## Execução automática (GitHub Actions)

O workflow [`.github/workflows/coletor-calor.yml`](../../.github/workflows/coletor-calor.yml) roda a cada **30 minutos** (e também sob demanda via `workflow_dispatch`) e commita os registros na branch dedicada **`dados-calor`** (criada como branch órfã na primeira execução). O código do projeto continua seguindo o fluxo `staging` → `main` definido em [AGENTS.md](../../AGENTS.md).
