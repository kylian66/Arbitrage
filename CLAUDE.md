# ARBITRAGE — Finance Quiz Platform
## Contexte projet pour Claude Code

---

## Vue d'ensemble

**ARBITRAGE** est une plateforme de quiz finance destinée à la préparation aux entretiens en finance de marché (stages, alternances, emplois). Le projet est développé en SPA (Single Page App) en HTML/CSS/JS pur, sans framework.

Objectif à terme : **commercialisation** de la plateforme.

---

## Structure des fichiers

```
Arbitrage/
├── frontend/
│   └── front.html          ← App principale (FICHIER UNIQUE — tout est ici)
├── backend/
│   ├── questions.csv       ← CSV source des questions (140 lignes, séparateur ;)
│   ├── quizz_engine/       ← App Django LEGACY : ses migrations définissent les tables quizz_engine_* (API Ninja non utilisée par le front)
│   └── core/               ← Settings Django
├── import_questions.py     ← Script d'import CSV en masse → Supabase (nécessite SUPABASE_SERVICE_KEY)
├── supabase/schema.sql     ← Schéma + RLS du projet Supabase (à exécuter dans SQL Editor d'un projet vierge)
├── paywall/strip.py        ← Serveur Flask Stripe : checkout (abonnement) + webhook → profiles.plan
├── .env.example            ← Modèle des variables d'environnement (le vrai .env n'est PAS versionné)
├── logo.png                ← Logo officiel ARBITRAGE (fond transparent, jaune néon)
├── .env                    ← Variables d'environnement (SUPABASE_URL, SUPABASE_KEY, SUPABASE_SERVICE_KEY)
└── docker-compose.yml
```

---

## Architecture de front.html

### Pages (transitions CSS translateY)
Le site a **2 pages superposées en position:fixed**, avec une transition slide :
- `#page-login` — Page de login (slide vers le haut au login)
- `#page-app` — App principale (slide vers le haut depuis le bas)

La transition est gérée par les classes CSS `.page-out` et `.page-in`.

### Écrans dans #page-app
```
#screen-dashboard   ← ACCUEIL après connexion : dashboard marché modulable (design + layout, données d'exemple)
#screen-welcome     ← Onglet QUIZ : sélection de catégorie
#screen-library     ← BIBLIOTHÈQUE (ex-Révision + Thèmes) : filtres, questions dépliables, vue Thèmes, quiz sur sélection
#screen-quiz        ← Quiz interactif avec timer
#screen-results     ← Résultats après quiz
#screen-leaderboard ← Classement global + par catégorie
#screen-admin       ← Panneau admin : ajout de questions directement en base
```

### Navigation et header (v2, style jetbrains.com)
```
Logo | Marchés  Quiz  Bibliothèque  Classement          [Rechercher ⌘K] [Passer Pro] (KC)
```
- Header **collant** (`#app-header`, fond noir translucide + flou, bordure au défilement via `#page-app` scroll), liens en **Inter 15 px** casse normale (classe `.nav-tab`, ids `nav-…` inchangés, actif = blanc + trait), burger ≤ 980 px (`toggleNavMenu`).
- **Passer Pro** (`#btn-upgrade`) : pilule sombre à contour dégradé, Free seulement. **Avatar** à initiales (`renderAccount()`) + menu (`#hd-menu` : nom, e-mail, plan, Mon espace, Classement, **Admin** (`#nav-admin`, admin seulement), Passer Pro, Se déconnecter).
- **Recherche globale** : bouton du header et Ctrl/Cmd K → `window.dashSearch()` (palette du dashboard) depuis n'importe quel écran.
- `#page-app.page-in` n'a plus de `transform` (sinon les éléments `position:fixed` du dashboard — tiroir, détail, palette — défilent avec la page).

---

## Design System

Langage visuel inspiré de **jetbrains.com/fr-fr** : noir + blanc, surfaces pleines `#19191C`, couleur uniquement dans les **tuiles/icônes de catégorie** (dégradés) et le bandeau violet.

### Tokens (variables dans :root)
```css
--bg:#000  --bg2:#19191C (header, cartes)  --bg3:#232327
--border: rgba(255,255,255,.12)  --border-mid:.18  --border2:.28
--text:.80  --text2:.58  --text3:.38  --white:#fff
--green:#2ee88f (juste)  --red:#ff5468 (faux)
--c-market:#ff8a3d  --c-macro:#4d9bff  --c-python:#2ee88f  --c-brain:#b07cff   (+ -a / -b pour les dégradés de tuile)
--gold/--gold2/--gold-dim  → alias redéfinis en BLANC (plus de jaune)
```

### Typographie
- `Inter` — texte (repli officiel de JetBrains Sans), titres 600, espacement serré (`letter-spacing:-0.03em`)
- `JetBrains Mono` — labels, boutons, chiffres, timer, badges (majuscules, `letter-spacing:.1em`)
- `Doto` (matrice de points) — mot-marque « arbitrage » du hero uniquement
- Google Fonts (Inter, JetBrains Mono, Doto). General Sans / IBM Plex ne sont plus utilisées.

### Composants
- Boutons principaux : pill **blanche** texte noir, hover → contour blanc ; nav/onglets/difficulté/classement : **segmented control** (pill blanche = actif)
- Cartes : `#19191C`, bordure 1 px, rayon 16 px, pas de blur
- **Médaillon rond** (`.tile` + `.t-market|macro|quant|python|brain|nb|dash`) : disque à dégradé, disque noir intérieur, 2 lettres mono (MK, MC, QT, PY, BR, QZ, RV, TH, CL, NB, DB) et petite barre blanche. Variante `.tile.sm` (30 px) pour les badges.
- **Section scroll** `#showcase` (`.sc-item` à gauche avec un **rail continu** `.sc-rail` — remplissage dégradé + pastille qui suivent la position de scroll via `--p` —, `.sc-panel` à droite en sticky avec badge lumineux + fausse fenêtre `.win`) : un `IntersectionObserver` (rootMargin -45 %) active l'item centré et son panneau. Panneaux : Quiz, Bibliothèque, Classement, Notebooks (GBM simulé, « Bientôt »), Dashboard (données d'exemple, « Bientôt »).
- **Bandeau `.firms`** « Prépare tes entretiens chez » : défilement CSS infini (`@keyframes marquee`, pause au survol), généré en JS : logo `frontend/logos/<slug>.png` (affiché en blanc) s'il existe, sinon nom en texte ; mention « aucune affiliation ».
- **Marque Premium** `.pmark` : petit disque dégradé avec un **Γ** (gamma : lettre des options et glyphe du logo). Remplace tout emoji (⭐) dans l'UI.
- **Touches de couleur** : `.hl` (texte dégradé violet→rose→orange), chiffres `.big-num.n1-n4` aux dégradés de catégories, accolades `{ }` violettes, étincelles `.spark` (dégradé `#g-spark`), pastilles de couleur dans les `.chip`.
- Titres de section de la landing : `.sec-kicker` (`{candidats}`) + `.sec-title` géant ; `.reveal` = apparition au scroll (IntersectionObserver)
- Bandeau violet `.top-banner` (fermable) sur la landing

### Logo
- `frontend/logo-white.png` (recadré, fond transparent, blanc) référencé `src="logo-white.png?v=3"` ; hauteur 22 px dans les deux headers. L'ancien `logo.png` (jaune) est conservé mais n'est plus utilisé.
- Le chemin doit rester `logo-white.png` (relatif à `front.html`).

---

## Architecture visuelle (fond + animations)

- Fond **noir uni** ; `#page-login` ajoute une grille de points très discrète (radial-gradient). Plus de nébuleuse ni de lueurs `.glow-spot`.
- **Surface de vol WebGL** : `<canvas id="volsurface-canvas">` dans `.hero-visual` (cadre arrondi sous le hero). Rendu en **basse résolution** (`PX = 4` px CSS par pixel, `image-rendering:pixelated`) avec **tramage de Bayer 4×4** et palette noir → bleu → blanc : look pixelisé façon hero JetBrains. **Carrousel de 5 vues** (bulles + flèches, auto 9 s, glissement/clavier/molette, pause au survol et hors écran) : surface de vol, Gamma d'un call, courbe des taux (Nelson-Siegel) en WebGL (`uMode`), Monte Carlo et frontière efficiente (8 actifs, CML, tangent, min-variance) en canvas 2D `#viz2d` tramé avec la même palette. Caméra en orbite ; un `MutationObserver` stoppe l'animation quand `#page-login` reçoit `page-out` ; `prefers-reduced-motion` → une seule image.
- `@media (prefers-reduced-motion)` coupe animations et transitions.

