from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.views.decorators.http import require_POST
from django.core.mail import send_mail
from django.db.models import Q
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from django.contrib.auth import login as auth_login, logout as auth_logout, update_session_auth_hash
import secrets
import string
from smtplib import SMTPException

from .models import (
    Hackathon,
    Track,
    Team,
    TeamMember,
    JoinRequest,
    HackathonRegistration,
    HackathonQuestion,
    User,
)
from .forms import (
    CustomAuthenticationForm,
    CustomUserCreationForm,
    UserProfileForm,
    CustomPasswordChangeForm,
    TempPasswordResetForm,
)

def index(request):
    """Главная страница хакатона (Лендинг) — доступна всем"""
    Hackathon.sync_statuses()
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

    finished_hackathons = (
    Hackathon.objects.filter(status='finished')
    .prefetch_related('teams', 'teams__leader', 'tracks')
    .order_by('-end_date')[:6]
    )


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
        'finished_hackathons': finished_hackathons,
    }
    return render(request, 'hackathons/index.html', context)

def _build_hub_context(user, selected_hackathon=None, hub_msg=None, hub_error=None):
    Hackathon.sync_statuses()
    if selected_hackathon is not None:
        selected_hackathon.refresh_from_db(fields=['status'])

    user_regs = list(
        HackathonRegistration.objects.filter(user=user)
        .select_related('hackathon', 'track')
        .order_by('-created_at')
    )

    if selected_hackathon is None and user_regs:
        selected_hackathon = user_regs[0].hackathon

    current_reg = None
    user_team = None
    open_teams = []
    solo_participants = []
    incoming_requests = []
    questions = []

    if selected_hackathon:
        current_reg = HackathonRegistration.objects.filter(
            user=user, hackathon=selected_hackathon
        ).select_related('track').first()

        user_team = Team.objects.filter(
            hackathon=selected_hackathon, members=user
        ).select_related('leader', 'track').prefetch_related('members').first()

        teams_qs = (
            Team.objects.filter(hackathon=selected_hackathon)
            .select_related('leader', 'track')
            .prefetch_related('members')
        )
        if user_team:
            teams_qs = teams_qs.exclude(id=user_team.id)
        open_teams = [t for t in teams_qs if t.members.count() < 5]

        busy_user_ids = TeamMember.objects.filter(
            team__hackathon=selected_hackathon
        ).values_list('user_id', flat=True)
        solo_participants = (
            HackathonRegistration.objects.filter(hackathon=selected_hackathon)
            .exclude(user=user)
            .exclude(user_id__in=busy_user_ids)
            .select_related('user', 'track')
        )

        if user_team and getattr(user_team, "leader_id", None) == user.id:
            incoming_requests = JoinRequest.objects.filter(
                team=user_team, status='pending'
            ).select_related('sender')

        questions = HackathonQuestion.objects.filter(
            hackathon=selected_hackathon
        ).select_related('user')[:15]

    return {
        'user': user,
        'user_regs': user_regs,
        'selected_hackathon': selected_hackathon,
        'current_reg': current_reg,
        'user_team': user_team,
        'open_teams': open_teams,
        'solo_participants': solo_participants,
        'incoming_requests': incoming_requests,
        'questions': questions,
        'hub_msg': hub_msg,
        'hub_error': hub_error,
    }


