from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from .models import Hackathon, Team, User, Track
from django.contrib.auth import login as auth_login
from .forms import CustomAuthenticationForm, CustomUserCreationForm

def index(request):
    """Главная страница хакатона (Лендинг) — доступна всем"""
    q = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()
    date = request.GET.get('date', '').strip()
    track = request.GET.get('track', '').strip()

    is_filtered = bool(q or status or date or track)

    if is_filtered:
        hackathons_qs = Hackathon.objects.all().order_by('start_date')
    else:
        hackathons_qs = Hackathon.objects.exclude(status='finished').order_by('start_date')

    if q:
        hackathons_qs = hackathons_qs.filter(
            Q(title__icontains=q) | Q(description__icontains=q)
        )
    if status:
        hackathons_qs = hackathons_qs.filter(status=status)
    if date:
        hackathons_qs = hackathons_qs.filter(
            Q(start_date__date=date) | (Q(start_date__date__lte=date) & Q(end_date__date__gte=date))
        )
    if track:
        hackathons_qs = hackathons_qs.filter(tracks__title__icontains=track)

    hackathons_list = list(hackathons_qs.distinct()[:12])
    tracks_list = Track.objects.values_list('title', flat=True).distinct()

    main_hackathon = hackathons_list[0] if len(hackathons_list) > 0 else None
    side_hackathon_1 = hackathons_list[1] if len(hackathons_list) > 1 else None
    side_hackathon_2 = hackathons_list[2] if len(hackathons_list) > 2 else None

    context = {
        'hackathons': hackathons_list,
        'main_hackathon': main_hackathon,
        'side_hackathon_1': side_hackathon_1,
        'side_hackathon_2': side_hackathon_2,
        'status_choices': Hackathon.STATUS_CHOICES,
        'tracks_list': tracks_list,
        'q': q,
        'selected_status': status,
        'selected_date': date,
        'selected_track': track,
        'is_filtered': is_filtered,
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
