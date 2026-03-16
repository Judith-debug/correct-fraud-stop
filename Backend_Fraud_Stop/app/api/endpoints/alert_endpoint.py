# app/api/endpoints/alert_endpoint.py
from fastapi import APIRouter, HTTPException
from fastapi.params import Query
from app.services.alert_service import get_alerts, update_alert_status, get_alert_stats
from app.websocket_manager import alert_manager
from datetime import datetime

router = APIRouter(prefix="/alerts")

@router.get("")  # Cette route devient /api/alerts
async def get_alerts_endpoint(
    limit: int = Query(0, description="Nombre maximal d'alertes à retourner. 0 pour aucun."),
    all: bool = Query(False, description="Si True, retourne toutes les alertes (attention : peut être lourd).")
):
    try:
        if limit == 0 and not all:
            return []  # ✅ Par défaut, retourne un tableau vide

        alerts = await get_alerts(limit if not all else None)  # None = pas de limite

        alerts = await get_alerts(limit)
        formatted_alerts = []
        
        for alert in alerts:
            formatted_alert = {
                "id": str(alert.get("_id", "")),
                "title": alert.get("title", "Alerte de fraude"),
                "description": alert.get("description", ""),
                "priority": alert.get("priority", "medium"),
                "type": alert.get("type", "fraud"),
                "timestamp": alert.get("timestamp", datetime.now().isoformat()),
                "transactionId": alert.get("transaction_id", ""),
                "user": alert.get("user", "system"),
                "amount": alert.get("amount", 0),
                "status": alert.get("status", "new"),
                "initiator_phone": alert.get("initiator_phone", ""),
                "receiver_phone": alert.get("receiver_phone", ""),
                "location": alert.get("location", "")
            }
            formatted_alerts.append(formatted_alert)
            
        return formatted_alerts
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.patch("/{alert_id}")
async def update_alert_status_endpoint(alert_id: str, status: str):
    try:
        if status not in ["new", "investigating", "resolved", "dismissed"]:
            raise HTTPException(status_code=400, detail="Statut invalide")
            
        alert = await update_alert_status(alert_id, status)
        if not alert:
            raise HTTPException(status_code=404, detail="Alerte non trouvée")
        return alert
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/stats")  # Cette route devient /api/alerts/stats
async def get_alert_stats_endpoint():
    try:
        stats_data = await get_alert_stats()
        
        return {
            "stats": {
                "critical": stats_data.get("critical", 0),
                "high": stats_data.get("high", 0),
                "medium": stats_data.get("medium", 0),
                "resolved": stats_data.get("resolved", 0)
            },
            "trends": {
                "critical": stats_data.get("critical_trend", 0),
                "high": stats_data.get("high_trend", 0),
                "medium": stats_data.get("medium_trend", 0),
                "resolved": stats_data.get("resolved_trend", 0)
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
