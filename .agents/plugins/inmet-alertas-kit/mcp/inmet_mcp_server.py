#!/usr/bin/env python3
"""Servidor MCP stdio mínimo (apenas Python stdlib) para avisos do INMET.

Expõe ferramentas somente leitura via JSON-RPC 2.0 sobre stdin/stdout:
  - inmet_list_sources: catálogo estático de fontes oficiais, severidades e emergência.
  - inmet_check_feed: consulta/inspeciona rss ou ativos via check_inmet.py.
  - inmet_self_test: executa o autoteste offline de parsing de check_inmet.py.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "inmet-alertas-mcp", "version": "0.1.0"}

CHECK_INMET_PATH = Path(__file__).resolve().parents[3] / "skills" / "inmet-alertas" / "scripts" / "check_inmet.py"

STATIC_SOURCES: dict[str, Any] = {
    "portal_oficial": "https://avisos.inmet.gov.br/",
    "orgao": "INMET — Instituto Nacional de Meteorologia (MAPA)",
    "endpoints": {
        "rss_cap": {
            "url": "https://apiprevmet3.inmet.gov.br/avisos/rss",
            "format": "XML (RSS + CAP 1.2)",
            "documented": True,
            "recommended": True,
        },
        "ativos_json": {
            "url": "https://apiprevmet3.inmet.gov.br/avisos/ativos",
            "format": "JSON",
            "documented": False,
            "notes": "API não documentada oficialmente; requer User-Agent próprio e validação estrita de esquema.",
        },
        "previsao_ibge": {
            "url": "https://apiprevmet3.inmet.gov.br/previsao/{codigo_ibge}",
            "format": "JSON",
        },
        "estacoes_automaticas": {
            "url": "https://apitempo.inmet.gov.br/estacoes/T",
            "format": "JSON",
            "auth": "Token por e-mail para observações",
        },
    },
    "severidades": [
        {"nivel": "Perigo Potencial", "cor": "amarelo"},
        {"nivel": "Perigo", "cor": "laranja"},
        {"nivel": "Grande Perigo", "cor": "vermelho"},
    ],
    "emergencia": {
        "defesa_civil": "199",
        "sms_cep": "40199",
        "bombeiros": "193",
    },
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "inmet_list_sources",
        "description": "Lista endpoints oficiais do INMET, níveis de severidade e contatos de emergência (offline).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "inmet_check_feed",
        "description": "Consulta ao vivo o feed rss (CAP 1.2) ou o JSON ativos do INMET usando User-Agent próprio. Erros nunca são reportados como 'sem alertas'.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "enum": ["rss", "ativos"], "default": "rss"},
                "inspect": {"type": "boolean", "default": False},
                "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 5},
                "timeout": {"type": "integer", "minimum": 3, "maximum": 30, "default": 15},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "inmet_self_test",
        "description": "Executa os autotestes offline de parsing de check_inmet.py.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]


def run_check_inmet(args: list[str], timeout: int = 25) -> tuple[int, str, str]:
    if not CHECK_INMET_PATH.exists():
        return 127, "", f"check_inmet.py não encontrado em {CHECK_INMET_PATH}"
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(
        [sys.executable, "-B", str(CHECK_INMET_PATH), *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "inmet_list_sources":
        return {
            "content": [{"type": "text", "text": json.dumps(STATIC_SOURCES, ensure_ascii=False, indent=2)}],
            "isError": False,
        }

    if name == "inmet_self_test":
        code, stdout, stderr = run_check_inmet(["--self-test"])
        text = stdout if code == 0 else (stderr or stdout)
        return {"content": [{"type": "text", "text": text.strip()}], "isError": code != 0}

    if name == "inmet_check_feed":
        source = str(arguments.get("source", "rss"))
        if source not in {"rss", "ativos"}:
            return {
                "content": [{"type": "text", "text": json.dumps({"error": "invalid_source", "source": source})}],
                "isError": True,
            }
        limit = int(arguments.get("limit", 5))
        timeout = int(arguments.get("timeout", 15))
        limit = max(1, min(20, limit))
        timeout = max(3, min(30, timeout))

        cli_args = ["--source", source, "--limit", str(limit), "--timeout", str(timeout)]
        if arguments.get("inspect"):
            cli_args.append("--inspect")

        code, stdout, stderr = run_check_inmet(cli_args, timeout=timeout + 5)
        payload = stdout if code == 0 else (stderr or stdout)
        return {"content": [{"type": "text", "text": payload.strip()}], "isError": code != 0}

    raise KeyError(f"Ferramenta desconhecida: {name}")


def handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name", "")
        arguments = params.get("arguments") or {}
        try:
            result = call_tool(name, arguments)
            return {"jsonrpc": "2.0", "id": req_id, "result": result}
        except KeyError as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": str(exc)},
            }
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"error": "tool_failure", "reason": str(exc)})}],
                    "isError": True,
                },
            }

    if req_id is None:
        return None
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Método não suportado: {method}"},
    }


def run_self_test() -> int:
    init_resp = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init_resp and init_resp["result"]["serverInfo"]["name"] == "inmet-alertas-mcp", init_resp

    list_resp = handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    tool_names = [t["name"] for t in list_resp["result"]["tools"]]
    assert set(tool_names) == {"inmet_list_sources", "inmet_check_feed", "inmet_self_test"}, tool_names

    src_resp = handle_request(
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "inmet_list_sources", "arguments": {}}}
    )
    assert not src_resp["result"]["isError"], src_resp
    parsed_src = json.loads(src_resp["result"]["content"][0]["text"])
    assert parsed_src["portal_oficial"] == "https://avisos.inmet.gov.br/", parsed_src

    test_resp = handle_request(
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "inmet_self_test", "arguments": {}}}
    )
    assert not test_resp["result"]["isError"], test_resp
    parsed_test = json.loads(test_resp["result"]["content"][0]["text"])
    assert parsed_test["self_test"] == "ok", parsed_test

    bad_resp = handle_request(
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "inexistente", "arguments": {}}}
    )
    assert "error" in bad_resp, bad_resp

    print(json.dumps({"self_test": "ok", "tools": tool_names}, ensure_ascii=False))
    return 0


def main() -> int:
    if "--self-test" in sys.argv[1:]:
        return run_self_test()

    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError as exc:
            err = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"JSON inválido: {exc}"}}
            sys.stdout.write(json.dumps(err, ensure_ascii=False) + "\n")
            sys.stdout.flush()
            continue

        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
