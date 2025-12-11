from flask import Flask
from . import models   # para init_db


def create_app():
    app = Flask(__name__)

    # crear tablas si no existen
    models.init_db()

    from . import views
    app.register_blueprint(views.bp)

    # debug: ver el mapa de URLs
    print(">>> URL MAP:")
    print(app.url_map)

    return app
