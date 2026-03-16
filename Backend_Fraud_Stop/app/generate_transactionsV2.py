import numpy as np
import pandas as pd
from faker import Faker
from datetime import datetime, timedelta
import random
import requests
import json
import math
import time

# Configuration initiale
fake = Faker()
base_date = datetime.now()

# Définition des opérateurs et leurs préfixes
etablissement_prefixes = {
    'Orange': ['04', '05', '06', '07', '64', '65', '66', '67', '74', '75', '76', '77'],
    'Moov': ['01', '02', '03', '60', '61', '62', '63', '70', '71', '72', '73'],
    'Telecel': ['68', '69', '78', '79'],
    'Coris': ['04', '05', '06', '07', '64', '65', '66', '67', '74', '75', '76', '77',
              '01', '02', '03', '60', '61', '62', '63', '70', '71', '72', '73',
              '68', '69', '78', '79']
}

# Locations pour les transactions
locations = [
    "Ouagadougou", "Bobo-Dioulasso", "Koudougou", "Banfora", "Ouahigouya",
    "Kaya", "Dédougou", "Fada N'gourma", "Tenkodogo", "Ziniaré"
]

# Générer des numéros de téléphone de commerçants pour différents opérateurs
def generate_merchant_numbers(num_merchants=100):
    merchant_numbers = []
    operators = list(etablissement_prefixes.keys())
    for _ in range(num_merchants):
        operator = random.choice(operators)
        prefix = random.choice(etablissement_prefixes[operator])
        phone_number = f"+226{prefix}{random.randint(0, 10**6):06d}"
        merchant_numbers.append(phone_number)
    return merchant_numbers

merchant_numbers = generate_merchant_numbers()

def generate_phone_number(operator):
    prefix = random.choice(etablissement_prefixes[operator])
    return f"+226{prefix}{random.randint(0, 10**6):06d}"

def generate_agency_phone_number():
    return f"226{random.randint(0, 10**7):07d}"

def generate_transaction_id(transaction_type, date_time):
    year = date_time.strftime('%Y')
    month = date_time.strftime('%m')
    day = date_time.strftime('%d')
    hour_minute = date_time.strftime('%H:%M')

    prefix = {
        'paiement': 'MP',
        'transfer': 'PP',
        'depot': 'CI',
        'retrait': 'CO'
    }

    return f"{prefix[transaction_type]}{year}{month}{day}.{hour_minute}.{random.randint(0, 10**8)}"

def generate_normal_transactions(num_transactions=1000, start_date=None, end_date=None):
    transactions = []

    for _ in range(num_transactions):
        operator = random.choice(list(etablissement_prefixes.keys()))
        initial_balance = random.randint(1000000, 5000000)
        amount = random.randint(1000, 500000)

        # Choisir un numéro de téléphone de commerçant avec une certaine probabilité
        if random.random() < 0.1:  # 10% de chance que ce soit un commerçant
            receiver_phone = random.choice(merchant_numbers)
            is_merchant = 1
            # Générer jusqu'à 5 transactions par jour pour les commerçants à des heures différentes
            num_daily_transactions = random.randint(1, 5)
            for i in range(num_daily_transactions):
                random_date = fake.date_time_between(start_date=start_date, end_date=end_date)
                transaction = {
                    'transaction_type': random.choice(['transfer', 'paiement', 'depot', 'retrait']),
                    'date_time': random_date + timedelta(hours=random.randint(0, 23), minutes=random.randint(0, 59)),
                    'amount': amount,
                    'operator': operator,
                    'initiator_phone': generate_phone_number(operator),
                    'receiver_phone': receiver_phone,
                    'status': 'SUCCESS',
                    'location': random.choice(locations),
                    'balance_before': initial_balance,
                    'balance_after': initial_balance - amount,
                    'is_fraud': 0,
                    'is_merchant': is_merchant,
                    'Fraud_type': ''
                }
                transaction['transaction_id'] = generate_transaction_id(
                    transaction['transaction_type'],
                    transaction['date_time']
                )
                transactions.append(transaction)
        else:
            receiver_phone = generate_phone_number(random.choice(list(etablissement_prefixes.keys())))
            is_merchant = 0
            random_date = fake.date_time_between(start_date=start_date, end_date=end_date)
            transaction = {
                'transaction_type': random.choice(['transfer', 'paiement', 'depot', 'retrait']),
                'date_time': random_date,
                'amount': amount,
                'operator': operator,
                'initiator_phone': generate_phone_number(operator),
                'receiver_phone': receiver_phone,
                'status': 'SUCCESS',
                'location': random.choice(locations),
                'balance_before': initial_balance,
                'balance_after': initial_balance - amount,
                'is_fraud': 0,
                'is_merchant': is_merchant,
                'Fraud_type': ''
            }
            transaction['transaction_id'] = generate_transaction_id(
                transaction['transaction_type'],
                transaction['date_time']
            )
            transactions.append(transaction)

    return transactions

