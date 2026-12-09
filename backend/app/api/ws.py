from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.notifications.manager import ws_manager
from app.security.auth import decode_access_token

router = APIRouter()


@router.websocket("/ws/notifications")
async def notifications_websocket(websocket: WebSocket, token: str = Query(...)):
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        await websocket.close(code=1008)
        return
    user_id = payload["sub"]
    await ws_manager.connect(user_id, websocket)
    try:
        while True:
            # Keep connection alive; echo ping/pong
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"event": "pong"})
    except WebSocketDisconnect:
        ws_manager.disconnect(user_id, websocket)
