from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import HackathonRegistration, HackathonQuestion
from .models import Hackathon, JoinRequest, Team, TeamMember, Track, User

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        "username",
        "email",
        "role",
        "specialization",
        "is_staff",
        "is_active",
    )
    list_filter = ("role", "specialization", "is_staff", "is_active")
    search_fields = ("username", "email", "first_name", "last_name", "github_url")

    fieldsets = (
        *(BaseUserAdmin.fieldsets or ()),
        (
            "Профиль хакатона",
            {
                "fields": [
                    "role",
                    "specialization",
                    "skills",
                    "github_url",
                    "bio",
                ]
            },
        ),
    )
    add_fieldsets = (
        *(BaseUserAdmin.add_fieldsets or ()),
        (
            "Профиль хакатона",
            {
                "fields": [
                    "role",
                    "specialization",
                    "skills",
                    "github_url",
                    "bio",
                ]
            },
        ),
    )
class TeamMemberInline(admin.TabularInline):
    model = TeamMember
    extra = 1
    autocomplete_fields = ("user",)


@admin.register(Hackathon)
class HackathonAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "status",
        "registration_start",
        "start_date",
        "end_date",
        "registration_deadline",
    )
    list_filter = ("status",)
    search_fields = ("title", "description")
    date_hierarchy = "start_date"

    def get_queryset(self, request):
        Hackathon.sync_statuses()
        return super().get_queryset(request)


@admin.register(Track)
class TrackAdmin(admin.ModelAdmin):
    list_display = ("title", "hackathon", "prize_pool")
    list_filter = ("hackathon",)
    search_fields = ("title", "description", "hackathon__title")


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "hackathon",
        "track",
        "leader",
        "place",
        "invite_code",
        "is_checked_in",
    )
    list_filter = ("hackathon", "track", "place", "is_checked_in")
    list_editable = ("place",)
    search_fields = ("name", "invite_code", "leader__username", "hackathon__title")
    readonly_fields = ("invite_code",)
    inlines = [TeamMemberInline]



@admin.register(JoinRequest)
class JoinRequestAdmin(admin.ModelAdmin):
    list_display = ("sender", "team", "status", "created_at")
    list_filter = ("status", "team__hackathon")
    search_fields = ("sender__username", "team__name", "message")
    autocomplete_fields = ("sender", "team")    

@admin.register(HackathonRegistration)
class HackathonRegistrationAdmin(admin.ModelAdmin):
    list_display = ("user", "hackathon", "track", "about_role", "created_at")
    list_filter = ("hackathon", "track")
    search_fields = ("user__username", "hackathon__title")


@admin.register(HackathonQuestion)
class HackathonQuestionAdmin(admin.ModelAdmin):
    list_display = ("hackathon", "user", "question_text", "answer_text", "created_at")
    list_filter = ("hackathon",)
    search_fields = ("user__username", "question_text", "answer_text")