def generate_smurfing_transactions(start_date=None, end_date=None):
    transactions = []

    smurf_operators = ['Orange', 'Moov', 'Telecel']
    smurfs = [(generate_phone_number(operator), operator) for operator in smurf_operators for _ in range(100)]

    central_accounts = [generate_phone_number('Coris') for _ in range(4)]

    days_range = (end_date - start_date).days
    fraud_start_dates = [start_date + timedelta(days=random.randint(0, days_range-5)) for _ in range(len(smurfs))]

    for (smurf_phone, smurf_operator), fraud_start in zip(smurfs, fraud_start_dates):
        initial_balance = 100000

        for day in range(20):
            transaction_date = fraud_start + timedelta(days=day, hours=random.randint(0, 23), minutes=random.randint(0, 59))

            deposit_amount = random.randint(100000, 500000)
            transaction = {
                'transaction_type': 'depot',
                'date_time': transaction_date,
                'amount': deposit_amount,
                'operator': smurf_operator,
                'initiator_phone': smurf_phone,
                'receiver_phone': smurf_phone,
                'status': 'SUCCESS',
                'location': random.choice(locations),
                'balance_before': initial_balance,
                'balance_after': initial_balance + deposit_amount,
                'is_fraud': 1,
                'is_merchant': 0,
                'Fraud_type': ''
            }

            transaction['transaction_id'] = generate_transaction_id('depot', transaction_date)
            transactions.append(transaction)
            initial_balance += deposit_amount

            for central_account in central_accounts:
                transfer_date = transaction_date + timedelta(
                    hours=random.randint(1, 3), minutes=random.randint(0, 59)
                )
                transfer_amount = random.randint(50000, 200000)

                transaction = {
                    'transaction_type': 'transfer',
                    'date_time': transfer_date,
                    'amount': transfer_amount,
                    'operator': smurf_operator,
                    'initiator_phone': smurf_phone,
                    'receiver_phone': central_account,
                    'status': 'SUCCESS',
                    'location': random.choice(locations),
                    'balance_before': initial_balance,
                    'balance_after': initial_balance - transfer_amount,
                    'is_fraud': 1,
                    'is_merchant': 0,
                    'Fraud_type': ''
                }

                transaction['transaction_id'] = generate_transaction_id('transfer', transfer_date)
                transactions.append(transaction)
                initial_balance -= transfer_amount

    return transactions

def generate_fraudsters_fraud_transactions(start_date=None, end_date=None, num_fraudsters=10):
    transactions = []

    fraudsters = {
        f'Fraudster_{i}': {
            'Orange': {'phone': generate_phone_number('Orange'), 'intermediate_numbers': [generate_phone_number('Orange') for _ in range(15)]},
            'Moov': {'phone': generate_phone_number('Moov'), 'intermediate_numbers': [generate_phone_number('Moov') for _ in range(15)]},
            'Telecel': {'phone': generate_phone_number('Telecel'), 'intermediate_numbers': [generate_phone_number('Telecel') for _ in range(15)]}
        } for i in range(num_fraudsters)
    }

    operator_amount_ranges = {
        'Orange': {'total_amount': (1000000, 2000000), 'splits': (4, 6)},
        'Moov': {'total_amount': (1200000, 1800000), 'splits': (3, 5)},
        'Telecel': {'total_amount': (1500000, 2000000), 'splits': (15, 20)}
    }

    for day in range((end_date - start_date).days):
        current_date = start_date + timedelta(days=day)

        for fraudster in fraudsters.values():
            for operator, details in operator_amount_ranges.items():
                total_amount = random.randint(details['total_amount'][0], details['total_amount'][1])
                splits = random.randint(details['splits'][0], details['splits'][1])

                split_amounts = np.random.randint(0, total_amount // splits, size=splits)
                split_amounts = split_amounts / split_amounts.sum() * total_amount
                split_amounts = split_amounts.astype(int)

                for split, split_amount in enumerate(split_amounts):
                    transaction_time = current_date + timedelta(hours=random.randint(0, 23), minutes=random.randint(0, 59))

                    intermediate_number = random.choice(fraudster[operator]['intermediate_numbers'])

                    if random.choice([True, False]):
                        initiator = generate_agency_phone_number()
                        transaction_type = 'depot'
                    else:
                        initiator = intermediate_number
                        transaction_type = 'transfer'

                    transaction = {
                        'transaction_type': transaction_type,
                        'date_time': transaction_time,
                        'amount': split_amount,
                        'operator': operator,
                        'initiator_phone': initiator,
                        'receiver_phone': fraudster[operator]['phone'],
                        'status': 'SUCCESS',
                        'location': random.choice(locations),
                        'balance_before': random.randint(500000, 2000000),
                        'balance_after': random.randint(500000, 2000000) - split_amount,
                        'is_fraud': 1,
                        'is_merchant': 0,
                        'Fraud_type': 'Aris'
                    }

                    transaction['transaction_id'] = generate_transaction_id(transaction_type, transaction_time)
                    transactions.append(transaction)

    return transactions

# Définir la période de 6 mois
end_date = datetime.now()
start_date = end_date - timedelta(days=180)

# S'assurer que les dates sont au format datetime
if isinstance(start_date, datetime):
    start_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)
