from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional

class Transaction(BaseModel):
    transaction_type: str
    date_time: datetime
    amount: float 
    operator: str
    initiator_phone: str
    receiver_phone: str
    status: str
    location: str
    balance_before: float
    balance_after: float
    is_fraud: int = Field(..., alias="is_Fraud")
    is_merchant: int
    transaction_id: str
    Fraud_type: Optional[str] = Field(None, alias="Fraud_Type")

    class Config:
        allow_population_by_alias = True
