"""El ángulo Mercado: Pinterest, Google Shopping y Bing Shopping, donde la gente entra buscando comprar."""
from urllib.parse import quote_plus

from analisis import contiene

PLATAFORMAS = {
    "pinterest": ("Pinterest", "https://www.pinterest.com/search/pins/?q={}", "Crea la cuenta de empresa de Pinterest de Ralf & Co. Es una sola para todos los productos."),
    "google_shopping": ("Google Shopping", "https://www.google.com/search?udm=28&gl=us&hl=en&q={}", "Entra a Google Merchant Center y activa los listados gratuitos."),
    "bing_shopping": ("Bing Shopping", "https://www.bing.com/shop?setmkt=en-US&q={}", "Primero conecta Google Merchant Center. Bing copia los productos de ahí."),
}


def _numero(x):
    return x if isinstance(x, (int, float)) else None


def analizar(negocio, hub, entradas, puestos):
    """Agrega negocio['mercado']. `puestos` son las búsquedas anotadas en config/mercados_puestos.json."""
    f = negocio["frases"][0] if negocio["frases"] else entradas[0]
    producto = hub.get("producto_asociado") or {}
    nombre, precio, salida = producto.get("nombre_completo") or negocio["nombre"], _numero(producto.get("precio_sugerido_usd")), {}
    for clave, (titulo, buscador, primer_paso) in PLATAFORMAS.items():
        m = (hub.get("mercados_usa") or {}).get(clave) or {}
        activo = str(m.get("estado") or "").startswith(("activ", "conect", "public"))
        visto = max((p for p in puestos if p.get("producto") == negocio["id"] and p.get("plataforma") == clave), key=lambda p: p.get("fecha") or "", default=None)
        q = (visto or f).get("q") or f["q"]
        lideres, puesto = (visto or {}).get("lideres") or [], (visto or {}).get("puesto")
        ordenes = [] if activo else [primer_paso]
        if clave == "pinterest":
            if not m.get("pines_publicados"):
                ordenes.append(f"Publica el primer pin en el tablero “{m.get('tablero') or negocio['nombre']}” con el título de abajo.")
        elif not contiene(nombre, q):
            ordenes.append(f"El producto se llama “{nombre}”. Agrega “{q}” al nombre en Shopify: {titulo} busca por ese texto.")
        primero = next((x for x in lideres if x.get("pos") == 1), lideres[0] if lideres else None)
        if puesto == 1:
            ordenes.append("Vas primero. Mantén el precio y el nombre como están.")
        elif primero and precio and _numero(primero.get("precio")):
            dif = precio - primero["precio"]
            ordenes.append(f"El primero, {primero.get('vende') or 'la competencia'}, cobra ${primero['precio']:.2f} y tú ${precio:.2f}. "
                           + (f"Son ${dif:.2f} más: muestra en la foto qué trae el tuyo que el otro no." if dif > 0 else "Ya eres igual o más barato: compite con la foto y el nombre."))
        if not visto:
            ordenes.append("Todavía no se ha anotado quién va primero aquí. Abre la búsqueda para ver contra quién corres.")
        salida[clave] = {"nombre": titulo, "activo": activo, "q": q, "buscar": buscador.format(quote_plus(q)), "titulo": f["titulo"], "texto": f["texto"],
                         "tablero": m.get("tablero"), "enlace": m.get("utm_url") or "", "precio": precio, "puesto": puesto,
                         "fecha": (visto or {}).get("fecha"), "revisados": (visto or {}).get("revisados"), "lideres": lideres[:10],
                         "impresiones": _numero(m.get("impresiones")) or 0, "clics": _numero(m.get("clics", m.get("clics_salientes"))) or 0, "ordenes": ordenes}
    negocio["mercado"] = salida
