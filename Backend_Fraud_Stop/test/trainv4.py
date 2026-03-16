# trainv4_fixed.py
import os
import random
import time
import math
from datetime import datetime, timedelta

import pandas as pd
import numpy as np
import networkx as nx
import community as community_louvain
from faker import Faker
import requests
import joblib

from sklearn.preprocessing import OrdinalEncoder
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier
from sklearn.metrics import classification_report, confusion_matrix, roc_auc_score

# ----------------- CONFIG -----------------
API_URL = "http://127.0.0.1:8000/predict"   # change si besoin
CSV_INPUT = "transactions_with_fraud.csv"   # si tu as un CSV local, sinon on génère
OUTPUT_CSV = f"transactions_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
TOTAL_TO_GENERATE_IF_NO_CSV = 2000
FRAUD_RATIO = 0.20
SEED = 42
random.seed(SEED)
np.random.seed(SEED)
fake = Faker()

# ----------------- Helpers (téléphones/opérateurs) -----------------
etablissement_prefixes = {
    'Orange': ['04', '05', '06', '07', '64', '65', '66', '67', '74', '75', '76', '77'],
    'Moov': ['01', '02', '03', '60', '61', '62', '63', '70', '71', '72', '73'],
    'Telecel': ['68', '69', '78', '79'],
    'Coris': ['04', '05', '06', '07', '64', '65', '66', '67', '74', '75', '76', '77',
              '01', '02', '03', '60', '61', '62', '63', '70', '71', '72', '73',
              '68', '69', '78', '79']
}
locations = ["Ouagadougou","Bobo-Dioulasso","Koudougou","Banfora","Ouahigouya","Kaya","Dédougou","Fada N'gourma","Tenkodogo","Ziniaré"]

def gen_phone(operator):
    prefix = random.choice(etablissement_prefixes[operator])
    return f"+226{prefix}{random.randint(0, 10**6):06d}"

def gen_agency_phone():
    return f"+226{random.randint(1000000,9999999)}"

def tx_id(prefix, dt):
    return f"{prefix}{dt.strftime('%Y%m%d%H%M%S')}{random.randint(1000,9999)}"

