from ninja import Schema
from typing import List, Union, Optional
from uuid import UUID



class CategorySchema(Schema): 
    id: int 
    name: str
    slug: str

class ThemeSchema(Schema):
    id : int
    name: str
    slug : str
    description: Optional[str] = "Aucune description disponible"
    question_count : int = 0

class CategoryExploreSchema(Schema):
    id: int
    name:str
    slug:str
    themes : List[ThemeSchema] = []

class CategorySetupSchema(Schema): 
    category_name: str
    themes : List[ThemeSchema]

class ChoiceSchema(Schema):
    id: int
    text: str
    is_correct: bool


class QuestionSchema(Schema):
    id: Union[int, UUID]
    category_id: int
    theme_id : int
    content: str
    explanation: str
    difficulty: int
    is_premium: bool
    choices: List[ChoiceSchema]


class AnswerInput(Schema):
    question_id: UUID
    choice_id: int

class QuizSubmissionSchema(Schema):
    theme_slug: str
    answers: List[AnswerInput]

class QuizResultSchema(Schema):
    score: int
    total: int
    percentage: float
    xp_gained: int
    new_level_reached: bool

class UserStatsSchema(Schema) : 
    total_modules: int = 0

class UserMeSchema(Schema) :
    username: str
    email: str
    is_premium: bool = False
    stats: UserStatsSchema 


class QuizzConfigSchema(Schema): 
    theme_slug: str
    difficulty: int
    question_count: int = 10