"""Conexión oficial con Instagram y Facebook (Meta Graph API). Solo lee; nunca publica ni cambia nada."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

NOMBRE = "META_GRAPH_ACCESS_TOKEN"
BASE = "https://graph.facebook.com/v25.0/"
PERMISOS = ["instagram_basic", "instagram_manage_insights", "pages_show_list", "pages_read_engagement", "read_insights"]
MAX_REELS = 25
POR_VUELTA = {"rivales": 9, "hashtag": 3}  # los hashtags son lentos y gastan mucho cupo: se turnan entre mediciones
CUPO = 50  # desde este % de uso, rivales y hashtags esperan a la próxima medición


class Limite(RuntimeError):
    """Meta pidió una pausa. El cupo es de la app y lo comparten el Hub y el bot, así que se deja de preguntar."""


USO = {"maximo": 0}


def _anotar_uso(encabezados):
    """Meta cuenta consultas y también el tiempo que tarda en responder; manda el más alto."""
    uso = json.loads(encabezados.get("X-App-Usage") or "{}")
    if uso:
        USO["maximo"] = max(v for v in uso.values() if isinstance(v, (int, float)))


def _pedir(ruta, token, esperas=(25, 60), **parametros):
    """El token viaja en el encabezado, nunca en la dirección. Si Meta tarda, reintenta una vez con más paciencia."""
    req = urllib.request.Request(BASE + ruta + "?" + urllib.parse.urlencode(parametros), headers={"Authorization": f"Bearer {token}"})
    for espera in esperas:
        try:
            with urllib.request.urlopen(req, timeout=espera) as r:
                _anotar_uso(r.headers)
                return json.loads(r.read())
        except urllib.error.HTTPError as error:
            _anotar_uso(error.headers)
            try:
                e = json.loads(error.read())["error"]
                codigo, motivo = e.get("code"), e["message"]
            except Exception:
                codigo, motivo = None, str(error)
            if codigo in (4, 17, 32, 613):
                raise Limite("Meta pidió una pausa por límite de consultas") from None
            raise RuntimeError(motivo[:200]) from None
        except (TimeoutError, urllib.error.URLError):
            if espera == esperas[-1]:
                raise RuntimeError("Meta tardó demasiado en responder") from None
            time.sleep(3)


def _primero(intentos):
    """Prueba pedidos del más completo al más básico: Meta rechaza todo si no acepta un solo campo."""
    for i, intento in enumerate(intentos):
        try:
            return intento()
        except Limite:
            raise
        except RuntimeError:
            if i == len(intentos) - 1:
                raise


def _valores(respuesta):
    salida = {}
    for x in respuesta.get("data") or []:
        valor = (x.get("total_value") or {}).get("value")
        if valor is None and x.get("values"):
            valor = x["values"][-1].get("value")
        if isinstance(valor, (int, float)):
            salida[x["name"]] = valor
    return salida


def _segundos(ms):
    return None if ms is None else round(ms / 1000, 1)


def _texto(s):
    return " ".join((s or "").split())


def probar(token, ig_id):
    """Lanza RuntimeError si Meta rechaza el token, le faltan permisos o no ve nuestras cuentas."""
    dados = {p["permission"] for p in _pedir("me/permissions", token).get("data", []) if p.get("status") == "granted"}
    faltan = [p for p in PERMISOS if p not in dados]
    if faltan:
        raise RuntimeError("a este token le faltan permisos: " + ", ".join(faltan))
    _pedir(ig_id, token, fields="username")


def instagram(ig_id, token):
    """Perfil, reels y métricas en una sola consulta."""
    campos = "id,caption,media_type,media_product_type,timestamp,permalink,like_count,comments_count"
    base = "views,reach,saved,shares"
    pedir = lambda extra: lambda: _pedir(ig_id, token, fields=f"followers_count,media.limit({MAX_REELS}){{{campos}{extra}}}")
    metricas = lambda m: f",insights.metric({m})"
    perfil = _primero([pedir(metricas(base + ",ig_reels_avg_watch_time,reels_skip_rate")), pedir(metricas(base + ",ig_reels_avg_watch_time")),
                       pedir(metricas(base)), pedir("")])
    videos = []
    for m in (perfil.get("media") or {}).get("data") or []:
        if m.get("media_product_type") != "REELS" and m.get("media_type") != "VIDEO":
            continue
        d = _valores(m.get("insights") or {})
        videos.append({"id": m["id"], "titulo": _texto(m.get("caption")), "fecha": (m.get("timestamp") or "")[:10], "url": m.get("permalink") or "",
                       "vistas": d.get("views"), "alcance": d.get("reach"), "likes": m.get("like_count"), "comentarios": m.get("comments_count"),
                       "guardados": d.get("saved"), "compartidos": d.get("shares"),
                       "segundos_vistos": _segundos(d.get("ig_reels_avg_watch_time")), "se_van": d.get("reels_skip_rate")})
    return {"seguidores": perfil.get("followers_count"), "videos": videos}


def facebook(pagina_id, token):
    """Dos consultas: el token de la página y sus reels con métricas."""
    pagina = _pedir(pagina_id, token, fields="followers_count,access_token")
    propio = pagina.get("access_token") or token  # las métricas de Facebook piden el token de la página
    campos = "id,created_time,description,permalink_url,likes.summary(true).limit(0),comments.summary(true).limit(0)"
    pedir = lambda extra: lambda: _pedir(f"{pagina_id}/video_reels", propio, limit=MAX_REELS, fields=campos + extra)
    reels = _primero([pedir(",video_insights.metric(blue_reels_play_count,post_video_avg_time_watched)"),
                      pedir(",video_insights.metric(blue_reels_play_count)"), pedir("")])
    cuenta = lambda r, campo: ((r.get(campo) or {}).get("summary") or {}).get("total_count")
    videos = []
    for r in reels.get("data") or []:
        d = _valores(r.get("video_insights") or {})
        enlace = r.get("permalink_url") or f"/reel/{r['id']}"
        videos.append({"id": r["id"], "titulo": _texto(r.get("description")), "fecha": (r.get("created_time") or "")[:10],
                       "url": "https://www.facebook.com" + enlace if enlace.startswith("/") else enlace,
                       "vistas": d.get("blue_reels_play_count"), "likes": cuenta(r, "likes"), "comentarios": cuenta(r, "comments"),
                       "segundos_vistos": _segundos(d.get("post_video_avg_time_watched"))})
    return {"seguidores": pagina.get("followers_count"), "videos": videos}


def rival(usuario, ig_id, token):
    """Cuenta pública de un competidor (solo cuentas profesionales de Instagram)."""
    campos = "caption,like_count,comments_count,timestamp,permalink,media_type,media_product_type"
    pedir = lambda c: lambda: _pedir(ig_id, token, fields=f"business_discovery.username({usuario}){{username,followers_count,media.limit({MAX_REELS}){{{c}}}}}")
    d = _primero([pedir(campos + ",view_count"), pedir(campos)])["business_discovery"]
    videos = [{"titulo": _texto(m.get("caption")), "vistas": m.get("view_count"), "likes": m.get("like_count"), "comentarios": m.get("comments_count"),
               "fecha": (m.get("timestamp") or "")[:10], "url": m.get("permalink") or ""}
              for m in (d.get("media") or {}).get("data") or [] if m.get("media_product_type") == "REELS" or m.get("media_type") == "VIDEO"]
    return {"usuario": d["username"], "seguidores": d.get("followers_count"), "videos": videos}


def hashtag(nombre, ig_id, token, ids):
    """Publicaciones destacadas de un hashtag. Su número se guarda en `ids` para no volver a preguntarlo."""
    if nombre not in ids:
        ids[nombre] = _pedir("ig_hashtag_search", token, user_id=ig_id, q=nombre)["data"][0]["id"]
    top = _pedir(f"{ids[nombre]}/top_media", token, esperas=(40,), user_id=ig_id, limit=10, fields="id,caption,permalink,like_count,comments_count").get("data") or []
    return [{"pos": i, "titulo": _texto(m.get("caption"))[:140], "url": m.get("permalink") or "", "likes": m.get("like_count"),
             "comentarios": m.get("comments_count")} for i, m in enumerate(top, 1)]


def medir(negocios, radar, token, memoria):
    """Lee cuentas propias, rivales y hashtags, en ese orden de importancia. Lo que falle sale de la última lectura buena."""
    guardado, ids = memoria.setdefault("lecturas", {}), memoria.setdefault("hashtags", {})
    ahora, pausa, errores = time.time(), [], []
    datos = {n["id"]: {"rivales": []} for n in negocios}
    tareas = [[], [], [], []]  # Instagram, Facebook, rivales, hashtags
    for n in negocios:
        cuentas, cfg = n.get("meta_ids") or {}, radar.get(n["id"]) or {}
        ig, fb = cuentas.get("ig_user_id"), cuentas.get("fb_page_id")
        if ig:
            tareas[0].append((n["id"], "Instagram", f"{n['nombre']} en Instagram", 0.5, lambda ig=ig: instagram(ig, token)))
            for u in cfg.get("rivales") or []:
                tareas[2].append((n["id"], "rivales", f"Rival @{u.lstrip('@')}", 20, lambda u=u, ig=ig: rival(u.lstrip("@"), ig, token)))
            if cfg.get("hashtag"):
                tareas[3].append((n["id"], "hashtag", f"Hashtag #{cfg['hashtag']}", 20, lambda h=cfg["hashtag"], ig=ig: hashtag(h, ig, token, ids)))
        if fb:
            tareas[1].append((n["id"], "Facebook", f"{n['nombre']} en Facebook", 0.5, lambda fb=fb: facebook(fb, token)))

    # Primero lo que lleva más tiempo sin leerse.
    turno = set()
    for etapa in tareas[2:]:
        viejas = sorted((t for t in etapa if ahora - guardado.get(t[2], {"hora": 0})["hora"] >= t[3] * 3600), key=lambda t: guardado.get(t[2], {"hora": 0})["hora"])
        turno |= {t[2] for t in viejas[:POR_VUELTA[etapa[0][1]] if etapa else 0]}

    def una(t):
        producto, lugar, que, horas, leer = t
        antes = guardado.get(que)
        if antes and ahora - antes["hora"] < horas * 3600:
            return t, antes["datos"], None
        motivo = "Meta pidió una pausa por límite de consultas"
        # Rivales y hashtags paran antes, para dejar cupo al Hub y al bot.
        if not pausa and (horas < 1 or (que in turno and USO["maximo"] < CUPO)):
            try:
                nuevo = leer()
                guardado[que] = {"hora": ahora, "datos": nuevo}
                return t, nuevo, None
            except Limite:
                pausa.append(1)
            except Exception as error:
                motivo = str(error)
        elif not pausa:
            if antes and ahora - antes["hora"] < 4 * 86400:
                return t, antes["datos"], None
            motivo = "Le toca en una de las próximas mediciones"
        if antes and ahora - antes["hora"] < 14 * 86400:
            return t, antes["datos"], f"{motivo}. Se muestran los datos del {time.strftime('%d/%m a las %H:%M', time.localtime(antes['hora']))}"
        return t, None, motivo

    with ThreadPoolExecutor(2) as grupo:
        for etapa in tareas:
            for (producto, lugar, que, *_), valor, motivo in grupo.map(una, etapa):
                if motivo:
                    errores.append({"que": que, "motivo": motivo})
                if lugar == "rivales":
                    if valor:
                        datos[producto]["rivales"].append(valor)
                else:
                    datos[producto][lugar] = valor
    return json.loads(json.dumps(datos)), errores  # copia: el análisis agrega campos que no van a la memoria
