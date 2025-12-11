import os
import uuid
import base64
from pathlib import Path
from datetime import datetime

import requests
from dotenv import load_dotenv

from .models import create_picture, get_picture_with_tags, list_pictures

load_dotenv()

IMAGE_DIR = Path("recursos")
IMAGE_DIR.mkdir(exist_ok=True)

# Credenciales de servicios externos
IMAGGA_AUTH = (os.getenv("IMAGGA_KEY"), os.getenv("IMAGGA_SECRET"))
IMAGGA_ENDPOINT = "https://api.imagga.com/v2/tags"

IMAGEKIT_PRIVATE_KEY = os.getenv("IMAGEKIT_PRIVATE_KEY")
IMAGEKIT_UPLOAD_ENDPOINT = "https://upload.imagekit.io/api/v1/files/upload"
IMAGEKIT_DELETE_ENDPOINT_BASE = "https://api.imagekit.io/v1/files/"


def _upload_to_imagekit(base64_data: str) -> tuple[str, str]:
    """
    Sube la imagen (base64) a ImageKit y devuelve (url, file_id).
    """
    if not IMAGEKIT_PRIVATE_KEY:
        raise RuntimeError("Faltan credenciales de ImageKit en el entorno.")

    file_name = f"{uuid.uuid4()}.jpg"
    resp = requests.post(
        IMAGEKIT_UPLOAD_ENDPOINT,
        auth=(IMAGEKIT_PRIVATE_KEY, ""),
        data={
            # La API espera el prefijo con mimetype
            "file": f"data:image/jpeg;base64,{base64_data}",
            "fileName": file_name,
            "useUniqueFileName": "true",
        },
        timeout=20,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"ImageKit upload failed ({resp.status_code}): {resp.text}")
    data = resp.json()
    return data["url"], data["fileId"]


def _delete_from_imagekit(file_id: str) -> None:
    if not IMAGEKIT_PRIVATE_KEY:
        return
    # Mejor esfuerzo: no interrumpir el flujo si falla el borrado
    try:
        requests.delete(
            f"{IMAGEKIT_DELETE_ENDPOINT_BASE}{file_id}",
            auth=(IMAGEKIT_PRIVATE_KEY, ""),
            timeout=10,
        )
    except Exception:
        pass


def _tags_from_imagga(image_url: str, min_confidence: float) -> list[dict]:
    """
    Pide tags a Imagga para una URL pública y filtra por min_confidence.
    """
    if not all(IMAGGA_AUTH):
        raise RuntimeError("Faltan credenciales de Imagga en el entorno.")

    resp = requests.get(
        f"{IMAGGA_ENDPOINT}?image_url={image_url}",
        auth=IMAGGA_AUTH,
        timeout=15,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Imagga failed ({resp.status_code}): {resp.text}")

    tags_raw = resp.json()["result"]["tags"]
    return [
        {
            "tag": t["tag"]["en"],
            "confidence": t["confidence"],
            "date": datetime.utcnow(),
        }
        for t in tags_raw
        if t["confidence"] >= min_confidence
    ]


def save_image_locally(base64_data: str, picture_id: str | None = None) -> str:
    """
    Guarda la imagen en recursos/ con un nombre único (usa el id si se pasa).
    """
    filename = f"{picture_id or uuid.uuid4()}.jpg"
    file_path = IMAGE_DIR / filename

    image_bytes = base64.b64decode(base64_data)
    with open(file_path, "wb") as f:
        f.write(image_bytes)

    return str(file_path)


def _compute_size_kb(image_bytes: bytes) -> float:
    return round(len(image_bytes) / 1024, 2)


def handle_post_image(payload: dict, min_confidence: float = 80.0) -> dict:
    """
    Orquesta el flujo POST /image:
    - recibe base64 en campo 'data'
    - sube a ImageKit, obtiene URL
    - pide tags a Imagga filtrando por min_confidence
    - borra en ImageKit
    - guarda local + BBDD
    - devuelve respuesta con id, size, date, tags, data
    """
    if "data" not in payload:
        raise ValueError("Falta el campo 'data' (base64).")

    base64_data = payload["data"]
    image_bytes = base64.b64decode(base64_data)
    size_kb = _compute_size_kb(image_bytes)

    upload_url, upload_file_id = _upload_to_imagekit(base64_data)

    try:
        tags = _tags_from_imagga(upload_url, min_confidence=min_confidence)
    finally:
        # Se borra siempre del almacenamiento temporal
        _delete_from_imagekit(upload_file_id)

    now = datetime.utcnow()
    picture_id = str(uuid.uuid4())
    path = save_image_locally(base64_data, picture_id=picture_id)
    # Guardar en BBDD (usa las tags calculadas y el mismo id que el archivo)
    create_picture(path, now, tags, picture_id=picture_id)

    return {
        "id": picture_id,
        "size": size_kb,
        "date": now.strftime("%Y-%m-%d %H:%M:%S"),
        "tags": [{"tag": t["tag"], "confidence": t["confidence"]} for t in tags],
        "data": base64_data,
    }


def handle_get_image(picture_id: str):
    """
    Recupera metadatos y añade tamaño y data base64.
    """
    result = get_picture_with_tags(picture_id)
    if result is None:
        return None

    path = result["path"]
    image_bytes = Path(path).read_bytes()

    return {
        "id": result["id"],
        "size": _compute_size_kb(image_bytes),
        "date": result["date"].strftime("%Y-%m-%d %H:%M:%S"),
        "tags": [
            {"tag": t["tag"], "confidence": t["confidence"]} for t in result["tags"]
        ],
        "data": base64.b64encode(image_bytes).decode("utf-8"),
    }


def handle_list_images(filters: dict):
    """
    Lista imágenes filtradas. Si no hay tags indicadas, el enunciado pide
    no devolver resultados.
    """
    min_date = (
        datetime.fromisoformat(filters["min_date"])
        if "min_date" in filters
        else None
    )
    max_date = (
        datetime.fromisoformat(filters["max_date"])
        if "max_date" in filters
        else None
    )

    tags_param = filters.get("tags")
    tags = tags_param.split(",") if tags_param else []
    if not tags:
        return []

    pictures = list_pictures(min_date=min_date, max_date=max_date, tags=tags)

    results = []
    for pic in pictures:
        image_bytes = Path(pic["path"]).read_bytes()
        results.append(
            {
                "id": pic["id"],
                "size": _compute_size_kb(image_bytes),
                "date": pic["date"].strftime("%Y-%m-%d %H:%M:%S"),
                "tags": [
                    {"tag": t["tag"], "confidence": t["confidence"]}
                    for t in pic["tags"]
                ],
            }
        )
    return results
