from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from .models import Hackathon, Team, User
from django.contrib.auth import login as auth_login
from .forms import CustomUserCreationForm

def index(request):
    """Главная страница хакатона (Лендинг) — доступна всем"""
    # Находим активный хакатон, чтобы передать его данные (таймер, треки) на лендинг
    active_hackathon = Hackathon.objects.filter(status='registration_open').first()
    
    context = {
        'hackathon': active_hackathon
    }
    return render(request, 'hackathons/index.html', context)


@login_required(login_url='login')
def dashboard(request):
    """
    Объединенный Личный кабинет — доступен только после входа.
    Здесь отображается профиль, управление командой и статус проекта.
    """
    user = request.user
    
    # Пытаемся найти команду пользователя на текущем хакатоне через промежуточную таблицу TeamMember
    user_team = Team.objects.filter(teammember__user=user).first()
    
    # Получаем активный хакатон для вывода таймера и дедлайнов в кабинете
    active_hackathon = Hackathon.objects.first() 

    context = {
        'user': user,
        'team': user_team,
        'hackathon': active_hackathon,
    }
    return render(request, 'hackathons/dashboard.html', context)


def register(request):
    """Страница регистрации нового аккаунта"""
    if request.user.is_authenticated:
        return redirect('dashboard') # Если уже вошел — кидаем в кабинет
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            auth_login(request, user)
            return redirect('dashboard')
    else:
        form = CustomUserCreationForm()

    return render(request, 'hackathons/register.html', {'form': form})



def login(request):
    """Страница входа в систему"""
    if request.user.is_authenticated:
        return redirect('dashboard') # Если уже вошел — кидаем в кабинет
    return render(request, 'hackathons/login.html')
