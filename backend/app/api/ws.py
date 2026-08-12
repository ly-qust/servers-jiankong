from __future__ import annotations

import asyncio
import contextlib
import time
from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    WebSocket,
    WebSocketDisconnect,
    WebSocketException,
    status,
)

from app.security import AuthenticationError, authenticate_session

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/metrics")
async def metrics_websocket(websocket: WebSocket) -> None:
    settings = websocket.app.state.settings
    database = websocket.app.state.database
    token = websocket.cookies.get(settings.session_cookie_name)
    try:
        with database.session_factory() as session:
            context = authenticate_session(session, token)
            expires_at = context.session.expires_at
    except AuthenticationError as exc:
        raise WebSocketException(
            code=status.WS_1008_POLICY_VIOLATION, reason="authentication required"
        ) from exc

    await websocket.accept()
    service = websocket.app.state.metrics_service
    sequence = -1
    last_auth_check = time.monotonic()
    try:
        while True:
            if datetime.now(timezone.utc) >= expires_at:
                await websocket.close(
                    code=status.WS_1008_POLICY_VIOLATION, reason="session expired"
                )
                return
            if time.monotonic() - last_auth_check >= 30:
                try:
                    with database.session_factory() as session:
                        context = authenticate_session(session, token)
                        expires_at = context.session.expires_at
                except AuthenticationError:
                    await websocket.close(
                        code=status.WS_1008_POLICY_VIOLATION,
                        reason="session is no longer valid",
                    )
                    return
                last_auth_check = time.monotonic()

            update_task = asyncio.create_task(
                service.wait_for_update(sequence, timeout=30.0)
            )
            receive_task = asyncio.create_task(websocket.receive())
            done, _pending = await asyncio.wait(
                {update_task, receive_task}, return_when=asyncio.FIRST_COMPLETED
            )
            if receive_task in done:
                event = receive_task.result()
                if event["type"] == "websocket.disconnect":
                    update_task.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await update_task
                    return
            if update_task not in done:
                update_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await update_task
                continue
            receive_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await receive_task
            current = update_task.result()
            sequence = current.collector.sequence
            await websocket.send_json(current.model_dump(mode="json"))
            if current.collector.status == "stopped":
                await asyncio.sleep(1)
    except WebSocketDisconnect:
        return
