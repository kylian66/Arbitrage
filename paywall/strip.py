import os
from flask import Flask, redirect, request, jsonify
from flask_cors import CORS
import stripe

# This is your test secret API key.
stripe.api_key = 'sk_test_51TG2IZ2UEwAGW74O2YImS3BAFfyL7n6SSBCRu2nTQR8yehTTkVpwlORiJMgMYNw7dx7kEKtH3VWIXMy1ItkpBMnY00UqBEXWlQ'

app = Flask(__name__)
# On autorise le frontend (qui tourne sûrement sur un autre port) à requêter ce backend
CORS(app)

# L'URL sur laquelle votre frontend de test tourne actuellement
# Par exemple = 'http://localhost:8000' si vous avez lancé `python -m http.server`
YOUR_DOMAIN = 'http://localhost:8000'

@app.route('/create-checkout-session', methods=['POST'])
def create_checkout_session():
    try:
        checkout_session = stripe.checkout.Session.create(
            line_items=[
                {
                    # ⚠️ À MODIFIER : Vous devez créer un "Produit" sur Stripe
                    # et récupérer son ID (il ressemble à 'price_123456789')
                    'price': 'price_1TG2NM2UEwAGW74O6puGUzsc', # <-- À REMPLACER
                    'quantity': 1,
                },
            ],
            mode='payment', # Utilisez 'subscription' si c'est un abonnement mensuel
            # URLs vers lesquelles Stripe redirigera l'utilisateur après le paiement
            success_url=YOUR_DOMAIN + '/front.html?success=true',
            cancel_url=YOUR_DOMAIN + '/front.html?canceled=true',
        )
        
        # On renvoie l'URL générée par Stripe au frontend au format JSON
        return jsonify({'url': checkout_session.url})
        
    except Exception as e:
        return jsonify(error=str(e)), 403

if __name__ == '__main__':
    # Le serveur Flask tournera sur le port 4242
    app.run(port=4242, debug=True)
