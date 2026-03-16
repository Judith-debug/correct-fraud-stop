from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from app.api.endpoints import transaction_endpoint, alert_endpoint
from app.database import connect_to_mongo, close_mongo_connection
from app.websocket_manager import transaction_manager, alert_manager
from app.api.endpoints import report_endpoint 
from app.api.endpoints import user_endpoint
app.include_router(user_endpoint.router, prefix="/api")
app = FastAPI()

# Configuration CORS pour permettre les requêtes depuis le frontend Vue.js
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inclusion des routers existants
app.include_router(transaction_endpoint.router, prefix="/api")
app.include_router(alert_endpoint.router, prefix="/api")

# Ajout du router pour les rapports
app.include_router(report_endpoint.router, prefix="/api")

# Connexion à MongoDB au démarrage
@app.on_event("startup")
async def startup_db_client():
    await connect_to_mongo()

# Fermeture de la connexion à MongoDB à l'arrêt
@app.on_event("shutdown")
async def shutdown_db_client():
    await close_mongo_connection()

# WebSocket pour les transactions
@app.websocket("/ws/transactions")
async def transaction_websocket_endpoint(websocket: WebSocket):
    await transaction_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except:
        transaction_manager.disconnect(websocket)

# WebSocket pour les alertes
@app.websocket("/ws/alerts")
async def alert_websocket_endpoint(websocket: WebSocket):
    await alert_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except:
        alert_manager.disconnect(websocket)

@app.get("/")
async def root():
    return {"message": "API de prédiction de fraude en cours d'exécution"}
