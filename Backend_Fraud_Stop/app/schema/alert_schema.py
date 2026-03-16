from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class TransactionInAlert(BaseModel):
    transaction_id: str
    initiator_phone: str
    amount: float

class Alert(BaseModel):
    id: str
    title: str
    description: str
    priority: str  # 'critical' ou 'high'
    type: str      # 'Fraude détectée'
    timestamp: str # Pydantic convertira automatiquement l'ISO string en datetime
    transactionId: str
    user: str
    amount: float
    status: str

class AlertCreate(BaseModel):
    pass

class Alert(Alert):
    id: str
    timestamp: datetime

    class Config:
        orm_mode = True