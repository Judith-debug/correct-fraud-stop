# app/api/router.py
from fastapi import APIRouter
from app.api.endpoints import transaction_endpoint, alert_endpoint, stats_endpoint

api_router = APIRouter()

api_router.include_router(
    transaction_endpoint.router, 
    prefix="/api", # Changé pour inclure le préfixe /api
    tags=["transactions"]
)

api_router.include_router(
    alert_endpoint.router, 
    prefix="/api/alerts", 
    tags=["alerts"]
)

api_router.include_router(
    stats_endpoint.router, 
    prefix="/api/stats", 
    tags=["stats"]
)
