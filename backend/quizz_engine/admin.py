from django.contrib import admin
from .models import User,Question, Choice, Category
from django.contrib.auth.admin import UserAdmin
from django import forms
from django.forms.models import BaseInlineFormSet


@admin.register(User)
class CustomeUserAdmin(UserAdmin):
    list_display = ("email", "username", "is_premium", "is_staff")

    fieldsets = UserAdmin.fieldsets + (
        ('Statut Fintech', {'fields': ('is_premium',)}),
    )  


class ChoiceInlineFormSet(BaseInlineFormSet) : 
    def clean(self):
        super().clean()

        correct_count = 0
        deleted_count = 0
        for form in self.forms:
            if not form.cleaned_data or form.cleaned_data.get("DELETE", False) : 
                deleted_count +=1
                continue
            if form.cleaned_data.get("is_correct"):
                correct_count +=1
        
        if (len(self.forms) - deleted_count) > 0 : 
            if correct_count == 0:
                raise forms.ValidationError("Attention : Tu dois cocher exactement une bonne réponse")    
            if correct_count > 1 : 
                raise forms.ValidationError(f"Attention : Tu as coché {correct_count} réponses. C'est  trop !")


class ChoiceInline(admin.TabularInline):
    model = Choice
    formset = ChoiceInlineFormSet
    extra = 4




@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "difficulty", "is_premium", "created_at")
    list_filter = ("category", "difficulty", "is_premium", "created_at")
    search_fields = ("text", "category__name")
    list_editable = ("difficulty", "is_premium")
    list_select_related = ("category",)
    list_per_page = 20
    autocomplete_fields = ["category"]
    inlines = [ChoiceInline]

    def text_short(self, obj) : 
        return obj.text[:80] + "..." if len(obj.text) > 80 else obj.text
    text_short.short_description = "Question"

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}

