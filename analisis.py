"""El ingeniero de carrera: compara nuestros videos con los que van adelante y dice qué falta."""
import math
import re
from collections import Counter
from statistics import median

REDES = {"youtube_shorts": "YouTube", "instagram_reels": "Instagram", "facebook_reels": "Facebook"}
VACIAS = set("the a an and or for to of in on with your you my is are it this that how best top vs from at by i we "
             "be do does what why new shorts short video review really not no can get all out "
             "these most will should".split())


def palabras(texto):
    return re.findall(r"[a-z0-9]+", (texto or "").lower())


def contiene(titulo, frase):
    return f" {' '.join(palabras(frase))} " in f" {' '.join(palabras(titulo))} "


def parecido(titulo, frase):
    """Qué parte de las palabras buscadas ya está en el título (0 a 1)."""
    buscadas = {p.rstrip("s") for p in palabras(frase) if p not in VACIAS}
    return len(buscadas & {p.rstrip("s") for p in palabras(titulo)}) / max(len(buscadas), 1)


def por_dia(video):
    if video.get("vistas") is None or video.get("dias") is None:
        return None
    return round(video["vistas"] / max(video["dias"], 1))


def mitad(valores):
    valores = [v for v in valores if v is not None]
    return int(median(valores)) if valores else None


def resumen_redes(negocio):
    salida = {}
    for clave, nombre in REDES.items():
        red = negocio["cluster_canales"].get(clave) or {}
        videos = red.get("videos_recientes") or []
        salida[nombre] = {
            "vistas": red.get("reproducciones_totales") or 0, "total": red.get("videos_publicados") or len(videos),
            "seguidores": red.get("seguidores") or 0, "url": red.get("canal_url") or "",
            "videos": [{"id": str(v.get("id") or ""), "titulo": " ".join((v.get("titulo") or "").split())[:140], "vistas": v.get("vistas") or 0,
                        "likes": v.get("likes"), "comentarios": v.get("comentarios"), "alcance": v.get("alcance"), "fecha": (v.get("fecha") or "")[:10], "url": v.get("url") or ""} for v in videos],
        }
    return salida


def ordenes(f, tiene_videos):
    """Lista corta de qué hacer, de lo más barato a lo más caro."""
    q, carro, pos, lista = f["q"], f["carro"], f["posicion"], []
    if not tiene_videos:
        return [f"Publica el primer video con este título: “{f['titulo']}”."]
    if carro and not f["frase_en_titulo"]:
        lista.append(f"Cambia el título de “{carro['titulo']}” para que empiece con “{q}”. Es gratis y toma un minuto.")
    elif not carro:
        lista.append(f"Ningún título tuyo habla de esto. Publica un video que se llame “{f['titulo']}”.")
    debil = f["debil"]
    if carro and debil and (not pos or pos > debil["pos"]) and debil["vistas"] < (carro["vistas"] or 0):
        lista.append(f"Se puede entrar: el puesto {debil['pos']} lo tiene un video con {debil['vistas']:,} vistas y el tuyo tiene "
                     f"{carro['vistas']:,}. Ahí no te frenan las vistas. Prueba otro video con “{q}” y el gancho de abajo.")
    elif carro and f["faltan_vistas"]:
        lista.append(f"Te faltan {f['faltan_vistas']:,} vistas para igualar al video típico del top 10. "
                     f"Publica otro video con “{q}” y abre con el gancho de abajo.")
    elif pos and pos > 1 and f["frase_en_titulo"]:
        lista.append(f"En vistas ya compites. Publica otro video con “{q}” y un gancho distinto para ganar el puesto.")
    if f["exactos"] <= 3:
        cuantos = {0: "ninguno de los 10 primeros la usa", 1: "solo 1 de los 10 primeros la usa"}.get(
            f["exactos"], f"solo {f['exactos']} de los 10 primeros la usan")
        lista.append(f"Escribe “{q}” tal cual en el título: {cuantos}, ahí hay un hueco.")
    return lista or ["Vas bien aquí. Mantén el título y sigue publicando sobre lo mismo."]