# ----------------- Data generation fallback (if no CSV) -----------------
def generate_transactions(total=2000, fraud_ratio=0.2):
    transactions = []
    operators = list(etablissement_prefixes.keys())
    normal_count = int(total * (1 - fraud_ratio))
    fraud_count = total - normal_count

    # Normals
    for _ in range(normal_count):
        op = random.choice(operators)
        dt = fake.date_time_between(start_date='-180d', end_date='now')
        amt = random.randint(1000, 200000)
        initiator = gen_phone(op)
        receiver = gen_phone(random.choice(operators))
        tx = {
            'transaction_type': random.choice(['transfer','paiement','depot','retrait']),
            'date_time': dt,
            'amount': amt,
            'operator': op,
            'initiator_phone': initiator,
            'receiver_phone': receiver,
            'status': 'SUCCESS',
            'location': random.choice(locations),
            'balance_before': random.randint(amt, amt+500000),
            'balance_after': None,
            'is_fraud': 0,
            'Fraud_Type': '',
            'is_merchant': 0,
            'transaction_id': tx_id('TX', dt)
        }
        tx['balance_after'] = tx['balance_before'] - amt if tx['transaction_type'] != 'depot' else tx['balance_before'] + amt
        transactions.append(tx)

    # Frauds: simple structuring + multi-operator + layering patterns
    # We'll create fraud clusters (same "actor" using multiple numbers)
    fraud_actors = []
    for i in range(max(3, fraud_count//10)):
        # each actor has 2-4 linked numbers across operators
        linked = []
        ops_sample = random.sample(operators, k=min(3,len(operators)))
        for op in ops_sample:
            linked.append(gen_phone(op))
        fraud_actors.append(linked)

    per_actor_tx = max(1, fraud_count // len(fraud_actors))
    for linked in fraud_actors:
        # create sequences of transfers among linked numbers
        for _ in range(per_actor_tx):
            base_time = fake.date_time_between(start_date='-30d', end_date='now')
            # deposit in first number
            amt = random.randint(500000, 1500000)
            tx = {
                'transaction_type':'depot',
                'date_time': base_time,
                'amount': amt,
                'operator': None,  # we'll set per number
                'initiator_phone': gen_agency_phone(),
                'receiver_phone': linked[0],
                'status':'SUCCESS',
                'location': random.choice(locations),
                'balance_before': random.randint(amt, amt+500000),
                'balance_after': None,
                'is_fraud':1,
                'Fraud_Type':'multi_operator_sequence',
                'is_merchant':0,
                'transaction_id': tx_id('DP', base_time)
            }
            tx['operator'] = [op for op in etablissement_prefixes][0]  # dummy, not used
            tx['balance_after'] = tx['balance_before'] + amt
            transactions.append(tx)

            # chain transfers across linked numbers
            ttime = base_time
            for i in range(len(linked)-1):
                ttime = ttime + timedelta(minutes=random.randint(1,60))
                amt_transfer = int(amt * (0.8 - 0.1*i))  # slightly decreasing
                tx2 = {
                    'transaction_type':'transfer',
                    'date_time': ttime,
                    'amount': amt_transfer,
                    'operator': random.choice(list(etablissement_prefixes.keys())),
                    'initiator_phone': linked[i],
                    'receiver_phone': linked[i+1],
                    'status':'SUCCESS',
                    'location': random.choice(locations),
                    'balance_before': random.randint(amt_transfer, amt_transfer+500000),
                    'balance_after': None,
                    'is_fraud':1,
                    'Fraud_Type':'multi_operator_sequence',
                    'is_merchant':0,
                    'transaction_id': tx_id('TF', ttime)
                }
                tx2['balance_after'] = tx2['balance_before'] - amt_transfer
                transactions.append(tx2)

            # optionally round-trip back to first
            if random.random() < 0.5:
                ttime = ttime + timedelta(minutes=random.randint(1,120))
                amt_rt = random.randint(100000, int(amt*0.6))
                tx_rt = {
                    'transaction_type':'transfer',
                    'date_time': ttime,
                    'amount': amt_rt,
                    'operator': random.choice(list(etablissement_prefixes.keys())),
                    'initiator_phone': linked[-1],
                    'receiver_phone': linked[0],
                    'status':'SUCCESS',
                    'location': random.choice(locations),
                    'balance_before': random.randint(amt_rt, amt_rt+500000),
                    'balance_after': None,
                    'is_fraud':1,
                    'Fraud_Type':'round_trip',
                    'is_merchant':0,
                    'transaction_id': tx_id('RT', ttime)
                }
                tx_rt['balance_after'] = tx_rt['balance_before'] - amt_rt
                transactions.append(tx_rt)

    # shuffle
    random.shuffle(transactions)
    return pd.DataFrame(transactions)

# ----------------- Load or generate dataset -----------------
if os.path.exists(CSV_INPUT):
    print(f"Chargement du CSV '{CSV_INPUT}'...")
    df = pd.read_csv(CSV_INPUT)
else:
    print("Aucun CSV trouvé -> génération synthétique...")
    df = generate_transactions(total=TOTAL_TO_GENERATE_IF_NO_CSV, fraud_ratio=FRAUD_RATIO)

# ----------------- Normalize column names (is_fraud) -----------------
if 'is_Fraud' in df.columns and 'is_fraud' not in df.columns:
    df['is_fraud'] = df['is_Fraud']
elif 'is_fraud' not in df.columns:
    # If neither exists, create with zeros
    df['is_fraud'] = 0

# make sure date parsing
if not np.issubdtype(df['date_time'].dtype, np.datetime64):
    df['date_time'] = pd.to_datetime(df['date_time'])

# ----------------- Build transaction graph -----------------
print("Construction du graphe transactionnel...")
G = nx.DiGraph()
for _, r in df.iterrows():
    a = r.get('initiator_phone')
    b = r.get('receiver_phone')
    amt = r.get('amount', 0) if not pd.isna(r.get('amount', 0)) else 0
    if pd.isna(a) or pd.isna(b):
        continue
    if G.has_edge(a,b):
        G[a][b]['weight'] += float(amt)
        G[a][b]['count'] += 1
    else:
        G.add_edge(a,b, weight=float(amt), count=1)

# Louvain needs undirected
G_und = G.to_undirected()
print("Louvain partitioning...")
partition = community_louvain.best_partition(G_und, weight='weight')
nx.set_node_attributes(G, partition, 'community')

nodes_df = pd.DataFrame.from_dict(partition, orient='index', columns=['community'])
nodes_df.index.name = 'phone_number'
nodes_df.reset_index(inplace=True)

# merge community info
df = df.merge(nodes_df.rename(columns={'phone_number':'initiator_phone','community':'initiator_community'}), on='initiator_phone', how='left')
df = df.merge(nodes_df.rename(columns={'phone_number':'receiver_phone','community':'receiver_community'}), on='receiver_phone', how='left')

# ----------------- Internal mapping for known linked numbers (e.g., Aris) -----------------
# This mapping is INTERNAL and not saved back to the CSV; it's used to create a feature
linked_persons = {
    'Aris': [
        # example numbers — you can replace with actual numbers you know for testing
        '+226071000001', '+226061000002', '+226051000003'
    ],
    # tu peux ajouter d'autres mappings ici
}

# create a fast lookup mapping number -> group_name
phone_to_group = {}
for name, nums in linked_persons.items():
    for p in nums:
        phone_to_group[p] = name

# create a feature indicating if initiator or receiver is in a linked group
def get_linked_flag(row):
    init = row.get('initiator_phone')
    recv = row.get('receiver_phone')
    if init in phone_to_group or recv in phone_to_group:
        return 1
    return 0

df['linked_group_flag'] = df.apply(get_linked_flag, axis=1)

# ----------------- Mark transactions of known linked group as fraud (optional for testing) ----------
# If you want to label known linked group transactions as fraud in train data (makes supervised learning possible),
# uncomment the following line. Be careful in production.
# df.loc[df['linked_group_flag']==1, 'is_fraud'] = 1

# ----------------- Create community-level fraud signal -----------------
fraud_amount_by_comm = df[df['is_fraud']==1].groupby('initiator_community')['amount'].sum().fillna(0)
fraud_threshold = fraud_amount_by_comm.quantile(0.90) if len(fraud_amount_by_comm)>0 else 0
suspicious_communities = set(fraud_amount_by_comm[fraud_amount_by_comm > fraud_threshold].index.tolist())

df['community_flagged'] = df['initiator_community'].apply(lambda x: 1 if x in suspicious_communities else 0)

# ----------------- Preprocessing: time features, encoders robust -----------------
print("Prétraitement et extraction des features...")
df['hour'] = df['date_time'].dt.hour
df['day_of_week'] = df['date_time'].dt.dayofweek
df['day_of_month'] = df['date_time'].dt.day
df['month'] = df['date_time'].dt.month

# categorical columns to encode
cat_cols = ['transaction_type', 'operator', 'status', 'location']
# Use OrdinalEncoder with handle_unknown
enc = OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)
# ensure columns exist
for c in cat_cols:
    if c not in df.columns:
        df[c] = 'UNKNOWN'

df[[c + '_enc' for c in cat_cols]] = enc.fit_transform(df[cat_cols])

df['balance_before'] = df['balance_before'].fillna(0)
df['balance_after'] = df['balance_after'].fillna(df['balance_before'])
df['balance_change'] = df['balance_after'] - df['balance_before']

# cyclic hour
df['hour_sin'] = np.sin(2*np.pi*df['hour']/24)
df['hour_cos'] = np.cos(2*np.pi*df['hour']/24)

# group stats (use day_of_month as simple grouping like before)
df['transactions_per_day'] = df.groupby('day_of_month')['day_of_month'].transform('count')
df['transactions_per_hour'] = df.groupby('hour')['hour'].transform('count')
df['mean_amount_per_day'] = df.groupby('day_of_month')['amount'].transform('mean')
df['std_amount_per_day'] = df.groupby('day_of_month')['amount'].transform('std').fillna(0)

# rolling merchant stats on receiver_phone (avoid future warning by explicit selection)
def rolling_count_amount(group, window='30D'):
    return group.set_index('date_time')['amount'].rolling(window, min_periods=1).count()

def rolling_mean_amount(group, window='30D'):
    return group.set_index('date_time')['amount'].rolling(window, min_periods=1).mean().fillna(0)

def rolling_std_amount(group, window='30D'):
    return group.set_index('date_time')['amount'].rolling(window, min_periods=1).std().fillna(0)

df = df.sort_values(['receiver_phone','date_time'])
df['merchant_transaction_count_30d'] = df.groupby('receiver_phone', group_keys=False).apply(lambda g: rolling_count_amount(g,'30D')).reset_index(level=0, drop=True)
df['merchant_avg_amount_30d'] = df.groupby('receiver_phone', group_keys=False).apply(lambda g: rolling_mean_amount(g,'30D')).reset_index(level=0, drop=True)
df['merchant_std_amount_30d'] = df.groupby('receiver_phone', group_keys=False).apply(lambda g: rolling_std_amount(g,'30D')).reset_index(level=0, drop=True)

# replace NaN
for col in ['merchant_transaction_count_30d','merchant_avg_amount_30d','merchant_std_amount_30d']:
    df[col] = df[col].fillna(0)

# ----------------- Prepare features and target -----------------
features = [
    'amount','balance_before','balance_after','balance_change',
    'hour','day_of_week','day_of_month','month',
    'hour_sin','hour_cos',
    'transaction_type_enc','operator_enc','status_enc','location_enc',
    'transactions_per_day','transactions_per_hour',
    'mean_amount_per_day','std_amount_per_day',
    'merchant_transaction_count_30d','merchant_avg_amount_30d','merchant_std_amount_30d',
    'community_flagged','linked_group_flag'
]

# Ensure all features exist
for f in features:
    if f not in df.columns:
        df[f] = 0

X = df[features].copy().fillna(0)
y = df['is_fraud'].astype(int).copy()

# quick class balance check
print("Distribution classes:", y.value_counts().to_dict())

# ----------------- Train/test split -----------------
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, stratify=y, random_state=SEED)

# recompute scale_pos_weight on train
neg = (y_train==0).sum()
pos = (y_train==1).sum()
scale_pos_weight = (neg / pos) if pos>0 else 1.0
print(f"scale_pos_weight used for XGBoost: {scale_pos_weight:.2f}")

# ----------------- Train XGBoost -----------------
model = XGBClassifier(
    max_depth=5,
    learning_rate=0.1,
    n_estimators=200,
    objective='binary:logistic',
    random_state=SEED,
    use_label_encoder=False,
    eval_metric='logloss',
    scale_pos_weight=scale_pos_weight
)

print("Entraînement XGBoost...")
model.fit(X_train, y_train)

# ----------------- Evaluation -----------------
y_pred = model.predict(X_test)
y_proba = model.predict_proba(X_test)[:,1]

print("\nClassification report:")
print(classification_report(y_test, y_pred))
try:
    auc = roc_auc_score(y_test, y_proba)
    print(f"ROC AUC: {auc:.4f}")
except Exception:
    pass

cm = confusion_matrix(y_test, y_pred)
print("Confusion matrix:\n", cm)

# ----------------- Save model & encoders -----------------
joblib.dump(model, 'fraud_model_with_community_and_linked.joblib')
joblib.dump(enc, 'ordinal_encoder.joblib')
print("Modèle et encodeur sauvegardés.")

# ----------------- Export CSV -----------------
df.to_csv(OUTPUT_CSV, index=False)
print(f"CSV exporté: {OUTPUT_CSV}")

# ----------------- Send each transaction to API (one by one) -----------------
def prepare_for_api(tx):
    txp = tx.copy()
    # ensure isoformat date
    if isinstance(txp.get('date_time'), pd.Timestamp) or isinstance(txp.get('date_time'), datetime):
        txp['date_time'] = txp['date_time'].isoformat()
    # keep keys serializable
    for k,v in txp.items():
        if isinstance(v, (np.generic, np.integer, np.floating)):
            txp[k] = v.item()
    return txp

print("Envoi des transactions vers l'API (un par un)...")
for i, row in df.iterrows():
    tx = row.to_dict()
    tx_api = prepare_for_api(tx)
    try:
        # envoi léger ; en test on peut garder mais commenter si API pas disponible
        resp = requests.post(API_URL, json=tx_api, timeout=3)
        # print minimal status
        if resp.status_code != 200:
            print(f"[{i}] API returned {resp.status_code}")
    except Exception as e:
        # ne bloque pas si API indisponible
        pass
    # small rate limit
    time.sleep(0.01)

print("Script terminé.")
