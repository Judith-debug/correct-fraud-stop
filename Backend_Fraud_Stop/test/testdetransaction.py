import random
import pandas as pd
from faker import Faker
from datetime import datetime, timedelta

# ================== CONFIGURATION ==================
NB_TRANSACTIONS = 100000
FRAUD_PERCENTAGE = 0.50  # 20% fraude
fake = Faker()

# Opérateurs disponibles
OPERATORS = ["Orange", "Moov", "Telecel"]

# Types de transactions
TRANSACTION_TYPES = ["Depot", "Retrait", "P2P", "Paiement", "Achat_credit"]

# Scénarios de fraude
FRAUD_SCENARIOS = {
    "Structuration": "Découpage de gros montants en plusieurs petits pour éviter détection",
    "Mule": "Un compte reçoit et transfère rapidement à plusieurs autres",
    "Multi_operateurs": "Transferts en chaîne via plusieurs opérateurs",
    "Boucle": "Montants envoyés et renvoyés pour brouiller les pistes"
}

# Montants réalistes
NORMAL_AMOUNT_RANGE = (1000, 200000)  # transactions normales
HIGH_AMOUNT = (500000, 2000000)  # gros montants suspects


# ================== FONCTIONS ==================
def generate_phone(operator):
    """Génère un numéro réaliste basé sur l'opérateur."""
    prefixes = {
        "Orange": ["070", "071", "072", "073", "074"],
        "Moov": ["050", "051", "052", "053"],
        "Telecel": ["060", "061", "062", "063"]
    }
    return random.choice(prefixes[operator]) + "".join([str(random.randint(0, 9)) for _ in range(6)])


def random_date():
    """Retourne une date/heure aléatoire dans le dernier mois."""
    start_date = datetime.now() - timedelta(days=30)
    return start_date + timedelta(seconds=random.randint(0, 30*24*3600))


def generate_normal_transaction():
    """Transaction normale aléatoire."""
    operator = random.choice(OPERATORS)
    amount = random.randint(*NORMAL_AMOUNT_RANGE)
    date_time = random_date()
    balance_before = random.randint(amount, amount + 500000)
    balance_after = balance_before - amount if random.choice(["Depot", "P2P", "Paiement"]) else balance_before + amount

    return {
        "transaction_type": random.choice(TRANSACTION_TYPES),
        "date_time": date_time.strftime("%Y-%m-%d %H:%M:%S"),
        "amount": amount,
        "operator": operator,
        "initiator_phone": generate_phone(operator),
        "receiver_phone": generate_phone(operator),
        "status": "Succès",
        "location": fake.city(),
        "balance_before": balance_before,
        "balance_after": balance_after,
        "is_Fraud": 0,
        "Fraud_Type": "None",
        "is_Merchant": random.randint(0, 1),
        "transaction_id": fake.uuid4()
    }


def generate_fraud_transaction(scenario):
    """Transaction frauduleuse selon un scénario AML."""
    if scenario == "Structuration":
        operator = random.choice(OPERATORS)
        base_amount = random.randint(*HIGH_AMOUNT)
        split_amount = base_amount // random.randint(5, 10)
        date_time = random_date()
        transactions = []
        for _ in range(random.randint(5, 10)):
            balance_before = random.randint(split_amount, split_amount + 500000)
            transactions.append({
                "transaction_type": "Depot",
                "date_time": date_time.strftime("%Y-%m-%d %H:%M:%S"),
                "amount": split_amount,
                "operator": operator,
                "initiator_phone": generate_phone(operator),
                "receiver_phone": generate_phone(operator),
                "status": "Succès",
                "location": fake.city(),
                "balance_before": balance_before,
                "balance_after": balance_before + split_amount,
                "is_Fraud": 1,
                "Fraud_Type": scenario,
                "is_Merchant": 0,
                "transaction_id": fake.uuid4()
            })
        return transactions

    elif scenario == "Mule":
        operator = random.choice(OPERATORS)
        mule_phone = generate_phone(operator)
        date_time = random_date()
        transactions = []
        for _ in range(random.randint(3, 6)):
            amount = random.randint(300000, 700000)
            balance_before = random.randint(amount, amount + 500000)
            transactions.append({
                "transaction_type": "P2P",
                "date_time": date_time.strftime("%Y-%m-%d %H:%M:%S"),
                "amount": amount,
                "operator": operator,
                "initiator_phone": mule_phone,
                "receiver_phone": generate_phone(operator),
                "status": "Succès",
                "location": fake.city(),
                "balance_before": balance_before,
                "balance_after": balance_before - amount,
                "is_Fraud": 1,
                "Fraud_Type": scenario,
                "is_Merchant": 0,
                "transaction_id": fake.uuid4()
            })
        return transactions

    elif scenario == "Multi_operateurs":
        operators = random.sample(OPERATORS, k=3)
        date_time = random_date()
        phone = generate_phone(operators[0])
        transactions = []
        for op in operators:
            amount = random.randint(400000, 900000)
            balance_before = random.randint(amount, amount + 500000)
            transactions.append({
                "transaction_type": "P2P",
                "date_time": date_time.strftime("%Y-%m-%d %H:%M:%S"),
                "amount": amount,
                "operator": op,
                "initiator_phone": phone,
                "receiver_phone": generate_phone(op),
                "status": "Succès",
                "location": fake.city(),
                "balance_before": balance_before,
                "balance_after": balance_before - amount,
                "is_Fraud": 1,
                "Fraud_Type": scenario,
                "is_Merchant": 0,
                "transaction_id": fake.uuid4()
            })
        return transactions

    elif scenario == "Boucle":
        operator = random.choice(OPERATORS)
        phone_a = generate_phone(operator)
        phone_b = generate_phone(operator)
        date_time = random_date()
        transactions = []
        for _ in range(random.randint(4, 6)):
            amount = random.randint(300000, 800000)
            balance_before = random.randint(amount, amount + 500000)
            transactions.append({
                "transaction_type": "P2P",
                "date_time": date_time.strftime("%Y-%m-%d %H:%M:%S"),
                "amount": amount,
                "operator": operator,
                "initiator_phone": phone_a,
                "receiver_phone": phone_b,
                "status": "Succès",
                "location": fake.city(),
                "balance_before": balance_before,
                "balance_after": balance_before - amount,
                "is_Fraud": 1,
                "Fraud_Type": scenario,
                "is_Merchant": 0,
                "transaction_id": fake.uuid4()
            })
            phone_a, phone_b = phone_b, phone_a  # inversion pour boucler
        return transactions


# ================== GÉNÉRATION DES DONNÉES ==================
transactions = []

# Génération normales
normal_count = int(NB_TRANSACTIONS * (1 - FRAUD_PERCENTAGE))
for _ in range(normal_count):
    transactions.append(generate_normal_transaction())

# Génération fraudes
fraud_count = NB_TRANSACTIONS - normal_count
frauds_per_scenario = fraud_count // len(FRAUD_SCENARIOS)

for scenario in FRAUD_SCENARIOS.keys():
    for _ in range(frauds_per_scenario):
        transactions.extend(generate_fraud_transaction(scenario))

# Création DataFrame et mélange
df = pd.DataFrame(transactions)
df = df.sample(frac=1).reset_index(drop=True)

# Export CSV
df.to_csv("transactions_mobile_money.csv", index=False, encoding="utf-8")
print(f"✅ {len(df)} transactions générées (dont {df['is_Fraud'].sum()} frauduleuses).")
