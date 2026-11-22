from django.contrib.auth import authenticate, get_user_model # <-- Modifié ici
from django.conf import settings 
from ninja import Schema, Router
from datetime import datetime, timedelta
import jwt
from ninja_jwt.tokens import RefreshToken

# On récupère ton modèle personnalisé (quizz_engine.User)
User = get_user_model() 

class LoginSchema(Schema):
    username: str
    password: str

class TokenSchema(Schema):
    access_token: str

class MessageSchema(Schema):
    message: str

router = Router()

@router.post("/login", response={200: TokenSchema, 401: MessageSchema})
def login(request, data: LoginSchema):
    # authenticate() fonctionnera maintenant avec ton modèle personnalisé
    user = authenticate(username=data.username, password=data.password)
    
    if not user:
        return 401, {"message": "Identifiants invalides"}
    
    refresh = RefreshToken.for_user(user)
    
    
    return {
        "access_token": str(refresh.access_token)}
