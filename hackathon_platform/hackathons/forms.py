from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from .models import User


class CustomAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Никнейм"
        self.fields["username"].widget.attrs.update({
            "class": "form-control vice-input",
            "placeholder": "Ваш никнейм",
            "autofocus": True,
        })
        self.fields["password"].label = "Пароль"
        self.fields["password"].widget.attrs.update({
            "class": "form-control vice-input",
            "placeholder": "Введите пароль",
        })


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

class UserProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("username", "first_name", "specialization", "github_url", "bio")
        labels = {
            "username": "Никнейм",
            "first_name": "Имя и фамилия",
            "specialization": "Специализация",
            "github_url": "Ссылка на GitHub",
            "bio": "О себе",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        placeholders = {
            "username": "Ваш никнейм",
            "first_name": "Иван Иванов",
            "github_url": "https://github.com",
            "bio": "Расскажите о своём стеке, опыте в хакатонах и интересах...",
        }
        for field_name, field in self.fields.items():
            if field_name == "specialization":
                field.widget.attrs["class"] = "form-select vice-input"
            else:
                field.widget.attrs["class"] = "form-control vice-input"
            if field_name in placeholders:
                field.widget.attrs["placeholder"] = placeholders[field_name]
        self.fields["bio"].widget.attrs["rows"] = 3
