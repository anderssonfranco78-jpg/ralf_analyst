"""Guarda y lee las claves de cada plataforma en ralf_analyst/.env (nunca se publica ni se muestra)."""
import os
from pathlib import Path

ARCHIVO = Path(__file__).resolve().parent / ".env"


def _lineas():
    return ARCHIVO.read_text(encoding="utf-8").splitlines() if ARCHIVO.exists() else []


def leer(nombre):
    for linea in _lineas():
        n, _, valor = linea.partition("=")
        if n.strip() == nombre and valor.strip():
            return valor.strip().strip("\"'")
    return os.environ.get(nombre, "").strip()


def guardar(nombre, valor):
    otras = [x for x in _lineas() if x.partition("=")[0].strip() != nombre]
    temporal = ARCHIVO.with_name(".env.tmp")
    temporal.write_text("\n".join(otras + [f"{nombre}={valor}"]) + "\n", encoding="utf-8")
    temporal.replace(ARCHIVO)
