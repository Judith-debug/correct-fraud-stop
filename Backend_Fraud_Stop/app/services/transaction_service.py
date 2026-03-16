from app.database import get_database
from datetime import datetime, timedelta
from typing import Dict, List
from bson import ObjectId

async def save_transaction(transaction_data: Dict) -> Dict:
    """Sauvegarde une transaction dans MongoDB"""
    db = get_database()
    
    transaction_data["created_at"] = datetime.utcnow()
    transaction_data["updated_at"] = datetime.utcnow()

    # Convertir la date si nécessaire
    if isinstance(transaction_data["date_time"], str):
        transaction_data["date_time"] = datetime.fromisoformat(transaction_data["date_time"].replace("Z", "+00:00"))

    result = await db.transactions.insert_one(transaction_data)
    transaction_data["_id"] = str(result.inserted_id)
    return transaction_data

async def get_transactions(limit: int = 100, skip: int = 0, filter_query: dict = None) -> List[Dict]:
    """
    Récupère les transactions récentes
    Args:
        limit: Nombre maximum de transactions à retourner
        skip: Nombre de transactions à sauter (pour la pagination)
        filter_query: Filtre MongoDB optionnel
    Returns:
        List[Dict]: Liste des transactions
    """
    db = get_database()
    
    # Utiliser le filtre s'il est fourni, sinon utiliser un filtre vide
    query = filter_query if filter_query is not None else {}
    
    transactions = []
    cursor = db.transactions.find(query)
    
    # Trier par date décroissante, appliquer la pagination
    cursor = cursor.sort("date_time", -1).skip(skip).limit(limit)
    
    async for tx in cursor:
        tx["_id"] = str(tx["_id"])  # Convertir ObjectId en string
        transactions.append(tx)
    
    return transactions

async def get_transaction_stats() -> Dict:
    """Récupère les statistiques des transactions"""
    db = get_database()
    
    pipeline = [
        {
            "$facet": {
                "total": [{"$count": "count"}],
                "amount_stats": [
                    {
                        "$group": {
                            "_id": None,
                            "total_amount": {"$sum": "$amount"},
                            "avg_amount": {"$avg": "$amount"},
                            "max_amount": {"$max": "$amount"}
                        }
                    }
                ],
                "fraud_stats": [
                    {
                        "$group": {
                            "_id": "$is_fraud",
                            "count": {"$sum": 1}
                        }
                    }
                ]
            }
        }
    ]
    
    result = await db.transactions.aggregate(pipeline).to_list(1)
    return result[0] if result else {}

