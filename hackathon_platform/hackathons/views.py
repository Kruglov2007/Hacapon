from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.core.mail import send_mail
from django.db.models import Q
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from .models import Hackathon, Track, Team, User
from django.contrib.auth import login as auth_login, logout as auth_logout, update_session_auth_hash
import secrets
import string
from .forms import CustomAuthenticationForm, CustomUserCreationForm, UserProfileForm, CustomPasswordChangeForm, TempPasswordResetForm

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
    """Удаление аккаунта пользователя (CRUD: Delete)"""
    user = request.user
    auth_logout(request)
    user.delete()
    return redirect('home')


@login_required(login_url='login')
@require_POST
def send_organizer_request(request):
    """HTMX: отправка заявки на роль организатора на почту администратору"""
    user = request.user
    hack_title = (request.POST.get('hack_title') or '').strip()
    topic = (request.POST.get('topic') or '').strip()
    hack_format = (request.POST.get('hack_format') or '').strip()
    dates = (request.POST.get('dates') or '').strip()
    description = (request.POST.get('description') or '').strip()
    org_name = (request.POST.get('org_name') or '').strip()
    experience = (request.POST.get('experience') or '').strip()
    contact = (request.POST.get('contact') or '').strip()

    if not hack_title or not description or not contact:
        return render(request, 'hackathons/partials/organizer_form.html', {
            'user': user,
            'error_msg': 'Заполните обязательные поля: название хакатона, описание и контакт для связи.',
            'form_data': request.POST,
        })

    email_body = (
        f"Новая заявка на статус организатора от @{user.username} ({user.email})\n\n"
        f"1. Название хакатона: {hack_title}\n"
        f"2. Тематика: {topic}\n"
        f"3. Формат: {hack_format}\n"
        f"4. Планируемые даты: {dates}\n"
        f"5. Описание задачи: {description}\n"
        f"6. Организация: {org_name}\n"
        f"7. О себе и опыте: {experience}\n"
        f"8. Контакт для связи: {contact}\n"
    )

    send_mail(
        subject=f"[Hacapon] Заявка на организатора: {hack_title}",
        message=email_body,
        from_email='noreply@hacapon.local',
        recipient_list=['admin@hacapon.local'],
        fail_silently=True,
    )

    return render(request, 'hackathons/partials/organizer_form.html', {
        'user': user,
        'request_sent': True,
    })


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


@login_required(login_url='login')
@require_POST
def create_hackathon(request):
    """HTMX: создание нового хакатона и трека в базе данных (для организаторов)"""
    user = request.user
    if user.role != 'organizer' and not user.is_staff:
        return render(request, 'hackathons/partials/create_hackathon_form.html', {
            'user': user,
            'error_msg': 'Недостаточно прав. Дождитесь одобрения заявки на роль организатора.',
        })

    title = (request.POST.get('title') or '').strip()
    description = (request.POST.get('description') or '').strip()
    start_raw = request.POST.get('start_date') or ''
    end_raw = request.POST.get('end_date') or ''
    deadline_raw = request.POST.get('registration_deadline') or ''
    track_title = (request.POST.get('track_title') or '').strip()
    prize_pool = (request.POST.get('prize_pool') or '').strip()

    if not title or not description or not start_raw or not end_raw or not deadline_raw:
        return render(request, 'hackathons/partials/create_hackathon_form.html', {
            'user': user,
            'error_msg': 'Заполните все обязательные поля: название, описание и все три даты.',
            'form_data': request.POST,
        })

    start_dt = parse_datetime(start_raw)
    end_dt = parse_datetime(end_raw)
    deadline_dt = parse_datetime(deadline_raw)

    if not (start_dt and end_dt and deadline_dt):
        return render(request, 'hackathons/partials/create_hackathon_form.html', {
            'user': user,
            'error_msg': 'Некорректный формат даты и времени.',
            'form_data': request.POST,
        })

    if timezone.is_naive(start_dt):
        start_dt = timezone.make_aware(start_dt)
    if timezone.is_naive(end_dt):
        end_dt = timezone.make_aware(end_dt)
    if timezone.is_naive(deadline_dt):
        deadline_dt = timezone.make_aware(deadline_dt)

    hackathon = Hackathon.objects.create(
        title=title,
        description=description,
        start_date=start_dt,
        end_date=end_dt,
        registration_deadline=deadline_dt,
        status='registration_open',
    )

    if track_title:
        Track.objects.create(
            hackathon=hackathon,
            title=track_title,
            description=f"Основной трек хакатона «{title}»",
            prize_pool=prize_pool or "Уточняется",
        )

    if user.role == 'organizer' and not user.is_staff:
        user.role = 'participant'
        user.save(update_fields=['role'])

    return render(request, 'hackathons/partials/create_hackathon_form.html', {
        'user': user,
        'created_hackathon': hackathon,
    })


@login_required(login_url='login')
def change_password(request):
    """HTMX: смена пароля внутри личного кабинета"""
    user = request.user
    if request.method == 'POST':
        form = CustomPasswordChangeForm(user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            return render(request, 'hackathons/partials/profile_card.html', {
                'user': user,
                'profile_form': UserProfileForm(instance=user),
                'password_changed': True,
            })
        return render(request, 'hackathons/partials/profile_card.html', {
            'user': user,
            'profile_form': UserProfileForm(instance=user),
            'password_form': form,
            'password_mode': True,
        })

    return render(request, 'hackathons/partials/profile_card.html', {
        'user': user,
        'profile_form': UserProfileForm(instance=user),
        'password_form': CustomPasswordChangeForm(user),
        'password_mode': True,
    })

def password_reset_temp(request):
    """Восстановление доступа: отправка временного пароля на привязанную почту аккаунта"""
    initial_email = (request.GET.get('email') or '').strip().lower()
    form = TempPasswordResetForm(
        request.POST if request.method == 'POST' else None,
        initial={'email': initial_email} if initial_email else None,
    )
    sent_done = False

    if request.method == 'POST' and form.is_valid():
        email = form.cleaned_data['email'].strip().lower()
        user = User.objects.filter(email__iexact=email).first()

        if user:
            alphabet = string.ascii_letters + string.digits
            temp_password = ''.join(secrets.choice(alphabet) for _ in range(10))
            user.set_password(temp_password)
            user.save(update_fields=['password'])

            send_mail(
                subject='[Hacapon] Временный пароль для входа в аккаунт',
                message=(
                    f'Здравствуйте, {user.username}!\n\n'
                    f'Вы запросили восстановление доступа к платформе Hacapon.\n'
                    f'Ваш новый временный пароль: {temp_password}\n\n'
                    f'Войдите с ним на сайт и обязательно смените его на свой в личном кабинете (Профиль → Сменить пароль).\n'
                    f'Если вы не запрашивали сброс пароля, обратитесь к администратору.'
                ),
                from_email=None,
                recipient_list=[user.email],
                fail_silently=False,
            )

        sent_done = True

    return render(request, 'hackathons/password_reset.html', {
        'form': form,
        'sent_done': sent_done,
    })
