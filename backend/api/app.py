"""FastAPI-App-Factory mit ASGI-max_body_size, Root-PWA-Serving und 127.0.0.1-Default."""

from __future__ import annotations

import json
import mimetypes
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.api.routes import router
from backend.api.state import AppRuntime
from backend.config import AppSettings, get_settings

# Windows-Registry-Schutz: .js immer als application/javascript ausliefern
mimetypes.add_type("application/javascript", ".js")

ReceiveFn = Callable[[], Awaitable[dict[str, Any]]]
SendFn = Callable[[dict[str, Any]], Awaitable[None]]
ASGIApp = Callable[[dict[str, Any], ReceiveFn, SendFn], Awaitable[None]]


class MaxBodySizeMiddleware:
    """ASGI-Middleware: blockiert uebergrosse Uploads vor Vollpufferung mit HTTP 413."""

    def __init__(self, app: ASGIApp, max_body_size: int) -> None:
        self.app = app
        self.max_body_size = max_body_size

    async def __call__(
        self,
        scope: dict[str, Any],
        receive: ReceiveFn,
        send: SendFn,
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {k.lower(): v for k, v in scope.get("headers", [])}
        content_length_raw = headers.get(b"content-length")
        if content_length_raw is not None:
            try:
                content_length = int(content_length_raw.decode("ascii"))
                if content_length > self.max_body_size:
                    await self._send_413(send)
                    return
            except ValueError:
                pass

        received_bytes = 0

        async def limited_receive() -> dict[str, Any]:
            nonlocal received_bytes
            message = await receive()
            if message.get("type") == "http.request":
                body = message.get("body", b"")
                received_bytes += len(body)
                if received_bytes > self.max_body_size:
                    raise _PayloadTooLargeError()
            return message

        try:
            await self.app(scope, limited_receive, send)
        except _PayloadTooLargeError:
            await self._send_413(send)

    async def _send_413(self, send: SendFn) -> None:
        payload = json.dumps(
            {
                "detail": f"Payload ueberschreitet max_body_size ({self.max_body_size} Bytes)."
            }
        ).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(payload)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": payload})


class _PayloadTooLargeError(Exception):
    pass


def create_app(
    settings: AppSettings | None = None,
    frontend_dir: Path | None = None,
) -> FastAPI:
    """Erstellt die konfigurierte FastAPI-App ohne globale Seiteneffekte."""
    cfg = settings if settings is not None else get_settings()
    app = FastAPI(
        title="dart-vision-scorer",
        version="0.2.0",
        description="Steeldart-Vision-Web-App (501/301 Double-Out, Dual-Mode PWA).",
    )
    app.state.runtime = AppRuntime(cfg)
    app.include_router(router)

    static_root = (
        frontend_dir
        if frontend_dir is not None
        else Path(__file__).resolve().parents[2] / "frontend"
    )
    if static_root.is_dir():
        @app.get("/sw.js", include_in_schema=False)
        async def serve_service_worker() -> FileResponse:
            return FileResponse(
                static_root / "sw.js",
                media_type="application/javascript",
                headers={"Cache-Control": "no-cache"},
            )

        app.mount("/static", StaticFiles(directory=str(static_root)), name="static")
        app.mount(
            "/",
            StaticFiles(directory=str(static_root), html=True),
            name="frontend",
        )

    app.add_middleware(MaxBodySizeMiddleware, max_body_size=cfg.max_upload_bytes)
    return app


def main() -> None:
    cfg = get_settings()
    uvicorn.run(
        create_app(cfg),
        host=cfg.bind_host,
        port=cfg.port,
        log_level=cfg.log_level.lower(),
    )


if __name__ == "__main__":
    main()
