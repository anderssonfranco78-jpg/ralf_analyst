# Analista de búsquedas: Ralf & Co.

Tu ingeniero de carrera: en qué puesto sale cada producto cuando alguien lo busca en YouTube, quién va adelante, cuánto falta y qué hacer para rebasarlo.

- **Abrirlo:** doble clic en `abrir_analista.vbs`. Enciende el motor sin ventana negra y abre http://127.0.0.1:8766. Si la última medición tiene más de 12 horas, mide de nuevo solo.
- **Desde la terminal:** `python main.py` mide todo; `python main.py --solo steamfur-pro` muestra un producto sin guardar nada.
- **Cambiar búsquedas, títulos o ganchos:** `config/palabras_clave.json`.
- **Claves (opcionales):** pestaña Conexión del panel. Quedan en `.env` como `YOUTUBE_API_KEY` y `META_GRAPH_ACCESS_TOKEN`; no subas ese archivo a ningún lado.
- **Instagram y Facebook:** pestaña Meta. Sin token usa las vistas del Multi-Account Hub; con token suma retención, guardados, compartidos y rivales.
- **Rivales y hashtag de Instagram:** `config/radar_instagram.json`.
- **Pinterest, Google Shopping y Bing Shopping:** pestaña Mercado. Las cuentas y los resultados vienen del Multi-Account Hub; los puestos se anotan en `config/mercados_puestos.json`.
- **En la nube:** `.github/workflows/centinela_analista.yml` mide a las 9:30 a. m. y 9:30 p. m. con los secrets `YOUTUBE_API_KEY` y `META_GRAPH_ACCESS_TOKEN`. El panel de GitHub Pages tiene el botón para medir desde el teléfono.
- **PC y GitHub iguales:** la tarea `RalfAnalyst_SyncGitHub` corre `scripts/sync_github_silencioso.py` sin ventanas; el registro queda en `logs/`.
- **Agregar otra plataforma:** un lector como `meta.py`, su nombre en `SERVICIOS` (`servidor.py`) y su tarjeta en Conexión (`index.html`).
- **Resultados:** `index.html` (panel), `reporte_analista.md` (texto corto) y `data/historial.json` (puestos de cada medición).

Solo lee `multi_account_hub/data/negocios.json` y `dropshipping_hunter/data/dashboard_data.js`; nunca los modifica. No hay que instalar nada además de Python.
