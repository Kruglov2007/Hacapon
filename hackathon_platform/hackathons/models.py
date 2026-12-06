from django.db import models
from django.contrib.auth.models import AbstractUser
import uuid

# Create your models here.


# 1. Расширяем стандартного пользователя Django
class User(AbstractUser):
    ROLE_CHOICES = [
        ('participant', 'Участник'),
        ('mentor', 'Ментор'),
        ('organizer', 'Организатор'),
        ('admin', 'Администратор'),
    ]
    SPEC_CHOICES = [
        ('frontend', 'Frontend-разработчик'),
        ('backend', 'Backend-разработчик'),
        ('design', 'UI/UX Дизайнер'),
        ('pm', 'Project Manager'),
        ('analyst', 'Аналитик'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='participant')
    specialization = models.CharField(max_length=20, choices=SPEC_CHOICES, null=True, blank=True)
    skills = models.JSONField(default=list, blank=True)  # Храним массив тегов: ['React', 'Django']
    github_url = models.URLField(max_length=500, null=True, blank=True)
    bio = models.TextField(max_length=1000, null=True, blank=True)

# 2. Модель Хакатона
class Hackathon(models.Model):
    STATUS_CHOICES = [
        ('upcoming', 'Скоро'),
        ('registration_open', 'Регистрация открыта'),
        ('ongoing', 'Идет кодинг'),
        ('voting', 'Голосование'),
        ('finished', 'Завершен'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255)
    description = models.TextField()
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    registration_deadline = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='upcoming')

    def __str__(self):
        return self.title

# 3. Треки (Номинации)
class Track(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hackathon = models.ForeignKey(Hackathon, on_delete=models.CASCADE, related_name='tracks')
    title = models.CharField(max_length=255)
    description = models.TextField()
    prize_pool = models.CharField(max_length=100)
    def __str__(self):
        return f"{self.hackathon.title} — {self.title}"

# 4. Команды
class Team(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hackathon = models.ForeignKey(Hackathon, on_delete=models.CASCADE, related_name='teams')
    track = models.ForeignKey(Track, on_delete=models.SET_NULL, null=True, blank=True, related_name='teams')
    name = models.CharField(max_length=100, unique=True)
    invite_code = models.CharField(max_length=12, unique=True, blank=True) # Генерируется при создании
    leader = models.ForeignKey(User, on_delete=models.PROTECT, related_name='led_teams')
    members = models.ManyToManyField(User, through='TeamMember', related_name='hackathon_teams')
    project_repository = models.URLField(max_length=500, null=True, blank=True)
    project_pitch_url = models.URLField(max_length=500, null=True, blank=True)
    is_checked_in = models.BooleanField(default=False)

# 5. Промежуточная таблица участников (Многие-ко-многим)
class TeamMember(models.Model):
    team = models.ForeignKey(Team, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('team', 'user') # Пользователь не может быть в одной команде дважды

# 6. Заявки на вступление (Тандем / Tinder-механика)
class JoinRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Ожидает'),
        ('accepted', 'Принято'),
        ('rejected', 'Отклонено'),
    ]
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_requests')
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='received_requests')
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='pending')
    message = models.TextField(blank=True)
