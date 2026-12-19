"""Búsquedas públicas en YouTube (sin clave ni costo), como las vería alguien en EE. UU."""
import json
import re
import time
import urllib.parse
import urllib.request

API = "https://www.youtube.com/youtubei/v1/search?prettyPrint=false"
CLIENTE = {"client": {"clientName": "WEB", "clientVersion": "2.20250101.00.00", "hl": "en", "gl": "US"}}
AGENTE = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"


def _pedir(url, cuerpo=None):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(url, data=datos, headers={"User-Agent": AGENTE, "Content-Type": "application/json"})
    for intento in (1, 2):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception:
            if intento == 2:
                raise
            time.sleep(2)


def _texto(nodo):
    if not nodo:
        return ""
    return nodo.get("simpleText") or nodo.get("content") or "".join(r.get("text", "") for r in nodo.get("runs", []))


def vistas_a_numero(texto):
    m = re.search(r"([\d.,]+)\s*([KMB]|thousand|million|billion)?\s*views?\b", texto or "", re.I)
    if not m:
        return None
    factor = {"k": 1e3, "t": 1e3, "m": 1e6, "b": 1e9}.get((m.group(2) or " ")[0].lower(), 1)
    return int(float(m.group(1).replace(",", "")) * factor)


def edad_en_dias(texto):
    """'5 years ago', '4mo ago' o '3d ago' -> días aproximados."""
    m = re.search(r"(\d+)\s*(y|mo|w|d|h|m|s)[a-z]*\s+ago", texto or "", re.I)
    if not m:
        return None
    return int(m.group(1)) * {"y": 365, "mo": 30, "w": 7, "d": 1}.get(m.group(2).lower(), 0)


def segundos(texto):
    """'2:36' -> 156"""
    total = 0
    for parte in (texto or "").split(":"):
        if not parte.isdigit():
            return None
        total = total * 60 + int(parte)
    return total


def _recorrer(nodo, videos, tokens):
    """Recorre la respuesta en el orden en que YouTube la muestra."""
    if isinstance(nodo, list):
        for hijo in nodo:
            _recorrer(hijo, videos, tokens)
        return
    if not isinstance(nodo, dict):
        return
    if "videoRenderer" in nodo:
        v = nodo["videoRenderer"]
        canal = (v.get("ownerText") or {}).get("runs") or [{}]
        ruta = json.dumps(v.get("navigationEndpoint") or {})
        videos.append({
            "id": v.get("videoId"), "titulo": _texto(v.get("title")), "canal": canal[0].get("text", ""),
            "canal_id": canal[0].get("navigationEndpoint", {}).get("browseEndpoint", {}).get("browseId", ""),
            "vistas": vistas_a_numero(_texto(v.get("viewCountText"))), "short": "/shorts/" in ruta,
            "dias": edad_en_dias(_texto(v.get("publishedTimeText"))), "segundos": segundos(_texto(v.get("lengthText"))),
        })
        return
    if "shortsLockupViewModel" in nodo:
        s = nodo["shortsLockupViewModel"]
        m = re.search(r'"videoId":\s*"([\w-]{11})"', json.dumps(s))
        datos = s.get("overlayMetadata") or {}
        partes = (datos.get("secondRow") or {}).get("metadataParts") or []
        detalle = _texto(datos.get("secondaryText")) or " ".join(_texto(p.get("text")) for p in partes)
        videos.append({
            "id": m.group(1) if m else None, "titulo": _texto(datos.get("primaryText")), "canal": "", "canal_id": "",
            "vistas": vistas_a_numero(detalle), "short": True,
            "dias": edad_en_dias(detalle), "segundos": None,
        })
        return
    if "continuationItemRenderer" in nodo:
        m = re.search(r'"token":\s*"([^"]+)"', json.dumps(nodo))
        if m:
            tokens.append(m.group(1))
        return
    for hijo in nodo.values():
        _recorrer(hijo, videos, tokens)


def buscar(frase, hasta=40):
    """Primeros `hasta` videos para la frase, sin anuncios ni repetidos."""
    vistos, salida, cuerpo = set(), [], {"context": CLIENTE, "query": frase}
    for _ in range(3):
        crudos, tokens = [], []
        _recorrer(_pedir(API, cuerpo), crudos, tokens)
        for v in crudos:
            if v["id"] and v["id"] not in vistos:
                vistos.add(v["id"])
                salida.append({"pos": len(salida) + 1, **v})
        if len(salida) >= hasta or not tokens:
            break
        cuerpo = {"context": CLIENTE, "continuation": tokens[-1]}
    if not salida:
        raise RuntimeError("YouTube no devolvió videos")
    return salida[:hasta]


def sugerencias(frase):
    """Frases reales que YouTube autocompleta cuando alguien escribe la nuestra."""
    q = urllib.parse.urlencode({"client": "firefox", "ds": "yt", "hl": "en", "gl": "US", "q": frase})
    try:
        return _pedir("https://suggestqueries.google.com/complete/search?" + q)[1]
    except Exception:
        return []
