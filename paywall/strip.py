"""
Serveur de paiement ARBITRAGE (Stripe Checkout + webhook).

Lancer :  python paywall/strip.py          (port 4242)
Webhook local :  stripe listen --forward-to localhost:4242/stripe-webhook

Variables d'environnement requises (voir .env.example) :
  STRIPE_SECRET_KEY, STRIPE_PRICE_ID, STRIPE_WEBHOOK_SECRET,
  SUPABASE_URL, SUPABASE_KEY, SUPABASE_SERVICE_KEY, FRONTEND_URL, ALLOWED_ORIGINS
"""
import os
import requests
import stripe
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))


def env(name):
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Variable d'environnement manquante : {name}")
    return value


stripe.api_key = env('STRIPE_SECRET_KEY')
PRICE_ID = env('STRIPE_PRICE_ID')
WEBHOOK_SECRET = env('STRIPE_WEBHOOK_SECRET')
SB_URL = env('SUPABASE_URL').rstrip('/')
SB_ANON_KEY = env('SUPABASE_KEY')
SB_SERVICE_KEY = env('SUPABASE_SERVICE_KEY')
FRONTEND_URL = os.environ.get('FRONTEND_URL', 'http://localhost:8000').rstrip('/')
ALLOWED_ORIGINS = [o.strip() for o in os.environ.get('ALLOWED_ORIGINS', FRONTEND_URL).split(',') if o.strip()]

app = Flask(__name__)
CORS(app, origins=ALLOWED_ORIGINS)


def sb_service_headers():
    return {'apikey': SB_SERVICE_KEY, 'Authorization': 'Bearer ' + SB_SERVICE_KEY,
            'Content-Type': 'application/json'}


def user_from_token(token):
    """Valide le jeton d'accès Supabase et renvoie l'utilisateur (ou None)."""
    r = requests.get(SB_URL + '/auth/v1/user',
                     headers={'apikey': SB_ANON_KEY, 'Authorization': 'Bearer ' + token}, timeout=10)
    return r.json() if r.ok else None


def set_plan(*, user_id=None, customer_id=None, plan, new_customer_id=None):
    """Met à jour profiles.plan avec la service key. Un admin n'est jamais rétrogradé."""
    flt = f'id=eq.{user_id}' if user_id else f'stripe_customer_id=eq.{customer_id}'
    body = {'plan': plan}
    if new_customer_id:
        body['stripe_customer_id'] = new_customer_id
    r = requests.patch(f'{SB_URL}/rest/v1/profiles?{flt}&plan=neq.admin',
                       headers=sb_service_headers(), json=body, timeout=10)
    r.raise_for_status()


@app.route('/create-checkout-session', methods=['POST'])
def create_checkout_session():
    auth = request.headers.get('Authorization', '')
    if not auth.startswith('Bearer '):
        return jsonify(error='Authentification requise'), 401
    user = user_from_token(auth[7:])
    if not user:
        return jsonify(error='Session invalide'), 401
    try:
        session = stripe.checkout.Session.create(
            mode='subscription',
            line_items=[{'price': PRICE_ID, 'quantity': 1}],
            client_reference_id=user['id'],
            customer_email=user.get('email'),
            success_url=FRONTEND_URL + '/front.html?checkout=success',
            cancel_url=FRONTEND_URL + '/front.html?checkout=canceled',
        )
        return jsonify(url=session.url)
    except Exception as e:
        app.logger.exception('Stripe checkout error')
        return jsonify(error='Impossible de créer la session de paiement'), 500


@app.route('/stripe-webhook', methods=['POST'])
def stripe_webhook():
    try:
        event = stripe.Webhook.construct_event(
            request.get_data(), request.headers.get('Stripe-Signature', ''), WEBHOOK_SECRET)
    except Exception:
        return jsonify(error='Signature invalide'), 400

    obj = event['data']['object']
    if event['type'] == 'checkout.session.completed' and obj.get('client_reference_id'):
        set_plan(user_id=obj['client_reference_id'], plan='Pro', new_customer_id=obj.get('customer'))
    elif event['type'] == 'customer.subscription.deleted':
        set_plan(customer_id=obj['customer'], plan='Free')
    elif event['type'] == 'customer.subscription.updated':
        active = obj.get('status') in ('active', 'trialing')
        set_plan(customer_id=obj['customer'], plan='Pro' if active else 'Free')
    return jsonify(received=True)


if __name__ == '__main__':
    app.run(port=4242, debug=os.environ.get('FLASK_DEBUG') == '1')
