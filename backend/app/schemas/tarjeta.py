from datetime import date, datetime

from pydantic import BaseModel, Field


class TarjetaCreate(BaseModel):
    """Todo opcional: la tarjeta nace al elegir la foto, y el nombre y el
    mensaje se escriben después, mirando la imagen ya subida."""

    persona: str = Field(default="", max_length=255)
    mensaje: str | None = Field(default=None, max_length=5000)
    fecha: date | None = None


class TarjetaUpdate(BaseModel):
    persona: str | None = Field(default=None, max_length=255)
    mensaje: str | None = Field(default=None, max_length=5000)
    fecha: date | None = None


class TarjetaOut(BaseModel):
    id: int
    persona: str
    mensaje: str | None = None
    imagen_url: str | None = None
    fecha: date
    created_at: datetime

    class Config:
        from_attributes = True
