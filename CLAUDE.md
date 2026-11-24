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
│   ├── quizz_engine/       ← App Django (modèles, API Django Ninja)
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
#screen-welcome     ← Accueil avec sélection de catégorie
#screen-revision    ← Mode révision (questions dépliables, explication seule — pas de QCM)
#screen-explorer    ← Explorateur de thèmes
#screen-quiz        ← Quiz interactif avec timer
#screen-results     ← Résultats après quiz
#screen-leaderboard ← Classement global + par catégorie
#screen-admin       ← Panneau admin : ajout de questions directement en base
```

### Navigation (onglets en haut)
```
QUIZ | RÉVISION | THÈMES | CLASSEMENT | + ADMIN
```
L'onglet ADMIN est affiché en or. À terme, le masquer pour les non-dev via `updateUserUI()` selon `currentUser.plan`.

---

## Design System

### Couleurs CSS (variables dans :root)
```css
--bg: #03060c          /* Fond principal (mis à jour) */
--bg2: #070b12         /* Fond secondaire (header, cards) */
--bg3: #0d1219         /* Fond tertiaire (inputs, badges) */
--border: rgba(255,255,255,0.08)   /* Bordures */
--gold: #f0b429        /* Couleur accent principale (jaune-or) */
--gold2: #e09800       /* Accent hover */
--gold-dim: rgba(240,180,41,0.10)
--green: #00d97e       /* Correct / positif */
--red: #ff4757         /* Incorrect / négatif */
--blue: #3d9df3
--purple: #a78bfa
--text: rgba(255,255,255,0.70)
--text2: rgba(255,255,255,0.50)
--text3: rgba(255,255,255,0.30)
--white: #ffffff
--glass: rgba(255,255,255,0.03)
```

### Typographie
- `General Sans` — police principale (remplace IBM Plex Mono)
- `IBM Plex Mono` / `IBM Plex Sans` — plus utilisées

### Logo
- Fichier : `frontend/logo.png` (fond transparent)
- Référencé en HTML avec `src="logo.png?v=2"` (cache-busting)
- Dans le header app : `height: 58px`
- Dans le header login : `width: 187px; height: auto`
- **Attention** : le chemin doit être `src="logo.png"` (relatif à `front.html`), **pas** `src="frontend/logo.png"`

---

## Architecture visuelle (fond + animations)

### Fond commun aux deux pages — Deep Market Nebula
Les deux pages (`#page-login` et `#page-app`) ont `background: transparent`.
Le fond est rendu par une `<div class="nebula-bg">` placée directement dans `<body>` (z-index:1), **avant** les deux divs de page.

```css
/* Couche statique : 4 gradients elliptiques colorés + linear-gradient de base */
.nebula-bg { background: radial-gradient(or) + radial-gradient(bleu) + ... + linear-gradient(#03060c→#060b14); }

/* Couche animée : pseudo-élément ::after qui cross-fade en 28s */
.nebula-bg::after { animation: nebulaShift 28s ease-in-out infinite; }
@keyframes nebulaShift { 0%,100%{opacity:0} 50%{opacity:1;transform:scale(1.06)} }
```

### Surface de vol WebGL — login uniquement
- `<canvas id="volsurface-canvas">` est à l'intérieur de `#page-login` (z-index:0 dans ce contexte)
- `background: transparent`, WebGL initialisé avec `alpha:true, premultipliedAlpha:false`, `clearColor(0,0,0,0)` → la nebula est visible entre les zones vides du mesh
- Caméra en orbite : `angle = t * 0.14`, `camH = 2.1 + sin(t*0.11)*0.55`, `camDist = 4.6 + sin(t*0.07)*0.5`
- Un `MutationObserver` stoppe l'animation (`cancelAnimationFrame`) quand `#page-login` reçoit la classe `page-out`

