# app/api/endpoints/stats.py
from fastapi import APIRouter
from app.services.transaction_service import get_transaction_stats
from app.services.alert_service import get_alert_stats

router = APIRouter()

@router.get("/transactions")
async def get_transaction_stats_endpoint():
    return await get_transaction_stats()

@router.get("/alerts")
async def get_alert_stats_endpoint():
    return await get_alert_stats()
