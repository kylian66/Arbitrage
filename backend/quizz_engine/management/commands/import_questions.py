import csv
from django.core.management.base import BaseCommand
from django.db import transaction
from quizz_engine.models import Category, Question, Choice, Theme
from django.utils.text import slugify
import os


class Command(BaseCommand):
    help = "Importe massivement des questions depuis un csv"

    def add_arguments(self, parser):
        parser.add_argument("csv_file", type=str)

    def handle(self, *args, **options):
        path = options["csv_file"]

        if not os.path.exists(path):
            self.stdout.write(self.style.ERROR(f"Fichier introuvable : {path}"))
            return

        try:
            with open(path, mode="r", encoding="utf-8-sig") as f:
                content = f.read(2048)
                f.seek(0)
                dialect = csv.Sniffer().sniff(content)

                if dialect.delimiter not in [",", ";"]:
                    dialect.delimiter = ","

                reader = csv.DictReader(f, delimiter=dialect.delimiter)
                rows = list(reader)
            self.stdout.write(self.style.SUCCESS(f"Lecture réussie : {len(rows)} lignes détectées (Séparateur: '{dialect.delimiter}')"))

            if rows:
                self.stdout.write(f"Colonnes trouvées : {list(rows[0].keys())}")

            with transaction.atomic():
                for i, row in enumerate(rows, 1):
                    if "category" not in row or "text" not in row:
                        raise KeyError(f"Colonnes category ou text manquantes à la ligne {i}")

                    cat_name = row["category"].strip()
                    category, _ = Category.objects.get_or_create(
                        name=cat_name,
                        defaults={"slug": slugify(cat_name)}
                    )

                    theme_name = row.get("theme", "").strip()
                    theme = None
                    if theme_name:
                        theme, _ = Theme.objects.get_or_create(
                            category=category,
                            name=theme_name,
                            defaults={"slug": slugify(theme_name)}
                        )

                    question = Question.objects.create(
                        category=category,
                        theme=theme,
                        title=row.get("title", "").strip() or row["text"].strip()[:100],
                        content=row["text"].strip(),
                        explanation=row.get("explanation", "").strip(),
                        difficulty=int(row.get("difficulty", 1)),
                        is_premium=row.get("is_premium", "false").lower() == "true"
                    )

                    choices_to_create = []
                    for j in range(1, 6):
                        choice_text = row.get(f"choice_{j}")
                        if choice_text and choice_text.strip():
                            is_correct = str(row.get(f"is_correct_{j}", "False")).lower() == "true"
                            choices_to_create.append(Choice(
                                question=question,
                                text=choice_text.strip(),
                                is_correct=is_correct
                            ))
                    if choices_to_create:
                        Choice.objects.bulk_create(choices_to_create)

            self.stdout.write(self.style.SUCCESS("Importation CSV réussie !"))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Erreur : {e}"))

