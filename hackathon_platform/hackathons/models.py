import secrets
import string
import uuid

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


def generate_invite_code(length: int = 6) -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


# 1. Расширяем стандартного пользователя Django
class User(AbstractUser):
    ROLE_CHOICES = [
        ("participant", "Участник"),
        ("mentor", "Ментор"),
        ("organizer", "Организатор"),
        ("admin", "Администратор"),
    ]
    SPEC_CHOICES = [
        ("frontend", "Frontend-разработчик"),
        ("backend", "Backend-разработчик"),
        ("design", "UI/UX Дизайнер"),
        ("pm", "Project Manager"),
        ("analyst", "Аналитик"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.CharField(
        max_length=20, choices=ROLE_CHOICES, default="participant"
    )
    specialization = models.CharField(
        max_length=20, choices=SPEC_CHOICES, null=True, blank=True
    )
    skills = models.JSONField(default=list, blank=True)  # ['React', 'Django']
    github_url = models.URLField(max_length=500, null=True, blank=True)
    bio = models.TextField(max_length=1000, null=True, blank=True)
    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"


# 2. Модель Хакатона
class Hackathon(models.Model):
    STATUS_CHOICES = [
        ("upcoming", "Скоро"),
        ("registration_open", "Регистрация открыта"),
        ("ongoing", "Идет кодинг"),
        ("voting", "Голосование"),
        ("finished", "Завершен"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255)
    description = models.TextField()
    registration_start = models.DateTimeField()
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    registration_deadline = models.DateTimeField()
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="upcoming"
    )

    def __str__(self) -> str:
        return self.title

    def calculate_status(self, at=None) -> str:
        at = at or timezone.now()
        if at >= self.end_date:
            return "finished"
        if at >= self.start_date:
            return "voting"
        if at >= self.registration_deadline:
            return "ongoing"
        if at >= self.registration_start:
            return "registration_open"
        return "upcoming"

    @classmethod
    def sync_statuses(cls) -> None:
        now = timezone.now()
        changed = []
        for hackathon in cls.objects.only(
            "id",
            "registration_start",
            "registration_deadline",
            "start_date",
            "end_date",
            "status",
        ).iterator():
            new_status = hackathon.calculate_status(now)
            if hackathon.status != new_status:
                hackathon.status = new_status
                changed.append(hackathon)
        if changed:
            cls.objects.bulk_update(changed, ["status"])

    def save(self, *args, **kwargs):
        self.status = self.calculate_status()
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = set(update_fields) | {"status"}
        super().save(*args, **kwargs)

    def clean(self) -> None:
        super().clean()
        errors = {}
        if (
            self.registration_start
            and self.registration_deadline
            and self.registration_start >= self.registration_deadline
        ):
            errors["registration_start"] = (
                "Начало регистрации должно быть раньше ее окончания."
            )
        if (
            self.registration_deadline
            and self.start_date
            and self.registration_deadline >= self.start_date
        ):
            errors["registration_deadline"] = (
                "Регистрация должна закончиться до начала хакатона."
            )
        if self.start_date and self.end_date and self.start_date >= self.end_date:
            errors["end_date"] = "Хакатон должен закончиться после начала."
        if errors:
            raise ValidationError(errors)

    class Meta:
        verbose_name = "Хакатон"
        verbose_name_plural = "Хакатоны"


# 3. Треки (Номинации)
class Track(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hackathon = models.ForeignKey(
        Hackathon, on_delete=models.CASCADE, related_name="tracks"
    )
    title = models.CharField(max_length=255)
    description = models.TextField()
    prize_pool = models.CharField(max_length=100)

    def __str__(self) -> str:
        return f"{self.hackathon.title} — {self.title}"
    class Meta:
        verbose_name = "Трек"
        verbose_name_plural = "Треки"


# 4. Команды
class Team(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hackathon = models.ForeignKey(
        Hackathon, on_delete=models.CASCADE, related_name="teams"
    )
    track = models.ForeignKey(
        Track,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="teams",
    )
    name = models.CharField(max_length=100)
    invite_code = models.CharField(max_length=12, unique=True, blank=True)
    leader = models.ForeignKey(
        User, on_delete=models.PROTECT, related_name="led_teams"
    )
    members = models.ManyToManyField(
        User, through="TeamMember", related_name="hackathon_teams"
    )
    project_repository = models.URLField(max_length=500, null=True, blank=True)
    project_pitch_url = models.URLField(max_length=500, null=True, blank=True)
    is_checked_in = models.BooleanField(default=False)
    PLACE_CHOICES = [
        (1, "1 место"),
        (2, "2 место"),
        (3, "3 место"),
    ]
    place = models.PositiveSmallIntegerField(
        choices=PLACE_CHOICES, null=True, blank=True, verbose_name="Призовое место"
    )


    class Meta:
        verbose_name = "Команда"
        verbose_name_plural = "Команды"
        constraints = [
            models.UniqueConstraint(
                fields=["hackathon", "name"],
                name="unique_team_name_per_hackathon",
            )
        ]

    def save(self, *args, **kwargs):
        if not self.invite_code:
            code = generate_invite_code()
            while Team.objects.filter(invite_code=code).exists():
                code = generate_invite_code()
            self.invite_code = code
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.name} ({self.hackathon.title})"


# 5. Промежуточная таблица участников (Многие-ко-многим)
class TeamMember(models.Model):
    team = models.ForeignKey(Team, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("team", "user")

    def __str__(self) -> str:
        return f"{self.user.username} в {self.team.name}"


# 6. Заявки на вступление (Тандем / Tinder-механика)
class JoinRequest(models.Model):
    STATUS_CHOICES = [
        ("pending", "Ожидает"),
        ("accepted", "Принято"),
        ("rejected", "Отклонено"),
    ]

    sender = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="sent_requests"
    )
    team = models.ForeignKey(
        Team, on_delete=models.CASCADE, related_name="received_requests"
    )
    status = models.CharField(
        max_length=15, choices=STATUS_CHOICES, default="pending"
    )
    message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Заявка на вступление"
        verbose_name_plural = "Заявки на вступление"
        constraints = [
            models.UniqueConstraint(
                fields=["sender", "team"],
                condition=Q(status="pending"),
                name="unique_pending_join_request",
            )
        ]

    def __str__(self) -> str:
        return f"{self.sender.username} -> {self.team.name} [{self.get_status_display()}]" # type: ignore


class HackathonRegistration(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="hackathon_registrations"
    )
    hackathon = models.ForeignKey(
        Hackathon, on_delete=models.CASCADE, related_name="registrations"
    )
    track = models.ForeignKey(
        Track, on_delete=models.SET_NULL, null=True, blank=True
    )
    about_role = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "hackathon")
        verbose_name = "Регистрация на хакатон"
        verbose_name_plural = "Регистрации на хакатоны"

    def __str__(self) -> str:
        return f"{self.user.username} -> {self.hackathon.title}"


class HackathonQuestion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hackathon = models.ForeignKey(
        Hackathon, on_delete=models.CASCADE, related_name="questions"
    )
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="hackathon_questions"
    )
    question_text = models.TextField(max_length=1000)
    answer_text = models.TextField(max_length=1500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Вопрос организатору"
        verbose_name_plural = "Вопросы организаторам"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.user.username}: {self.question_text[:40]}"
