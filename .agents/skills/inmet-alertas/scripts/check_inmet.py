#!/usr/bin/env python3
"""Inspetor CLI leve (apenas stdlib) para avisos oficiais do INMET.

Uso:
  python3 scripts/check_inmet.py --source rss
  python3 scripts/check_inmet.py --source ativos --inspect
  python3 scripts/check_inmet.py --self-test
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

ENDPOINTS = {
    "rss": "https://apiprevmet3.inmet.gov.br/avisos/rss",
    "ativos": "https://apiprevmet3.inmet.gov.br/avisos/ativos",
}

DEFAULT_USER_AGENT = "inmet-alertas-agent/1.0 (skill-inspector)"


def fetch_url(url: str, user_agent: str, timeout: int) -> tuple[int, str, bytes]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept": "application/xml, text/xml, application/rss+xml, application/json;q=0.9, */*;q=0.5",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        status = getattr(resp, "status", 200)
        content_type = resp.headers.get("Content-Type", "")
        return status, content_type, resp.read()


def local_name(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def summarize_xml(raw: bytes, limit: int) -> dict[str, Any]:
    root = ET.fromstring(raw)
    root_name = local_name(root.tag)
    items: list[dict[str, Any]] = []

    for elem in root.iter():
        name = local_name(elem.tag)
        if name not in {"item", "entry"}:
            continue
        fields: dict[str, str] = {}
        for child in list(elem):
            child_name = local_name(child.tag)
            text = (child.text or "").strip()
            if text:
                fields[child_name] = text[:160]
        if fields:
            items.append(fields)
        if len(items) >= limit:
            break

    total_items = sum(1 for e in root.iter() if local_name(e.tag) in {"item", "entry"})
    return {
        "format": "xml",
        "root": root_name,
        "total_items": total_items,
        "sample_items": items,
    }


def summarize_json(raw: bytes, inspect: bool, limit: int) -> dict[str, Any]:
    data = json.loads(raw.decode("utf-8"))
    summary: dict[str, Any] = {
        "format": "json",
        "type": type(data).__name__,
    }
    if isinstance(data, dict):
        summary["top_level_keys"] = sorted(data.keys())
        bucket_sizes: dict[str, Any] = {}
        samples: dict[str, Any] = {}
        for k, v in data.items():
            if isinstance(v, list):
                bucket_sizes[k] = len(v)
                if inspect and v:
                    first = v[0]
                    if isinstance(first, dict):
                        samples[k] = {
                            "item_keys": sorted(first.keys()),
                            "preview": {fk: str(fv)[:120] for fk, fv in list(first.items())[:limit]},
                        }
                    else:
                        samples[k] = [str(x)[:120] for x in v[:limit]]
            elif isinstance(v, dict):
                bucket_sizes[k] = f"dict({len(v)} keys)"
            else:
                bucket_sizes[k] = type(v).__name__
        summary["buckets"] = bucket_sizes
        if inspect:
            summary["samples"] = samples
    elif isinstance(data, list):
        summary["count"] = len(data)
        if inspect and data:
            first = data[0]
            if isinstance(first, dict):
                summary["item_keys"] = sorted(first.keys())
            summary["sample_items"] = data[:limit]
    return summary


def run_self_test() -> int:
    sample_rss = b"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel><title>INMET</title>
    <item><title>Chuvas Intensas - Perigo Potencial</title>
    <link>https://avisos.inmet.gov.br/56879</link>
    <pubDate>Sun, 27 Dec 2026 08:55:00 -0300</pubDate></item>
    </channel></rss>"""
    xml_out = summarize_xml(sample_rss, limit=5)
    assert xml_out["root"] == "rss", xml_out
    assert xml_out["total_items"] == 1, xml_out
    assert "Chuvas Intensas" in xml_out["sample_items"][0]["title"], xml_out

    sample_json = json.dumps({"hoje": [{"id": 1, "descricao": "Exemplo"}], "futuro": []}).encode("utf-8")
    json_out = summarize_json(sample_json, inspect=True, limit=5)
    assert json_out["top_level_keys"] == ["futuro", "hoje"], json_out
    assert json_out["buckets"]["hoje"] == 1, json_out
    assert json_out["samples"]["hoje"]["item_keys"] == ["descricao", "id"], json_out

    print(json.dumps({"self_test": "ok", "xml": xml_out, "json": json_out}, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspeciona endpoints de avisos do INMET sem inventar esquema.")
    parser.add_argument("--source", choices=sorted(ENDPOINTS.keys()), default="rss")
    parser.add_argument("--inspect", action="store_true", help="Mostra chaves/amostras dos itens retornados.")
    parser.add_argument("--limit", type=int, default=5, help="Limite de itens/campos de amostra.")
    parser.add_argument("--timeout", type=int, default=15, help="Timeout HTTP em segundos.")
    parser.add_argument("--user-agent", default=DEFAULT_USER_AGENT, help="Header User-Agent (evite curl/...).")
    parser.add_argument("--self-test", action="store_true", help="Executa testes offline de parsing.")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()

    url = ENDPOINTS[args.source]
    try:
        status, content_type, raw = fetch_url(url, args.user_agent, args.timeout)
    except urllib.error.HTTPError as exc:
        print(
            json.dumps(
                {"error": "http_error", "url": url, "status": exc.code, "reason": str(exc.reason)},
                ensure_ascii=False,
                indent=2,
            ),
            file=sys.stderr,
        )
        return 1
    except urllib.error.URLError as exc:
        print(
            json.dumps(
                {"error": "network_error", "url": url, "reason": str(exc.reason)},
                ensure_ascii=False,
                indent=2,
            ),
            file=sys.stderr,
        )
        return 1

    try:
        result = summarize_xml(raw, args.limit) if args.source == "rss" else summarize_json(raw, args.inspect, args.limit)
    except (ET.ParseError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(
            json.dumps(
                {
                    "error": "parse_error",
                    "url": url,
                    "status": status,
                    "content_type": content_type,
                    "reason": str(exc),
                },
                ensure_ascii=False,
                indent=2,
            ),
            file=sys.stderr,
        )
        return 2

    output = {
        "source": args.source,
        "url": url,
        "status": status,
        "content_type": content_type,
        "bytes": len(raw),
        "summary": result,
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
