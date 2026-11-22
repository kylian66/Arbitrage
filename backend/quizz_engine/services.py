import random
from .models import Question, Category


class QuizzService:
    @staticmethod
    def get_random_questions(category_slug, count = 10, user_is_premium=False):

        try : 
            category = Category.objects.get(slug=category_slug)
        except Category.DoesNotExist:
            return []

        queryset = Question.objects.filter(category__slug=category_slug)

        if not user_is_premium:
            queryset = queryset.filter(is_premium=False)
        
        all_ids = list(queryset.values_list("id", flat=True))

        if not all_ids:
            return []

        selected_ids = random.sample(all_ids, min(len(all_ids), count))

        questions =  Question.objects.prefetch_related("choices").filter(id__in=selected_ids)
        questions_list = list(questions)
        random.shuffle(questions_list)

        return questions_list