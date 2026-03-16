import os
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()

SMTP_SERVER = os.getenv("MAIL_SERVER")
SMTP_PORT = int(os.getenv("MAIL_PORT"))
SMTP_USERNAME = os.getenv("MAIL_USERNAME")
SMTP_PASSWORD = os.getenv("MAIL_PASSWORD")

def send_welcome_email(to_email: str, temporary_password: str):
    
    login_url = "http://localhost:3000/login"

    msg = EmailMessage()
    msg["Subject"] = "Bienvenue sur Fraud Stop"
    msg["From"] = "noreply@fraudstop.com"
    msg["To"] = to_email

    # Version texte (fallback)
    msg.set_content(f"""
Bienvenue sur Fraud Stop

Votre compte a été activé avec succès.

Mot de passe temporaire : {temporary_password}

Connectez-vous ici : {login_url}

© 2025 Fraud Stop
""")

    # Version HTML
    msg.add_alternative(f"""
    <html>
        <body style="font-family: Arial, sans-serif; background-color:#f4f6f8; padding:20px;">
            <div style="max-width:600px; margin:auto; background:white; padding:30px; border-radius:8px;">
                
                <h2 style="color:#1a73e8;">Bienvenue sur Fraud Stop</h2>
                
                <p>Votre compte a été activé avec succès.</p>

                <p><strong>⚠️ Important :</strong> Votre mot de passe temporaire a été généré automatiquement. 
                Vous devrez le changer lors de votre première connexion.</p>

                <p style="font-size:18px;">
                    <strong>Mot de passe temporaire :</strong> 
                    <span style="color:#d93025;">{temporary_password}</span>
                </p>

                <ol>
                    <li>Cliquez sur le bouton ci-dessous</li>
                    <li>Utilisez votre email et le mot de passe temporaire</li>
                    <li>Renseignez votre nouveau mot de passe</li>
                    <li>Vous serez redirigé(e) vers la page d'accueil</li>
                </ol>

                <div style="text-align:center; margin:30px 0;">
                    <a href="{login_url}" 
                       style="background-color:#1a73e8; 
                              color:white; 
                              padding:12px 25px; 
                              text-decoration:none; 
                              border-radius:5px;
                              font-weight:bold;">
                        Changer mon mot de passe
                    </a>
                </div>

                <hr>

                <p style="font-size:12px; color:gray;">
                    © 2025 Fraud Stop. Tous droits réservés.
                </p>

                <p style="font-size:12px; color:gray;">
                    Si vous n'avez pas demandé cette activation, veuillez ignorer cet email.
                </p>

            </div>
        </body>
    </html>
    """, subtype="html")

    with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
        server.starttls()
        server.login(SMTP_USERNAME, SMTP_PASSWORD)
        server.send_message(msg)