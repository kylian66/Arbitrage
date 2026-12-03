# Mise en ligne — bêta fermée (0 €)

Front statique sur **Cloudflare Pages**, base sur **Supabase** (projet actuel = prod), ingestion marchés sur **GitHub Actions**. Paiement Stripe non déployé (`CHECKOUT_API` vide).

## 0. Avant tout
1. Sauvegarde : Supabase → Database → Backups, ou `pg_dump "<URI de connexion>" > backup_$(date +%F).sql` (URI : Settings → Database).
2. `cd tests && npm test` → « 0 échec(s) ».
3. Vérifie qu'aucune clé secrète n'est dans le front : `git grep -n "service_role\|sk_live\|sk_test" frontend/` ne doit rien renvoyer.

## 1. Supabase — SQL (SQL Editor, dans cet ordre, relançables)
Si le projet est déjà à jour, ne rejoue que ce qui manque (`supabase/recette.sql` → « 0 échec(s) » ) :
`add_tags` → `add_gamification` → `add_profile` → `add_avatars` → `add_avatar_admin` → `add_numeric` → `update_difficulty` → `add_storage` → `add_quiz_images` → `add_logos` → `add_inbox` → `add_contrib_xp` → `add_contrib_pro` → `update_grades` → `add_landing_count` → `add_qotd` → `rename_python_informatique` → **`add_invites`**.
Puis `Questions/reset_questions.sql` (destructif) et import des 3 CSV (`Questions/refonte/`) via Admin → Import en masse.

## 2. Supabase — Authentication
- **Hook d'invitation** : Authentication → Hooks → *Before User Created* → type **Postgres** → fonction `public.hook_before_user_created` → Enable. (Sans cela, l'inscription reste ouverte.)
- **URL Configuration** : Site URL = `https://<ton-projet>.pages.dev` ; Redirect URLs = la même ; retire `localhost`.
- **E-mails** : l'envoi par défaut est très limité. Pour la bêta, Providers → Email → désactive *Confirm email*.
- Crée ton compte, puis : `update public.profiles set plan='admin' where id=(select id from auth.users where email='TON_EMAIL');`
- Crée les codes : `insert into public.invite_codes(code,max_uses,expires_at,note) values ('BETA-JEAN',1,now()+interval '30 days','Jean');`
- **Test du hook** : inscription sans code → refusée ; avec bon code → OK ; même code deux fois → refusée.

## 3. Cloudflare Pages
1. Pousse le dépôt sur GitHub (privé).
2. dash.cloudflare.com → Workers & Pages → Create → Pages → Connect to Git → ce dépôt.
3. Build command : *(vide)* ; output directory : `frontend`.
4. Déploie. L'URL `…pages.dev` sert `front.html` à la racine (`_redirects`), avec les en-têtes de `_headers` (CSP, noindex).
5. Ouvre le site, console du navigateur : aucune violation CSP ni erreur réseau.

## 4. Données de marché (GitHub Actions)
Dépôt → Settings → Secrets and variables → Actions : `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `FRED_KEY`, `BDF_KEY`, `FINNHUB_KEY`, `COINGECKO_KEY`, `MARKETAUX_KEY`. Lance le workflow *market-ingest* à la main une fois, puis exécute `supabase/add_market_trigger.sql` (jeton GitHub fine-grained « Actions » dans le Vault sous `github_actions_token`).

## 5. Pages légales
Complète les champs « à compléter » de `frontend/mentions-legales.html`, `cgu.html`, `confidentialite.html` (éditeur, e-mail de contact), idéalement après relecture.

## 6. Donner Pro à un testeur
`update public.profiles set plan='Pro' where id=(select id from auth.users where email='...');`

## 7. Avant l'ouverture publique (hors bêta)
Droits des questions issues de livres, licences des données de marché, domaine + SMTP (Resend/Brevo), Stripe live + serveur `paywall/strip.py` hébergé, retrait du `noindex`, TVA/statut.
