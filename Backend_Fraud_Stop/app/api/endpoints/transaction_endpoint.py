# app/api/endpoints/transaction_endpoint.py
from fastapi import APIRouter, Request, HTTPException
from app.services.transaction_service import save_transaction, get_transactions
from app.services.alert_service import save_alert
from app.fraud_predictor import predict_fraud, create_alert
from app.database import get_database
from app.websocket_manager import transaction_manager
from typing import List
from datetime import datetime

router = APIRouter()

@router.post("/predict")
async def predict_transaction(request: Request):
    try:
        transaction_data = await request.json()

        # Prédire la fraude
        prediction = predict_fraud(transaction_data)
        transaction_data["fraud_probability"] = prediction
        transaction_data["is_fraud"] = int(prediction > 0.5)

        # Sauvegarder la transaction dans MongoDB
        saved_transaction = await save_transaction(transaction_data)

        # Formater la transaction pour le frontend
        formatted_tx = {
            "transaction_type": saved_transaction.get("transaction_type", ""),
            "date_time": saved_transaction.get("timestamp", datetime.now().isoformat()),
            "amount": saved_transaction.get("amount", 0),
            "operator": saved_transaction.get("operator", ""),
            "initiator_phone": saved_transaction.get("initiator_phone", ""),
            "receiver_phone": saved_transaction.get("receiver_phone", ""),
            "status": saved_transaction.get("status", "SUCCESS"),
            "location": saved_transaction.get("location", ""),
            "balance_before": saved_transaction.get("balance_before", 0),
            "balance_after": saved_transaction.get("balance_after", 0),
            "is_fraud": int(prediction > 0.5),
            "is_merchant": saved_transaction.get("is_merchant", 0),
            "transaction_id": saved_transaction.get("transaction_id", ""),
            "fraud_type": saved_transaction.get("fraud_type", None),
            "fraud_probability": prediction
        }

        # Envoyer la transaction aux clients WebSocket connectés
        await transaction_manager.broadcast(formatted_tx)

        # Créer une alerte si fraude détectée
        if prediction > 0.5:
            alert = create_alert(transaction_data, prediction)
            if alert:
                await save_alert(alert)

        return {
            "transaction_id": saved_transaction["transaction_id"],
            "is_fraud": prediction > 0.5,
            "fraud_probability": prediction,
            "message": "Transaction traitée avec succès"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/transactions")
async def list_transactions(
    limit: int = 100,
    skip: int = 0,
    since: str = None
):
    """
    Récupère les transactions récentes avec tous les détails
    Args:
        limit: Nombre maximum de transactions à retourner
        skip: Nombre de transactions à sauter (pour la pagination)
        since: Timestamp ISO pour ne récupérer que les transactions plus récentes
    Returns:
        Dict: Transactions et métadonnées de pagination
    """
    # Créer le filtre pour les transactions
    filter_query = {}
    if since:
        try:
            since_date = datetime.fromisoformat(since.replace('Z', '+00:00'))
            filter_query["timestamp"] = {"$gt": since_date}
        except (ValueError, TypeError):
            pass

    # Récupérer le total avant la pagination
    total_count = await get_database().transactions.count_documents(filter_query)
    
    # Récupérer les transactions avec pagination
    transactions = await get_transactions(limit=limit, skip=skip, filter_query=filter_query)
    
    # Formater les transactions
    formatted_transactions = []
    last_timestamp = None
    
    for tx in transactions:
        formatted_tx = {
            "transaction_type": tx.get("transaction_type", ""),
            "date_time": tx.get("timestamp", datetime.now().isoformat()),
            "amount": tx.get("amount", 0),
            "operator": tx.get("operator", ""),
            "initiator_phone": tx.get("initiator_phone", ""),
            "receiver_phone": tx.get("receiver_phone", ""),
            "status": tx.get("status", "SUCCESS"),
            "location": tx.get("location", ""),
            "balance_before": tx.get("balance_before", 0),
            "balance_after": tx.get("balance_after", 0),
            "is_fraud": 1 if tx.get("is_fraud", False) else 0,
            "is_merchant": tx.get("is_merchant", 0),
            "transaction_id": tx.get("transaction_id", ""),
            "fraud_type": tx.get("fraud_type", None),
            "fraud_probability": tx.get("fraud_probability", 0)
        }
        formatted_transactions.append(formatted_tx)
        last_timestamp = tx.get("timestamp")
    
    return {
        "transactions": formatted_transactions,
        "metadata": {
            "total": total_count,
            "limit": limit,
            "skip": skip,
            "has_more": (skip + limit) < total_count,
            "last_timestamp": last_timestamp
        }
    }

@router.get("/stats/transactions")
async def get_transaction_stats():
    """
    Récupère les statistiques des transactions
    """
    transactions = await get_transactions(1000)  # Prendre les 1000 dernières transactions pour les stats
    
    total_transactions = len(transactions)
    total_volume = sum(tx.get("amount", 0) for tx in transactions)
    fraudulent_transactions = sum(1 for tx in transactions if tx.get("is_fraud", False))
    success_transactions = sum(1 for tx in transactions if tx.get("status") == "SUCCESS")
    
    return {
        "total_transactions": total_transactions,
        "total_volume": total_volume,
        "fraudulent_transactions": fraudulent_transactions,
        "success_rate": (success_transactions / total_transactions * 100) if total_transactions > 0 else 0
    }
