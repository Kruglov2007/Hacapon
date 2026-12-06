
from django.urls import path
from . import views
urlpatterns = [
    path('', views.index, name='home'),
     # Объединенный личный кабинет (Профиль + Команда)
    path('dashboard/', views.dashboard, name='dashboard'),
    
    # Авторизация и регистрация
    path('login/', views.login, name='login'),
    path('registration/', views.register, name='registration'),
]