def analizar_frase(entrada, resultados, sug, canal_id, propios):
    top = [{**r, "por_dia": por_dia(r)} for r in resultados[:10]]
    ids = {v["id"] for v in propios}
    nuestros = [r for r in resultados if r["id"] in ids or (canal_id and r["canal_id"] == canal_id)]
    pos = nuestros[0]["pos"] if nuestros else None
    # Nuestro "carro": el video que ya sale o, si no sale ninguno, el que más se parece a la búsqueda.
    if nuestros:
        guardado = next((v for v in propios if v["id"] == nuestros[0]["id"]), {})
        carro = {**nuestros[0], **{k: v for k, v in guardado.items() if v is not None}}
    else:
        carro = max(propios, key=lambda v: (parecido(v["titulo"], entrada["q"]), v["vistas"] or 0), default=None)
        if carro and parecido(carro["titulo"], entrada["q"]) < 0.5:
            carro = None
    if carro:
        carro = {**carro, "por_dia": por_dia(carro)}

    tipicas = mitad(r["vistas"] for r in top)
    exactos = sum(contiene(r["titulo"], entrada["q"]) for r in top)
    buscada = any(contiene(s, entrada["q"]) for s in sug)
    cortos = sum(r["short"] for r in top)
    # Más bajo = más fácil: rivales con pocas vistas, Shorts arriba, frase que la gente escribe y puesto ya ganado.
    dificultad = ((9 if tipicas is None else math.log10(tipicas + 1)) + 0.15 * exactos - 0.1 * cortos
                  - (1 if buscada else 0) - (1 if pos and pos <= 20 else 0.5 if pos else 0))
    meta = next((m for m in (1, 3, 5, 10) if pos and pos <= {1: 3, 3: 5, 5: 10, 10: 999}[m]), 10)
    f = {**entrada, "top": top, "revisados": len(resultados), "posicion": pos, "carro": carro, "meta": meta,
         "adelante": resultados[pos - 2] if pos and pos > 1 else None,
         "rival_meta": resultados[min(meta, len(resultados)) - 1],
         "debil": min((r for r in top if r["vistas"] is not None), key=lambda r: r["vistas"], default=None),
         "tipicas": tipicas, "tipicas_dia": mitad(r["por_dia"] for r in top), "segundos": mitad(r["segundos"] for r in top),
         "exactos": exactos, "cortos": cortos, "buscada": buscada, "sugerencias": sug[:6], "dificultad": round(dificultad, 2),
         "frase_en_titulo": bool(carro and contiene(carro["titulo"], entrada["q"])),
         "faltan_vistas": max((tipicas or 0) - ((carro or {}).get("vistas") or 0), 0)}
    f["ordenes"] = ordenes(f, bool(propios))
    return f


def palabras_faltantes(frases, titulos):
    """Palabras repetidas en títulos del top 10 que nosotros nunca usamos."""
    usadas = {p for t in titulos for p in palabras(t)}
    cuenta = Counter()
    for titulo in {r["titulo"] for f in frases for r in f["top"]}:
        cuenta.update({p for p in palabras(titulo) if len(p) > 2 and p not in VACIAS and p not in usadas and not p.isdigit()})
    return [p for p, n in cuenta.most_common(8) if n >= 3]


def analizar_negocio(negocio, entradas, busquedas, hoy):
    yt = negocio["cluster_canales"].get("youtube_shorts") or {}
    propios = [{"id": v.get("id"), "titulo": v.get("titulo") or "", "vistas": v.get("vistas") or 0, "short": True,
                "dias": (hoy - v["fecha_real"]).days if v.get("fecha_real") else None}
               for v in (yt.get("videos_recientes") or [])]
    canal = re.search(r"UC[\w-]{22}", yt.get("canal_url") or "")
    frases, fallidas = [], []
    for e in entradas:
        dato = busquedas[e["q"]]
        if dato.get("error"):
            fallidas.append(e["q"])
        else:
            frases.append(analizar_frase(e, dato["resultados"], dato["sugerencias"], canal and canal.group(0), propios))
    frases.sort(key=lambda f: f["dificultad"])
    producto = negocio.get("producto_asociado") or {}
    return {"id": negocio["id"], "nombre": negocio["nombre"], "categoria": producto.get("categoria") or "",
            "imagen": "assets/" + (producto.get("product_image") or "").rsplit("/", 1)[-1],
            "redes": resumen_redes(negocio), "frases": frases, "fallidas": fallidas,
            "faltantes": palabras_faltantes(frases, [v["titulo"] for v in propios]),
            "dias": [{"fecha": h.get("fecha"), "vistas": h.get("vistas") or 0} for h in (negocio.get("historial_metricas") or [])[-14:]]}