if isinstance(end_date, datetime):
    end_date = end_date.replace(hour=23, minute=59, second=59, microsecond=999999)

# Générer les transactions
normal_transactions = generate_normal_transactions(80000, start_date, end_date)
fraud_transactions = generate_smurfing_transactions(start_date, end_date)
aris_fraud_transactions = generate_fraudsters_fraud_transactions(start_date, end_date, num_fraudsters=10)

# Combiner et mélanger aléatoirement toutes les transactions
all_transactions = normal_transactions + fraud_transactions + aris_fraud_transactions
random.shuffle(all_transactions)

# Convertir en DataFrame
df = pd.DataFrame(all_transactions)

# Trier par date
df = df.sort_values('date_time')

# Sauvegarder en CSV
now = datetime.now().strftime('%Y%m%d_%H%M%S')
df.to_csv(f'../others/transactions_{now}.csv', index=False)


print("Nombre total de transactions:", len(df))
print("Nombre de transactions frauduleuses:", len(df[df['is_fraud'] == 1]))
print("Nombre de transactions normales:", len(df[df['is_fraud'] == 0]))
print("Nombre de transactions de commerçants:", len(df[df['is_merchant'] == 1]))

def prepare_transaction_for_api(transaction):
    corrected = transaction.copy()
    # Assurez-vous que tous les noms de champs sont corrects
    corrected['balance_after'] = corrected.get('balance_after', corrected.get('balancce_after', 0))
    corrected['is_Fraud'] = corrected.get('is_fraud', 0)
    corrected['Fraud_Type'] = str(corrected.get('Fraud_type', corrected.get('Fraud_Type', "")))
    # Supprimer les champs inutiles
    corrected.pop('Fraud_type', None)
    corrected.pop('is_fraud', None)
    corrected.pop('balancce_after', None)
    return corrected

def clean_nan_values(transaction):
    for key, value in transaction.items():
        if isinstance(value, float) and math.isnan(value):
            transaction[key] = 0  # ou une autre valeur par défaut
        elif isinstance(value, str) and value.lower() == 'nan':
            transaction[key] = ""
    return transaction

def send_transactions_to_api(transaction, api_url="http://localhost:8000/api/predict"):
    try:
        if isinstance(transaction["date_time"], (pd.Timestamp, datetime)):
            transaction["date_time"] = transaction["date_time"].isoformat()

        transaction_cleaned = clean_nan_values(transaction)
        transaction_api = prepare_transaction_for_api(transaction_cleaned)

        print ("Sending transaction to API:", json.dumps(transaction_api, indent=2, ensure_ascii=False))

        response = requests.post(api_url, json=transaction_api)

        if response.status_code == 200:
            result = response.json()
            print("\nTransaction envoyée avec succès:")
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            print(f"Erreur API : {response.status_code} - {response.text}")
    except Exception as e:
        print(f"Erreur lors de l'envoi de la transaction: {e}")
        print("Transaction en erreur:", transaction)

    print("\nEnvoi des transactions à l'API de prédiction")

# Limitez le nombre de transactions pour le test
for tx in df.head(100).to_dict(orient='records'):
    print("Préparation de la transaction :", tx)  # Log pour vérifier la transaction
    send_transactions_to_api(tx)
    #time.sleep(30)

# toutes les transactions sont envoyées à l'API
#for i, tx in enumerate(df.to_dict(orient='records'), 1):
    #print(f"Envoi transaction #{i}")
    #send_transactions_to_api(tx)