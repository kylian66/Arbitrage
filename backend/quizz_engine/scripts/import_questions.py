from django.core.management.base import BaseCommand
from quizz_engine.models import Category, Theme, Question, Choice
import csv
import os
from django.utils.text import slugify



class Command(BaseCommand):
    help = "Import questions depuis CSV"

    def add_arguments(self, parser):
        parser.add_argument('file_path', type=str)

    def handle(self, *args, **kwargs):
        file_path = kwargs['file_path']
        import_quizz(file_path)


def import_quizz(file_path):
    if not os.path.exists(file_path):
        print(f"❌ Fichier introuvable : {file_path}")
        return

    with open(file_path, mode='r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(
            f,
            delimiter=';',
            quotechar='"',
            doublequote=True,
            skipinitialspace=True
        )

        for i, row in enumerate(reader, 1):

            row = {k.strip().lower(): v.strip() if v else "" for k, v in row.items()}

            if i == 1:
                print(f"DEBUG - Clés détectées : {list(row.keys())}")
                print(f"DEBUG - Valeur du titre : '{row.get('title')}'")

            try:
                if not row.get('category'):
                    print(f"⚠️ Ligne {i} ignorée (category vide)")
                    continue

                cat, _ = Category.objects.get_or_create(
                    slug=row['category'],
                    defaults={'name': row['category'].replace('-', ' ').title()}
                )

                if not row.get('theme', "").strip():
                    print(f"❌ Ligne {i} ignorée (theme vide)")
                    continue

                theme_obj, _ = Theme.objects.get_or_create(
                    category=cat,
                    slug=slugify(row.get("theme", "").strip()),
                    defaults={
                        "name": row.get("theme", "").strip().replace('-', ' ').title()
                    }
                )

                if not row.get('title'):
                    print(f"❌ Ligne {i} ignorée (title vide)")
                    continue

                q = Question.objects.create(
                    category=cat,
                    theme=theme_obj,
                    title=row['title'],
                    content=row['text'],
                    explanation=row['explanation'],
                    difficulty=int(row['difficulty']),
                    is_premium=row['is_premium'].upper() == 'TRUE'
                )

                for j in range(1, 5):
                    Choice.objects.create(
                        question=q,
                        text=row[f'choice_{j}'],
                        is_correct=row[f'is_correct_{j}'].upper() == 'TRUE'
                    )

                print(f"✅ [{i}] Ajouté : {row['title']}")

            except Exception as e:
                print(f"❌ Erreur ligne {i} ({row.get('title')}): {e}")