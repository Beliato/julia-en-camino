"""Tarjetas escritas a mano, fotografiadas para que no se pierdan.

Todo acá es privado: son mensajes que alguien les escribió a ellos, y
publicarlos sin preguntarle a quien los escribió no es decisión de la
app. Ninguna ruta de este módulo es pública.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core import storage_r2
from app.core.database import get_db
from app.core.deps import get_current_admin
from app.models.admin import Admin
from app.models.tarjeta import Tarjeta
from app.schemas.foto import FotoConfirmar, PresignRequest, PresignResponse
from app.schemas.tarjeta import TarjetaCreate, TarjetaOut, TarjetaUpdate

router = APIRouter(prefix="/tarjetas", tags=["tarjetas"])


def _get_or_404(tarjeta_id: int, db: Session) -> Tarjeta:
    tarjeta = db.query(Tarjeta).filter(Tarjeta.id == tarjeta_id).first()
    if not tarjeta:
        raise HTTPException(status_code=404, detail="Tarjeta no encontrada")
    return tarjeta


@router.post("", response_model=TarjetaOut, status_code=status.HTTP_201_CREATED)
def crear(
    body: TarjetaCreate,
    db: Session = Depends(get_db),
    _: Admin = Depends(get_current_admin),
):
    """La tarjeta nace vacía al elegir la foto; el resto se llena después."""
    datos = body.model_dump(exclude_none=True)
    datos["persona"] = datos.get("persona", "").strip()
    tarjeta = Tarjeta(**datos)
    db.add(tarjeta)
    db.commit()
    db.refresh(tarjeta)
    return tarjeta


@router.get("", response_model=list[TarjetaOut])
def listar(
    persona: str | None = Query(default=None, max_length=255),
    db: Session = Depends(get_db),
    _: Admin = Depends(get_current_admin),
):
    query = db.query(Tarjeta)
    if persona:
        query = query.filter(Tarjeta.persona.ilike(f"%{persona.strip()}%"))
    # Las más nuevas primero: se cargan por tandas, después de cada evento.
    return query.order_by(Tarjeta.fecha.desc(), Tarjeta.id.desc()).all()


@router.get("/personas", response_model=list[str])
def listar_personas(
    db: Session = Depends(get_db),
    _: Admin = Depends(get_current_admin),
):
    """Quiénes escribieron tarjetas. Alimenta el autocompletado junto con
    los nombres que ya vienen de los regalos."""
    filas = (
        db.query(Tarjeta.persona)
        .filter(Tarjeta.persona != "")
        .distinct()
        .order_by(Tarjeta.persona)
        .all()
    )
    return [p for (p,) in filas]


@router.patch("/{tarjeta_id}", response_model=TarjetaOut)
def editar(
    tarjeta_id: int,
    body: TarjetaUpdate,
    db: Session = Depends(get_db),
    _: Admin = Depends(get_current_admin),
):
    tarjeta = _get_or_404(tarjeta_id, db)
    for campo, valor in body.model_dump(exclude_unset=True).items():
        if valor is None:
            continue
        if campo == "persona":
            # Vaciar el nombre es válido: una tarjeta sin firmar.
            tarjeta.persona = valor.strip()
        elif campo == "mensaje":
            tarjeta.mensaje = valor.strip() or None
        else:
            setattr(tarjeta, campo, valor)
    db.commit()
    db.refresh(tarjeta)
    return tarjeta


@router.delete("/{tarjeta_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar(
    tarjeta_id: int,
    db: Session = Depends(get_db),
    _: Admin = Depends(get_current_admin),
):
    tarjeta = _get_or_404(tarjeta_id, db)
    if tarjeta.imagen_url and storage_r2.esta_configurado():
        key = storage_r2.key_desde_url(tarjeta.imagen_url)
        if key:
            storage_r2.borrar_objeto(key)
    db.delete(tarjeta)
    db.commit()


# --- La foto ---


def _check_r2():
    if not storage_r2.esta_configurado():
        raise HTTPException(
            status_code=503,
            detail="Storage de fotos no configurado (variables R2_* faltantes)",
        )


@router.post("/{tarjeta_id}/imagen/presign", response_model=PresignResponse)
def presign_imagen(
    tarjeta_id: int,
    body: PresignRequest,
    db: Session = Depends(get_db),
    _: Admin = Depends(get_current_admin),
):
    _check_r2()
    _get_or_404(tarjeta_id, db)
    if body.content_type not in storage_r2.CONTENT_TYPES_PERMITIDOS:
        raise HTTPException(
            status_code=422, detail="Tipo de archivo no permitido (jpeg, png, webp)"
        )
    if body.size_bytes > storage_r2.MAX_BYTES:
        raise HTTPException(
            status_code=422, detail="La imagen supera el tamaño máximo de 5 MB"
        )
    key = storage_r2.generar_key(tarjeta_id, body.content_type, prefijo="tarjetas")
    return PresignResponse(
        upload_url=storage_r2.presign_put(key, body.content_type), key=key
    )


@router.post("/{tarjeta_id}/imagen", response_model=TarjetaOut)
def confirmar_imagen(
    tarjeta_id: int,
    body: FotoConfirmar,
    db: Session = Depends(get_db),
    _: Admin = Depends(get_current_admin),
):
    tarjeta = _get_or_404(tarjeta_id, db)
    if not storage_r2.key_pertenece_a_item(body.key, tarjeta_id, prefijo="tarjetas"):
        raise HTTPException(
            status_code=422,
            detail="La key no corresponde a un presign de esta tarjeta",
        )
    anterior = tarjeta.imagen_url
    tarjeta.imagen_url = storage_r2.url_publica(body.key)
    db.commit()
    # La foto vieja ya no la referencia nadie.
    if anterior:
        key = storage_r2.key_desde_url(anterior)
        if key:
            storage_r2.borrar_objeto(key)
    db.refresh(tarjeta)
    return tarjeta
