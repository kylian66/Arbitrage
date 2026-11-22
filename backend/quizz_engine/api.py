from typing import List
from .models import Category, Question
from .schemas import CategorySchema, QuestionSchema
from ninja_jwt.controller import NinjaJWTDefaultController
from ninja_extra import NinjaExtraAPI

from .api_quizz import router as quizz_router
from .api_auth import router as auth_router 

api = NinjaExtraAPI(title="Finance Quizz API")

api.register_controllers(NinjaJWTDefaultController)

api.add_router("/quizz", quizz_router)
api.add_router("/auth", auth_router)


@api.get("/categories", response=List[CategorySchema])
def list_categories(request):
    return Category.objects.all()

@api.get("/questions", response=List[QuestionSchema])
def list_questions(request, category_id: int = None, difficulty: int = None):
    qs = Question.objects.prefetch_related("choices").all()
    if category_id:
        qs= qs.filter(category_id=category_id)
    if difficulty:
        qs = qs.filter(difficulty=difficulty)


    return qs[:20]

@api.get("/questions/random", response=QuestionSchema)
def get_random_question(request, category_id: int = None):
    qs = Question.objects.prefetch_related('choices').all()
    if category_id:
        qs = qs.filter(category_id=category_id)
    question = qs.order_by('?').first()
    return question



