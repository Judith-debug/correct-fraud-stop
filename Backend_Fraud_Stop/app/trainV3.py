import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBClassifier
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime, timedelta
import joblib

# Charger les données
print("Chargement des données...")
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

    # Ajouter des caractéristiques contextuelles dynamiques pour les commerçants
    df = df.sort_values(['receiver_phone', 'date_time'])

    def rolling_window(group, window='30D'):
        return group.set_index('date_time').rolling(window, min_periods=1).count()

    # Utiliser include_groups=False pour éviter l'avertissement
    df['merchant_transaction_count_30d'] = df.groupby('receiver_phone', group_keys=False).apply(
        lambda x: rolling_window(x, '30D')['amount'], include_groups=False).reset_index(level=0, drop=True)
    df['merchant_avg_amount_30d'] = df.groupby('receiver_phone', group_keys=False).apply(
        lambda x: rolling_window(x, '30D')['amount'].mean(), include_groups=False).reset_index(level=0, drop=True)
    df['merchant_std_amount_30d'] = df.groupby('receiver_phone', group_keys=False).apply(
        lambda x: rolling_window(x, '30D')['amount'].std(), include_groups=False).reset_index(level=0, drop=True)

    return df, label_encoders

# Prétraiter les données
print("Prétraitement des données...")
df, label_encoders = preprocess_data(df)

# Sélectionner les caractéristiques pour l'entraînement
features = [
    'amount', 'balance_before', 'balance_after', 'balance_change',
    'hour', 'day_of_week', 'day_of_month', 'month',
    'transaction_hour_sin', 'transaction_hour_cos',
    'transaction_type_encoded', 'operator_encoded',
    'status_encoded', 'location_encoded',
    'transactions_per_day', 'transactions_per_hour',
    'mean_amount_per_day', 'std_amount_per_day',
    'merchant_transaction_count_30d', 'merchant_avg_amount_30d',
    'merchant_std_amount_30d'
]

X = df[features]
y = df['is_fraud']

# Supprimer les lignes avec des valeurs NaN
X = X.dropna()
y = y[X.index]

# Division en ensembles d'entraînement et de test
print("Division des données en ensembles d'entraînement et de test...")
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

# Définir et entraîner le modèle XGBoost
print("Entraînement du modèle XGBoost...")
model = XGBClassifier(
    max_depth=5,
    learning_rate=0.1,
    n_estimators=100,
    objective='binary:logistic',
    random_state=42,
    scale_pos_weight=len(y[y==0])/len(y[y==1])  # Pour gérer le déséquilibre des classes
)
model.fit(X_train, y_train)

# Évaluer le modèle
print("\nÉvaluation du modèle...")
y_pred = model.predict(X_test)
print("\nRapport de classification :")
print(classification_report(y_test, y_pred))

# Afficher la matrice de confusion
plt.figure(figsize=(10, 8))
cm = confusion_matrix(y_test, y_pred)
sns.heatmap(cm, annot=True, fmt='d', cmap='Blues')
plt.title('Matrice de Confusion')
plt.ylabel('Vraies étiquettes')
plt.xlabel('Prédictions')
plt.savefig('confusion_matrix.png')
plt.close()

# Sauvegarder le modèle et les encodeurs
print("\nSauvegarde du modèle et des encodeurs...")
joblib.dump(model, 'fraud_detection_modelV4.joblib')
joblib.dump(label_encoders, 'label_encodersV4.joblib')

print("\nProcessus terminé ! Les fichiers suivants ont été créés :")
print("- fraud_detection_modelV4.joblib (modèle entraîné)")
print("- label_encodersV4.joblib (encodeurs pour les variables catégorielles)")
print("- confusion_matrix.png (visualisation de la matrice de confusion)")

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

    # Ajouter des caractéristiques contextuelles dynamiques pour les commerçants
    transaction_df['merchant_transaction_count_30d'] = 1  # Placeholder value
    transaction_df['merchant_avg_amount_30d'] = transaction_df['amount']  # Placeholder value
    transaction_df['merchant_std_amount_30d'] = 0  # Placeholder value

    # Faire la prédiction
    X_new = transaction_df[features]
    prediction = model.predict_proba(X_new)[0]

    return prediction[1]  # Retourne la probabilité que la transaction soit frauduleuse

# Exemple d'utilisation de la fonction de prédiction
print("\nExemple de prédiction sur une nouvelle transaction :")
example_transaction = {
    'date_time': datetime.now(),
    'transaction_type': 'transfer',
    'amount': 400000,
    'operator': 'Orange',
    'status': 'SUCCESS',
    'location': 'Ouagadougou',
    'balance_before': 500000,
    'balance_after': 100000,
    'receiver_phone': '+22670123456'
}

fraud_probability = predict_fraud(example_transaction, model, label_encoders, features)
print(f"Probabilité de fraude pour la transaction exemple : {fraud_probability:.2%}")
