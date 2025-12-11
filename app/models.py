# app/models.py
import os
import uuid
from contextlib import contextmanager
from datetime import datetime

from sqlalchemy import (
    create_engine,
    Column,
    String,
    DateTime,
    Float,
    ForeignKey,
    func,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

# --- Configuración de la conexión -------------------------------------------

DB_USER = os.getenv("DB_USER", "mbit")
DB_PASSWORD = os.getenv("DB_PASSWORD", "mbit")
DB_HOST = os.getenv("DB_HOST", "localhost")   # desde tu máquina al contenedor
DB_PORT = os.getenv("DB_PORT", "3306")
DB_NAME = os.getenv("DB_NAME", "Pictures")

DATABASE_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

engine = create_engine(DATABASE_URL, echo=False, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()

# --- Definición de tablas (ORM) ---------------------------------------------

class Picture(Base):
    __tablename__ = "pictures"

    id = Column(String(36), primary_key=True)
    path = Column(String(255), nullable=False)
    date = Column(DateTime, nullable=False)

    tags = relationship("Tag", back_populates="picture", cascade="all, delete-orphan")


class Tag(Base):
    __tablename__ = "tags"

    tag = Column(String(32), primary_key=True)
    picture_id = Column(String(36), ForeignKey("pictures.id"), primary_key=True)
    confidence = Column(Float, nullable=False)
    date = Column(DateTime, nullable=False)

    picture = relationship("Picture", back_populates="tags")


# --- Utilidades de sesión ---------------------------------------------------

def init_db():
    """
    Crea las tablas en la BBDD si no existen.
    La llamaremos al arrancar la app Flask.
    """
    Base.metadata.create_all(bind=engine)


@contextmanager
def get_session():
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# --- Funciones de dominio ---------------------------------------------------

def create_picture(path: str, date: datetime, tags: list[dict], picture_id: str | None = None) -> str:
    """
    Crea un registro en pictures y sus tags asociadas.
    Cada tag puede venir sin 'date' ni 'confidence'; rellenamos valores por defecto.
    """
    picture_id = picture_id or str(uuid.uuid4())
    picture = Picture(id=picture_id, path=path, date=date)

    tag_objs = []
    for t in tags:
        tag_objs.append(
            Tag(
                tag=t["tag"],
                confidence=float(t.get("confidence", 0)),
                date=t.get("date", datetime.utcnow()),
                picture_id=picture_id,
            )
        )

    picture.tags = tag_objs

    with get_session() as session:
        session.add(picture)

    return picture_id


def get_picture_with_tags(picture_id: str) -> dict | None:
    """
    Devuelve un dict con info de la imagen + tags, o None si no existe.
    No se incluye aún el contenido binario/base64, solo metadatos.
    """
    with get_session() as session:
        pic = session.query(Picture).filter_by(id=picture_id).first()
        if pic is None:
            return None

        tags = [
            {
                "tag": t.tag,
                "confidence": t.confidence,
                "date": t.date,
            }
            for t in pic.tags
        ]

        return {
            "id": pic.id,
            "path": pic.path,
            "date": pic.date,
            "tags": tags,
        }


def list_pictures(min_date: datetime | None = None,
                  max_date: datetime | None = None,
                  tags: list[str] | None = None) -> list[dict]:
    """
    Lista imágenes filtrando por rango de fechas y por tags.
    Si se pasan tags, devolvemos solo imágenes que tengan TODAS esas tags.
    """
    tags = tags or []

    with get_session() as session:
        q = session.query(Picture)

        if min_date:
            q = q.filter(Picture.date >= min_date)
        if max_date:
            q = q.filter(Picture.date <= max_date)

        if tags:
            q = (
                q.join(Tag)
                 .filter(Tag.tag.in_(tags))
                 .group_by(Picture.id)
                 .having(func.count(func.distinct(Tag.tag)) == len(tags))
            )

        pics = q.all()

        results = []
        for pic in pics:
            results.append(
                {
                    "id": pic.id,
                    "path": pic.path,
                    "date": pic.date,
                    "tags": [
                        {
                            "tag": t.tag,
                            "confidence": t.confidence,
                            "date": t.date,
                        }
                        for t in pic.tags
                    ],
                }
            )
        return results