### Lueurs sporadiques — communes aux deux pages
6 divs `.glow-spot` (`.gs1`→`.gs6`) dans `<body>` au z-index:60 (au-dessus des deux pages).
- Blanches : `rgba(255,255,255,0.20)`, `mix-blend-mode: screen` (effet d'éclaircissement)
- Grandes (200–420px), formes non-circulaires (width ≠ height)
- **Une seule animation par spot** : `@keyframes gsWave` fusionne opacité + morphing border-radius + scale
- `ease-in-out` sur toute la keyframe → courbe sinusoïdale douce, zéro scintillement
- `will-change: opacity, transform` pour compositing GPU
- Délais décalés (0s→15s) et durées variées (16s→29s) : elles n'apparaissent jamais en même temps

```css
@keyframes gsWave {
  0%  { opacity:0;    transform:scale(0.88); border-radius:58% 42% 62% 38% / 48% 64% 36% 52%; }
  50% { opacity:0.42; transform:scale(1.06); border-radius:44% 56% 48% 52% / 64% 38% 60% 40%; }
  100%{ opacity:0;    transform:scale(0.88); border-radius:58% 42% 62% 38% / 48% 64% 36% 52%; }
}
```

### Structure HTML du body
```html
<body>
  <div class="nebula-bg"></div>          <!-- fond, z-index:1 -->
  <div class="glow-spot gs1"></div>      <!-- lueurs, z-index:60 -->
  ...
  <div class="glow-spot gs6"></div>

  <div id="page-login">                  <!-- z-index:50, background:transparent -->
    <canvas id="volsurface-canvas"></canvas>
    <div class="login-video-overlay"></div>
    ...
  </div>

  <div id="page-app">                    <!-- z-index:40, background:transparent -->
    ...
  </div>
</body>
```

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
| `quizz_engine_category` | Catégories (finance-de-marche, macroeconomie, brainteaser, python) |
| `quizz_engine_theme` | Sous-thèmes (options, grecques, taux, obligations...) |
| `quizz_engine_question` | Questions (id UUID, content, explanation, difficulty, is_premium, category_id, theme_id) |
| `quizz_engine_choice` | Choix de réponse (text, is_correct, question_id) |
| `scores` | Scores du leaderboard (email, name, score, total, category, created_at) |

### Mapping catégorie Supabase → clé frontend
```js
const CAT_SLUG_MAP = {
  'finance-de-marche': 'market',
  'macroeconomie': 'macro',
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
| `scores` | utilisateurs connectés | insert de ses propres scores (`user_id = auth.uid()`, email du JWT) |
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
| `submitScore(data)` | POST vers Supabase /rest/v1/scores |
| `renderLeaderboard()` | Fetch scores Supabase + affichage classement |
| `aggregateScores(rows, filterCat)` | Groupe les scores par user, calcule best/avg/count |
| `renderMyRank(rows)` | Affiche le rang du user courant |
| `lbSetTab(tab)` | Switche entre onglets Global/Macro/Marché/Python/Brain |
| `renderRevision()` | Mode révision avec filtres par thème |
| `revSetCat(el)` | Sélectionne une catégorie (surbrillance couleur par catégorie) |
| `renderRevisionCards()` | Génère les cards dépliables (affiche explication seule, pas de QCM) |
| `toggleRevCard()` | Déplie/replie une réponse |
| `renderThemeExplorer()` | Explorateur de thèmes |
| `loadProgress()` / `saveProgress()` | localStorage par user email |
| `submitNewQuestion(e)` | **async** — crée (POST) ou modifie (PATCH) une question selon le mode actif |
| `adminSearch(val)` | Filtre les questions en live par mot-clé (titre, contenu, thème), affiche jusqu'à 10 résultats |
| `adminSelectQuestion(id)` | Charge une question dans le formulaire et passe en mode édition |
| `adminCancelEdit()` | Remet le formulaire en mode création |
| `showAdmFeedback(msg, ok)` | Affiche un message de succès/erreur dans le formulaire admin |

---

## Base de données questions

### Format CSV (séparateur `;`)
```
category;theme;title;difficulty;is_premium;text;explanation;
choice_1;is_correct_1;choice_2;is_correct_2;choice_3;is_correct_3;choice_4;is_correct_4
```

### Catégories et thèmes
- `finance-de-marche` — options, grecques, produits-structures, volatilite, taux, obligations, correlation, credit, probabilites, indices
- `macroeconomie` — politique-monetaire, pib-dette, marches-globaux
- `brainteaser` — probabilites
- `python` — pandas, algorithmique *(non encore dans Supabase)*

### Difficulté
- `1` = facile, `2` = moyen, `3` = difficile

### is_premium
- `True` pour les questions avancées (verrouillées pour les users Free)
- `False` pour les questions accessibles gratuitement

---

## État d'avancement du projet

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

- **[Session sécurité / nouvelle base]** `.env` retiré de git, clé Stripe passée en variable d'env, webhook Stripe (plan attribué côté serveur), RLS stricte (`supabase/schema.sql`), plan non modifiable par le client, scores non falsifiables, admin réservé au plan `admin`, photos compressées, doublons (`app.html`, `quizz_engine/scripts/`) supprimés, settings Django via variables d'env.

### En cours / À faire 🔧
- Créer le nouveau projet Supabase, exécuter `supabase/schema.sql`, renseigner `SB_URL`/`SB_KEY` et `.env`, réimporter les questions (le CSV complet de 140 questions est à retrouver ; `backend/questions.csv` n'est qu'un échantillon de 3 lignes)
- **Régénérer la clé Stripe** (l'ancienne `sk_test_` a été committée) et créer un prix récurrent → `STRIPE_PRICE_ID`
- Importer les questions `python`
- Teaser premium pour les comptes Free (RPC `premium_counts()` déjà dans le schéma, pas encore utilisée par le front)
- Refresh token Supabase (la session expire au bout d'1 h) ; échapper `user_name` dans le leaderboard (innerHTML)
- Déploiement public (remplacer `CHECKOUT_API`, `FRONTEND_URL`, `ALLOWED_ORIGINS`)

---

## Erreurs et pièges connus

| Problème | Cause | Solution |
|---|---|---|
| Plan Pro non attribué après paiement | Webhook non reçu | Vérifier `stripe listen` / `STRIPE_WEBHOOK_SECRET` |
| Boucle de redirect infinie | `sessionStorage` + redirect entre fichiers | Tout dans un seul fichier, pas de sessionStorage |
| `{"code":"42501"}` sur les questions | RLS ou permissions manquantes | Relancer le SQL GRANT SELECT sur les tables quizz_engine_* |
| `{"code":"42501"}` sur scores | RLS manquante | Relancer le SQL de permissions scores |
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