@login_required(login_url='login')
def dashboard(request):
    """Личный кабинет: профиль, участие в хакатонах, команды и форма организатора"""
    user = request.user
    profile_form = UserProfileForm(instance=user)

    selected_hackathon = None
    hack_id = request.GET.get('hackathon')
    if hack_id:
        selected_hackathon = Hackathon.objects.filter(id=hack_id).first()

    context = _build_hub_context(user, selected_hackathon=selected_hackathon)
    context['profile_form'] = profile_form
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
    registration_start_raw = request.POST.get('registration_start') or ''
    deadline_raw = request.POST.get('registration_deadline') or ''
    start_raw = request.POST.get('start_date') or ''
    end_raw = request.POST.get('end_date') or ''
    track_title = (request.POST.get('track_title') or '').strip()
    prize_pool = (request.POST.get('prize_pool') or '').strip()

    if (
        not title
        or not description
        or not registration_start_raw
        or not deadline_raw
        or not start_raw
        or not end_raw
    ):
        return render(request, 'hackathons/partials/create_hackathon_form.html', {
            'user': user,
            'error_msg': 'Заполните все обязательные поля: название, описание и все четыре даты.',
            'form_data': request.POST,
        })

    registration_start_dt = parse_datetime(registration_start_raw)
    start_dt = parse_datetime(start_raw)
    end_dt = parse_datetime(end_raw)
    deadline_dt = parse_datetime(deadline_raw)

    if not (registration_start_dt and start_dt and end_dt and deadline_dt):
        return render(request, 'hackathons/partials/create_hackathon_form.html', {
            'user': user,
            'error_msg': 'Некорректный формат даты и времени.',
            'form_data': request.POST,
        })

    if timezone.is_naive(registration_start_dt):
        registration_start_dt = timezone.make_aware(registration_start_dt)
    if timezone.is_naive(start_dt):
        start_dt = timezone.make_aware(start_dt)
    if timezone.is_naive(end_dt):
        end_dt = timezone.make_aware(end_dt)
    if timezone.is_naive(deadline_dt):
        deadline_dt = timezone.make_aware(deadline_dt)

    hackathon = Hackathon(
        title=title,
        description=description,
        registration_start=registration_start_dt,
        start_date=start_dt,
        end_date=end_dt,
        registration_deadline=deadline_dt,
    )
    try:
        hackathon.full_clean()
    except ValidationError as error:
        return render(request, 'hackathons/partials/create_hackathon_form.html', {
            'user': user,
            'error_msg': ' '.join(error.messages),
            'form_data': request.POST,
        })
    hackathon.save()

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
@require_POST
def register_hackathon(request):
    """HTMX: регистрация пользователя на выбранный хакатон"""
    hackathon = get_object_or_404(Hackathon, id=request.POST.get('hackathon_id'))
    track_id = request.POST.get('track_id')
    track = Track.objects.filter(id=track_id, hackathon=hackathon).first() if track_id else None
    about_role = (request.POST.get('about_role') or '').strip()

    HackathonRegistration.objects.get_or_create(
        user=request.user,
        hackathon=hackathon,
        defaults={'track': track, 'about_role': about_role},
    )
    ctx = _build_hub_context(
        request.user,
        selected_hackathon=hackathon,
        hub_msg=f'Вы зарегистрированы на хакатон «{hackathon.title}»!',
    )
    return render(request, 'hackathons/partials/hackathon_hub.html', ctx)


@login_required(login_url='login')
@require_POST
def create_team(request):
    """HTMX: создание команды с генерацией 6-значного кода"""
    hackathon = get_object_or_404(Hackathon, id=request.POST.get('hackathon_id'))
    name = (request.POST.get('team_name') or '').strip()
    track_id = request.POST.get('track_id')
    track = Track.objects.filter(id=track_id, hackathon=hackathon).first() if track_id else None

    if not name:
        ctx = _build_hub_context(request.user, hackathon, hub_error='Введите название команды.')
        return render(request, 'hackathons/partials/hackathon_hub.html', ctx)

    if Team.objects.filter(hackathon=hackathon, members=request.user).exists():
        ctx = _build_hub_context(request.user, hackathon, hub_error='Вы уже состоите в команде этого хакатона.')
        return render(request, 'hackathons/partials/hackathon_hub.html', ctx)

    if Team.objects.filter(hackathon=hackathon, name__iexact=name).exists():
        ctx = _build_hub_context(request.user, hackathon, hub_error='Команда с таким названием уже существует.')
        return render(request, 'hackathons/partials/hackathon_hub.html', ctx)

    team = Team.objects.create(
        hackathon=hackathon,
        track=track,
        name=name,
        leader=request.user,
    )
    TeamMember.objects.create(team=team, user=request.user)

    ctx = _build_hub_context(
        request.user,
        hackathon,
        hub_msg=f'Команда «{team.name}» создана! Ваш 6-значный пароль: {team.invite_code}',
    )
    return render(request, 'hackathons/partials/hackathon_hub.html', ctx)


@login_required(login_url='login')
@require_POST
def join_team_by_code(request):
    """HTMX: вступление в команду по 6-значному инвайт-коду"""
    hackathon = get_object_or_404(Hackathon, id=request.POST.get('hackathon_id'))
    code = (request.POST.get('invite_code') or '').strip().upper()

    if Team.objects.filter(hackathon=hackathon, members=request.user).exists():
        ctx = _build_hub_context(request.user, hackathon, hub_error='Вы уже состоите в команде этого хакатона.')
        return render(request, 'hackathons/partials/hackathon_hub.html', ctx)

    team = Team.objects.filter(hackathon=hackathon, invite_code=code).first()
    if not team:
        ctx = _build_hub_context(request.user, hackathon, hub_error='Неверный 6-значный пароль команды.')
        return render(request, 'hackathons/partials/hackathon_hub.html', ctx)

    if team.members.count() >= 5:
        ctx = _build_hub_context(request.user, hackathon, hub_error='В этой команде уже максимум участников (5).')
        return render(request, 'hackathons/partials/hackathon_hub.html', ctx)

    TeamMember.objects.create(team=team, user=request.user)
    ctx = _build_hub_context(
        request.user,
        hackathon,
        hub_msg=f'Вы успешно вступили в команду «{team.name}»!',
    )
    return render(request, 'hackathons/partials/hackathon_hub.html', ctx)


