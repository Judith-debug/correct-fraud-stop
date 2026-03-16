# api/endpoints/report_endpoint.py
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from datetime import date
from pydantic import BaseModel
from typing import Optional
from typing import List, Dict


from app.services.report_service import (
    get_daily_fraud_reports,
    generate_daily_excel_report,
    generate_daily_pdf_report,
    get_fraud_statistics,
    create_fraud_report,
    get_reports_count,
    get_all_reports,
    get_fraud_report_by_id
)
import os

class FraudReportCreate(BaseModel):
    fraud_type: str
    amount: float
    description: Optional[str] = None
    location: Optional[str] = None
    status: Optional[str] = "pending"
    risk_score: Optional[int] = 0

class FraudReportResponse(FraudReportCreate):
    id: str
    created_at: date
    updated_at: date


router = APIRouter(prefix="/reports", tags=["reports"])

@router.get("/daily")
async def get_daily_reports(
    report_data: date = Query(default=None, description="Date du rapport (format: YYYY-MM-DD)"),
    location: str = Query(default=None, description="Filtrer par lieu (ex: Kaya)"),
    fraud_status: int = Query(default=1, description="1 pour les fraudes, 0 pour les non-fraudes")
):
    """
    Récupère les rapports de fraude pour une journée donnée.
    """
    reports = await get_daily_fraud_reports(report_data, location, fraud_status)
    return {"reports": reports}

@router.get("/daily/export/excel")
async def export_daily_report_excel(
    report_data: date = Query(default=None, description="Date du rapport (format: YYYY-MM-DD)"),
    location: str = Query(default=None, description="Filtrer par lieu (ex: Kaya)"),
    fraud_status: int = Query(default=1, description="1 pour les fraudes, 0 pour les non-fraudes")
):
    """
    Exporte les rapports de fraude au format Excel.
    """
    reports = await get_daily_fraud_reports(report_data, location, fraud_status)
    output_path = f"daily_fraud_report_{report_data or date.today().isoformat()}.xlsx"
    await generate_daily_excel_report(reports, output_path, report_data or date.today())
    return FileResponse(output_path, filename=output_path)

@router.get("/daily/export/pdf")
async def export_daily_report_pdf(
    report_data: date = Query(default=None, description="Date du rapport (format: YYYY-MM-DD)"),
    location: str = Query(default=None, description="Filtrer par lieu (ex: Kaya)"),
    fraud_status: int = Query(default=1, description="1 pour les fraudes, 0 pour les non-fraudes")
):
    """
    Exporte les rapports de fraude au format PDF.
    """
    reports = await get_daily_fraud_reports(report_data, location, fraud_status)
    output_path = f"daily_fraud_report_{report_data or date.today().isoformat()}.pdf"
    await generate_daily_pdf_report(reports, output_path, report_data or date.today())
    return FileResponse(output_path, filename=output_path)

@router.get("/statistics")
async def get_statistics():
    """
    Récupère les statistiques des fraudes.
    """
    stats = await get_fraud_statistics()
    return stats

# Endpoint pour créer un rapport
@router.post("/", response_model=FraudReportResponse)
async def create_report(report: FraudReportCreate):
    """
    Enregistre un nouveau rapport de fraude dans 'fraud_reports'.
    """
    report_data = report.dict()
    inserted_report = await create_fraud_report(report_data)
    return inserted_report

# Endpoint pour récupérer le nombre total de rapports
@router.get("/count")
async def get_reports_count_endpoint():
    """
    Récupère le nombre total de rapports dans 'fraud_reports'.
    """
    count = await get_reports_count()
    return {"totalFraudReports": count}

# Endpoint pour récupérer tous les rapports
@router.get("/", response_model=List[FraudReportResponse])
async def get_all_reports_endpoint():
    """
    Récupère tous les rapports de 'fraud_reports'.
    """
    reports = await get_all_reports()
    return reports

# Endpoint pour récupérer un rapport par ID
@router.get("/{report_id}", response_model=FraudReportResponse)
async def get_report_by_id(report_id: str):
    """
    Récupère un rapport par son ID.
    """
    report = await get_fraud_report_by_id(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Rapport non trouvé")
    return report


