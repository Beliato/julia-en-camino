from datetime import UTC, date, datetime

from sqlalchemy import Date, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Tarjeta(Base):
    """Una tarjeta escrita a mano, fotografiada para que no se pierda.

    No es lo mismo que FotoRegalo, que son fotos de Julia usando lo que le
    regalaron. Acá lo que se guarda es lo que alguien escribió, y eso no
    siempre viene con un regalo: hay quien solo trae la tarjeta.

    Por eso no cuelga de `regalos`. Si colgara, una tarjeta sin regalo no
    tendría dónde ir, y habría que inventar un regalo vacío para poder
    guardarla.

    El vínculo con la persona es el nombre, igual que en los regalos: texto
    libre con autocompletado, que es lo que permite preguntar después qué
    regaló y qué escribió la misma persona. Queda opcional porque a veces
    la letra no se reconoce y la tarjeta no va firmada.
    """

    __tablename__ = "tarjetas"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Indexado: la consulta natural es "qué me escribió Ana".
    persona: Mapped[str] = mapped_column(String(255), default="", index=True)
    # Transcripción de lo que dice. Opcional: la foto ya es el recuerdo,
    # esto es para poder buscarlo y para cuando la letra cueste leerla.
    mensaje: Mapped[str | None] = mapped_column(Text)
    imagen_url: Mapped[str | None] = mapped_column(String(2000))
    fecha: Mapped[date] = mapped_column(Date, default=lambda: datetime.now(UTC).date())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
