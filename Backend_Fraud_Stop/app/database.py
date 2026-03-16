from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from typing import Optional
import os
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
import os

MONGO_URL = "mongodb://localhost:27017"

client = AsyncIOMotorClient(MONGO_URL)
db = client.fraud_detect

load_dotenv()

MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27018")
DATABASE_NAME = os.getenv("DATABASE_NAME", "fraud_detect")

client: Optional[AsyncIOMotorClient] = None
db: Optional[AsyncIOMotorDatabase] = None

async def connect_to_mongo():
    global client, db
    try:
        client = AsyncIOMotorClient(MONGODB_URL, serverSelectionTimeoutMS=2000)
        db = client[DATABASE_NAME]
        await client.admin.command('ping')
        print("✅ Connecté à MongoDB!")
    except Exception as e:
        print(f"❌ Erreur de connexion à MongoDB: {e}")
        raise e

async def close_mongo_connection():
    global client, db
    if client:
        client.close()
        print("Connexion MongoDB fermée")
    db = None

def get_database() -> AsyncIOMotorDatabase:
    global db
    if db is None:
        raise Exception("La base de données n'est pas connectée. Appelez connect_to_mongo() d'abord.")
    return db