@login_required(login_url='login')
@require_POST
def send_join_request(request, team_id):
    """HTMX: отправка заявки на вступление в открытую команду"""
    team = get_object_or_404(Team, id=team_id)
    hackathon = team.hackathon

    if Team.objects.filter(hackathon=hackathon, members=request.user).exists():
        ctx = _build_hub_context(request.user, hackathon, hub_error='Вы уже состоите в команде этого хакатона.')
        return render(request, 'hackathons/partials/hackathon_hub.html', ctx)

    JoinRequest.objects.get_or_create(
        sender=request.user,
        team=team,
        status='pending',
        defaults={'message': (request.POST.get('message') or '').strip()},
    )
    ctx = _build_hub_context(
        request.user,
        hackathon,
        hub_msg=f'Заявка в команду «{team.name}» отправлена капитану!',
    )
    return render(request, 'hackathons/partials/hackathon_hub.html', ctx)


@login_required(login_url='login')
@require_POST
def handle_join_request(request, req_id, decision):
    """HTMX: капитан принимает или отклоняет заявку участника"""
    join_req = get_object_or_404(JoinRequest, id=req_id, team__leader=request.user)
    team = join_req.team
    hackathon = team.hackathon

    if decision == 'accept':
        if team.members.count() < 5 and not Team.objects.filter(hackathon=hackathon, members=join_req.sender).exists():
            TeamMember.objects.get_or_create(team=team, user=join_req.sender)
            join_req.status = 'accepted'
            join_req.save(update_fields=['status'])
            msg = f'Участник {join_req.sender.username} принят в команду!'
        else:
            join_req.status = 'rejected'
            join_req.save(update_fields=['status'])
            msg = 'Не удалось принять участника (команда заполнена или участник уже в другой команде).'
    else:
        join_req.status = 'rejected'
        join_req.save(update_fields=['status'])
        msg = 'Заявка отклонена.'

    ctx = _build_hub_context(request.user, hackathon, hub_msg=msg)
    return render(request, 'hackathons/partials/hackathon_hub.html', ctx)


@login_required(login_url='login')
@require_POST
def ask_organizer_question(request):
    """HTMX: отправка вопроса организаторам хакатона"""
    hackathon = get_object_or_404(Hackathon, id=request.POST.get('hackathon_id'))
    question_text = (request.POST.get('question_text') or '').strip()

    if not question_text:
        ctx = _build_hub_context(request.user, hackathon, hub_error='Напишите текст вопроса перед отправкой.')
        return render(request, 'hackathons/partials/hackathon_hub.html', ctx)

    HackathonQuestion.objects.create(
        hackathon=hackathon,
        user=request.user,
        question_text=question_text,
    )
    ctx = _build_hub_context(
        request.user,
        hackathon,
        hub_msg='Ваш вопрос отправлен организаторам!',
    )
    return render(request, 'hackathons/partials/hackathon_hub.html', ctx)
@login_required(login_url='login')
def switch_hackathon(request, hackathon_id):
    """HTMX: мгновенное переключение между хакатонами без перезагрузки страницы"""
    hackathon = get_object_or_404(Hackathon, id=hackathon_id)
    ctx = _build_hub_context(request.user, selected_hackathon=hackathon)
    return render(request, 'hackathons/partials/hackathon_hub.html', ctx)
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
    reset_error = None

    if request.method == 'POST' and form.is_valid():
        email = form.cleaned_data['email'].strip().lower()
        user = User.objects.filter(email__iexact=email).first()

        if user:
            alphabet = string.ascii_letters + string.digits
            temp_password = ''.join(secrets.choice(alphabet) for _ in range(10))
            try:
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
            except (SMTPException, OSError):
                reset_error = 'Не удалось отправить письмо. Проверьте настройки почтового сервера.'
            else:
                user.set_password(temp_password)
                user.save(update_fields=['password'])

        sent_done = reset_error is None

    return render(request, 'hackathons/password_reset.html', {
        'form': form,
        'sent_done': sent_done,
        'reset_error': reset_error,
    })

@require_POST
def leave_hackathon(request, hackathon_id):
    """HTMX: отказ от участия в хакатоне"""
    hackathon = get_object_or_404(Hackathon, id=hackathon_id)
    HackathonRegistration.objects.filter(user=request.user, hackathon=hackathon).delete()

    user_team = Team.objects.filter(hackathon=hackathon, members=request.user).first()
    if user_team:
        TeamMember.objects.filter(team=user_team, user=request.user).delete()
        if user_team.members.count() == 0:
            user_team.delete()
        elif user_team.leader == request.user:
            next_leader = user_team.members.first()
            if next_leader:
                user_team.leader = next_leader
                user_team.save(update_fields=['leader'])

    ctx = _build_hub_context(
        request.user,
        selected_hackathon=None,
        hub_msg=f'Вы отказались от участия в хакатоне «{hackathon.title}».',
    )
    return render(request, 'hackathons/partials/hackathon_hub.html', ctx)
