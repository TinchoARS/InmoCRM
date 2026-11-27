"""Protección antes de leer el body.

FastAPI parsea los formularios multipart (y los guarda en archivos temporales) *antes* de
resolver dependencias como `get_current_user`. Sin este middleware, cualquiera podría mandar
archivos enormes al disco del servidor aunque después reciba un 401 o un 413.

- Rechaza con 413 los requests cuyo `Content-Length` supera `max_request_mb`, y corta los que
  lo superan mientras llegan (cuerpos sin `Content-Length`).
- Exige un token con firma válida antes de aceptar un `multipart/form-data`. Es solo un control
  previo y barato: la autorización completa (usuario activo, versión del token) la sigue haciendo
  `get_current_user` en el endpoint.
"""

import jwt
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.security import decode_access_token


class RequestLimitsMiddleware:
    def __init__(self, app: ASGIApp, max_body_bytes: int) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {key.lower(): value for key, value in scope["headers"]}
        too_large_detail = f"El envío supera el máximo de {self.max_body_bytes // (1024 * 1024)} MB"
        too_large = JSONResponse({"detail": too_large_detail}, status_code=413)

        content_length = headers.get(b"content-length")
        if content_length is not None:
            try:
                declared = int(content_length)
            except ValueError:
                await JSONResponse({"detail": "Content-Length inválido"}, status_code=400)(scope, receive, send)
                return
            if declared > self.max_body_bytes:
                await too_large(scope, receive, send)
                return

        if headers.get(b"content-type", b"").lower().startswith(b"multipart/form-data"):
            if not self._has_valid_token(headers.get(b"authorization", b"")):
                await JSONResponse(
                    {"detail": "No autenticado"},
                    status_code=401,
                    headers={"WWW-Authenticate": "Bearer"},
                )(scope, receive, send)
                return

        received = 0
        max_body_bytes = self.max_body_bytes

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > max_body_bytes:
                    # FastAPI deja pasar HTTPException al leer el body y responde 413.
                    raise HTTPException(status_code=413, detail=too_large_detail)
            return message

        await self.app(scope, limited_receive, send)

    @staticmethod
    def _has_valid_token(authorization: bytes) -> bool:
        scheme, _, token = authorization.decode("latin-1").partition(" ")
        if scheme.lower() != "bearer" or not token:
            return False
        try:
            decode_access_token(token.strip())
        except jwt.InvalidTokenError:
            return False
        return True
