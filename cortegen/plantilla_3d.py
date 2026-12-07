"""Adaptador de plantilla 3D compartido, independiente del modelo del taller."""

import json
from pathlib import Path

PLANTILLA = Path(__file__).resolve().parent / "web" / "taller3d.html"


def html_taller3d(datos: dict) -> str:
    plantilla = PLANTILLA.read_text(encoding="utf-8")
    return plantilla.replace(
        "__DATOS__", json.dumps(datos, ensure_ascii=False).replace("<", "\\u003c")
    )
