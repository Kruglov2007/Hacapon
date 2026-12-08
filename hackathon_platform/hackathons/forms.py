from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User


class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        label="Электронная почта",
        error_messages={
            "required": "Укажите email — он нужен для связи с командой.",
            "invalid": "Введите корректный адрес электронной почты (например, name@example.com).",
        },
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email", "specialization")
        labels = {
            "username": "Никнейм",
            "specialization": "Основной профиль (необязательно)",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].label = "Пароль"
        self.fields["password2"].label = "Подтверждение пароля"
        

        placeholders = {
            "username": "Придумайте уникальный никнейм",
            "email": "name@example.com",
            "password1": "Минимум 8 символов",
            "password2": "Повторите пароль",
        }
        for field_name, field in self.fields.items():
            if field_name == "specialization":
                field.widget.attrs["class"] = "form-select vice-input"
            else:
                field.widget.attrs["class"] = "form-control vice-input"
            if field_name in placeholders:
                field.widget.attrs["placeholder"] = placeholders[field_name]

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").lower()
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("Пользователь с таким email уже зарегистрирован.")
        return email