### Structure HTML du body
```html
<body>
  <div id="page-login">                  <!-- z-index:50, fond noir + grille de points -->
    <div class="top-banner">…</div>
    <header class="login-header">…</header>
    <div class="login-body"><div class="login-wrap">
      hero + .hero-visual (canvas WebGL) + chiffres + features + équipe + auth
    </div></div>
  </div>

  <div id="page-app">                    <!-- z-index:40, fond noir -->
    ...
  </div>
</body>
```


---

## Dashboard marché (`#screen-dashboard`)
Accueil après connexion (`goHome()`/`finishLogin()` → `showNav('dashboard')`). Terminal de chiffres : tableaux/matrices denses, cellules qui clignotent quand une valeur change, courbe seulement au clic. **RÈGLE : aucune donnée simulée.** Chaque chiffre vient du cache de marché (`market_symbols`, `market_quotes`, `market_hist`, `market_news`, `market_fundamentals`, `market_events`, alimentés par `market/ingest.py` via GitHub Actions) ; sans donnée → « — » ou « Disponible bientôt » (`SOON`, `SOONC`). Pastille globale `#dash-src` + pastille source/heure par widget (`setBadge`). Variation = dernier vs clôture veille (`prev_close`). La pastille globale suit les cotations Yahoo et passe en orange « Données en retard » (`isLate`) ; une donnée quotidienne affiche sa date, pas une heure. Usage privé (`MARKET_LICENSED` : sources non redistribuables).
- **Un seul espace personnel à pages nommées** (onglets en haut : double-clic = renommer, `⋯` = renommer/dupliquer/déplacer/supprimer, `+` = page vide ou modèle **Actions** / **Macro**). Plus de KPI ni de ruban. Grille 12 colonnes (Éditer : glisser, redimensionner, retirer ; `+ Widget` = galerie, un widget peut être posé plusieurs fois). État : `localStorage['arb_dash_v3_'+email]` = `{pages:[{id,name,tpl,items:[{uid,type,x,y,w,h,cfg}]}],active}`. ≤ 900 px : colonne unique.
- **Widgets configurables** : `cfg` par instance. `+` dans l'en-tête → sélecteur cherchable (ticker/nom, ↑↓ Entrée) ; `×` au survol d'une ligne. Listes de symboles (`cfg.syms`) : indices, matières, crédit, vol, watchlist (tout instrument), corrélations ; govies (`cfg.ctry`, `cfg.mats`), fx-matrix (`cfg.ccys`) ; heatmap et movers ont un sélecteur d'indice (`cfg.index` : SP, NQ, CAC, DAX, FTSE, STX). Heatmap = treemap (surface = capitalisation, couleur = variation).
- **Ajout d'un ticker** : sélecteur de la watchlist (et des widgets « tout instrument ») → « + Ajouter » → RPC `market_add_symbol` → symbole `Y.<ticker>` partagé, affiché « En attente » jusqu'à la collecte ; `ingest.py new_symbols` (dans `tick`) remplit nom et historiques, désactive après 24 h sans donnée. « Prochain événement » = imp ≥ 2 dans les pays des widgets Calendrier (défaut US, EU, GB).
- **Crypto (lot 1)** : page modèle « Crypto » ; widgets `crypto-prices`, `crypto-heat` (surface = √capitalisation), `crypto-global`, `crypto-fng` (source affichée à côté), actualités thème « Crypto » (exclues du bandeau). Deux flux : lent `ingest.py crypto` (CoinGecko top 50 hors stablecoins → `CX.*`, agrégats `CXG.*`, alternative.me, RSS CoinDesk ; dans `tick`, et toutes les 30 min la nuit/week-end via `add_market_trigger.sql`) et direct `CXL` (le navigateur lit OKX : WebSocket tickers, repli REST, bougies pour les historiques ; seule exception à « le navigateur ne contacte pas les sources » ; prix à plus de 20 % du cache ignoré ; connexion fermée hors du dashboard). Variation = 24 h glissantes. **Bougies** : la fiche d'une crypto s'ouvre en bougies de 1 min en direct (`CXC` : REST `market/candles` puis WebSocket `wss://ws.okx.com/ws/v5/business`, canaux `candle1m`…`candle1Dutc`, bougie en cours remplacée à chaque transaction, fermé avec la fiche ; `candleSvg`, `candleTip`) ; bouton « Courbe » = ancienne vue. **Zoom** (bougies et courbe) : molette = zoom centré sur le curseur, glisser = déplacer, double-clic = tout voir (`DD.vz`, `viewRange`/`viewZoom`/`viewPan`). WebSocket OKX en port 443 (le 8443 est retiré). Actualités thème « Crypto » : CoinDesk, Cointelegraph, Decrypt, The Block (RSS, titres et liens), rattachées à une crypto par `crypto.attach` ; thème actif par défaut dans les nouveaux widgets Actualités. Clé `COINGECKO_KEY` ; CoinGecko Demo et affichage OKX non licenciés pour un usage commercial. **Dérivés (lot 2)** : modèle de page « Crypto dérivés », lecture directe par le navigateur (module `DX`, toutes les 15 s tant qu'un widget dérivés est affiché, sans table ni collecte serveur) : `crypto-funding` (funding 8 h et annualisé OKX/Binance/Deribit pour BTC, ETH, SOL ; « indisp. » si une plateforme échoue), `crypto-oi` (open interest en $), `crypto-futures` (futures datés Deribit, base et base annualisée, courbe ; boutons `data-dxa`), `crypto-dvol` (DVOL BTC/ETH, 7 jours horaires). Étiquette de source par `W.src`. CORS ouvert chez les trois ; conditions d'usage non confirmées → usage privé. **On-chain / DeFi / ETF (lot 3)** : `ingest.py onchain` (dans `tick`, toutes les ~55 min ; `providers/chain.py`, sans clé) → `CXN.HASH|DIFF|FEE|MEMP` (mempool.space : hashrate, difficulté + prochain ajustement, frais, mempool ; historique du hashrate 1M/3M/1A), `DFL.TVL` (TVL DeFi totale, TVL par blockchain en `market_fundamentals`) et `DFL.STB` (capitalisation des stablecoins, 8 premiers émetteurs) via DefiLlama, et 8 ETF crypto `ETF.IBIT|FBTC|BITB|ARKB|GBTC|ETHA|FETH|ETHE` (Yahoo, via les flux quotes/hist habituels ; pas de flux d'entrées/sorties : aucune source gratuite fiable). Widgets `btc-network`, `defi-tvl`, `crypto-etf`, modèle de page « On-chain & ETF ». Pas de SQL à exécuter. Sources non licenciées pour la vente (mempool.space, DefiLlama : conditions à vérifier).
- **Catalogue** `CAT_RAW` (TICKER|Nom|secteur|région, sans cours ni capitalisation) → symboles `EQ.<TICKER>` ; `members(indice)` ne garde que les valeurs présentes dans `market_symbols` ; recherche `search(q,types)` limitée aux symboles `listed`.
- **Bandeau d'en-tête `#mk-strip`** : bandeau « À la une » (titres qui défilent, pause au survol, point rouge = flash, clic → fiche de l'instrument) + cartes Marchés ouverts/fermés (5 places, horloges `Intl`, horaires indicatifs), Prochain événement (`market_events`, sinon « Disponible bientôt ») et Humeur du marché (score risk-on/off). News = `market_news` (thème **Macro**, ex-« Banques centrales » : RSS BCE (+ blog)/Fed/BoE/BRI/Banque du Canada/BoJ ; BLS, FMI, OCDE refusent les robots (403), non utilisés ; l'ancien nom est converti à la lecture dans `DBNews` et dans la config des widgets + titres de marché `yfinance`, **Finnhub** (titres généraux et par société US, secret `FINNHUB_KEY`) et **Marketaux** (presse FR + lot tournant de valeurs européennes, 2 requêtes/h sur 100/jour, secret `MARKETAUX_KEY`) ; un titre n'est rattaché à un instrument que s'il le mentionne, `universe.companies()` / `providers/tag.py`) via `DBNews` (une requête par thème, plafond de 100 titres par thème ; bandeau `bannerNews` : 16 titres, ≤ 3 par éditeur, jusqu'à 3 de banques centrales < 48 h). Cron en semaine décalé hors des minutes pleines (`3-59/10`). Le planificateur GitHub n'ayant lancé aucun run, `supabase/add_market_trigger.sql` (pg_cron + pg_net, jeton GitHub fine-grained « Actions » dans le Vault sous `github_actions_token`) déclenche `tick` aux mêmes horaires. Gratuit Finnhub = US seulement (Europe, calendrier économique, chandeliers : 403) ; Twelve Data (pas d'Europe) et Alpha Vantage (actualités et fiches payantes) non utilisés ; licences gratuites = usage personnel. SKEW : Yahoo, clôture quotidienne seulement (`DAILY_ONLY`). Même flux pour tous les plans (plus de retard Free). Le widget Actualités lit le même flux.
- **Calendrier économique** (`market_events`, `ingest.py calendar`, toutes les 3 h) : flux JSON `nfs.faireconomy.media/ff_calendar_thisweek.json` (**non officiel**, conditions non publiées → usage privé ; semaine en cours, pas de valeur publiée ; en cas de refus on s'arrête, aucun contournement). La synchro ne retire que les évènements reprogrammés (même pays + titre), jamais les saisies manuelles. Scrapers (market-calendar-tool, ForexFactoryScrapper, tradingview-scraper) écartés : contournement anti-robots ou conditions interdisant la collecte ; piste ouverte : widget officiel TradingView.
- **Ctrl/Cmd + K** : palette (instruments, ajout de widget, pages). Fiche action : fondamentaux réels (`market_fundamentals`) sinon « Disponible bientôt ». **Lien quiz** : bouton « S'entraîner » (fiche) et widget `quiz-market` → `quizFor(sym)` (table `QT` sujet → thèmes, appelle `startThemeQuiz`).
- **Limites Free / Pro** (`LIM`, interface seulement) : **1 page, 5 widgets, 15 instruments ajoutés** ; dépassement → fenêtre « Passe en Pro » (`buyPremium()`). Modèle de départ unique `TPL.start` (Watchlist, Indices, Taux souverains, Devises, Heatmap) ; modèles Actions/Macro et pages multiples réservés Pro.
- **Drapeaux** : `ctryOf(sym)` → code pays/zone, `iconOf(sym)` (drapeau CSS ou logo), `nameOf(sym)` ; présents sur taux, crédit, indices, vol, swaps, inflation, taux directeurs, calendrier, FX. **Swaps** par taux de référence (`SWC` : Euribor 3M/6M, €STR, SOFR, SONIA, SARON, TONA, CORRA, AONIA). Tous les widgets ont un `+` (listes via `cands/add/rm`, `dualPick` pour les matrices ; banques centrales, pays du calendrier, thèmes d'actualités).
- **Logos (actions, tickers ajoutés, cryptos)** : récupérés une seule fois puis **stockés dans Supabase Storage** (bucket public `logos`, fichier `<sym>.webp`), nom dans `market_symbols.logo` (+ `logo_checked_at`). **À exécuter : `supabase/add_storage.sql` puis `supabase/add_logos.sql`.** Collecte `ingest.py logos` (dans `tick`, 20 symboles par passe ; échec retenté après 7 jours, logo revérifié après 90 jours) : `providers/logos.py` `find()` = image CoinGecko (cryptos, `data.img` de `market_fundamentals`), sinon icône du site officiel (apple-touch-icon / favicon ; domaine = colonne `domain`, ou site Yahoo pour un `Y.*`), sinon favicon Google ; normalisation Pillow (WebP ≤ 20 Ko). Un site qui refuse le robot est abandonné (pas de contournement). **`find` est la seule fonction à remplacer pour un fournisseur licencié (logo.dev Pro / Brandfetch : leur plan gratuit interdit le stockage).** Front : `logoUrl(sym)`, `lgSpan`, `MD.loadLogos` (au démarrage puis toutes les 5 min) ; repli : `DOM` + `LOGO_PROVIDER` (favicons Google), puis pastille à initiales. Marques déposées : usage nominatif, revue juridique avant la vente. ETF et indices : initiales. **Drapeaux** : SVG de `flag-icons` (MIT, licence dans `frontend/flags/`, 46 pays + UE) ; `flag(code)` = `<span class="flag" style="background:url(flags/xx.svg)">`, `FLAGS` = liste des pays disponibles (en ajouter = copier le SVG et l'inscrire dans `FLAGS`). Lots suivants prévus (plan) : images de quiz, logos de banques par l'admin, photos d'avatar.
- Moteur `Feed` + registre `S` (noms seulement : `IDX.*`, `GOV.<pays>.<mat>`, `X.<base><cotée>` dérivés de `FX.<devise>`, `CMD.*`, `CRD.*`, `VOL.*`, `SWP.*`, `BE.*`, `EQ.*`, `RATE.*`). `MD` charge `market_symbols` (→ `s.listed`) puis `market_quotes` toutes les 60 s via `RealAdapter` (`applyQuote`) ; un symbole non listé ou sans cotation → « — »/« Bientôt ». Dérivés (`X.*`, spreads) calculés seulement si toutes les jambes sont réelles. Flash WAAPI quand la valeur change ; batch rAF.
- Cellules vivantes : `data-s="SYM" data-f="last|chg|pct|bp|open|hi|lo"` (+ `data-fl` flash, `data-nc` sans couleur) ; `data-open="SYM"` → `openInstrument(sym)` ; `data-tile` = fond de tuile.
- **Réel aujourd'hui** : actions/indices/FX/matières/vol (Yahoo, différé ~15 min), taux US (Trésor), zone euro (BCE), Allemagne (Bundesbank, Bund 1–30 ans), France (Banque de France, TEC = taux de l'échéance constante des OAT, 1–30 ans, secret `BDF_KEY`), Canada (Banque du Canada, 2–10 ans), Japon (MoF, 1–30 ans) et Royaume-Uni (BoE : gilts 5/10/20 ans, SONIA, Bank Rate), €STR/SOFR/taux de dépôt BCE, 8 autres taux directeurs (BoJ, BNS, BoC, RBA, RBNZ, Riksbank, Norges, PBoC LPR 1 an) via la BRI (`providers/bis.py`, publication différée de quelques jours), spread UST–Bund (dérivé), OAS crédit ICE BofA / breakevens US 5-10A / Fed funds (FRED, secret `FRED_KEY`), news RSS (BCE, Fed, BoE, BRI) et titres de marché yfinance (`ingest.py news_market`, toutes les ~25 min, purge à 10 jours). **« Bientôt »** : autres souverains (BTP/Bono/Suisse/Australie : pas de source quotidienne gratuite ; Stooq interdit les scripts, RBA répond 403, SNB périmé), crédit, swaps à terme, breakevens, calendrier, réunions de banques centrales, calendrier. Ingestion serveur : `ingest.py fundamentals` (capitalisation, PER, rendement, 52 s, résultats, domaine ; 1×/jour) et `hist_official` (taux Trésor/BCE/NY Fed 1M–5A, sans intraday). `hist()` → `loadHist(sym,per)` lit `market_hist` (`HC`) ; absent → « disponible bientôt » dans la fiche. Changer de source = module `market/providers/*` + `market_symbols.provider`.

---

## Authentification

Supabase Auth (REST direct, sans SDK) : `doLogin()`, `doSignup()`, reset mot de passe, `checkSession()` (session dans `localStorage['sb_session']`).
- Le profil (`profiles`: name, plan, stripe_customer_id) est créé par un **trigger** à l'inscription, plan = `Free`.
- `plan` ∈ `Free | Pro | admin`. **Le client ne peut pas modifier `plan`** (grant UPDATE limité à `name`) : seul le serveur (service_role) l'écrit.
- Passer admin : `update public.profiles set plan='admin' where id=(select id from auth.users where email='...');`
- Toutes les requêtes REST utilisent `sbHeaders()` (jeton de l'utilisateur) pour que les RLS s'appliquent.

### Paiement (Stripe)
1. Le front appelle `CHECKOUT_API/create-checkout-session` avec le jeton Supabase → le serveur valide l'utilisateur et crée une session Checkout (`mode=subscription`, `client_reference_id=user_id`).
2. Le webhook `/stripe-webhook` (signature vérifiée) passe `profiles.plan` à `Pro` (`checkout.session.completed`) ou `Free` (abonnement résilié/inactif). Un `admin` n'est jamais rétrogradé.
3. Au retour (`?checkout=success`), le front attend que le webhook ait écrit le plan.
Lancer : `python paywall/strip.py` + `stripe listen --forward-to localhost:4242/stripe-webhook`.

---

## Backend — Supabase

### Configuration
Copier `.env.example` → `.env` (ignoré par git) et renseigner `SUPABASE_URL`, `SUPABASE_KEY` (publique), `SUPABASE_SERVICE_KEY` (secrète, jamais dans le front).
Dans `front.html`, renseigner `SB_URL` / `SB_KEY` (clé publique uniquement) et `CHECKOUT_API`.
Création d'un projet : exécuter `supabase/schema.sql` dans SQL Editor, puis `python import_questions.py <csv>`.

### Tables Supabase
Les tables questions sont créées par les migrations Django (préfixe `quizz_engine_`) :

| Table | Rôle |
|---|---|
| `quizz_engine_category` | Catégories (finance-de-marche, macroeconomie, quantitatif, brainteaser, python ; `quantitatif` ajoutée par `supabase/add_quant_category.sql`, couleur rose `--c-quant`) |
| `quizz_engine_theme` | Sous-thèmes (options, grecques, taux, obligations...) |
| `quizz_engine_question` | Questions (id UUID, content, explanation, difficulty, is_premium, category_id, theme_id) |
| `quizz_engine_choice` | Choix de réponse (text, is_correct, question_id) |
| `scores` | **Obsolète** (remplacée par `answers` + RPC `leaderboard`) ; plus utilisée par le front |

### Mapping catégorie Supabase → clé frontend
```js
const CAT_SLUG_MAP = {
  'finance-de-marche': 'market',
  'macroeconomie': 'macro',
  'quantitatif': 'quant',
  'brainteaser': 'brain',
  'python': 'python'
};
```

### Sécurité (RLS — définie dans supabase/schema.sql)
| Table | Lecture | Écriture |
|---|---|---|
| `profiles` | son propre profil | `name` uniquement (son propre profil) |
| `category`, `theme` | publique | admin |
| `question`, `choice` | non-premium : tous ; **premium : Pro/admin seulement** | admin |
| `scores` | obsolète — voir « Gamification, anti-triche et Classement » |
Erreur `42501` → le schéma/les policies n'ont pas été appliqués ou l'utilisateur n'est pas connecté/admin.

---

## Chargement des questions (front.html)

Les questions ne sont **plus hardcodées**. Elles sont chargées depuis Supabase au login :

```js
// Requête Supabase avec join imbriqué (questions + choices + category + theme)
async function loadQuestions() { ... }

// finishLogin() est async et attend loadQuestions() avant d'afficher l'app
async function finishLogin() {
  await loadQuestions();
  ...
}
```

Le bouton login affiche `...` pendant le chargement (`id="login-submit-btn"`).

### Shuffle des réponses
Les choix de réponse sont **mélangés aléatoirement à chaque chargement** dans `loadQuestions()` :
```js
const shuffled = [...choices].sort(() => Math.random() - 0.5);
const answers = shuffled.map(c => c.text);
const correct = shuffled.findIndex(c => c.is_correct);
```
Dans le CSV source, la bonne réponse est toujours en position A — le shuffle empêche que ce soit toujours le cas en jeu.

### Contrôle premium
- Protection **côté serveur** : la RLS ne renvoie les questions premium qu'aux plans Pro/admin. Un compte Free ne reçoit donc que les questions gratuites.
- Le verrouillage/floutage côté UI (`isLocked`, `buyPremium()`) reste en filet de sécurité mais ne se déclenche plus pour les Free.

---

## Scripts d'import / maintenance

### import_questions.py
Importe un CSV complet dans Supabase (catégories + thèmes + questions + choix).
```bash
# Ajouter dans .env : SUPABASE_SERVICE_KEY=eyJ...
python import_questions.py backend/questions.csv
```
**Nécessite `SUPABASE_SERVICE_KEY`** (la clé anon n'a pas les droits INSERT).

---

## Fonctions JavaScript principales

| Fonction | Rôle |
|---|---|
| `loadQuestions()` | **async** — fetch questions+choix depuis Supabase, peuple `QUESTIONS` |
| `doLogin()` / `doSignup()` | Supabase Auth, charge le profil (plan) |
| `sbHeaders()` | En-têtes REST avec le jeton de l'utilisateur (RLS) |
| `buyPremium()` | Crée la session Stripe Checkout via `CHECKOUT_API` |
| `finishLogin()` | **async** — attend loadQuestions(), puis affiche l'app |
| `startQuiz()` | Lance un quiz selon catégorie/difficulté |
| `renderQuestion()` | Affiche la question courante |
| `showResults()` | Affiche les résultats + appelle submitScore() |
| `renderLeaderboard()` | Classement via RPC `leaderboard` (voir section Gamification) |
| `renderMyRank(rows)` | Affiche le rang du user courant |
| `lbSetTab(tab)` | Switche entre onglets Global/Macro/Marché/Python/Brain |
| `renderLibrary()` / `libRender()` | Bibliothèque : cartes catégories, colonne de filtres (`lib.f` = Sets par groupe : cat, theme, company, job, desk, diff, status ; OU dans un groupe, ET entre groupes, compteurs par facette), liste/Thèmes |
| `libInitNew()` / `updateNewBadge()` | Balise « Nouveau » : `fq_known_<email>` (ids connus) et `fq_new_<email>` (ids nouveaux non vus) ; 1re visite = rien de nouveau |
| `libQuiz(qs)` | Quiz sur la sélection (25 max, non vues d'abord) via `startThemeQuiz` |
| `loadProgress()` / `saveProgress()` | localStorage par user email |
| `adminSubmit(e)` / `admSaveQuestion(d,id)` | **async** — crée (POST) ou modifie (PATCH + remplacement des choix) une question |
| `adminSearch(val)` | Filtre les questions en live par mot-clé (titre, contenu, thème), affiche jusqu'à 10 résultats |
| `adminSelectQuestion(id)` / `adminOpen(id,origin)` | Charge une question dans l'éditeur (choix non mélangés depuis la base) ; `adminOpen` vient aussi du crayon / bouton « + Question » de la Bibliothèque |
| `adminNew()` | Remet l'éditeur en mode création |
| `showAdmFeedback(msg, ok)` | Affiche un message de succès/erreur dans le formulaire admin |

---

## Base de données questions

### Format CSV (séparateur `;`)
```
category;theme;title;difficulty;is_premium;text;explanation;
choice_1;is_correct_1;choice_2;is_correct_2;choice_3;is_correct_3;choice_4;is_correct_4
```

### Catégories et thèmes
- `quantitatif` — catégorie vide au départ (probabilités, calcul stochastique, statistiques… à créer via l'éditeur / l'import)
- `finance-de-marche` — options, grecques, produits-structures, volatilite, taux, obligations, correlation, credit, probabilites, indices
- `macroeconomie` — politique-monetaire, pib-dette, marches-globaux
- `brainteaser` — probabilites
- `informatique` (ex-`python`, renommée par `supabase/rename_python_informatique.sql` ; clé interne du front restée `python`, `CAT_SLUG_MAP['informatique']`) — algorithmique, complexité, programmation dynamique
- Règle de classement : **brainteaser** = toute probabilité simple/conditionnelle (dés, cartes, pièces, urnes), dénombrement, logique, temps d'attente, ruine du joueur ; **finance-de-marche** = application de formules (Black-Scholes, grecques, parité, duration, VaR) ; **quantitatif** = démonstrations/modèles, calcul stochastique, statistiques, méthodes numériques, tout le ML/DL ; **informatique** = code et algorithmes

### Difficulté
- `1` = facile, `2` = moyen, `3` = difficile, `4` = très difficile, `5` = expert (**à exécuter : `supabase/update_difficulty.sql`** : contrainte 1-5 et XP du niveau 5  ; les propositions de joueurs acceptent aussi 1-5 : **relancer `supabase/add_inbox.sql`**)

### is_premium
- `True` pour les questions avancées (verrouillées pour les users Free)
- `False` pour les questions accessibles gratuitement

---

## État d'avancement du projet

### Tests
`cd tests && npm i && npm test` : smoke test navigateur (Chrome local via playwright-core, `tests/mock.js` simule Supabase et fournit des fixtures `market_*` factices : valeurs affichées = fixtures, aucun « Simulation », « Bientôt » pour les données absentes) ; `supabase/recette.sql` pour la base.

### Fait ✅
- SPA complète avec login + 7 écrans (+ admin)
- Transitions CSS entre pages (translateY)
- Mode quiz avec timer (30s/question)
- Mode révision avec filtres par thème — affiche uniquement l'explication (pas de QCM)
- Explorateur de thèmes
- Leaderboard connecté à Supabase (global + par catégorie)
- Sauvegarde de progression par user (localStorage)
- Logo intégré (PNG transparent)
- Questions chargées dynamiquement depuis Supabase (plus hardcodées)
- Script d'import CSV → Supabase (`import_questions.py`)
- Script de rattachement des thèmes (`fix_themes.py` + `fix_themes.sql`)
- Contrôle premium côté UI (questions verrouillées pour users Free)
- Shuffle des réponses à chaque chargement (bonne réponse non toujours en A)
- Floutage des questions premium dans l'onglet Révision pour users Free
- Écran admin avec formulaire d'ajout de questions directement en base Supabase (création de thème automatique si inexistant, rechargement immédiat)
- Écran admin : recherche de questions par mot-clé + pré-remplissage du formulaire pour modification
- Écran admin : mode édition (PATCH question + DELETE/re-INSERT choix) avec bannière et bouton Annuler
- `fix_themes.py` et `fix_themes.sql` supprimés (devenus inutiles avec l'admin)
- **[Session graphique]** Refonte visuelle complète :
  - Police passée de IBM Plex Mono → General Sans
  - Fond "Deep Market Nebula" animé (gradients colorés + cross-fade 28s) commun aux deux pages
  - Surface de vol WebGL 3D (mesh 120×120) sur la page login uniquement, caméra en orbite dynamique
  - 6 lueurs blanches sporadiques (`mix-blend-mode:screen`, formes organiques liquides, animation sinusoïdale sans scintillement)
  - Logo agrandi à 58px dans le header app, cache-busting `?v=2`

- **[Session redesign JetBrains]** (branche `redesign`) : refonte complète du front — noir/blanc + surfaces `#19191C`, Inter + JetBrains Mono + Doto, médaillons ronds (dégradé + disque noir + lettres), section scroll avec visuels, bandeau d'entreprises, touches de couleur, segmented controls, surface de vol pixelisée/tramée dans un cadre, logo blanc, apparition au scroll. Aucune modification de la logique JS.
- **[Session sécurité / nouvelle base]** `.env` retiré de git, clé Stripe passée en variable d'env, webhook Stripe (plan attribué côté serveur), RLS stricte (`supabase/schema.sql`), plan non modifiable par le client, scores non falsifiables, admin réservé au plan `admin`, photos compressées, doublons (`app.html`, `quizz_engine/scripts/`) supprimés, settings Django via variables d'env.

### En cours / À faire 🔧
- Créer le nouveau projet Supabase, exécuter `supabase/schema.sql`, renseigner `SB_URL`/`SB_KEY` et `.env`, réimporter les questions (le CSV complet de 140 questions est à retrouver ; `backend/questions.csv` n'est qu'un échantillon de 3 lignes)
- **Régénérer la clé Stripe** (l'ancienne `sk_test_` a été committée) et créer un prix récurrent → `STRIPE_PRICE_ID`
- Importer les questions `python`
- Teaser premium pour les comptes Free (RPC `premium_counts()` déjà dans le schéma, pas encore utilisée par le front)
- Échapper `user_name` dans le leaderboard (innerHTML)
- Déploiement public (remplacer `CHECKOUT_API`, `FRONTEND_URL`, `ALLOWED_ORIGINS`)

---

## Erreurs et pièges connus

| Problème | Cause | Solution |
|---|---|---|
| Plan Pro non attribué après paiement | Webhook non reçu | Vérifier `stripe listen` / `STRIPE_WEBHOOK_SECRET` |
| Boucle de redirect infinie | `sessionStorage` + redirect entre fichiers | Tout dans un seul fichier, pas de sessionStorage |
| `{"code":"42501"}` sur les questions | RLS ou permissions manquantes | Relancer le SQL GRANT SELECT sur les tables quizz_engine_* |
| `{"code":"42501"}` sur INSERT admin | Permissions INSERT manquantes | Relancer le SQL GRANT INSERT + policies admin |
| Questions non chargées (compteurs à `—`) | `loadQuestions()` a échoué | Ouvrir la console navigateur pour voir l'erreur |
| Quiz Python ne se lance pas | Catégorie Python non importée en base → pool vide | `startQuiz()` garde contre pool vide ; importer les questions Python |
| Script import → HTTP 401 | Clé anon utilisée à la place de service_role | Ajouter `SUPABASE_SERVICE_KEY` dans `.env` |
| Thèmes vides en révision | `theme_id` null sur les questions | Ré-importer via `import_questions.py` ou corriger dans l'écran admin |
| Surbrillance catégorie révision incorrecte | Mismatch classe CSS (`cat-macro` vs `cat-active-macro`) | Corrigé — utilise désormais `cat-{slug}` |
| Leaderboard "Erreur de chargement :" vide | `res.statusText` vide en HTTP/2 | Lire le body de la réponse d'erreur |
| Logo avec fond noir | PNG sans transparence | Traitement via Pillow (suppression pixels sombres) |
| Admin INSERT → "null value in column id" | UUID non généré côté client, pas de DEFAULT en base | `crypto.randomUUID()` fourni dans le payload INSERT |
| Admin INSERT → "null value in column title" | Champ `title` requis NOT NULL, absent du payload | Champ titre ajouté au formulaire et au payload |
| Admin INSERT → "null value in column created_at/updated_at" | Colonnes requises sans DEFAULT | `new Date().toISOString()` fourni dans le payload |
| Admin PATCH → "permission denied for table quizz_engine_question" | Droits UPDATE manquants | `GRANT UPDATE` + policy `admin_update_question` |

---

## Commandes utiles

```bash
# Importer des questions depuis un CSV
python import_questions.py backend/questions.csv

# Retirer le fond noir d'un logo PNG
python3 -c "
from PIL import Image
import numpy as np
img = Image.open('logo.png').convert('RGBA')
data = np.array(img)
mask = data[:,:,0].astype(int)+data[:,:,1].astype(int)+data[:,:,2].astype(int) < 60
data[:,:,3] = np.where(mask, 0, data[:,:,3])
Image.fromarray(data,'RGBA').save('logo.png')
"
```

---

## Bibliothèque (`#screen-library`)
Remplace Révision + Thèmes. Colonne de filtres à gauche (panneau « Filtres » ≤ 900 px), liste à droite : recherche, catégorie, thème, **entreprise** (logo `frontend/logos/<slug>.png` sur pastille blanche si présent), **métier**, **desk**, difficulté, statut (nouvelles / non vues / vues / à revoir). Statut par question depuis `userProgress` (ouvrir une carte = vue ; réponse fausse en quiz = « À revoir »). Balise **Nouveau** + compteur sur l'onglet.
- Étiquettes en base : colonnes `companies`, `jobs`, `desks` (`text[]`) sur `quizz_engine_question` → **exécuter `supabase/add_tags.sql`** sur une base existante. Sans elles, `loadQuestions()` retombe sur l'ancienne requête (pas d'étiquettes) et l'admin affiche un avertissement.
- CSV d'import : colonnes optionnelles `companies;jobs;desks` (valeurs séparées par `|`). `import_questions.py` gère aussi `kind;answer;tolerance;tolerance_mode;unit` (questions numériques) ; `backend/questions.csv` = exemple de 3 lignes au format complet (séparateur `;`).
- Admin : étiquettes (Entreprises / Métiers / Desks) en **combo box** : on choisit une valeur existante (menu filtrable, ↑↓ Entrée) ou on la crée via « + Créer » ; la graphie existante est toujours réutilisée (`admAddTag`, `cbItems`), rien n'est ajouté sans choix explicite.

---

## Quiz (`#screen-welcome` → `#screen-quiz` → `#screen-results`)
- **Réglages** (`qcfg`, `renderQuizSetup()`) : catégories multi-sélection (aucune = toutes), mode (Toutes / Non vues / À revoir), niveau des questions (Mixte / 1 / 2 / 3 = difficulté en base), chrono (45/30/20 s ou sans), longueur (10/20/30/tout). Section **Affiner** (Pro/admin ; verrou Γ pour Free → `buyPremium()`) : thème, desk, entreprise, métier. `qzMatch()` / `qzPool()` construisent le pool (non vues d'abord).
- **Récap** : `fq_quizmeta_<email>` = `{last:{cfg,score,total,pct,cat,ts}, days:{'YYYY-MM-DD':nb répondues}}` → dernier quiz, série (`quizStreak`), objectif du jour (10 questions), bouton « Reprendre » (`quizResume`).
- **Moteur** : `quizLaunch(pool,{timer,level,cfg,nav})` ; `state.timer` (0 = sans chrono) et `state.level` remplacent l'ancien `state.difficulty`. `startThemeQuiz` (Bibliothèque / dashboard) = chrono 30 s. Raccourcis clavier 1-4 / A-D / Entrée.
- **Résultats** : comparaison avec le dernier quiz, réussite par thème, revue dépliable (filtre erreurs), « Refaire les erreurs », « Rejouer », « Erreurs en Bibliothèque ».
- **Classement** : le score n'est envoyé que si le quiz compte ≥ 10 questions (`QZ_MIN_RANKED`) ; `difficulty` = « niveau|chrono ».

---

## Admin et LaTeX
- **LaTeX** : KaTeX 0.16 chargé depuis jsDelivr (`<head>`). `rt(texte)` → HTML sûr (texte échappé, maths rendues) ; délimiteurs `$…$`, `\(…\)` en ligne, `$$…$$`, `\[…\]` en bloc, `\$` = dollar littéral ; `rtCheck()` renvoie les erreurs de syntaxe. Utilisé pour énoncés, réponses et corrections (quiz, Bibliothèque, revue des résultats, aperçu admin). Sans KaTeX (hors ligne) le texte s'affiche brut.
- **Éditeur** (`#screen-admin`, onglet « Éditeur ») : deux colonnes, saisie à gauche (classement, énoncé + insertions LaTeX rapides, 4 réponses dont la bonne se choisit en cliquant la lettre, correction, étiquettes), aperçu en direct à droite (vue Quiz / Bibliothèque) et contrôles (champs, LaTeX, doublon) ; `Ctrl/⌘ + Entrée` enregistre. Accessible par le menu avatar, par « + Question » (en-tête de la Bibliothèque) et par le crayon de chaque carte (admin seulement).
- **Import en masse** (onglet « Import en masse ») : CSV collé ou fichier, même format que `import_questions.py` (+ `companies;jobs;desks` séparés par `|`), parseur CSV avec guillemets, aperçu ligne par ligne (valide / erreur / déjà en base), import par paquets de 50 avec annulation du paquet si l'insertion des choix échoue. Après un import réussi, la zone de texte et l'aperçu sont vidés (message de confirmation conservé) ; en cas de paquet en échec, ils restent pour corriger et relancer. Effacer tout le texte retire aussi l'aperçu (`importClear`).

## ADN landing dans l'app
Briques réutilisées sur Bibliothèque, Quiz, Résultats et Admin : kicker `{ mot }` + étincelle (`.sec-kicker`, `SPARK_SVG`), mot en dégradé `.hl` dans les titres, chiffres en police pixel (`.dots` / `var(--dots)` : récap, chrono, score, stats, compteurs des cartes catégories avec dégradé de catégorie), motif de points sur `.lib-cat`, étincelle + halo sur bonne réponse (`.spark.spk-pop`), score des résultats en dégradé avec étoiles ≥ 80 %, barres par thème au dégradé de la catégorie, confettis d'étincelles à l'enregistrement admin (`sparkBurst`), cadre « fenêtre » pour l'aperçu admin, mini graphique tramé Bayer (`ditherChart(canvas,valeurs,{max})`) : activité 14 jours dans le récap Quiz, progression des derniers quiz dans les Résultats (`quizMeta.hist`, 14 derniers %). Piège : ne pas nommer une classe `pop`, `hl` ou `sel` sans vérifier les collisions (`.pop` = menus du dashboard, `.hl` = texte dégradé).

**Compteur de la landing** : `#lp-qcount` (« 100+ » par défaut) est remplacé par `loadLandingCount()` → RPC `landing_question_count` (**à exécuter : `supabase/add_landing_count.sql`**), arrondie au multiple de 10 inférieur côté serveur (le vrai nombre n'est jamais exposé ; premium incluses).

**Marchés (même ADN)** : en-tête `.dash-head` (kicker `{ marchés }`, titre au mot en dégradé, pastille Simulation), cartes du haut avec motif de points, nombre de places ouvertes / compte à rebours / score d'humeur en Doto (`.mk-cd`, `.mk-sc`), jauge d'humeur au dégradé de marque, bandeau `{ à la une }` avec séparateurs en losange et étincelle (`.nw-sp`) sur les flashs, onglet de page actif souligné en dégradé, bouton Éditer en dégradé, étincelles + halo à l'ajout d'un widget ou d'une page, `EMPTY` illustré, tiroir avec kicker `{ widgets }`.

---

## Gamification, anti-triche et Classement
**À exécuter dans le SQL Editor avant de déployer le front : `supabase/add_tags.sql` puis `supabase/add_gamification.sql`** (sans lui, bannière « exécute add_gamification.sql » et quiz/classement inopérants).
- **Validation côté serveur** : `content`/`explanation`/`quizz_engine_choice` ne sont plus lisibles directement. `loadQuestions()` ne charge que les métadonnées. RPC (`rpc(name,args)` ; `MISSING_SQL` si 404) : `quiz_fetch(ids)` (énoncé + choix sans bonne réponse), `quiz_answer(qid,choice)` (valide, calcule l'XP, enregistre dans `answers`), `my_progress()`, `my_stats()`, `get_question(qid)` (seulement si déjà répondue, ou admin), `leaderboard(period,cat,lim)`, `daily_ids()`, `daily_board()`, `admin_dup_check(texts,except_id)`. Plus de `submitScore`/table `scores` côté front.
- **XP** : base par difficulté (1:10, 2:20, 3:40, 4:60, 5:80). 1er essai réussi = 100 %, ratée puis réussie un autre jour = 50 %, déjà réussie ou déjà répondue aujourd'hui = 0. **Aucun point lié au temps** ; le chrono est une option (défaut « sans chrono »).
- **Bibliothèque verrouillée** : titre/tags/difficulté/statut visibles, énoncé + correction seulement après passage en quiz (`libUnlocked`, `libLoad` → `get_question`, cache `libContent`). « Vue » = répondue en quiz ; la recherche ne porte plus sur l'énoncé.
- **Grades** `GRADES` (8 niveaux : Stagiaire café 0, Deuxième stage de fin d'étude 100, V.I.E Banque Postale 300, Graduate (0 rotations) 700, Sales Roland Garros 1 300, Monkey Pricer (VBA) 2 200, Trader 4 écrans 3 500, Quant (chinois) 5 000 XP ; seuils à calibrer), **succès** `BADGES` (calculés côté client depuis la progression), série et objectif du jour depuis `my_stats().days` (jours UTC, `dkeyU`). Grade dans le menu avatar, les résultats et le classement.
- **Défi du jour** (`#qz-daily`, `startDaily`) : 5 questions communes, classement du jour.
- **Classement** (`#screen-leaderboard`, `lb`, `renderLeaderboard`) : onglets Semaine / Cumulé / Défi du jour + catégories, carte « Ton rang » (grade, barre, `ditherChart` XP 14 jours), podium top 3, liste, succès. Noms échappés (`libEsc`), jamais d'e-mail.
- Admin : contenu via `get_question`, doublons via `admin_dup_check`.
- Départ à zéro : l'ancienne progression localStorage n'est pas migrée.

---

## Blasons et profil
**À exécuter : `supabase/add_profile.sql`** (après `add_gamification.sql`) : colonnes `profiles` (`first_name,last_name,job,avatar,badge,is_private` ; `bio` supprimée par `add_avatars.sql` ; `plan` reste non modifiable), `leaderboard`/`daily_board` enrichies (`user_id,avatar,badge,job`, masqués si privé), `public_profile(uid)`, `my_extra()` (indicateurs des blasons secrets).
- **Blasons** : `BADGES` (26, dont « Contributeur » secret = une question acceptée, « Admin » secret = plan admin, raretés c/r/e/s, glyphe, indice pour les secrets), `badgeCtx()` (progression + `gami.x` = `my_extra`), `badgeSVG(b,on)` = écu SVG à dégradé par rareté + emblème (`BADGE_GLYPH`), `badgeDefs()` injecte les dégradés, `renderBadges()` (compteur + filtre par rareté, dans le Classement). Secrets affichés « ??? » + indice. « Podium » mémorisé dans `localStorage['arb_podium_<email>']` quand on est top 3 de la semaine.
- **Profil** (`#screen-profile`, `accGo('profile')`, entrée « Mon profil » du menu avatar) : prénom, nom, poste, description (280), avatar prédéfini (`AVATARS`, 12 : `AV_X` + glyphes des blasons), blason affiché (parmi les débloqués), profil privé ; aperçu en direct ; `profSave()` PATCH `profiles`. `currentUser` porte `first,last,job,bio,avatar,badge,priv` (`profExtra()` ; `profCols=false` si les colonnes n'existent pas). `avDisc(id,name,cls)` = pastille d'avatar/initiales.
- Classement : avatar + blason + poste, clic sur une ligne/podium → fiche (`openFiche` → `public_profile`). Un profil privé apparaît « Anonyme » sans avatar ni fiche.
- Limite : le blason affiché est choisi côté client (le serveur ne vérifie que le format).
- **Avatars à débloquer** (`supabase/add_avatars.sql`, à exécuter après `add_profile.sql`) : `AVATARS` (28, dont « Sudo (il a les clés) » secret, réservé au plan admin : `avList()` le cache aux autres, `check_avatar` le refuse (**à exécuter : `supabase/add_avatar_admin.sql`**) ; noms humoristiques ; **à exécuter : `supabase/update_grades.sql`** après `add_contrib_xp.sql` : `[id,nom,rareté c/r/e/l,XP minimum,dégradé]`, seuils = ceux de `GRADES`), `avOpen`, `avGrade`. Cadre par rareté (`.av-disc.r-*`, header `.hd-av.r-*` ; légendaire = anneau doré animé). Grille du profil : verrous + « grade X requis », compteur, prochain déblocage ; message « Avatar débloqué » à la promotion (résultats). Serveur : `avatar_min_xp()` + trigger `check_avatar` refusent un avatar verrouillé. Plus de description de profil.

---

Les corrections longues (`.explanation-text`, `.lq-ex`, `.qt-x`) défilent dans leur boîte (`max-height:min(62vh,560px)`, formules en bloc défilantes) : aucune limite de longueur de correction.

## Questions numériques
**À exécuter : `supabase/add_numeric.sql`** (après `add_gamification.sql`) : colonnes `quizz_engine_question` `kind('mcq'|'numeric'), answer_value, tolerance, tolerance_mode('abs'|'pct'), unit` ; `answer_value`/`tolerance*` non lisibles directement (seuls `kind`, `unit` le sont) ; `parse_num(text)` (virgule/point, espaces, `%` ignoré) ; `quiz_fetch` (+`kind`,`unit`), `quiz_answer(qid, choice, val)`, `get_question` étendus. XP identique aux QCM ; `answers.given_value` conserve la valeur saisie.
- Quiz : `renderNumInput()` (champ `#qn-in`, unité, Entrée valide, pas de raccourcis A-D), `submitNumeric()` → `quiz_answer({qid,val})`, affichage vert/rouge + « Valeur attendue 0,52 (± 0,01) » (`numAns`, `fmtNum`), chrono → `autoFail` (val null). Résultats : « Ta réponse / Valeur attendue ». Bibliothèque : `libBody` gère `kind:'numeric'` ; pastille « Numérique » (`.lq-tag.num`). `loadQuestions` : replis si `kind`/étiquettes absents (`numCols`, `tagCols`).
- Admin : sélecteur « Type de question » (QCM / Numérique) → carte valeur attendue + tolérance (absolue/%) + unité (`admKind`, `admNm`, `parseNum`), aperçu en direct, pas de choix insérés ; édition via `get_question`. Import CSV : colonnes optionnelles `kind;answer;tolerance;tolerance_mode;unit` (modèle mis à jour).

---

## Images (Supabase Storage)
**À exécuter : `supabase/add_storage.sql` (buckets `logos`, `quiz`, `avatars`, publics en lecture, sans listage), puis `add_logos.sql` (logos du marché) et `add_quiz_images.sql` (images de quiz).** Le front réduit l'image dans le navigateur (`imgToWebp(file,max,maxBytes)` : canvas → WebP) puis l'envoie avec le jeton de l'utilisateur (`stoUpload(bucket,path,blob)`) ; les politiques Storage décident (admin, ou son propre dossier `<uid>/`).
- **Logos d'entreprises (Bibliothèque)** : l'admin choisit une entreprise dans l'éditeur → ligne « Changer le logo » (`admRenderFirms`) → `logos/firms/<slug>.webp` (≤ 256 px, ≤ 40 Ko). Lecture : `firmSrc(slug)` puis repli `firmFb` sur `frontend/logos/<slug>.png` puis rien. Le bandeau de la landing (`.firms`) n'est pas touché (PNG livrés).
- **Images de quiz** : colonnes `quizz_engine_question.image/image_alt/explanation_image/explanation_image_alt` et `quizz_engine_choice.image/image_alt` ; la base ne garde que `<uuid>.webp` (contrainte, pas d'URL externe) et ces colonnes ne sont lisibles que par `quiz_fetch`, `quiz_answer` (image de la correction) et `get_question`. Front : `qImg(fichier,alt)` (valide le nom, alt échappé), affichage dans le quiz, la correction, la Bibliothèque, la revue des résultats et l'aperçu admin. Éditeur : zone `+ Image` sous l'énoncé et la correction seulement, **pas d'image par réponse** (`admImgs`, `ADM_SLOTS=['q','e']`, `admImgRender`), ≤ 800 px et ≤ 150 Ko, **texte alternatif obligatoire**, « Retirer » détache l'image (le fichier reste dans le bucket). Colonnes absentes : message « exécute add_quiz_images.sql ».
- **Limite assumée** : une image de question premium est lisible par quiconque connaît son nom aléatoire.

---

## Question du jour
**À exécuter : `supabase/add_qotd.sql`** (après `add_quiz_images.sql` et `add_contrib_pro.sql`). Un admin choisit **une question par jour** ; elle s'affiche dans le widget `qotd` du dashboard de tous les joueurs, qui répondent directement dedans (`quiz_answer`, XP et correction comme au quiz).
- **Base** : table `daily_question(day, question_id)` sans droit direct ; RPC `qotd_today()` (énoncé sans bonne réponse + `done`), `qotd_hidden()` (ids programmés aujourd'hui ou plus tard, vide pour un admin), admin : `qotd_list()`, `qotd_set(p_day,p_qid)` (refuse une date passée), `qotd_delete(p_day)`. Jours UTC. `quiz_fetch`/`quiz_answer`/`get_question` ouvrent la question du jour **à tous les comptes même si elle est premium**, ce jour-là seulement ; `daily_ids` (Défi du jour) ne la tire pas.
- **Bibliothèque** : `loadQuestions()` retire les ids de `qotd_hidden` ; la question réapparaît toute seule le lendemain.
- **Widget** : module `QOD` (`qtLoad`, `qtSend`, `qtSolved`), rechargé toutes les 5 min ; poussé **une seule fois** en haut de la 1re page de chaque dashboard (`load()` → drapeau `qotdDone` ; le joueur peut le retirer) ; **hors limite Free** (`nW()`). Ne pas nommer une variable `QT` (déjà : table sujet → thèmes).
- **Admin** : onglet « Question du jour » (`qdLoad`, `qdSearch`/`qdChoose` pour piocher dans la Bibliothèque, `qdSchedule`, `qdRemove`, `qdCreate` = éditeur avec `admQotd`, la question publiée est programmée automatiquement ; remplacer un jour déjà pris demande un second clic).

## Boîte aux lettres des admins (propositions de questions, signalements)
**À exécuter : `supabase/add_inbox.sql`** (après `add_gamification.sql`). Les joueurs (tous les comptes connectés, **5 envois / 24 h**, côté base) proposent une question ou écrivent un message ; tous les admins voient tout. Pas de retour au joueur, pas d'e-mail.
- **Base** : table `inbox` (RLS sans politique, aucun droit direct) ; tout passe par `inbox_submit(p_kind,p_topic,p_body,p_payload,p_context)` (validation : `inbox_check_question`, taille, catégorie existante, `context.qid` = question existante), `inbox_list(p_filter)` (nom de l'auteur, jamais l'e-mail), `inbox_count()`, `inbox_resolve(p_id,p_status,p_note)`, `inbox_delete(p_id)`. Statuts : `new`, `accepted`, `rejected`, `done`.
- **Joueur** : `#screen-contact` affiche **un seul formulaire selon l'entrée** (`contactOpen(tab,from)`, `renderContact`, pas d'onglets). **« Proposer une question »** : bouton dans l'en-tête de la Bibliothèque (`#lib-prop`, joueurs seulement ; les admins ont « + Question ») → formulaire QCM ou numérique (`ctDraft`/`ctCheck`/`ctSendQuestion`, formules vérifiées par `rtCheck`), lien « ← Retour à la Bibliothèque ». **Menu avatar « Signaler / poser une question »** (`#nav-contact`) → formulaire de message global (`ctMsgMount`) avec sujets *Signaler un problème / Poser une question sur l'application (`ask`) / Suggestion-demande / Autre* (`CT_TOPICS`). Bouton « Signaler un problème » dans la correction du quiz et sur les cartes de la Bibliothèque → fenêtre `ctReport(qid)` (le message porte `context.qid`). Côté admin, un message `ask` s'affiche « Poser une question sur l'application » avec l'icône « ? » (à ne pas confondre avec une proposition de question de quiz, `kind='question'`).
- **Admin** : onglet « Boîte de réception » de l'écran Admin (`ibLoad`, `ibRender`, filtres À traiter / Traités / Tous) avec pastille (`ibCount`, toutes les 2 min) sur l'onglet, l'entrée « Admin » du menu et l'avatar. Message : lu en **texte** (`libEsc`), « Marquer traité », « Remettre à traiter », suppression en deux temps. Question : « Ouvrir dans l'éditeur » (`adminFromProposal` : champs pré-remplis, bannière « Proposition de … », bouton « Accepter et publier ») → l'admin modifie librement, `adminSubmit` publie (doublons, images, étiquettes comme d'habitude) puis `inbox_resolve('accepted')` ; « Rejeter la proposition » (motif facultatif) ou depuis la liste. `admProposal` est remis à zéro par `adminNew` / `adminSelectQuestion`. `rpc()` accepte une réponse vide (fonctions sans retour).
- **Récompense** (`supabase/add_contrib_xp.sql`, après `add_inbox.sql`, `add_profile.sql`, `add_avatars.sql`) : accepter une proposition (`inbox_resolve(…,'accepted')`, `kind='question'`) crée côté serveur un bonus de **50 XP** dans `xp_bonus` (unique par envoi : jamais payé deux fois ; survit à la suppression de l'envoi). Le bonus compte dans `my_stats`, le classement (semaine, cumulé, catégorie), `public_profile` et le déblocage des avatars (`check_avatar`) ; `my_extra().contrib` alimente le blason secret `author`. Le front met `gami.xp_total` à jour par `+res.xp` (et non `res.total_xp`, qui n'inclut pas le bonus). Aucune notification au joueur.
- **Pro offert** (`supabase/add_contrib_pro.sql`, après `add_contrib_xp.sql`) : à la **25ᵉ** proposition acceptée (lignes de `xp_bonus` du joueur), `inbox_resolve` passe `profiles.plan` de `Free` à `Pro` (définitif ; `Pro`/`admin` jamais modifiés ; aucune notification). Limite : un compte ayant aussi un abonnement Stripe peut être remis à Free par le webhook.
- Pas d'image dans une proposition (le bucket `quiz` reste réservé aux admins). Les photos de profil importées par les joueurs ont été **abandonnées** (`supabase/remove_avatar_photos.sql` nettoie une base où elles avaient été activées).

---

## Robustesse et accessibilité
- **Réseau** : `rpc()` a un délai de 15 s (`AbortController`), des messages clairs (hors ligne / trop lent) et traite un 401 non renouvelable par `sessionExpired()` (retour à la connexion). Bandeau `#net-banner` hors ligne. `nextQuestion()` ignore le double-clic ; `state.done` ignore les réponses tardives après « Terminer ». Une réponse dont la confirmation est perdue n'est pas rejouée automatiquement (le serveur ne compte pas l'XP deux fois).
- **Accessibilité** : bloc « Accessibilité » en fin de script : éléments cliquables non natifs (`.nav-tab,.lq-h,.pd[data-u],.lb-row[data-u],.rv-h`) → `role=button`, `tabindex=0`, Entrée/Espace ; `aria-pressed` (segmented controls), `aria-current` (navigation), `aria-expanded` (cartes dépliables), labels des champs `.ad-f` ; lien d'évitement ; fiche joueur en `role=dialog` (focus, Échap) ; texte caché `.sr-only` « Bonne/Mauvaise réponse » ; `--text3` relevé à .54 (contraste).
- **Recette** : `supabase/recette.sql` (lecture seule, doit afficher « 0 échec(s) » ; contrôle aussi la boîte aux lettres) ; `supabase/fix_parse_num.sql` = correctif déjà intégré à `add_numeric.sql`.

---

## Mise en ligne (bêta fermée)
Guide pas-à-pas : `DEPLOY.md`. Front sur Cloudflare Pages (`frontend/`, `_headers` = CSP/noindex, `_redirects` → `front.html`, `robots.txt` Disallow). **Code d'invitation obligatoire** (`INVITE_REQUIRED`, champ `#signup-invite`) vérifié côté serveur par le hook Auth `hook_before_user_created` (`supabase/add_invites.sql`, table `invite_codes`, RPC admin `invite_list/create/delete`) ; le hook doit être activé dans le dashboard. `CHECKOUT_API` vide = « Passer Pro » affiche que l'abonnement n'est pas ouvert ; Pro donné par SQL. Polices (`frontend/fonts/`) et KaTeX (`frontend/vendor/katex/`) auto-hébergés : plus aucun CDN ni favicon Google (`LOGO_PROVIDER` renvoie null → initiales). CSP : seules exceptions réseau OKX/Binance/Deribit/alternative.me/Supabase.

**Éditeur admin — suppression** : en mode modification, bouton « Supprimer la question » (`admDelete`, confirmation en deux temps, `DELETE quizz_engine_question?id=eq.<id>` ; choix, réponses des joueurs et question du jour partent en cascade). **Cartes de catégorie** `.lib-cats` : grille `auto-fill minmax(220px,1fr)` (le nombre pixel `.big` ne se comprime pas). **Piège bloqueurs de pubs** : ne jamais préfixer une classe ou un id par `ad-`, `ads-`, `banner`… (Arc/Dia masquent ces éléments) ; le préfixe de l'admin est `mg-` / `adm-`.
