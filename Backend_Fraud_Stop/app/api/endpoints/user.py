from fastapi import APIRouter, BackgroundTasks, HTTPException
from passlib.context import CryptContext
from app.models.user_model import UserCreate
from app.services.email_service import send_welcome_email
from app.database import db  # ⚠️ On suppose que tu exposes db ici
import secrets
import string

router = APIRouter()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Génération mot de passe temporaire
def generate_temporary_password(length=12):
    characters = string.ascii_letters + string.digits + "_"
    return ''.join(secrets.choice(characters) for _ in range(length))

@router.post("/users")
async def create_user(user: UserCreate, background_tasks: BackgroundTasks):

    # Vérifier si utilisateur existe déjà
    existing_user = await db.users.find_one({"email": user.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Utilisateur déjà existant")

    # Générer mot de passe temporaire
    temporary_password = generate_temporary_password()

    # Hasher le mot de passe
    hashed_password = pwd_context.hash(temporary_password)

    # Enregistrer en base
    await db.users.insert_one({
        "email": user.email,
        "password": hashed_password,
        "must_change_password": True
    })

    # Envoyer email
    background_tasks.add_task(
        send_welcome_email,
        user.email,
        temporary_password
    )

    return {"message": "Utilisateur créé avec succès"}