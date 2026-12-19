"""Analista de búsquedas de Ralf & Co.   Uso: python main.py [--solo steamfur-pro]"""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import analisis
import analisis_mercado
import analisis_meta
import buscador
import claves as llaves
import meta
import oficial
import reporte

AQUI = Path(__file__).resolve().parent
NEGOCIOS = AQUI.parent / "multi_account_hub" / "data" / "negocios.json"  # solo lectura
HUNTER = AQUI.parent / "dropshipping_hunter" / "data" / "dashboard_data.js"  # solo lectura
HISTORIAL = AQUI / "data" / "historial.json"
MEMORIA_META = AQUI / "data" / "memoria_meta.json"
FORMATO = "%d/%m/%Y %H:%M"


def leer(ruta, defecto=None):
    if defecto is not None and not ruta.exists():
        return defecto
    return json.loads(ruta.read_text(encoding="utf-8"))


def guardar(ruta, texto):
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_text(texto, encoding="utf-8")
    temporal.replace(ruta)


def consultar(frase):
    try:
        return {"resultados": buscador.buscar(frase), "sugerencias": buscador.sugerencias(frase)}
    except Exception as error:
        return {"error": str(error)}


def pausados_por_hunter():
    """Primera palabra del nombre de cada producto que el Hunter pide pausar. Si no se puede leer, None."""
    try:
        texto = HUNTER.read_text(encoding="utf-8")
        datos = json.JSONDecoder().raw_decode(texto[texto.index("{"):])[0]
        return {r["candidate"]["name"].split()[0] for r in datos["results"] if "PAUSAR" in json.dumps(r.get("verdict"))}
    except Exception:
        return None


def ejecutar(solo=None):
    """Hace la medición completa y devuelve los datos del panel. Con `solo` no escribe nada."""
    hub = leer(NEGOCIOS)
    claves = leer(AQUI / "config" / "palabras_clave.json")
    negocios = [n for n in hub["businesses"] if not solo or n["id"] == solo]
    if not negocios:
        raise RuntimeError(f"No existe el producto '{solo}' en negocios.json")
    sin_frases = [n["nombre"] for n in negocios if not claves.get(n["id"])]
    negocios = [n for n in negocios if claves.get(n["id"])]

    frases = list({e["q"]: 1 for n in negocios for e in claves[n["id"]]})
    with ThreadPoolExecutor(3) as grupo:
        busquedas = dict(zip(frases, grupo.map(consultar, frases)))
    buenas = [b for b in busquedas.values() if not b.get("error")]
    if not buenas:
        raise RuntimeError("No se pudo consultar YouTube. El reporte anterior queda igual. "
                           + next((b["error"] for b in busquedas.values()), ""))

    oficial_estado, clave = "sin_clave", llaves.leer(oficial.NOMBRE)
    if clave:
        try:
            oficial.completar([v for b in buenas for v in b["resultados"]], clave)
            oficial_estado = "ok"
        except Exception as error:
            oficial_estado = f"error: {error}"

    ahora = datetime.now().astimezone()
    for n in negocios:
        for v in n["cluster_canales"].get("youtube_shorts", {}).get("videos_recientes") or []:
            if v.get("fecha"):
                v["fecha_real"] = datetime.fromisoformat(v["fecha"])
    analizados = [analisis.analizar_negocio(n, claves[n["id"]], busquedas, ahora) for n in negocios]

    radar, token, meta_datos = leer(AQUI / "config" / "radar_instagram.json", {}), llaves.leer(meta.NOMBRE), {}
    meta_estado, meta_errores = "sin_clave", []
    if token:
        memoria = leer(MEMORIA_META, {})
        meta_datos, meta_errores = meta.medir(negocios, radar, token, memoria)
        if not solo:
            guardar(MEMORIA_META, json.dumps(memoria, ensure_ascii=False))
        sirve = any(d.get(r) for d in meta_datos.values() for r in analisis_meta.REDES)
        meta_estado = "ok" if sirve else "error: " + (meta_errores[0]["motivo"] if meta_errores else "Meta no devolvió datos.")
    puestos, por_id = leer(AQUI / "config" / "mercados_puestos.json", []), {n["id"]: n for n in negocios}
    for n in analizados:
        analisis_mercado.analizar(n, por_id[n["id"]], claves[n["id"]], puestos)
        datos = meta_datos.get(n["id"])
        analisis_meta.unir(n["redes"], datos)
        analisis_meta.analizar(n, claves[n["id"]], datos, (radar.get(n["id"]) or {}).get("hashtag"))
    analisis_meta.parrilla(analizados)

    historial = leer(HISTORIAL, [])
    historial.append({"fecha": ahora.isoformat(timespec="seconds"),
                      "puestos": {f["q"]: f["posicion"] for n in analizados for f in n["frases"]}})
    historial = historial[-200:]
    pausados = pausados_por_hunter()
    for n in analizados:
        n["pausar"] = bool(pausados) and n["nombre"].split()[0] in pausados
        for f in n["frases"]:
            f["historia"] = [{"fecha": h["fecha"], "puesto": h["puestos"][f["q"]]} for h in historial if f["q"] in h["puestos"]][-30:]

    # Plan: la mejor búsqueda de cada producto que no esté en pausa, de la más fácil a la más difícil.
    primeras = sorted(((n["frases"][0], n) for n in analizados if n["frases"] and not n["pausar"]), key=lambda x: x[0]["dificultad"])
    panel = {
        "fecha": ahora.strftime(FORMATO), "fecha_iso": ahora.isoformat(timespec="seconds"),
        "fecha_vistas": datetime.fromisoformat(hub["updated_at"]).astimezone().strftime(FORMATO),
        "totales": reporte.totales(analizados), "oficial": oficial_estado, "meta": {"estado": meta_estado, "errores": meta_errores}, "hunter": pausados is not None,
        "sin_frases": sin_frases, "notas": reporte.NOTAS, "negocios": analizados,
        "plan": [{"id": n["id"], "nombre": n["nombre"], "q": f["q"], "posicion": f["posicion"], "orden": f["ordenes"][0]} for f, n in primeras],
    }
    if not solo:
        guardar(HISTORIAL, json.dumps(historial, ensure_ascii=False, indent=1))
        guardar(AQUI / "reporte_analista.md", reporte.markdown(panel))
        guardar(AQUI / "data" / "panel.js", "window.ANALISTA = " + json.dumps(panel, ensure_ascii=False).replace("</", "<\\/") + ";\n")
    return panel


def main():
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--solo", help="id de un solo producto; muestra el resultado sin tocar los reportes")
    solo = args.parse_args().solo
    try:
        panel = ejecutar(solo)
    except RuntimeError as error:
        sys.exit(str(error))
    print(reporte.markdown(panel) if solo else reporte.resumen(panel["totales"]))


if __name__ == "__main__":
    main()
