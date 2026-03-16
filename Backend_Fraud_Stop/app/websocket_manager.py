from fastapi import WebSocket
from typing import List, Dict
from fastapi.websockets import WebSocketState

class WebSocketManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"🔌 Nouvelle connexion. Total: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            print(f"🔴 Connexion fermée. Total: {len(self.active_connections)}")

    async def broadcast(self, data: Dict):
        for connection in self.active_connections[:]:
            try:
                if connection.client_state == WebSocketState.CONNECTED:
                    await connection.send_json(data)
                else:
                    self.disconnect(connection)
            except Exception as e:
                print(f"⚠️ Erreur: {e}")
                self.disconnect(connection)

# Instances globales
transaction_manager = WebSocketManager()  # Pour les transactions
alert_manager = WebSocketManager()        # Pour les alertes
