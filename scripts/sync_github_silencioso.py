"""Trae a la PC la última medición de GitHub, sin ventanas. Si la de la PC es más nueva, la sube. El historial se une, nunca se pierde."""
import json
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REGISTRO = RAIZ / "logs" / "sync_github.log"
HISTORIAL = "data/historial.json"
DATOS = ["data/panel.js", "data/memoria_meta.json", "reporte_analista.md", HISTORIAL]
OCULTO = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def anotar(texto):
    REGISTRO.parent.mkdir(exist_ok=True)
    antes = REGISTRO.read_text(encoding="utf-8").splitlines()[-300:] if REGISTRO.exists() else []
    REGISTRO.write_text("\n".join(antes + [f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {texto}"]) + "\n", encoding="utf-8")


def git(*args, bien=True):
    r = subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, timeout=120, creationflags=OCULTO)
    if bien and r.returncode:
        raise RuntimeError(f"git {args[0]}: {r.stderr.decode(errors='replace').strip()[:200]}")
    return r.stdout if r.returncode == 0 else None


def ultima(historial):
    return datetime.fromisoformat(historial[-1]["fecha"]).astimezone() if historial else datetime.min.astimezone()


def midiendo():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8766/api/estado", timeout=2) as r:
            return json.loads(r.read())["corriendo"]
    except Exception:
        return False


def sincronizar():
    if midiendo():
        return "El panel está midiendo; se intenta en la próxima vuelta."
    git("fetch", "origin", "main")
    locales = {f: (RAIZ / f).read_bytes() for f in DATOS if (RAIZ / f).exists()}
    aqui = json.loads(locales.get(HISTORIAL, b"[]"))
    nube = json.loads(git("show", f"origin/main:{HISTORIAL}", bien=False) or b"[]")
    juntos = sorted({h["fecha"]: h for h in aqui + nube}.values(), key=lambda h: datetime.fromisoformat(h["fecha"]).astimezone())[-200:]
    pc_gana = ultima(aqui) > ultima(nube)
    for f in locales:
        git("checkout", "--", f, bien=False)
    try:
        git("pull", "--rebase", "--autostash", "origin", "main")
    except Exception:
        git("rebase", "--abort", bien=False)
        for f, contenido in locales.items():
            (RAIZ / f).write_bytes(contenido)
        raise
    if pc_gana:
        for f, contenido in locales.items():
            (RAIZ / f).write_bytes(contenido)
    if juntos != nube:
        (RAIZ / HISTORIAL).write_text(json.dumps(juntos, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        git("add", *DATOS)
        if git("diff", "--staged", "--quiet", bien=False) is None:
            git("commit", "-m", "chore(pc): medicion de la PC", "--", *DATOS)
            git("push", "origin", "HEAD:main")
    return "Se subió la medición de la PC." if pc_gana else "La PC quedó con la última medición de GitHub."


if __name__ == "__main__":
    try:
        anotar(sincronizar())
    except Exception as error:
        anotar(f"ERROR: {error}")
        sys.exit(1)
