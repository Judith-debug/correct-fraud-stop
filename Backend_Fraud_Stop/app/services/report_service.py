from datetime import datetime, date, timedelta
from typing import List, Dict, Optional, Any
from app.database import get_database
import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorGridFSBucket
import os
import tempfile

async def get_daily_fraud_reports(
    report_data: Optional[date] = None,
    location: Optional[str] = None,
    fraud_status: Optional[int] = 1
) -> List[Dict]:
    """
    Récupère les rapports de fraude pour une journée donnée.
    """
    db = get_database()
    if report_data is None:
        report_data = date.today()

    start_of_day = datetime(report_data.year, report_data.month, report_data.day, 0, 0, 0)
    end_of_day = datetime(report_data.year, report_data.month, report_data.day, 23, 59, 59)

    query = {
        "date_time": {
            "$gte": start_of_day,
            "$lte": end_of_day
        },
        "is_Fraud": fraud_status
    }

    if location:
        query["location"] = location

    transactions = await db.transactions.find(query).to_list(length=None)

    for tx in transactions:
        tx["_id"] = str(tx["_id"])
        tx["fraud_probability"] = round(tx.get("fraud_probability", 0), 4)

    return transactions

async def generate_daily_excel_report(data: List[Dict], output_path: str, report_data: date) -> str:
    """
    Génère un rapport Excel journalier.
    """
    df = pd.DataFrame([{
        "ID Transaction": tx.get("transaction_id", ""),
        "Date/Heure": tx.get("date_time", ""),
        "Type": tx.get("transaction_type", ""),
        "Montant": tx.get("amount", 0),
        "Opérateur": tx.get("operator", ""),
        "Téléphone Initiateur": tx.get("initiator_phone", ""),
        "Téléphone Récepteur": tx.get("receiver_phone", ""),
        "Lieu": tx.get("location", ""),
        "Solde Avant": tx.get("balance_before", 0),
        "Solde Après": tx.get("balance_after", 0),
        "Probabilité de Fraude": tx.get("fraud_probability", 0),
        "Est une Fraude": "Oui" if tx.get("is_Fraud", 0) == 1 else "Non",
        "Type de Fraude": tx.get("Fraud_Type", "Inconnu")
    } for tx in data])

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=f"Rapport {report_data.isoformat()}")

    return output_path

async def generate_daily_pdf_report(data: List[Dict], output_path: str, report_data: date) -> Dict[str, str]:
    """
    Génère un rapport PDF journalier et l'enregistre dans GridFS.
    """
    doc = SimpleDocTemplate(output_path, pagesize=letter)
    elements = []
    styles = getSampleStyleSheet()
    title = Paragraph(f"Rapport Journalier des Transactions - {report_data.isoformat()}", styles["Title"])
    elements.append(title)

    # Préparation des données pour le tableau
    table_data = [
        ["ID", "Date/Heure", "Type", "Montant", "Opérateur", "Lieu", "Probabilité de Fraude", "Est une Fraude"]
    ]

    for tx in data:
        table_data.append([
            tx.get("transaction_id", ""),
            tx.get("date_time", "").strftime("%Y-%m-%d %H:%M:%S") if isinstance(tx.get("date_time"), datetime) else tx.get("date_time", ""),
            tx.get("transaction_type", ""),
            str(tx.get("amount", 0)),
            tx.get("operator", ""),
            tx.get("location", ""),
            str(round(tx.get("fraud_probability", 0), 4)),
            "Oui" if tx.get("is_Fraud", 0) == 1 else "Non"
        ])

    table = Table(table_data)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
        ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
    ]))
    elements.append(table)
    doc.build(elements)

    # Sauvegarde dans GridFS
    db = get_database()
    fs = AsyncIOMotorGridFSBucket(db)

    try:
        with open(output_path, "rb") as f:
            file_id = await fs.upload_from_stream(
                filename=f"rapport_{report_data.isoformat()}.pdf",
                source=f,
                metadata={"report_date": report_data.isoformat(), "created_at": datetime.now()}
            )
        print(f"Rapport PDF enregistré dans GridFS avec l'ID : {file_id}")
        return {"output_path": output_path, "file_id": str(file_id)}
    except Exception as e:
        print(f"Erreur lors de l'enregistrement du rapport PDF dans GridFS : {e}")
        raise

async def get_fraud_statistics() -> Dict:
    """
    Récupère les statistiques des fraudes.
    """
    db = get_database()
    pipeline = [
        {
            "$match": {
                "date_time": {
                    "$gte": datetime.combine(date.today(), datetime.min.time()),
                    "$lte": datetime.combine(date.today(), datetime.max.time())
                }
            }
        },
        {
            "$facet": {
                "total_transactions": [{"$count": "count"}],
                "total_amount": [
                    {
                        "$group": {
                            "_id": None,
                            "total": {"$sum": "$amount"}
                        }
                    }
                ],
                "fraud_stats": [
                    {
                        "$group": {
                            "_id": "$is_Fraud",
                            "count": {"$sum": 1},
                            "total_amount": {"$sum": "$amount"}
                        }
                    }
                ],
                "fraud_types": [
                    {
                        "$match": {"is_Fraud": 1}
                    },
                    {
                        "$group": {
                            "_id": "$Fraud_Type",
                            "count": {"$sum": 1}
                        }
                    }
                ]
            }
        }
    ]

    result = await db.transactions.aggregate(pipeline).to_list(1)
    stats = result[0] if result else {}

    return {
        "total_transactions": stats.get("total_transactions", [{}])[0].get("count", 0) if stats.get("total_transactions") else 0,
        "total_amount": stats.get("total_amount", [{}])[0].get("total", 0) if stats.get("total_amount") else 0,
        "fraud_count": next((item["count"] for item in stats.get("fraud_stats", []) if item["_id"] == 1), 0),
        "non_fraud_count": next((item["count"] for item in stats.get("fraud_stats", []) if item["_id"] == 0), 0),
        "fraud_amount": next((item["total_amount"] for item in stats.get("fraud_stats", []) if item["_id"] == 1), 0),
        "fraud_types": {item["_id"]: item["count"] for item in stats.get("fraud_types", []) if item["_id"]}
    }

async def create_fraud_report(report_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Enregistre un rapport de fraude dans la collection 'fraud_reports'.
    """
    db = get_database()
    report_data.update({
        "created_at": datetime.now(),
        "updated_at": datetime.now(),
        "status": report_data.get("status", "pending"),
    })
    result = await db.fraud_reports.insert_one(report_data)
    inserted_report = await db.fraud_reports.find_one({"_id": result.inserted_id})
    inserted_report["_id"] = str(inserted_report["_id"])
    return inserted_report

async def get_reports_count() -> int:
    """
    Récupère le nombre total de rapports dans 'fraud_reports'.
    """
    db = get_database()
    return await db.fraud_reports.count_documents({})

async def get_all_reports() -> List[Dict[str, Any]]:
    """
    Récupère tous les rapports de la collection 'fraud_reports'.
    """
    db = get_database()
    reports = []
    async for report in db.fraud_reports.find():
        report["_id"] = str(report["_id"])
        reports.append(report)
    return reports

async def get_fraud_report_by_id(report_id: str) -> Optional[Dict[str, Any]]:
    """
    Récupère un rapport par son ID.
    """
    db = get_database()
    report = await db.fraud_reports.find_one({"_id": ObjectId(report_id)})
    if report:
        report["_id"] = str(report["_id"])
    return report
