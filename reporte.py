"""Escribe reporte_analista.md, la versión corta en texto del panel."""

NOTAS = [
    "El puesto es el que ve alguien en EE. UU. sin sesión iniciada. A cada persona YouTube le muestra un orden algo distinto.",
    "YouTube mueve los puestos solo: en dos corridas con un minuto de diferencia, un video nuestro pasó del 20 al 8. Cree en una subida cuando se repita varios días.",
    "Tener las mismas vistas que el top 10 no garantiza el puesto: YouTube también mira cuánto se queda la gente y cómo responde. Las vistas son una meta para guiarse.",
    "Los títulos y ganchos son propuestas escritas para cada producto. El analista no mira los videos rivales, solo sus datos públicos.",
    "Instagram y Facebook no publican en qué puesto sale cada reel al buscar una frase. Ahí se mide vistas por reel, retención, rivales y hashtags.",
    "En Pinterest, Google Shopping y Bing Shopping los puestos se anotan a mano: esas páginas no dan su ranking de forma oficial y gratuita.",
    "La parrilla de Instagram y Facebook compara nuestros propios productos entre sí, por las vistas de su reel típico.",
]


def num(n):
    return "sin dato" if n is None else f"{n:,}"


def limpio(s):
    return " ".join((s or "").split()).replace("|", "/").replace("[", "(").replace("]", ")")


def totales(negocios):
    frases = [f for n in negocios for f in n["frases"]]
    hasta = lambda m: sum(bool(f["posicion"] and f["posicion"] <= m) for f in frases)
    return {"frases": len(frases), "top5": hasta(5), "top10": hasta(10), "aparece": hasta(999),
            "con_frase": sum(f["frase_en_titulo"] for f in frases), "fallidas": sum(len(n["fallidas"]) for n in negocios)}


def resumen(t):
    s = (f"Revisé {t['frases']} búsquedas. Salimos en los primeros 5 en {t['top5']}, en los primeros 10 en {t['top10']} "
         f"y entre los primeros 40 en {t['aparece']}.")
    return s + (f" Otras {t['fallidas']} no se pudieron consultar." if t["fallidas"] else "")


def markdown(p):
    L = ["# Reporte del analista: Ralf & Co.", "", f"Búsquedas: {p['fecha']}. Nuestras vistas: {p['fecha_vistas']}.", "", resumen(p["totales"]), ""]
    if p["plan"]:
        L += ["## Qué hacer primero", ""] + [f"{i}. **{a['nombre']}**, `{a['q']}`: {a['orden']}" for i, a in enumerate(p["plan"], 1)] + [""]
    for n in p["negocios"]:
        L += [f"## {n['nombre']}", ""]
        if n["pausar"]:
            L += ["El Hunter recomienda pausar la promoción de este producto (no borrarlo de la tienda).", ""]
        L += [" · ".join(f"{r}: {num(d['vistas'])} vistas, {d['total']} videos" for r, d in n["redes"].items()), ""]
        if n["frases"]:
            f = n["frases"][0]
            L += [f"**Empieza por:** `{f['q']}`", "", f"- **Título:** {f['titulo']}", f"- **Primeros 2 segundos:** {f['ver']}.",
                  f"- **Texto en pantalla:** {f['texto']}"]
            if n["faltantes"]:
                L.append(f"- **Palabras que usan los de arriba y nosotros no:** {', '.join(n['faltantes'])}")
            L += ["", "| Búsqueda | Nosotros | Primer lugar | Vistas típicas del top 10 |", "|---|---|---|---|"]
            for f in n["frases"]:
                g = f["top"][0]
                puesto = f"puesto {f['posicion']}" if f["posicion"] else f"fuera de los {f['revisados']}"
                L.append(f"| {f['q']} | {puesto} | [{limpio(g['titulo'])}](https://www.youtube.com/watch?v={g['id']}) ({num(g['vistas'])}) | {num(f['tipicas'])} |")
        for red, r in n["meta"].items():
            L += ["", f"**{red}** (reel típico: {num(r['tipicas'])} vistas" + (f", puesto {r['puesto']} de {r['de']} entre nuestros productos" if r["puesto"] else "") + ")", ""]
            L += [f"- {o}" for o in r["ordenes"]]
        L += ["", "**Mercado**", ""] + [f"- {m['nombre']}: {m['ordenes'][0]}" for m in n["mercado"].values()]
        if n["fallidas"]:
            L += ["", f"No se pudo consultar: {', '.join(n['fallidas'])}."]
        L.append("")
    return "\n".join(L + ["## Cómo leer esto", ""] + [f"- {x}" for x in NOTAS]) + "\n"
