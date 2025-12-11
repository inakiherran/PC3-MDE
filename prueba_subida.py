"""
prueba_subida.py
----------------
Script de utilidad para probar el auto-etiquetado de todas las imágenes que
haya en la carpeta `recursos/` usando la API de Imagga.

Requisitos:
    pip install python-dotenv requests rich
    (.env con IMAGGA_KEY y IMAGGA_SECRET)
"""

from __future__ import annotations

import os
import pathlib
from datetime import datetime
from pprint import pformat

import requests
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table

# ──────────────────────────────────────────────────────────────
# 1. Cargar credenciales (desde .env o variables de entorno)
# ──────────────────────────────────────────────────────────────
load_dotenv()  # busca un archivo .env en la ruta actual

IMAGGA_KEY: str | None = os.getenv("IMAGGA_KEY")
IMAGGA_SECRET: str | None = os.getenv("IMAGGA_SECRET")
IMAGGA_ENDPOINT = "https://api.imagga.com/v2/tags"

if not IMAGGA_KEY or not IMAGGA_SECRET:
    raise RuntimeError(
        "Faltan IMAGGA_KEY o IMAGGA_SECRET. "
        "Añádelos al archivo .env o exporta las variables."
    )

# ──────────────────────────────────────────────────────────────
# 2. Función auxiliar para etiquetar una imagen
# ──────────────────────────────────────────────────────────────
def get_imagga_tags(path: pathlib.Path, limit: int = 5) -> list[dict]:
    """
    Devuelve las `limit` etiquetas principales de una imagen usando Imagga.

    Cada tag es un dict: {"tag": str, "confidence": float, "date": datetime}
    """
    try:
        with path.open("rb") as f:
            resp = requests.post(
                IMAGGA_ENDPOINT,
                auth=(IMAGGA_KEY, IMAGGA_SECRET),
                files={"image": f},
                timeout=15,
            )
        resp.raise_for_status()
    except requests.exceptions.RequestException as exc:
        raise RuntimeError(f"Imagga request failed: {exc}") from exc

    tags_raw = resp.json()["result"]["tags"][:limit]
    now = datetime.utcnow()

    return [
        {
            "tag": t["tag"]["en"],
            "confidence": t["confidence"],
            "date": now,
        }
        for t in tags_raw
    ]


# ──────────────────────────────────────────────────────────────
# 3. Recorrer carpeta `recursos/` y mostrar resultados
# ──────────────────────────────────────────────────────────────
def main() -> None:
    img_dir = pathlib.Path("recursos")
    if not img_dir.exists():
        raise FileNotFoundError("No existe la carpeta 'recursos/'")

    console = Console()
    table = Table(title="Etiquetas Imagga", show_lines=True)
    table.add_column("Imagen", style="cyan", overflow="fold")
    table.add_column("Tags (top-5)", style="green")

    supported_ext = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}

    for img_path in sorted(img_dir.iterdir()):
        if img_path.suffix.lower() not in supported_ext or not img_path.is_file():
            continue

        try:
            tags = get_imagga_tags(img_path)
            tags_pretty = ", ".join(
                f"{t['tag']} ({t['confidence']:.1f}%)" for t in tags
            )
        except Exception as exc:
            tags_pretty = f"[error] {exc}"

        table.add_row(str(img_path.name), tags_pretty)

    console.print(table)


if __name__ == "__main__":
    main()
