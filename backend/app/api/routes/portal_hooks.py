"""Endpoints que llama Zonaprop, sin sesión de usuario.

- Callback de eventos: lo valida un secreto compartido que Zonaprop manda en el encabezado
  `Authorization` (ZONAPROP_CALLBACK_SECRET). Tiene que responder en menos de 1,5 s.
- Push de activación del botón "Login": no se confía en él; solo dispara la verificación contra
  la API de Zonaprop (que es la que dice si la inmobiliaria autorizó al CRM). Como es público,
  verifica como mucho una vez cada ACTIVATION_COOLDOWN segundos; el admin igual puede verificar
  cuando quiera desde la pantalla de Portales.
"""

import hmac
import logging
import threading
import time

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.core.config import settings
from app.schemas.portal import ZonapropCallback
from app.services.portals import zonaprop as zp
from app.services.portals.leads import import_lead
from app.services.portals.zonaprop_api import PortalError, ZonapropApi, get_zonaprop_api

logger = logging.getLogger(__name__)

router = APIRouter()

LEAD_EVENTS = {"CONTACTO_MENSAJE", "CONTACTO"}
ACTIVATION_COOLDOWN = 30.0

_activation_lock = threading.Lock()
_last_activation_check = float("-inf")


def _activation_allowed() -> bool:
    global _last_activation_check
    with _activation_lock:
        now = time.monotonic()
        if now - _last_activation_check < ACTIVATION_COOLDOWN:
            return False
        _last_activation_check = now
        return True


@router.post("/zonaprop/callback")
def zonaprop_callback(
    payload: ZonapropCallback,
    authorization: str | None = Header(default=None),
    db: Session = Depends(db_session),
) -> dict[str, bool]:
    secret = settings.zonaprop_callback_secret
    if not secret or not hmac.compare_digest((authorization or "").encode(), secret.encode()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No autorizado")
    if (payload.tipoEvento or "").upper() in LEAD_EVENTS:
        lead = zp.lead_from_callback(payload.payload())
        if lead is not None:
            import_lead(db, lead)
    else:
        # Estado de avisos, calidad y créditos: por ahora solo se registran.
        logger.info("Callback de Zonaprop ignorado: %s", payload.tipoEvento)
    return {"ok": True}


@router.get("/zonaprop/activation")
def zonaprop_activation(
    codigo: str = Query(max_length=80),
    db: Session = Depends(db_session),
    api: ZonapropApi = Depends(get_zonaprop_api),
) -> dict[str, bool]:
    account = zp.get_account(db)
    if (settings.zonaprop_enabled and account is not None and account.agency_code == codigo
            and not account.associated and _activation_allowed()):
        try:
            zp.verify_association(db, api, account)
        except PortalError:
            pass  # el error queda en la cuenta
    return {"ok": True}
