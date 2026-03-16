from random import random
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import time
import json
import joblib
from generate_transactions import generate_normal_transactions, generate_phone_number, generate_smurfing_transactions, generate_transaction_id
from train_fraud_detection import predict_fraud, features

# Charger le modèle et les encodeurs
print("Chargement du modèle et des encodeurs...")
model = joblib.load('fraud_detection_model.joblib')
label_encoders = joblib.load('label_encoders.joblib')



def analyze_transaction_stream(num_transactions=5000, interval_seconds=60):
    """Génère et analyse un flux de transactions en temps réel"""
    analyzed_transactions = []
    
    print(f"\nDémarrage de l'analyse en temps réel de {num_transactions} transactions...")
    print(f"Intervalle entre les transactions: {interval_seconds} secondes\n")
    end_date = datetime.now()
    start_date = end_date - timedelta(days=180)  # 6 mois
    normal_transactions = generate_normal_transactions(10000, start_date, end_date)
    fraud_transactions = generate_smurfing_transactions(start_date, end_date)
    all_transactions = normal_transactions + fraud_transactions
    #random.shuffle(all_transactions)
    all_transactions = sorted(all_transactions, key=lambda x: x['date_time'])


    for i in range(num_transactions):
        # Créer une nouvelle transaction
        transaction = all_transactions[i]
        print(f"\n=== Analyse de la transaction {i}/{num_transactions} ===")
        print(f"ID: {transaction['transaction_id']}")
        print(f"Type: {transaction['transaction_type']}")
        print(f"Montant: {transaction['amount']:,} FCFA")
        
        # Analyser la transaction avec le modèle
        fraud_probability = predict_fraud(transaction, model, label_encoders, features)
        
        # Ajouter les résultats de l'analyse
        transaction_results = {
            'date_time': transaction['date_time'].strftime("%Y-%m-%d %H:%M:%S"),
            'transaction_id': transaction['transaction_id'],
            'transaction_type': transaction['transaction_type'],
            'amount': int(transaction['amount']),  # Convertir en int pour être sûr
            'operator': transaction['operator'],
            'initiator_phone': transaction['initiator_phone'],
            'receiver_phone': transaction['receiver_phone'],
            'location': transaction['location'],
            'balance_before': int(transaction['balance_before']),
            'balance_after': int(transaction['balance_after']),
            'fraud_probability': float(fraud_probability),
            'is_fraudulent': int(fraud_probability > 0.7)  # Convertir le booléen en int (0 ou 1)
        }
        
        analyzed_transactions.append(transaction_results)
        
        # Afficher les résultats en temps réel
        print(f"\nTransaction {i+1}/{num_transactions}")
        print(f"ID: {transaction_results['transaction_id']}")
        print(f"Type: {transaction_results['transaction_type']}")
        print("=== Résultats de l'analyse ===")
        print(f"Probabilité de fraude: {fraud_probability:.2%}")
        print(f"Verdict: {'FRAUDULEUSE' if fraud_probability > 0.7 else 'LÉGITIME'}")
        print(f"Émetteur: {transaction_results['initiator_phone']}")
        print(f"Récepteur: {transaction_results['receiver_phone']}")
        print(f"Localisation: {transaction_results['location']}")
        print("----------------------------------------")
        
        # Attendre avant la prochaine analyse
        print("Analyse suivante")
    
    # Sauvegarder les résultats dans un fichier JSON
    output_file = 'real_time_analysis.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(analyzed_transactions, f, ensure_ascii=False, indent=2)
    
    # Afficher les statistiques finales
    fraudulent_count = sum(1 for t in analyzed_transactions if t['is_fraudulent'])
    legitimate_count = len(analyzed_transactions) - fraudulent_count
    
    print("\n=== Résumé de l'analyse ===")
    print(f"Total des transactions analysées: {len(analyzed_transactions)}")
    print(f"Transactions frauduleuses détectées: {fraudulent_count}")
    print(f"Transactions légitimes: {legitimate_count}")
    print(f"\nLes résultats détaillés ont été sauvegardés dans {output_file}")

if __name__ == "__main__":
    analyze_transaction_stream(num_transactions=5000, interval_seconds=60)
