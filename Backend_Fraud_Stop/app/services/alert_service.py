from app.database import get_database
from datetime import datetime
from typing import Dict, Optional, List
from bson import ObjectId

async def save_alert(alert_data: Dict) -> Dict:
    from app.websocket_manager import alert_manager
    db = get_database()

    # Normaliser les clés pour éviter les incohérences
    if "transactionID" in alert_data and "transaction_id" not in alert_data:
        alert_data["transaction_id"] = alert_data.pop("transactionID")

    # Debug (à remplacer par un logger en prod)
    print("Original alert data:", alert_data)

    # Récupérer la transaction associée
    transaction = None
    if alert_data.get("transaction_id"):
        transaction = await db.transactions.find_one({"transaction_id": alert_data["transaction_id"]})
        print("Found transaction:", transaction)

    # Ajouter les timestamps
    #now = datetime.utcnow()
    #alert_data["created_at"] = now
    #alert_data["updated_at"] = now

    # Si on a trouvé la transaction, compléter les données
    if transaction:
        alert_data["receiver_phone"] = transaction.get("receiver_phone", "")
        alert_data["transaction_type"] = transaction.get("transaction_type", "")
        alert_data["location"] = transaction.get("location", "")
        alert_data["fraud_probability"] = transaction.get("fraud_probability", 0)
    
    else:
        # Si pas de transaction, mettre une valeur par défaut pour receiver_phone
        alert_data["receiver_phone"] = alert_data.get("receiver_phone", "")
        alert_data["transaction_type"] = alert_data.get("transaction_type", "")
        alert_data["location"] = alert_data.get("location", "")
        alert_data["fraud_probability"] = alert_data.get("fraud_probability", 0)

    # Sauvegarder dans MongoDB
    result = await db.alerts.insert_one(alert_data)
    alert_data["_id"] = str(result.inserted_id)

    # Préparer l'alerte pour le frontend (ici, on envoie l'alerte originale)
    alert_for_frontend = alert_data.copy()
    alert_for_frontend["id"] = alert_for_frontend.pop("_id")  # Remplacer _id par id pour le frontend

    # Debug final
    print("Alert to send to frontend:", alert_for_frontend)

    # Diffuser l'alerte originale via WebSocket
    await alert_manager.broadcast(alert_for_frontend)

    return alert_data

async def get_alerts(limit: int = 100) -> List[Dict]:
    """
    Récupère les alertes récentes
    Args:
        limit: Nombre maximum d'alertes à retourner
    Returns:
        List[Dict]: Liste des alertes
    """
    db = get_database()
    alerts = []
    async for alert in db.alerts.find().sort("created_at", -1).limit(limit):
        alert["id"] = str(alert["_id"])
        alerts.append(alert)
    return alerts

async def update_alert_status(alert_id: str, status: str) -> Optional[Dict]:
    """
    Met à jour le statut d'une alerte et diffuse la mise à jour
    Args:
        alert_id: ID de l'alerte
        status: Nouveau statut
    Returns:
        Dict: L'alerte mise à jour ou None si non trouvée
    """
    from app.websocket_manager import alert_manager
    
    db = get_database()
    update_time = datetime.utcnow()
    
    result = await db.alerts.update_one(
        {"_id": ObjectId(alert_id)},
        {"$set": {"status": status, "updated_at": update_time}}
    )
    
    if result.modified_count == 0:
        return None
        
    alert = await db.alerts.find_one({"_id": ObjectId(alert_id)})
    if alert:
        alert["id"] = str(alert["_id"])
        
        # Formater la mise à jour pour le frontend
        update_notification = {
            "type": "status_update",
            "id": str(alert["_id"]),
            "status": status,
            "timestamp": update_time.isoformat()
        }
        
        # Diffuser la mise à jour via WebSocket
        await alert_manager.broadcast(update_notification)
        
    return alert

async def get_alert_stats() -> Dict:
    """
    Récupère les statistiques des alertes
    Returns:
        Dict: Statistiques des alertes
    """
    db = get_database()
    pipeline = [
        {"$group": {
            "_id": "$status",
            "count": {"$sum": 1}
        }},
        {"$group": {
            "_id": None,
            "status_counts": {"$push": {"status": "$_id", "count": "$count"}},
            "total": {"$sum": "$count"}
        }},
        {"$project": {
            "status_counts": 1,
            "total": 1,
            "critical": {
                "$sum": {
                    "$cond": [
                        {"$eq": [{"$arrayElemAt": ["$status_counts.status", 0]}, "critical"]},
                        {"$arrayElemAt": ["$status_counts.count", 0]},
                        0
                    ]
                }
            }
        }}
    ]

    result = await db.alerts.aggregate(pipeline).to_list(1)
    stats = result[0] if result else {"total": 0, "status_counts": [], "critical": 0}

    # Compter manuellement les priorités si l'agrégation est trop complexe
    stats["critical_count"] = await db.alerts.count_documents({"priority": "High"})
    stats["medium_count"] = await db.alerts.count_documents({"priority": "Medium"})

    return stats