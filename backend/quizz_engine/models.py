from django.db import models
import uuid
import ninja
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.conf import settings  


class User(AbstractUser):
    email = models.EmailField(unique=True)
    is_premium = models.BooleanField(default=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    def __str__(self):
        return self.email


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True)

    class Meta : 
        verbose_name_plural = "Categories"
    
    def __str__(self) : 
        return self.name

class Theme(models.Model): 
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="themes")
    name = models.CharField(max_length=100)
    slug = models.SlugField()
    description = models.TextField(blank=True)

    class Meta :
        unique_together = [("category", "name"), ("category", "slug")]
        indexes = [
            models.Index(fields=["category", "slug"], name="idx_theme_cat_slug")
        ]
    def __str__(self) :
        return f"{self.category.name} - {self.name}"




class Question(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='questions')
    theme = models.ForeignKey(Theme, on_delete=models.PROTECT, related_name='questions')
    title = models.TextField()
    content = models.TextField(help_text="Supporte LaTex pour les formules")
    explanation = models.TextField()
    difficulty = models.IntegerField(choices=[(1, "Stagiaire"), (2, "Junior"), (3, "Associate"), (4, "Senior")])
    is_premium = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    def clean(self) : 
        if self.pk :
            if self.choices.exists():
                correct_count = self.choices.filter(is_correct=True).count()
                if correct_count ==0: 
                    raise ValueError("Une question doit avoir au moins une bonne réponse")
                if correct_count > 1:
                    raise ValueError("Une question ne peut avoir plusieurs bonnes réponses")
            
    def save(self, *args, **kwargs) : 
        super().save(*args, **kwargs)


    class Meta():
        indexes = [
            models.Index(fields=["category","theme", "difficulty"], name="idx_ques_cat_diff"),
            models.Index(fields=["-created_at"], name="idx_ques_created")
        ]

        

    def _str__(self): 
        return f"{self.category.name} - {self.title}"
    
class UserProgress(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='progress')
    theme = models.ForeignKey(Theme, on_delete=models.CASCADE)
    completed_questions = models.ManyToManyField(Question, blank=True)
    last_score = models.IntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("user", "theme")



class Choice(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name= "choices")
    text = models.CharField(max_length=500)
    is_correct = models.BooleanField(default=False)

    class Meta():
        constraints = [
                models.CheckConstraint(condition=~models.Q(text=""),
                                    name="choice_text_not_empty"
                                    ),
            ]
        




class QuizAttempt(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    theme = models.ForeignKey(Theme, on_delete=models.CASCADE)
    score = models.IntegerField()
    total_questions = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']