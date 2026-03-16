import numpy as np
import pandas as pd
from datetime import datetime
import joblib
import uuid

#charger le modèle et les encodeurs
model = joblib.load('./model_ia/fraud_detection_modelV4.joblib')
label_encoders = joblib.load('./model_ia/label_encodersV4.joblib')


#liste des feature utilisé par le modèle
features = ['amount', 'balance_before', 'balance_after', 'balance_change',
    'hour', 'day_of_week', 'day_of_month', 'month',
    'transaction_hour_sin', 'transaction_hour_cos',
    'transaction_type_encoded', 'operator_encoded',
    'status_encoded', 'location_encoded',
    'transactions_per_day', 'transactions_per_hour',
    'mean_amount_per_day', 'std_amount_per_day',
    'merchant_transaction_count_30d', 'merchant_avg_amount_30d',
    'merchant_std_amount_30d'
    ]

def predict_fraud(new_transaction: dict) -> float:
    # Convertire le dataFrame
    transaction_df = pd.DataFrame([new_transaction])
    transaction_df['date_time'] = pd.to_datetime(transaction_df['date_time'])


    # Extraire les caractéristiques temporelles
    transaction_df['hour'] = transaction_df['date_time'].dt.hour
    transaction_df['day_of_week'] = transaction_df['date_time'].dt.dayofweek
    transaction_df['day_of_month'] = transaction_df['date_time'].dt.day
    transaction_df['month'] = transaction_df['date_time'].dt.month

     # Encoder les variables catégorielles
    for column, encoder in label_encoders.items():
        if column in transaction_df.columns:
            transaction_df[column + '_encoded'] = encoder.transform(transaction_df[column])
        else:
            transaction_df[column + '_encoded'] = 0  # valeur par défaut

    # Caractéristiques supplémentaires
    transaction_df['balance_change'] = transaction_df['balance_after'] - transaction_df['balance_before']
    transaction_df['transaction_hour_sin'] = np.sin(2 * np.pi * transaction_df['hour'] / 24)
    transaction_df['transaction_hour_cos'] = np.cos(2 * np.pi * transaction_df['hour'] / 24)

    # Valeurs par défaut pour les variables contextuelles
    transaction_df['transactions_per_day'] = 1
    transaction_df['transactions_per_hour'] = 1
    transaction_df['mean_amount_per_day'] = transaction_df['amount']
    transaction_df['std_amount_per_day'] = 0
    transaction_df['merchant_transaction_count_30d'] = 1
    transaction_df['merchant_avg_amount_30d'] = transaction_df['amount']
    transaction_df['merchant_std_amount_30d'] = 0

    # Sélectionner les features et prédire
    X_new = transaction_df[features]
    prediction = model.predict_proba(X_new)[0]

    return float(prediction[1])

def create_alert(transaction_data: dict, prediction: float) -> dict: 
    if prediction > 0.5:
        return{
            "id": str(uuid.uuid4()),
            "title": "Fraud Alert",
            "description": f"Transaction suspecte dont le montant est de {transaction_data['amount']}",
            "priority": "High" if prediction > 0.75 else "Medium",
            "type": "Fraud de blanchiment d'argent",
            "date_time": f"{transaction_data['date_time']}",
            "transactionID": transaction_data['transaction_id'],
            "initiator_phone": transaction_data['initiator_phone'],
            "amount": transaction_data['amount'],
            "status": "new",
        }
    return None

