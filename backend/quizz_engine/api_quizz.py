from typing import List, Optional
from uuid import UUID
import logging

from django.conf import settings
from django.shortcuts import get_object_or_404
from django.contrib.auth import get_user_model
from django.db.models import Q

from ninja import Router, Schema, Query
from ninja.errors import HttpError
from ninja.pagination import paginate, PageNumberPagination
from ninja_jwt.authentication import JWTAuth

from .models import Category, Theme, Question, UserProgress, Choice
from .schemas import (
    CategoryExploreSchema, QuestionSchema, CategorySetupSchema, 
    CategorySchema, QuizResultSchema, QuizSubmissionSchema, QuizzConfigSchema
)
from .services import QuizzService
from ninja_extra import throttling

User = get_user_model()
router = Router()
logger = logging.getLogger("quizz_app")

# --- THROTTLING ---
class QuizzBurstThrottle(throttling.UserRateThrottle):
    scope = "quizz_burst"

class QuizzSustainedThrottle(throttling.UserRateThrottle):
    scope = "quizz_sustained"

# --- ROUTES UTILISATEUR ---

@router.get("/me", auth=JWTAuth())
def get_me(request):
    user = request.auth
    # Calcul des stats pour le dashboard
    #total_modules_started = UserProgress.objects.filter(user=user).count()
    return {
        "username": user.username,
        "email": user.email,
        "is_premium": user.is_premium,
        "stats": {
            "total_modules": 0
        }
    }

# --- EXPLORATION & LOBBY ---

@router.get("/categories", response=List[CategorySchema])
def list_categories(request):
    return Category.objects.all()

@router.get("/explore", response=List[CategoryExploreSchema], auth=JWTAuth())
def explore_catalog(request):
    categories = Category.objects.prefetch_related("themes").all()
    results = []
    for cat in categories:
        results.append({
            "id": cat.id,
            "name": cat.name,
            "slug": cat.slug,
            "themes": [
                {
                    "id": t.id, 
                    "name": t.name, 
                    "slug": t.slug, 
                    "description": t.description,
                    "question_count": t.questions.count()
                } for t in cat.themes.all()
            ]
        })
    return results

@router.get("/lobby/{category_slug}", auth=JWTAuth())
def get_lobby_details(request, category_slug: str):
    user = request.auth
    category = get_object_or_404(Category, slug=category_slug)
    themes = Theme.objects.filter(category=category)

    lobby_data = []
    for theme in themes:
        progress = UserProgress.objects.filter(user=user, theme=theme).first()
        lobby_data.append({
            "id": theme.id,
            "name": theme.name,
            "slug": theme.slug,
            "description": theme.description,
            "total_questions": theme.questions.count(),
            "user_completed": progress.completed_questions.count() if progress else 0,
            "is_locked": not user.is_premium and theme.questions.filter(is_premium=True).exists()
        })
    return {"category_name": category.name, "modules": lobby_data}

@router.get("/{category_slug}/setup", response=CategorySetupSchema, auth=JWTAuth())
def get_lobby_setup(request, category_slug: str):
    category = get_object_or_404(Category, slug=category_slug)
    themes = Theme.objects.filter(category=category)
    return {
        "category_name": category.name,
        "config_options": {
            "durations": [5, 10, 20, 30],
            "question_counts": [5, 10, 15, 20],
            "difficulties": [
                {"id": 1, "label": "Stagiaire"}, {"id": 2, "label": "Junior"},
                {"id": 3, "label": "Associate"}, {"id": 4, "label": "Senior"}
            ]
        },
        "themes": [{"name": t.name, "slug": t.slug} for t in themes]
    }

# --- MOTEUR DE JEU & LISTES ---

class QuestionSortFilter(Schema):
    theme_slug: Optional[str] = None
    difficulty: Optional[int] = None
    order_by: str = "-created_at"

@router.get("/{category_slug}/all-questions", response=List[QuestionSchema], auth=JWTAuth())
@paginate(PageNumberPagination, page_size=30)
def list_category_questions(request, category_slug: str, filters: QuestionSortFilter = Query(...)):
    user = request.auth
    qs = Question.objects.filter(category__slug=category_slug).prefetch_related('choices')
    
    # Sécurité Premium
    if not user.is_premium:
        qs = qs.filter(is_premium=False)
    
    # Filtres
    if filters.theme_slug:
        qs = qs.filter(theme__slug=filters.theme_slug)
    if filters.difficulty:
        qs = qs.filter(difficulty=filters.difficulty)
        
    # Tri
    allowed_sorts = ['created_at', '-created_at', 'difficulty', '-difficulty', 'title']
    sort_field = filters.order_by if filters.order_by in allowed_sorts else "-created_at"
    
    return qs.order_by(sort_field)

@router.get("/generate", auth=JWTAuth())
def generate_quiz(request, theme_slug: str):
    user = request.auth
    theme = get_object_or_404(Theme, slug=theme_slug)
    
    if theme.is_premium and not user.is_premium:
         raise HttpError(403, "Module Premium verrouillé.")

    return Question.objects.filter(theme=theme).order_by("?")[:10]

@router.post("/submit", response=QuizResultSchema, auth=JWTAuth())
def submit_quiz(request, data: QuizSubmissionSchema):
    user = request.auth
    theme = get_object_or_404(Theme, slug=data.theme_slug)
    
    correct_count = 0
    total_questions = len(data.answers)
    progress, _ = UserProgress.objects.get_or_create(user=user, theme=theme)
    
    for ans in data.answers:
        choice = Choice.objects.filter(
            id=ans.choice_id, question_id=ans.question_id, question__theme=theme, is_correct=True
        ).first()
        
        if choice:
            correct_count += 1
            question = Question.objects.get(id=ans.question_id)
            progress.completed_questions.add(question)

    percentage = (correct_count / total_questions) * 100 if total_questions > 0 else 0
    progress.last_score = int(percentage)
    progress.save()

    return {
        "score": correct_count,
        "total": total_questions,
        "percentage": percentage,
        "xp_gained": correct_count * 10,
        "new_level_reached": False
    }


@router.post("/start-session", auth=JWTAuth())
def start_session(request, config : QuizzConfigSchema): 
    theme = get_object_or_404(Theme, slug=config.theme_slug)

    available_qs = Question.objects.filter(theme=theme, 
                                           difficulty=config.difficulty).count()

    if available_qs == 0 : 
        raise HttpError(404, "AUCUNE QUESTION DISPONIBLE POUR CE NIVEAU")

    return {"status" : "READY", "available_questions": available_qs}



