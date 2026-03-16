import pandas as pd
import numpy as np
from sklearn.preprocessing import LabelEncoder
import joblib
from datetime import datetime

# Charger les données
df = pd.read_csv('transactions_with_fraud.csv')

# Prétraitement des données
def preprocess_data(df):
    # Convertir la date_time en datetime
    df['date_time'] = pd.to_datetime(df['date_time'])

    # Extraire des caractéristiques temporelles
    df['hour'] = df['date_time'].dt.hour
    df['day_of_week'] = df['date_time'].dt.dayofweek
    df['day_of_month'] = df['date_time'].dt.day
    df['month'] = df['date_time'].dt.month

    # Encoder les variables catégorielles
    categorical_columns = ['transaction_type', 'operator', 'status', 'location']
    label_encoders = {}

    for column in categorical_columns:
        label_encoders[column] = LabelEncoder()
        df[column + '_encoded'] = label_encoders[column].fit_transform(df[column])

    # Créer des caractéristiques supplémentaires
    df['balance_change'] = df['balance_after'] - df['balance_before']
    df['transaction_hour_sin'] = np.sin(2 * np.pi * df['hour'] / 24)
    df['transaction_hour_cos'] = np.cos(2 * np.pi * df['hour'] / 24)

    # Ajouter des caractéristiques spécifiques pour capturer les comportements de fraude
    df['transactions_per_day'] = df.groupby('day_of_month')['day_of_month'].transform('count')
    df['transactions_per_hour'] = df.groupby('hour')['hour'].transform('count')
    df['mean_amount_per_day'] = df.groupby('day_of_month')['amount'].transform('mean')
    df['std_amount_per_day'] = df.groupby('day_of_month')['amount'].transform('std')

    return df, label_encoders

# Prétraiter les données
df, label_encoders = preprocess_data(df)

# Sélectionner les caractéristiques pour l'entraînement
features = [
    'amount', 'balance_before', 'balance_after', 'balance_change',
    'hour', 'day_of_week', 'day_of_month', 'month',
    'transaction_hour_sin', 'transaction_hour_cos',
    'transaction_type_encoded', 'operator_encoded',
    'status_encoded', 'location_encoded',
    'transactions_per_day', 'transactions_per_hour',
    'mean_amount_per_day', 'std_amount_per_day'
]

# Charger le modèle entraîné
model = joblib.load('fraud_detection_modelV2.joblib')

# Fonction pour faire des prédictions sur de nouvelles transactions
def predict_fraud(new_transaction, model, label_encoders, features):
    # Prétraitement de la nouvelle transaction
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

    # Créer les caractéristiques supplémentaires
    transaction_df['balance_change'] = transaction_df['balance_after'] - transaction_df['balance_before']
    transaction_df['transaction_hour_sin'] = np.sin(2 * np.pi * transaction_df['hour'] / 24)
    transaction_df['transaction_hour_cos'] = np.cos(2 * np.pi * transaction_df['hour'] / 24)

    # Ajouter des caractéristiques spécifiques pour capturer les comportements de fraude
    transaction_df['transactions_per_day'] = 1  # Placeholder value
    transaction_df['transactions_per_hour'] = 1  # Placeholder value
    transaction_df['mean_amount_per_day'] = transaction_df['amount']  # Placeholder value
    transaction_df['std_amount_per_day'] = 0  # Placeholder value

    # Faire la prédiction
    X_new = transaction_df[features]
    prediction = model.predict_proba(X_new)[0]

    return prediction[1]  # Retourne la probabilité que la transaction soit frauduleuse

# Extraire les 500 premières transactions
first_500_transactions = df.head(500).to_dict('records')

# Tester la fonction de prédiction sur les 500 premières transactions
fraud_probabilities = []
for transaction in first_500_transactions:
    fraud_probability = predict_fraud(transaction, model, label_encoders, features)
    fraud_probabilities.append(fraud_probability)

# Afficher les résultats
for i, prob in enumerate(fraud_probabilities):
    print(f"Transaction {i + 1}: Probabilité de fraude = {prob:.2%}")
