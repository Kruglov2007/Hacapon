from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from .models import Hackathon, Team, User
from django.contrib.auth import login as auth_login
from .forms import CustomAuthenticationForm, CustomUserCreationForm

def index(request):
    """Главная страница хакатона - доступна всем"""
    hackathons_qs = Hackathon.objects.exclude(status='finished').order_by('start_date')[:8]
    hackathons_list = list(hackathons_qs)

    main_hackathon = hackathons_list[0] if len(hackathons_list) > 0 else None
    side_hackathon_1 = hackathons_list[1] if len(hackathons_list) > 1 else None
    side_hackathon_2 = hackathons_list[2] if len(hackathons_list) > 2 else None

    context = {
        'hackathons': hackathons_list,
        'main_hackathon': main_hackathon,
        'side_hackathon_1': side_hackathon_1,
        'side_hackathon_2': side_hackathon_2,
    }
    return render(request, 'hackathons/index.html', context)


@login_required(login_url='login')
def dashboard(request):
    """
    Объединенный Личный кабинет - доступен только после входа.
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
        return redirect('dashboard') # Если уже вошел - кидаем в кабинет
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
    form = CustomAuthenticationForm(
        request,
        data=request.POST if request.method == 'POST' else None,
    )
    if request.method == 'POST' and form.is_valid():
        auth_login(request, form.get_user())
        return redirect('dashboard')
    return render(request, 'hackathons/login.html', {'form': form})
