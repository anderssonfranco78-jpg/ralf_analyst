"""Motor local del panel: http://127.0.0.1:8766. Solo escucha en esta PC, nunca en la red."""
import json
import sys
import threading
import time
import urllib.request
import webbrowser
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import claves
import main
import meta
import oficial

PUERTO = int(next((a[9:] for a in sys.argv if a.startswith("--puerto=")), 8766))
ANFITRIONES = {f"127.0.0.1:{PUERTO}", f"localhost:{PUERTO}"}
TRABAJO = {"corriendo": False, "error": ""}
CANDADO = threading.Lock()
SERVICIOS = {"youtube": (oficial.NOMBRE, "Google"), "meta": (meta.NOMBRE, "Meta")}


def _huella():
    return max(f.stat().st_mtime for f in main.AQUI.glob("*.py"))


HUELLA = _huella()  # para saber si el código cambió después de encender el motor


def _medir():
    try:
        main.ejecutar()
        TRABAJO["error"] = ""
    except Exception as error:
        TRABAJO["error"] = str(error)
    finally:
        TRABAJO["corriendo"] = False


def actualizar():
    with CANDADO:
        if TRABAJO["corriendo"]:
            return
        TRABAJO.update(corriendo=True, error="")
    threading.Thread(target=_medir, daemon=True).start()


def horas_desde_ultima():
    try:
        ultima = datetime.fromisoformat(main.leer(main.HISTORIAL)[-1]["fecha"]).astimezone()
        return (datetime.now().astimezone() - ultima).total_seconds() / 3600
    except Exception:
        return 999


class Panel(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(main.AQUI), **k)

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _json(self, datos, codigo=200):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _estado(self):
        return {**TRABAJO, "claves": {s: bool(claves.leer(n)) for s, (n, _) in SERVICIOS.items()}, "viejo": _huella() != HUELLA}

    def _permitido(self):
        origen = self.headers.get("Origin")
        return self.headers.get("Host") in ANFITRIONES and (not origen or origen.removeprefix("http://") in ANFITRIONES)

    def do_GET(self):
        ruta = self.path.split("?")[0]
        if not self._permitido():
            return self._json({"error": "No permitido"}, 403)
        if ruta == "/api/estado":
            return self._json(self._estado())
        # Lista cerrada: el archivo .env con la clave nunca se puede descargar.
        imagen = ruta.startswith("/assets/") and ruta.endswith(".webp") and ".." not in ruta and "%" not in ruta
        if ruta in ("/", "/index.html", "/data/panel.js") or imagen:
            return super().do_GET()
        self._json({"error": "No existe"}, 404)

    def do_HEAD(self):
        self._json({"error": "No permitido"}, 405)

    def do_POST(self):
        largo = int(self.headers.get("Content-Length") or 0)
        if not self._permitido() or self.headers.get_content_type() != "application/json" or largo > 4000:
            return self._json({"error": "No permitido"}, 403)
        try:
            datos = json.loads(self.rfile.read(largo) or "{}")
        except ValueError:
            return self._json({"error": "Datos no válidos"}, 400)
        if self.path == "/api/actualizar":
            actualizar()
            return self._json(self._estado())
        if self.path == "/api/apagar":
            self._json({"ok": True})
            return threading.Thread(target=self.server.shutdown, daemon=True).start()
        if self.path == "/api/clave":
            servicio, clave = datos.get("servicio"), str(datos.get("clave", "")).strip()
            if servicio not in SERVICIOS:
                return self._json({"error": "Plataforma no reconocida"}, 400)
            nombre, empresa = SERVICIOS[servicio]
            if not clave or not clave.isascii() or not clave.isprintable() or " " in clave:
                return self._json({"error": "Pega la clave completa, sin espacios."}, 400)
            try:
                if servicio == "youtube":
                    oficial.probar(clave)
                else:
                    meta.probar(clave, next(n["meta_ids"]["ig_user_id"] for n in main.leer(main.NEGOCIOS)["businesses"] if n.get("meta_ids")))
            except Exception as error:
                return self._json({"error": f"{empresa} no aceptó la clave: {error}"}, 400)
            claves.guardar(nombre, clave)
            actualizar()
            return self._json(self._estado())
        self._json({"error": "No existe"}, 404)


class Servidor(ThreadingHTTPServer):
    allow_reuse_address = False  # en Windows evita dos motores en el mismo puerto


def relevar():
    """Si el motor encendido quedó con código anterior y no está midiendo, lo apaga para que este tome su lugar."""
    def pedir(ruta, cuerpo=None):
        req = urllib.request.Request(f"http://127.0.0.1:{PUERTO}{ruta}", data=cuerpo, headers={"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(req, timeout=5).read())
    try:
        estado = pedir("/api/estado")
        if estado.get("viejo") and not estado["corriendo"]:
            pedir("/api/apagar", b"{}")
            return True
    except Exception:
        pass
    return False


def encender():
    for intento in range(10):
        try:
            return Servidor(("127.0.0.1", PUERTO), Panel)
        except OSError:
            if intento == 0 and not relevar():
                return None
            time.sleep(0.5)


if __name__ == "__main__":
    servidor = encender()
    if "--abrir" in sys.argv:
        threading.Timer(0.7, webbrowser.open, [f"http://127.0.0.1:{PUERTO}/"]).start()
    if not servidor:  # ya estaba encendido: basta con abrir el panel
        time.sleep(1.5)
        sys.exit(0)
    if horas_desde_ultima() > 12:
        actualizar()
    servidor.serve_forever()
    servidor.server_close()
