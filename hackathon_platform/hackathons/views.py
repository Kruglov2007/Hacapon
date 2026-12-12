from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.views.decorators.http import require_POST
from .models import Hackathon, Team, User
from .forms import CustomAuthenticationForm, CustomUserCreationForm, UserProfileForm


def index(request):
    """Главная страница хакатона"""
    hackathons_qs = Hackathon.objects.exclude(status='finished').order_by('start_date')[:3]
    hackathons_list = list(hackathons_qs)

    main_hackathon = hackathons_list[0] if len(hackathons_list) > 0 else None
    side_hackathon_1 = hackathons_list[1] if len(hackathons_list) > 1 else None
    side_hackathon_2 = hackathons_list[2] if len(hackathons_list) > 2 else None

    context = {
        'main_hackathon': main_hackathon,
        'side_hackathon_1': side_hackathon_1,
        'side_hackathon_2': side_hackathon_2,
    }
    return render(request, 'hackathons/index.html', context)


@login_required(login_url='login')
def dashboard(request):
    """Личный кабинет: профиль, заявка на организатора и создание хакатона"""
    user = request.user
    user_team = Team.objects.filter(teammember__user=user).first()
    active_hackathon = Hackathon.objects.first()
    profile_form = UserProfileForm(instance=user)

    context = {
        'user': user,
        'team': user_team,
        'hackathon': active_hackathon,
        'profile_form': profile_form,
    }
    return render(request, 'hackathons/dashboard.html', context)


def logout_view(request):
    """Выход из аккаунта с возвратом на главную"""
    auth_logout(request)
    return redirect('home')


@login_required(login_url='login')
def edit_profile(request):
    """HTMX: обновление данных профиля"""
    user = request.user
    if request.method == 'POST':
        form = UserProfileForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            return render(request, 'hackathons/partials/profile_card.html', {
                'user': user,
                'profile_form': UserProfileForm(instance=user),
                'saved_success': True,
            })
        return render(request, 'hackathons/partials/profile_card.html', {
            'user': user,
            'profile_form': form,
            'edit_mode': True,
        })

    edit_mode = request.GET.get('mode') == 'edit'
    return render(request, 'hackathons/partials/profile_card.html', {
        'user': user,
        'profile_form': UserProfileForm(instance=user),
        'edit_mode': edit_mode,
    })


@login_required(login_url='login')
@require_POST
def add_skill(request):
    """HTMX: добавление навыка в список skills пользователя"""
    user = request.user
    new_skill = (request.POST.get('skill') or '').strip()
    skills = list(user.skills or [])
    if new_skill and len(new_skill) <= 30 and new_skill not in skills:
        skills.append(new_skill)
        user.skills = skills
        user.save(update_fields=['skills'])
    return render(request, 'hackathons/partials/skills_list.html', {'user': user})


@login_required(login_url='login')
@require_POST
def delete_skill(request, skill):
    """HTMX: удаление навыка из списка skills"""
    user = request.user
    skills = list(user.skills or [])
    if skill in skills:
        skills.remove(skill)
        user.skills = skills
        user.save(update_fields=['skills'])
    return render(request, 'hackathons/partials/skills_list.html', {'user': user})


@login_required(login_url='login')
@require_POST
def delete_account(request):
    """Удаление аккаунта пользователя"""
    user = request.user
    auth_logout(request)
    user.delete()
    return redirect('home')


def register(request):
    """Страница регистрации нового аккаунта"""
    if request.user.is_authenticated:
        return redirect('dashboard')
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
        return redirect('dashboard')
    form = CustomAuthenticationForm(
        request,
        data=request.POST if request.method == 'POST' else None,
    )
    if request.method == 'POST' and form.is_valid():
        auth_login(request, form.get_user())
        return redirect('dashboard')
    return render(request, 'hackathons/login.html', {'form': form})
