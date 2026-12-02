"""
Import questions CSV → Supabase

Usage:
    python import_questions.py questions.csv

Le CSV peut être séparé par ; ou , (détecté automatiquement) avec ce format :
category;theme;title;difficulty;is_premium;text;explanation;
choice_1;is_correct_1;choice_2;is_correct_2;choice_3;is_correct_3;choice_4;is_correct_4

Nécessite la SERVICE ROLE KEY (pas la clé publique) :
- Supabase Dashboard → Settings → API → service_role key
- Mettre dans .env : SUPABASE_SERVICE_KEY=...
"""

import csv


def split_tags(v):
    """'Goldman Sachs|JP Morgan' -> ['Goldman Sachs', 'JP Morgan'] (colonne optionnelle)."""
    return [t.strip() for t in (v or '').split('|') if t.strip()]
import sys
import os
import json
import urllib.request
import urllib.error
from dotenv import load_dotenv

load_dotenv()

SB_URL = os.environ['SUPABASE_URL'].rstrip('/')
# La service role key est obligatoire pour INSERT/UPDATE (la clé anon est en lecture seule)
SB_KEY = os.environ.get('SUPABASE_SERVICE_KEY')
if not SB_KEY:
    print("Erreur : SUPABASE_SERVICE_KEY manquant dans .env")
    print("Trouvez-la dans : Supabase Dashboard → Settings → API → service_role")
    sys.exit(1)

HEADERS = {
    'apikey': SB_KEY,
    'Authorization': 'Bearer ' + SB_KEY,
    'Content-Type': 'application/json',
    'Prefer': 'return=representation'
}


def sb_get(table, params=''):
    url = f"{SB_URL}/rest/v1/{table}?{params}"
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


def sb_post(table, data, upsert_on=None):
    url = f"{SB_URL}/rest/v1/{table}"
    headers = dict(HEADERS)
    if upsert_on:
        headers['Prefer'] = 'resolution=merge-duplicates,return=representation'
        url += f'?on_conflict={upsert_on}'
    body = json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(f"  ERREUR {e.code}: {body}")
        return None


def get_or_create_category(name, slug, cache):
    if slug in cache:
        return cache[slug]
    existing = sb_get('quizz_engine_category', f'slug=eq.{slug}')
    if existing:
        cache[slug] = existing[0]['id']
        return cache[slug]
    result = sb_post('quizz_engine_category', {'name': name, 'slug': slug})
    if result:
        cache[slug] = result[0]['id']
        return cache[slug]
    return None


def get_or_create_theme(name, slug, category_id, cache):
    key = f"{category_id}:{slug}"
    if key in cache:
        return cache[key]
    existing = sb_get('quizz_engine_theme', f'slug=eq.{slug}&category_id=eq.{category_id}')
    if existing:
        cache[key] = existing[0]['id']
        return cache[key]
    result = sb_post('quizz_engine_theme', {
        'name': name,
        'slug': slug,
        'category_id': category_id,
        'description': ''
    })
    if result:
        cache[key] = result[0]['id']
        return cache[key]
    return None


def main():
    if len(sys.argv) < 2:
        print("Usage: python import_questions.py <fichier.csv>")
        sys.exit(1)

    csv_path = sys.argv[1]
    if not os.path.exists(csv_path):
        print(f"Fichier introuvable : {csv_path}")
        sys.exit(1)

    cat_cache = {}
    theme_cache = {}
    imported = 0
    errors = 0

    with open(csv_path, newline='', encoding='utf-8') as f:
        header = f.readline()
        f.seek(0)
        delimiter = ';' if header.count(';') >= header.count(',') else ','
        rows = list(csv.DictReader(f, delimiter=delimiter))

    print(f"{len(rows)} questions à importer...")

    for i, row in enumerate(rows):
        cat_slug = row['category'].strip()
        theme_raw = row['theme'].strip()
        theme_slug = theme_raw.lower().replace(' ', '-').replace('_', '-')

        # Catégorie
        cat_id = get_or_create_category(cat_slug, cat_slug, cat_cache)
        if not cat_id:
            print(f"  [{i+1}] SKIP — impossible de créer la catégorie '{cat_slug}'")
            errors += 1
            continue

        # Thème
        theme_id = get_or_create_theme(theme_raw, theme_slug, cat_id, theme_cache)

        # Question
        is_premium = row['is_premium'].strip().lower() in ('true', '1', 'yes', 'oui')
        difficulty = int(row['difficulty'].strip()) if row['difficulty'].strip().isdigit() else 2

        q_data = {
            'category_id': cat_id,
            'theme_id': theme_id,
            'title': row.get('title', '').strip(),
            'content': row['text'].strip(),
            'explanation': row['explanation'].strip(),
            'difficulty': difficulty,
            'is_premium': is_premium,
            'companies': split_tags(row.get('companies')),
            'jobs': split_tags(row.get('jobs')),
            'desks': split_tags(row.get('desks')),
        }
        numeric = (row.get('kind') or '').strip().lower().startswith('num')
        if numeric:   # question numérique : valeur attendue + tolérance, pas de choix (colonnes de add_numeric.sql)
            try:
                q_data['answer_value'] = float((row.get('answer') or '').strip().replace(',', '.').replace('%', '').replace(' ', ''))
                q_data['tolerance'] = float((row.get('tolerance') or '0').strip().replace(',', '.') or 0)
            except ValueError:
                print(f"  [{i+1}] SKIP — valeur ou tolérance numérique invalide: {row.get('title','?')}")
                errors += 1
                continue
            q_data['kind'] = 'numeric'
            q_data['tolerance_mode'] = 'pct' if (row.get('tolerance_mode') or '').strip().lower().startswith(('pct', '%', 'percent')) else 'abs'
            q_data['unit'] = (row.get('unit') or '').strip() or None

        q_result = sb_post('quizz_engine_question', q_data)
        if not q_result:
            print(f"  [{i+1}] ERREUR insertion question: {row.get('title','?')}")
            errors += 1
            continue

        q_id = q_result[0]['id']

        # Choices (4 par question)
        choices = []
        for n in range(1, 5):
            if numeric: break
            text = row.get(f'choice_{n}', '').strip()
            is_correct_raw = row.get(f'is_correct_{n}', 'false').strip().lower()
            is_correct = is_correct_raw in ('true', '1', 'yes', 'oui')
            if text:
                choices.append({'question_id': q_id, 'text': text, 'is_correct': is_correct})

        if choices:
            sb_post('quizz_engine_choice', choices)

        imported += 1
        if (i + 1) % 10 == 0:
            print(f"  {i+1}/{len(rows)} importées...")

    print(f"\nTerminé. {imported} importées, {errors} erreurs.")


if __name__ == '__main__':
    main()
