from ninja.errors import HttpError
from functools import wraps

def premium_required(func):
    @wraps(func)
    def wrapper(request, *args, **kwargs):
        user = request.auth # Récupéré via JWTAuth
        if not user.is_premium:
            raise HttpError(403, "Ce contenu est réservé aux membres Premium. Passez à la vitesse supérieure ! 🚀")
        return func(request, *args, **kwargs)
    return wrapper