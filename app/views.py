from flask import Blueprint, request, jsonify, make_response
from . import controller

bp = Blueprint("api", __name__, url_prefix="/")


@bp.get("/health")
def health():
    # Campo extra para confirmar que usamos este fichero
    return {"status": "ok", "route": "health-from-views.py"}


@bp.post("/image")
@bp.post("/images")  # alias por compatibilidad
def post_image():
    payload = request.get_json() or {}
    min_confidence = float(request.args.get("min_confidence", 80))

    if "data" not in payload:
        return make_response({"error": "field 'data' (base64) is required"}, 400)

    try:
        result = controller.handle_post_image(payload, min_confidence=min_confidence)
    except ValueError as exc:
        return make_response({"error": str(exc)}, 400)
    except Exception as exc:
        return make_response({"error": str(exc)}, 500)

    return jsonify(result), 201


@bp.get("/image/<picture_id>")
@bp.get("/images/<picture_id>")  # alias por compatibilidad
def get_image(picture_id):
    result = controller.handle_get_image(picture_id)

    if result is None:
        return make_response({"error": "not found"}, 404)

    return jsonify(result)


@bp.get("/images")
def list_images():
    filters = request.args.to_dict()
    result = controller.handle_list_images(filters)
    return jsonify(result)
