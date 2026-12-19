"""El ingeniero de Instagram y Facebook: qué reel funciona, qué falta y contra quién corremos."""
from analisis import contiene, mitad

REDES = ("Instagram", "Facebook")


def unir(redes, oficial):
    """Cambia los datos del hub por los oficiales. Si a un reel le falta la cifra, conserva la del hub."""
    for red in REDES:
        nuevo = (oficial or {}).get(red)
        if not nuevo:
            continue
        antes = {v["id"]: v for v in redes[red]["videos"]}
        for v in nuevo["videos"]:
            if v["vistas"] is None:
                v["vistas"] = antes.get(v["id"], {}).get("vistas", 0)
        redes[red].update(videos=nuevo["videos"], total=len(nuevo["videos"]), vistas=sum(v["vistas"] for v in nuevo["videos"]),
                          seguidores=nuevo["seguidores"] or 0, oficial=True)


def corto(t, n=70):
    return t if len(t) <= n else t[:n].rstrip(" .…") + "…"


def _ordenes(r, otra_red, otros):
    videos, q, lista = r["videos"], r["q"], []
    if not videos:
        return [f"Todavía no hay reels de este producto aquí. El primero puede empezar con “{r['titulo']}”."]
    mejor = videos[0]
    if not r["con_frase"]:
        lista.append(f"Edita la descripción de “{corto(mejor['titulo'])}” y pon “{q}” en la primera línea. "
                     "Ninguno de tus reels empieza con las frases que medimos.")
    fuga = max((v for v in videos if v.get("se_van") is not None and v["vistas"] >= 20), key=lambda v: v["se_van"], default=None)
    if fuga and fuga["se_van"] >= 50:
        lista.append(f"En “{corto(fuga['titulo'])}”, {fuga['se_van']:.0f} de cada 100 se van en los primeros 3 segundos. Abre el próximo con: {r['ver'].lower()}.")
    if r["tipicas_rival"] and r["tipicas_rival"] > r["tipicas"]:
        lista.append(f"El reel típico de tus rivales tiene {r['tipicas_rival']:,} vistas y el tuyo {r['tipicas']:,}. Te faltan {r['tipicas_rival'] - r['tipicas']:,} para alcanzarlos.")
    if len(videos) > 1 and mejor["vistas"] >= 50 and mejor["vistas"] >= 2 * max(r["tipicas"], 1):
        lista.append(f"Repite la fórmula de tu mejor reel, “{corto(mejor['titulo'])}”: tiene {mejor['vistas']:,} vistas y tu reel típico {r['tipicas']:,}.")
    # El mismo video en la otra red: se reconoce por el comienzo de la descripción.
    gemelos = {o["titulo"][:60]: o for o in otros}
    flojo = max(((gemelos[v["titulo"][:60]], v) for v in videos if v["titulo"][:60] in gemelos), key=lambda p: p[0]["vistas"] - p[1]["vistas"], default=None)
    if flojo and flojo[0]["vistas"] >= 50 and flojo[1]["vistas"] * 5 <= flojo[0]["vistas"]:
        lista.append(f"“{corto(flojo[1]['titulo'])}” suma menos vistas aquí ({flojo[1]['vistas']:,}) que en {otra_red} ({flojo[0]['vistas']:,}). "
                     "Abre esta publicación y confirma que esté visible para todos.")
    return lista or ["Vas bien aquí. Sigue publicando con esta misma fórmula."]


def analizar(negocio, entradas, oficial, hashtag):
    """Agrega negocio['meta'] = {Instagram: {...}, Facebook: {...}}."""
    oficial, salida = oficial or {}, {}
    meta_frase = negocio["frases"][0] if negocio["frases"] else entradas[0]
    for red, otra in (REDES, REDES[::-1]):
        videos = sorted(negocio["redes"][red]["videos"], key=lambda v: -v["vistas"])
        for v in videos:
            v["frase"] = any(contiene(v["titulo"][:125], e["q"]) for e in entradas)
        rivales = oficial.get("rivales") or [] if red == "Instagram" else []
        for x in rivales:
            x["tipicas"] = mitad(v["vistas"] for v in x["videos"])
            x["mejor"] = max(x["videos"], key=lambda v: (v["vistas"] or 0, v["likes"] or 0), default=None)
        r = {"q": meta_frase["q"], "titulo": meta_frase["titulo"], "ver": meta_frase["ver"], "texto": meta_frase["texto"],
             "videos": videos, "con_frase": sum(v["frase"] for v in videos), "tipicas": mitad(v["vistas"] for v in videos) or 0,
             "rivales": rivales, "tipicas_rival": mitad(x["tipicas"] for x in rivales), "oficial": bool(negocio["redes"][red].get("oficial"))}
        if red == "Instagram" and oficial.get("hashtag"):
            nuestros = {v["url"].rstrip("/").rsplit("/", 1)[-1] for v in videos if v["url"]}
            top = oficial["hashtag"]
            r["hashtag"] = {"nombre": hashtag, "revisados": len(top), "top": top[:10],
                            "puesto": next((x["pos"] for x in top if x["url"].rstrip("/").rsplit("/", 1)[-1] in nuestros), None)}
        r["ordenes"] = _ordenes(r, otra, negocio["redes"][otra]["videos"])
        salida[red] = r
    negocio["meta"] = salida


def parrilla(negocios):
    """Orden interno de nuestros productos en cada red, por vistas del reel típico."""
    for red in REDES:
        con = sorted((n for n in negocios if n["meta"][red]["videos"]), key=lambda n: -n["meta"][red]["tipicas"])
        for n in negocios:
            n["meta"][red].update(puesto=con.index(n) + 1 if n in con else None, de=len(con))
