#!/usr/bin/env python3
"""Coletor periódico de alertas de calor do INMET (apenas biblioteca padrão).

Consulta a fonte oficial do INMET (endpoint JSON usado pelo portal
https://avisos.inmet.gov.br/), filtra os fenômenos relacionados a calor
(padrão: "Onda de Calor" e "Baixa Umidade") em todas as severidades
("Perigo Potencial", "Perigo", "Grande Perigo") e registra o histórico em
arquivos texto amigáveis ao Git:

- ``alertas_calor.jsonl``        revisões de cada aviso (append-only);
- ``indice.json``                primeiro/último avistamento de cada aviso;
- ``alertas_calor_por_uf.csv``   uma linha por aviso x UF (última revisão);
- ``ultimo_snapshot.json``       último snapshot VÁLIDO (não é renovado em falhas);
- ``estado.json``                status da última tentativa (ok/erro/stale);
- ``execucoes/AAAA-MM.jsonl``    log de todas as execuções, inclusive falhas.

Regras de integridade (AGENTS.md):
- nunca inventa alertas: tudo vem da fonte oficial; dados fictícios existem
  apenas no autoteste e são rotulados como ``exemplo``;
- falha de rede/HTTP/timeout/esquema NÃO vira "sem alertas": a execução é
  registrada como erro, o estado fica ``stale`` e o último snapshot válido
  é preservado sem renovar seu timestamp;
- envia User-Agent próprio.

Uso:
    python3 coletor_calor.py --once --data-dir dados
    python3 coletor_calor.py --loop --intervalo-min 30 --data-dir dados
    python3 coletor_calor.py --resumo --data-dir dados
    python3 coletor_calor.py --self-test
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

FONTE_URL = "https://apiprevmet3.inmet.gov.br/avisos/ativos"
FONTE_ROTULO = "INMET — apiprevmet3.inmet.gov.br/avisos/ativos (endpoint não documentado)"
PORTAL_URL = "https://avisos.inmet.gov.br/"
USER_AGENT = (
    "inmet-alertas-agent/1.0 (coletor-calor; "
    "+https://github.com/zshgustavo/inmet-alertas-agent)"
)
ATRIBUICAO = (
    "Fonte: INMET — Instituto Nacional de Meteorologia (https://avisos.inmet.gov.br/). "
    "Projeto independente, sem vínculo oficial com o INMET/MAPA."
)
EMERGENCIA = (
    "Emergência: Defesa Civil 199 (ou SMS com o CEP para 40199) · Corpo de Bombeiros 193."
)

EVENTOS_PADRAO = ("Onda de Calor", "Baixa Umidade")

# Severidade sempre combinada com cor, rótulo textual e ícone (acessibilidade).
SEVERIDADES: dict[str, dict[str, Any]] = {
    "Perigo Potencial": {"nivel": 1, "cor": "amarelo", "icone": "🟡⚠"},
    "Perigo": {"nivel": 2, "cor": "laranja", "icone": "🟠⚠"},
    "Grande Perigo": {"nivel": 3, "cor": "vermelho", "icone": "🔴⛔"},
}

UF_POR_ESTADO = {
    "Acre": "AC", "Alagoas": "AL", "Amapá": "AP", "Amazonas": "AM", "Bahia": "BA",
    "Ceará": "CE", "Distrito Federal": "DF", "Espírito Santo": "ES", "Goiás": "GO",
    "Maranhão": "MA", "Mato Grosso": "MT", "Mato Grosso do Sul": "MS",
    "Minas Gerais": "MG", "Pará": "PA", "Paraíba": "PB", "Paraná": "PR",
    "Pernambuco": "PE", "Piauí": "PI", "Rio de Janeiro": "RJ",
    "Rio Grande do Norte": "RN", "Rio Grande do Sul": "RS", "Rondônia": "RO",
    "Roraima": "RR", "Santa Catarina": "SC", "São Paulo": "SP", "Sergipe": "SE",
    "Tocantins": "TO",
}
ESTADO_POR_UF = {uf: nome for nome, uf in UF_POR_ESTADO.items()}

# Campos exigidos (e seus tipos) nos avisos que passam pelo filtro de calor.
# Mudança de esquema => erro explícito, nunca descarte silencioso.
ESQUEMA_AVISO: dict[str, type] = {
    "id": int,
    "id_aviso": int,
    "id_sequencia": int,
    "codigo": str,
    "descricao": str,
    "severidade": str,
    "id_severidade": int,
    "aviso_cor": str,
    "estados": str,
    "regioes": str,
    "municipios": str,
    "inicio": str,
    "fim": str,
    "riscos": list,
    "instrucoes": list,
    "encerrado": bool,
    "alterado": bool,
    "created_at": str,
    "updated_at": str,
}
INICIO_FIM_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")
MUNICIPIO_RE = re.compile(r"\s*(?P<nome>[^,]+?) - (?P<uf>[A-Z]{2}) \((?P<ibge>\d{7})\)")

CSV_COLUNAS = [
    "id", "id_aviso", "revisao", "evento", "severidade", "cor", "icone", "uf", "estado",
    "inicio", "fim", "municipios_na_uf", "encerrado", "primeiro_visto_em",
    "ultimo_visto_em", "ativo_na_ultima_coleta", "url_oficial",
]

Fetcher = Callable[[], Any]


class ErroColeta(Exception):
    """Falha de rede, HTTP, timeout ou esquema inesperado."""


# --------------------------------------------------------------------------- #
# Utilidades
# --------------------------------------------------------------------------- #

def agora_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def normalizar_texto(valor: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", valor)
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return " ".join(sem_acento.casefold().split())


def escrever_atomico(caminho: Path, conteudo: str) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(caminho.parent), prefix=f".{caminho.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(conteudo)
        os.replace(tmp, caminho)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def escrever_json(caminho: Path, dados: Any) -> None:
    escrever_atomico(caminho, json.dumps(dados, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def anexar_jsonl(caminho: Path, registros: list[dict[str, Any]]) -> None:
    if not registros:
        return
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("a", encoding="utf-8") as fh:
        for reg in registros:
            fh.write(json.dumps(reg, ensure_ascii=False, sort_keys=True) + "\n")


def ler_json(caminho: Path, padrao: Any) -> Any:
    if not caminho.exists():
        return padrao
    return json.loads(caminho.read_text(encoding="utf-8"))


def ler_jsonl(caminho: Path) -> list[dict[str, Any]]:
    if not caminho.exists():
        return []
    linhas = caminho.read_text(encoding="utf-8").splitlines()
    return [json.loads(linha) for linha in linhas if linha.strip()]


# --------------------------------------------------------------------------- #
# Coleta na fonte oficial
# --------------------------------------------------------------------------- #

def buscar_fonte(url: str = FONTE_URL, timeout: float = 30.0, tentativas: int = 3,
                 user_agent: str = USER_AGENT) -> Any:
    """Baixa e decodifica o JSON oficial, com retentativas e backoff exponencial."""
    ultimo_erro: Optional[Exception] = None
    for tentativa in range(1, tentativas + 1):
        req = urllib.request.Request(
            url, headers={"User-Agent": user_agent, "Accept": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (URL fixa https)
                status = getattr(resp, "status", 200)
                tipo = resp.headers.get("Content-Type", "")
                corpo = resp.read()
            if status != 200:
                raise ErroColeta(f"HTTP {status} em {url}")
            if "json" not in tipo.lower():
                raise ErroColeta(f"Content-Type inesperado '{tipo}' em {url}")
            return json.loads(corpo.decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, ErroColeta) as exc:
            ultimo_erro = exc
            if tentativa < tentativas:
                time.sleep(2 ** tentativa)
    raise ErroColeta(f"Falha ao consultar {url} após {tentativas} tentativa(s): {ultimo_erro}")


# --------------------------------------------------------------------------- #
# Validação, filtro e normalização
# --------------------------------------------------------------------------- #

def _tipo_ok(valor: Any, tipo: type) -> bool:
    if tipo is int:
        return isinstance(valor, int) and not isinstance(valor, bool)
    return isinstance(valor, tipo)


def extrair_avisos(payload: Any) -> list[tuple[dict[str, Any], list[str]]]:
    """Valida a estrutura de topo e deduplica avisos de 'hoje' e 'futuro' por id."""
    if not isinstance(payload, dict):
        raise ErroColeta(f"Esquema inesperado: raiz é {type(payload).__name__}, esperado objeto")
    for chave in ("hoje", "futuro"):
        if not isinstance(payload.get(chave), list):
            raise ErroColeta(f"Esquema inesperado: chave '{chave}' ausente ou não é lista")

    vistos: dict[int, tuple[dict[str, Any], list[str]]] = {}
    for lista in ("hoje", "futuro"):
        for item in payload[lista]:
            if not isinstance(item, dict):
                raise ErroColeta(f"Esquema inesperado: item de '{lista}' não é objeto")
            for campo in ("id", "descricao", "severidade"):
                if not _tipo_ok(item.get(campo), ESQUEMA_AVISO[campo]):
                    raise ErroColeta(
                        f"Esquema inesperado: campo '{campo}' ausente/inválido em item de '{lista}'"
                    )
            if item["id"] in vistos:
                vistos[item["id"]][1].append(lista)
            else:
                vistos[item["id"]] = (item, [lista])
    return list(vistos.values())


def eh_alerta_de_calor(item: dict[str, Any], eventos: set[str], severidades: set[str]) -> bool:
    return (
        normalizar_texto(item["descricao"]) in eventos
        and normalizar_texto(item["severidade"]) in severidades
    )


def _lista_texto(valor: list[Any], campo: str, aviso_id: int) -> list[str]:
    if not all(isinstance(v, str) for v in valor):
        raise ErroColeta(f"Esquema inesperado: '{campo}' do aviso {aviso_id} contém não-texto")
    return [" ".join(v.split()) for v in valor if v.strip()]


def normalizar_aviso(item: dict[str, Any], listas: list[str]) -> dict[str, Any]:
    """Converte um aviso bruto em registro canônico (sem timestamps de coleta)."""
    aviso_id = item.get("id")
    for campo, tipo in ESQUEMA_AVISO.items():
        if not _tipo_ok(item.get(campo), tipo):
            raise ErroColeta(
                f"Esquema inesperado no aviso {aviso_id}: campo '{campo}' ausente ou não é "
                f"{tipo.__name__}"
            )

    severidade = item["severidade"].strip()
    if severidade not in SEVERIDADES:
        raise ErroColeta(f"Severidade desconhecida no aviso {aviso_id}: '{severidade}'")

    for campo in ("inicio", "fim"):
        if not INICIO_FIM_RE.match(item[campo]):
            raise ErroColeta(f"Formato inesperado de '{campo}' no aviso {aviso_id}: '{item[campo]}'")

    estados = [e.strip() for e in item["estados"].split(",") if e.strip()]
    desconhecidos = [e for e in estados if e not in UF_POR_ESTADO]
    if not estados or desconhecidos:
        raise ErroColeta(f"Estados inesperados no aviso {aviso_id}: {desconhecidos or 'lista vazia'}")
    ufs = sorted({UF_POR_ESTADO[e] for e in estados})

    municipios_ibge: dict[str, list[str]] = {}
    total_municipios = 0
    for m in MUNICIPIO_RE.finditer(item["municipios"]):
        municipios_ibge.setdefault(m.group("uf"), []).append(m.group("ibge"))
        total_municipios += 1
    if item["municipios"].strip() and total_municipios == 0:
        raise ErroColeta(f"Formato inesperado de 'municipios' no aviso {aviso_id}")
    municipios_ibge = {uf: sorted(set(cods)) for uf, cods in sorted(municipios_ibge.items())}

    meta = SEVERIDADES[severidade]
    return {
        "id": aviso_id,
        "id_aviso": item["id_aviso"],
        "id_sequencia": item["id_sequencia"],
        "codigo": item["codigo"],
        "evento": item["descricao"].strip(),
        "severidade": severidade,
        "id_severidade": item["id_severidade"],
        "nivel": meta["nivel"],
        "cor": meta["cor"],
        "cor_hex_fonte": item["aviso_cor"],
        "icone": meta["icone"],
        "inicio": item["inicio"],
        "fim": item["fim"],
        "horarios_observacao": "copiados literalmente da fonte; a API não informa o fuso horário",
        "estados": estados,
        "ufs": ufs,
        "regioes": [r.strip() for r in item["regioes"].split(",") if r.strip()],
        "total_municipios": total_municipios,
        "municipios_ibge_por_uf": municipios_ibge,
        "riscos": _lista_texto(item["riscos"], "riscos", aviso_id),
        "instrucoes": _lista_texto(item["instrucoes"], "instrucoes", aviso_id),
        "encerrado": item["encerrado"],
        "alterado": item["alterado"],
        "created_at": item["created_at"],
        "updated_at": item["updated_at"],
        "listas_fonte": sorted(listas),
        "url_oficial": f"https://avisos.inmet.gov.br/{aviso_id}",
    }


def impressao_digital(registro: dict[str, Any]) -> str:
    estavel = {k: v for k, v in registro.items() if k != "listas_fonte"}
    bruto = json.dumps(estavel, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(bruto).hexdigest()


# --------------------------------------------------------------------------- #
# Persistência
# --------------------------------------------------------------------------- #

class Armazenamento:
    def __init__(self, base: Path) -> None:
        self.base = base
        self.revisoes = base / "alertas_calor.jsonl"
        self.indice = base / "indice.json"
        self.csv = base / "alertas_calor_por_uf.csv"
        self.snapshot = base / "ultimo_snapshot.json"
        self.estado = base / "estado.json"
        self.execucoes_dir = base / "execucoes"
        self.leiame = base / "README.md"

    def garantir_leiame(self) -> None:
        if self.leiame.exists():
            return
        escrever_atomico(self.leiame, (
            "# Registro de alertas de calor do INMET\n\n"
            "Dados gerados automaticamente pelo coletor `apps/coletor-calor` do repositório "
            "`zshgustavo/inmet-alertas-agent`. Não edite manualmente.\n\n"
            f"- Fenômenos padrão: {', '.join(EVENTOS_PADRAO)}; todas as severidades.\n"
            "- `alertas_calor.jsonl`: revisões de cada aviso (append-only).\n"
            "- `alertas_calor_por_uf.csv`: uma linha por aviso x UF (última revisão).\n"
            "- `ultimo_snapshot.json`: último snapshot válido (não é renovado em falhas).\n"
            "- `estado.json`: status da última tentativa (`ok` ou `erro`/`stale`).\n"
            "- `execucoes/`: log de todas as execuções, inclusive falhas.\n\n"
            f"{ATRIBUICAO}\n\n{EMERGENCIA}\n"
        ))

    def registrar_execucao(self, execucao: dict[str, Any]) -> None:
        mes = execucao["iniciado_em"][:7]
        anexar_jsonl(self.execucoes_dir / f"{mes}.jsonl", [execucao])

    def reconstruir_csv(self, indice: dict[str, Any]) -> int:
        ultimas: dict[int, dict[str, Any]] = {}
        for rev in ler_jsonl(self.revisoes):
            ultimas[rev["id"]] = rev
        saida = io.StringIO()
        escritor = csv.DictWriter(saida, fieldnames=CSV_COLUNAS, lineterminator="\n")
        escritor.writeheader()
        linhas = 0
        for aviso_id in sorted(ultimas, reverse=True):
            rev = ultimas[aviso_id]
            info = indice["avisos"].get(str(aviso_id), {})
            for uf in rev["ufs"]:
                escritor.writerow({
                    "id": rev["id"], "id_aviso": rev["id_aviso"], "revisao": rev["revisao"],
                    "evento": rev["evento"], "severidade": rev["severidade"], "cor": rev["cor"],
                    "icone": rev["icone"], "uf": uf, "estado": ESTADO_POR_UF[uf],
                    "inicio": rev["inicio"], "fim": rev["fim"],
                    "municipios_na_uf": len(rev["municipios_ibge_por_uf"].get(uf, [])),
                    "encerrado": rev["encerrado"],
                    "primeiro_visto_em": info.get("primeiro_visto_em", ""),
                    "ultimo_visto_em": info.get("ultimo_visto_em", ""),
                    "ativo_na_ultima_coleta": info.get("ativo_na_ultima_coleta", False),
                    "url_oficial": rev["url_oficial"],
                })
                linhas += 1
        escrever_atomico(self.csv, saida.getvalue())
        return linhas


# --------------------------------------------------------------------------- #
# Execução de uma coleta
# --------------------------------------------------------------------------- #

def coletar(base: Path, eventos: tuple[str, ...] = EVENTOS_PADRAO,
            severidades: tuple[str, ...] = tuple(SEVERIDADES),
            fetch: Optional[Fetcher] = None,
            relogio: Callable[[], str] = agora_utc) -> dict[str, Any]:
    """Executa uma coleta completa. Retorna o registro da execução."""
    armazenamento = Armazenamento(base)
    armazenamento.garantir_leiame()
    iniciado_em = relogio()
    eventos_norm = {normalizar_texto(e) for e in eventos}
    severidades_norm = {normalizar_texto(s) for s in severidades}
    estado_anterior = ler_json(armazenamento.estado, {})
    execucao: dict[str, Any] = {
        "iniciado_em": iniciado_em,
        "fonte": FONTE_URL,
        "eventos": list(eventos),
        "severidades": list(severidades),
    }

    try:
        payload = (fetch or buscar_fonte)()
        brutos = extrair_avisos(payload)
        atuais = [
            normalizar_aviso(item, listas)
            for item, listas in brutos
            if eh_alerta_de_calor(item, eventos_norm, severidades_norm)
        ]
    except ErroColeta as exc:
        execucao.update({"status": "erro", "erro": str(exc)})
        armazenamento.registrar_execucao(execucao)
        escrever_json(armazenamento.estado, {
            "status": "erro",
            "dados_desatualizados": True,
            "ultima_tentativa_em": iniciado_em,
            "erro": str(exc),
            # Falha != "sem alertas": o último sucesso NÃO é renovado.
            "ultimo_sucesso_em": estado_anterior.get("ultimo_sucesso_em"),
            "fonte": FONTE_URL,
        })
        return execucao

    indice = ler_json(armazenamento.indice, {"avisos": {}})
    novas_revisoes: list[dict[str, Any]] = []
    novos_avisos = 0
    ids_atuais = set()
    for reg in atuais:
        chave = str(reg["id"])
        ids_atuais.add(chave)
        digital = impressao_digital(reg)
        info = indice["avisos"].get(chave)
        if info is None:
            novos_avisos += 1
            info = {"primeiro_visto_em": iniciado_em, "revisoes": 0, "hash": None}
            indice["avisos"][chave] = info
        if info["hash"] != digital:
            info["revisoes"] += 1
            info["hash"] = digital
            novas_revisoes.append({
                **reg,
                "revisao": info["revisoes"],
                "registrado_em": iniciado_em,
                "hash": digital,
                "fonte": FONTE_ROTULO,
            })
        info["ultimo_visto_em"] = iniciado_em
        info["evento"] = reg["evento"]
        info["severidade"] = reg["severidade"]
        info["ufs"] = reg["ufs"]
    for chave, info in indice["avisos"].items():
        info["ativo_na_ultima_coleta"] = chave in ids_atuais
    indice["atualizado_em"] = iniciado_em

    anexar_jsonl(armazenamento.revisoes, novas_revisoes)
    escrever_json(armazenamento.indice, indice)
    linhas_csv = armazenamento.reconstruir_csv(indice)

    por_uf: dict[str, dict[str, int]] = {}
    for reg in atuais:
        for uf in reg["ufs"]:
            por_uf.setdefault(uf, {}).setdefault(reg["severidade"], 0)
            por_uf[uf][reg["severidade"]] += 1

    escrever_json(armazenamento.snapshot, {
        "coletado_em": iniciado_em,
        "fonte": FONTE_ROTULO,
        "atribuicao": ATRIBUICAO,
        "emergencia": EMERGENCIA,
        "total_avisos_na_fonte": len(brutos),
        "total_alertas_calor": len(atuais),
        "por_uf": dict(sorted(por_uf.items())),
        "alertas": sorted(atuais, key=lambda r: (-r["nivel"], r["id"])),
    })
    escrever_json(armazenamento.estado, {
        "status": "ok",
        "dados_desatualizados": False,
        "ultima_tentativa_em": iniciado_em,
        "ultimo_sucesso_em": iniciado_em,
        "erro": None,
        "fonte": FONTE_URL,
    })
    execucao.update({
        "status": "ok",
        "total_avisos_na_fonte": len(brutos),
        "total_alertas_calor": len(atuais),
        "avisos_novos": novos_avisos,
        "revisoes_registradas": len(novas_revisoes),
        "linhas_csv": linhas_csv,
        "ufs_afetadas": sorted(por_uf),
    })
    armazenamento.registrar_execucao(execucao)
    return execucao


# --------------------------------------------------------------------------- #
# Resumo legível
# --------------------------------------------------------------------------- #

def gerar_resumo(base: Path) -> str:
    armazenamento = Armazenamento(base)
    estado = ler_json(armazenamento.estado, {})
    snapshot = ler_json(armazenamento.snapshot, None)
    linhas: list[str] = []
    if not estado:
        return "Nenhuma coleta registrada ainda neste diretório.\n" + EMERGENCIA
    if estado.get("status") != "ok":
        linhas.append(
            f"⚠ DADOS DESATUALIZADOS (stale): a última tentativa ({estado.get('ultima_tentativa_em')}) "
            f"falhou: {estado.get('erro')}"
        )
        linhas.append(f"  Último snapshot válido: {estado.get('ultimo_sucesso_em') or 'nenhum'}")
    if snapshot is None:
        linhas.append("Ainda não há snapshot válido. Isto NÃO significa ausência de alertas.")
    else:
        linhas.append(
            f"Alertas de calor ativos/futuros em {snapshot['coletado_em']}: "
            f"{snapshot['total_alertas_calor']} (de {snapshot['total_avisos_na_fonte']} avisos na fonte)"
        )
        for alerta in snapshot["alertas"]:
            linhas.append(
                f"  {alerta['icone']} {alerta['severidade']} ({alerta['cor']}) — {alerta['evento']} "
                f"#{alerta['id']} | {alerta['inicio']} → {alerta['fim']} | "
                f"UFs: {', '.join(alerta['ufs'])} | {alerta['url_oficial']}"
            )
        if snapshot["por_uf"]:
            linhas.append("Por UF:")
            for uf, contagem in snapshot["por_uf"].items():
                partes = [
                    f"{SEVERIDADES[s]['icone']} {s}: {n}"
                    for s, n in sorted(contagem.items(), key=lambda kv: -SEVERIDADES[kv[0]]["nivel"])
                ]
                linhas.append(f"  {uf} ({ESTADO_POR_UF[uf]}): " + " · ".join(partes))
    linhas.append(ATRIBUICAO)
    linhas.append(EMERGENCIA)
    return "\n".join(linhas)


# --------------------------------------------------------------------------- #
# Autoteste offline (dados FICTÍCIOS rotulados como exemplo)
# --------------------------------------------------------------------------- #

def _aviso_exemplo(**alteracoes: Any) -> dict[str, Any]:
    base = {
        "id": 900001, "id_aviso": 900001, "id_sequencia": 1,
        "codigo": "exemplo:urn:oid:mock.900001.1",
        "descricao": "Onda de Calor", "severidade": "Grande Perigo", "id_severidade": 8,
        "aviso_cor": "#F80703", "estados": "Goiás,Distrito Federal", "regioes": "Centro-Oeste",
        "municipios": "Exemplo A - GO (5200050),Exemplo B - DF (5300108)",
        "inicio": "2099-01-01 08:00", "fim": "2099-01-03 23:59",
        "riscos": ["exemplo: risco fictício "], "instrucoes": ["exemplo: instrução fictícia"],
        "encerrado": False, "alterado": False,
        "created_at": "2099-01-01T00:00:00.000Z", "updated_at": "2099-01-01T00:00:00.000Z",
    }
    base.update(alteracoes)
    return base


def _payload_exemplo(severidade: str = "Grande Perigo") -> dict[str, Any]:
    calor = _aviso_exemplo(severidade=severidade)
    umidade = _aviso_exemplo(
        id=900002, id_aviso=900002, descricao="Baixa Umidade", severidade="Perigo Potencial",
        id_severidade=6, aviso_cor="#FFFE00", estados="São Paulo",
        municipios="Exemplo C - SP (3500105)",
    )
    tempestade = _aviso_exemplo(id=900003, descricao="Tempestade", severidade="Perigo")
    return {"_exemplo": True, "hoje": [calor, tempestade], "futuro": [calor, umidade]}


def autoteste() -> int:
    falhas: list[str] = []

    def verificar(condicao: bool, mensagem: str) -> None:
        if not condicao:
            falhas.append(mensagem)

    relogios = iter([f"2099-01-01T0{i}:00:00Z" for i in range(10)])

    def relogio() -> str:
        return next(relogios)

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)

        r1 = coletar(base, fetch=_payload_exemplo, relogio=relogio)
        verificar(r1["status"] == "ok", f"coleta 1 deveria ser ok: {r1}")
        verificar(r1["total_alertas_calor"] == 2, "deveria filtrar 2 alertas de calor (exemplo)")
        verificar(r1["ufs_afetadas"] == ["DF", "GO", "SP"], f"UFs inesperadas: {r1.get('ufs_afetadas')}")
        verificar(r1["revisoes_registradas"] == 2, "deveria registrar 2 revisões iniciais")
        verificar(r1["linhas_csv"] == 3, "CSV deveria ter 3 linhas (aviso x UF)")

        r2 = coletar(base, fetch=_payload_exemplo, relogio=relogio)
        verificar(r2["revisoes_registradas"] == 0, "payload idêntico não deveria gerar revisão")

        r3 = coletar(base, fetch=lambda: _payload_exemplo("Perigo"), relogio=relogio)
        verificar(r3["revisoes_registradas"] == 1, "mudança de severidade deveria gerar revisão 2")
        revisoes = ler_jsonl(base / "alertas_calor.jsonl")
        verificar([r["revisao"] for r in revisoes if r["id"] == 900001] == [1, 2],
                  "aviso 900001 deveria ter revisões 1 e 2")
        snapshot_ok = (base / "ultimo_snapshot.json").read_text(encoding="utf-8")

        def falha_rede() -> Any:
            raise ErroColeta("exemplo: timeout simulado")

        r4 = coletar(base, fetch=falha_rede, relogio=relogio)
        estado = ler_json(base / "estado.json", {})
        verificar(r4["status"] == "erro", "falha de rede deveria ser registrada como erro")
        verificar(estado.get("dados_desatualizados") is True, "estado deveria ficar stale")
        verificar(estado.get("ultimo_sucesso_em") == "2099-01-01T02:00:00Z",
                  f"último sucesso não deveria ser renovado: {estado.get('ultimo_sucesso_em')}")
        verificar((base / "ultimo_snapshot.json").read_text(encoding="utf-8") == snapshot_ok,
                  "snapshot válido não deveria ser sobrescrito em falha")

        def esquema_quebrado() -> Any:
            payload = _payload_exemplo()
            payload["hoje"][0] = _aviso_exemplo(estados="Atlântida")
            return payload

        r5 = coletar(base, fetch=esquema_quebrado, relogio=relogio)
        verificar(r5["status"] == "erro" and "Estados inesperados" in r5.get("erro", ""),
                  "estado desconhecido deveria virar erro de esquema")

        r6 = coletar(base, fetch=lambda: [], relogio=relogio)
        verificar(r6["status"] == "erro", "raiz inválida deveria virar erro de esquema")

        execucoes = ler_jsonl(base / "execucoes" / "2099-01.jsonl")
        verificar(len(execucoes) == 6, f"deveria haver 6 execuções registradas, há {len(execucoes)}")

        resumo = gerar_resumo(base)
        verificar("DADOS DESATUALIZADOS" in resumo and "199" in resumo and "193" in resumo,
                  "resumo deveria sinalizar stale e canais de emergência")
        verificar((base / "README.md").exists(), "README do diretório de dados deveria existir")

    verificar(normalizar_texto(" ONDA  de calor ") == "onda de calor", "normalização de texto")
    verificar(normalizar_texto("Ácido") == "acido", "remoção de acentos")

    resultado = {"ok": not falhas, "falhas": falhas}
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    return 0 if not falhas else 1


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def _lista_csv(valor: str) -> tuple[str, ...]:
    itens = tuple(v.strip() for v in valor.split(",") if v.strip())
    if not itens:
        raise argparse.ArgumentTypeError("lista vazia")
    return itens


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Coletor periódico de alertas de calor do INMET.")
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--once", action="store_true", help="executa uma coleta (padrão)")
    modo.add_argument("--loop", action="store_true", help="coleta continuamente a cada --intervalo-min")
    modo.add_argument("--resumo", action="store_true", help="mostra o último snapshot registrado")
    modo.add_argument("--self-test", action="store_true", help="autoteste offline com dados de exemplo")
    parser.add_argument("--data-dir", type=Path, default=Path("dados-alertas-calor"),
                        help="diretório onde os registros são gravados")
    parser.add_argument("--eventos", type=_lista_csv, default=EVENTOS_PADRAO,
                        help="fenômenos separados por vírgula (padrão: %(default)s)")
    parser.add_argument("--severidades", type=_lista_csv, default=tuple(SEVERIDADES),
                        help="severidades separadas por vírgula (padrão: todas)")
    parser.add_argument("--intervalo-min", type=float, default=30.0,
                        help="intervalo entre coletas no modo --loop (mínimo 5)")
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--tentativas", type=int, default=3)
    parser.add_argument("--user-agent", default=USER_AGENT)
    parser.add_argument("--fixture", type=Path,
                        help="usa um JSON local no lugar da fonte (apenas desenvolvimento/testes)")
    args = parser.parse_args(argv)

    if args.self_test:
        return autoteste()
    if args.resumo:
        print(gerar_resumo(args.data_dir))
        return 0

    desconhecidas = [s for s in args.severidades if s not in SEVERIDADES]
    if desconhecidas:
        parser.error(f"severidade(s) desconhecida(s): {desconhecidas}; use {list(SEVERIDADES)}")

    if args.fixture:
        fixture_path: Path = args.fixture

        def fetch() -> Any:
            try:
                return json.loads(fixture_path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise ErroColeta(f"Falha ao ler fixture {fixture_path}: {exc}") from exc
    else:
        def fetch() -> Any:
            return buscar_fonte(timeout=args.timeout, tentativas=args.tentativas,
                                user_agent=args.user_agent)

    def executar() -> int:
        execucao = coletar(args.data_dir, args.eventos, args.severidades, fetch=fetch)
        print(json.dumps(execucao, ensure_ascii=False, indent=2))
        print(gerar_resumo(args.data_dir))
        return 0 if execucao["status"] == "ok" else 2

    if not args.loop:
        return executar()

    intervalo = max(args.intervalo_min, 5.0) * 60
    try:
        while True:
            executar()
            time.sleep(intervalo)
    except KeyboardInterrupt:
        print("Coletor interrompido pelo usuário.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
