"""Conexión oficial con YouTube Data API v3 (opcional). Sin clave, el analista funciona igual con datos públicos."""
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

NOMBRE = "YOUTUBE_API_KEY"
BASE = "https://www.googleapis.com/youtube/v3/"


def _pedir(recurso, clave, **parametros):
    req = urllib.request.Request(BASE + recurso + "?" + urllib.parse.urlencode(parametros), headers={"X-Goog-Api-Key": clave})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as error:
        try:
            motivo = json.loads(error.read())["error"]["message"]
        except Exception:
            motivo = str(error)
        raise RuntimeError(re.sub(r"<[^>]+>", "", motivo)[:200]) from None


def probar(clave):
    """Lanza RuntimeError si Google rechaza la clave."""
    _pedir("videos", clave, part="id", id="dQw4w9WgXcQ")


def _por_lotes(recurso, clave, partes, ids):
    ids, salida = sorted(ids), {}
    for i in range(0, len(ids), 50):
        for item in _pedir(recurso, clave, part=partes, id=",".join(ids[i:i + 50]), maxResults=50).get("items", []):
            salida[item["id"]] = item
    return salida


def _duracion(iso):
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return None
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def completar(videos, clave):
    """Cambia los datos aproximados por los exactos y agrega likes, comentarios y suscriptores."""
    entero = lambda x: int(x) if x is not None else None
    fichas = _por_lotes("videos", clave, "snippet,statistics,contentDetails", {v["id"] for v in videos})
    canales = _por_lotes("channels", clave, "statistics", {f["snippet"]["channelId"] for f in fichas.values()})
    ahora = datetime.now(timezone.utc)
    for v in videos:
        f = fichas.get(v["id"])
        if not f:
            continue
        s, e = f["snippet"], f.get("statistics", {})
        publicado = datetime.fromisoformat(s["publishedAt"].replace("Z", "+00:00"))
        v.update(canal=s["channelTitle"], canal_id=s["channelId"], dias=(ahora - publicado).days,
                 likes=entero(e.get("likeCount")), comentarios=entero(e.get("commentCount")),
                 segundos=_duracion(f.get("contentDetails", {}).get("duration")) or v.get("segundos"),
                 suscriptores=entero(canales.get(s["channelId"], {}).get("statistics", {}).get("subscriberCount")))
        if e.get("viewCount") is not None:
            v["vistas"] = int(e["viewCount"])
