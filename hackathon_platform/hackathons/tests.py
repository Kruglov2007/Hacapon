from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.core.exceptions import ValidationError
from datetime import timedelta

from .forms import CustomUserCreationForm, CustomPasswordChangeForm
from .models import (
    Hackathon,
    HackathonQuestion,
    HackathonRegistration,
    JoinRequest,
    Team,
    TeamMember,
    Track,
    User,
)


class BaseFixtureMixin:
    def setUp(self):
        self.user = User.objects.create_user(
            username="participant",
            email="participant@example.com",
            password="Secure-test-password-123",
        )
        now = timezone.now()
        self.hackathon = Hackathon.objects.create(
            title="Hacapon 2026",
            description="Description for the test hackathon",
            registration_start=now + timedelta(days=2),
            start_date=now + timedelta(days=10),
            end_date=now + timedelta(days=12),
            registration_deadline=now + timedelta(days=5),
            status="upcoming",
        )
        self.track = Track.objects.create(
            hackathon=self.hackathon,
            title="Backend",
            description="Backend track",
            prize_pool="100 points",
        )


class LoginViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="participant",
            password="Secure-test-password-123",
        )

    def test_valid_credentials_log_user_in(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": self.user.username,
                "password": "Secure-test-password-123",
            },
        )

        self.assertRedirects(
            response,
            reverse("dashboard"),
            fetch_redirect_response=False,
        )
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_invalid_credentials_keep_user_on_login_page(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": self.user.username,
                "password": "incorrect",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertTrue(response.context["form"].non_field_errors())


class RegistrationViewTests(TestCase):
    def test_registration_creates_user_logs_in_and_redirects(self):
        response = self.client.post(
            reverse("registration"),
            {
                "username": "new-user",
                "email": "New-User@example.com",
                "specialization": "backend",
                "password1": "Unique-password-123!",
                "password2": "Unique-password-123!",
            },
        )

        user = User.objects.get(username="new-user")
        self.assertEqual(user.email, "new-user@example.com")
        self.assertRedirects(
            response,
            reverse("dashboard"),
            fetch_redirect_response=False,
        )
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user(
            username="existing",
            email="duplicate@example.com",
            password="Secure-test-password-123",
        )

        form = CustomUserCreationForm({
            "username": "another",
            "email": "Duplicate@example.com",
            "specialization": "backend",
            "password1": "Another-password-123!",
            "password2": "Another-password-123!",
        })

        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)


class ModelTests(BaseFixtureMixin, TestCase):
    def test_team_generates_unique_invite_code(self):
        team = Team.objects.create(
            hackathon=self.hackathon,
            track=self.track,
            name="Alpha",
            leader=self.user,
        )

        self.assertEqual(len(team.invite_code), 6)
        self.assertTrue(team.invite_code.isalnum())

    def test_team_member_unique_constraint(self):
        team = Team.objects.create(
            hackathon=self.hackathon,
            name="Alpha",
            leader=self.user,
        )
        TeamMember.objects.create(team=team, user=self.user)

        with self.assertRaises(Exception):
            TeamMember.objects.create(team=team, user=self.user)

    def test_hackathon_registration_is_unique_per_user_and_hackathon(self):
        HackathonRegistration.objects.create(
            user=self.user,
            hackathon=self.hackathon,
            track=self.track,
        )

        with self.assertRaises(Exception):
            HackathonRegistration.objects.create(
                user=self.user,
                hackathon=self.hackathon,
                track=self.track,
            )


class HackathonDateValidationTests(BaseFixtureMixin, TestCase):
    def test_registration_must_start_before_its_deadline(self):
        self.hackathon.registration_start = self.hackathon.registration_deadline

        with self.assertRaises(ValidationError) as error:
            self.hackathon.full_clean()

        self.assertIn("registration_start", error.exception.message_dict)

    def test_registration_must_end_before_hackathon_starts(self):
        self.hackathon.registration_deadline = self.hackathon.start_date

        with self.assertRaises(ValidationError) as error:
            self.hackathon.full_clean()

        self.assertIn("registration_deadline", error.exception.message_dict)

    def test_hackathon_must_end_after_it_starts(self):
        self.hackathon.end_date = self.hackathon.start_date

        with self.assertRaises(ValidationError) as error:
            self.hackathon.full_clean()

        self.assertIn("end_date", error.exception.message_dict)


class HackathonStatusTests(BaseFixtureMixin, TestCase):
    def test_status_is_derived_from_each_date_interval(self):
        dates_and_statuses = (
            (self.hackathon.registration_start - timedelta(seconds=1), "upcoming"),
            (self.hackathon.registration_start, "registration_open"),
            (self.hackathon.registration_deadline, "ongoing"),
            (self.hackathon.start_date, "voting"),
            (self.hackathon.end_date, "finished"),
        )

        for at, expected_status in dates_and_statuses:
            with self.subTest(at=at):
                self.assertEqual(self.hackathon.calculate_status(at), expected_status)

    def test_save_updates_stored_status_with_date_changes(self):
        now = timezone.now()
        self.hackathon.registration_start = now - timedelta(days=1)
        self.hackathon.registration_deadline = now + timedelta(days=1)
        self.hackathon.start_date = now + timedelta(days=2)
        self.hackathon.end_date = now + timedelta(days=3)
        self.hackathon.status = "finished"

        self.hackathon.save(
            update_fields=[
                "registration_start",
                "registration_deadline",
                "start_date",
                "end_date",
            ]
        )

        self.hackathon.refresh_from_db()
        self.assertEqual(self.hackathon.status, "registration_open")

    def test_home_refreshes_stored_status_from_dates(self):
        now = timezone.now()
        Hackathon.objects.filter(pk=self.hackathon.pk).update(
            registration_start=now - timedelta(days=4),
            registration_deadline=now - timedelta(days=3),
            start_date=now - timedelta(days=2),
            end_date=now - timedelta(days=1),
            status="upcoming",
        )

        self.client.get(reverse("home"))

        self.hackathon.refresh_from_db()
        self.assertEqual(self.hackathon.status, "finished")


class HackathonCreationTests(BaseFixtureMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.user.role = "organizer"
        self.user.save(update_fields=["role"])
        self.client.force_login(self.user)

    def test_create_rejects_registration_deadline_after_hackathon_start(self):
        now = timezone.now()
        starts = now + timedelta(days=10)
        values = {
            "title": "Invalid date order",
            "description": "Test hackathon",
            "registration_start": (now + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
            "registration_deadline": (starts + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M"),
            "start_date": starts.strftime("%Y-%m-%dT%H:%M"),
            "end_date": (starts + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M"),
        }

        response = self.client.post(reverse("create_hackathon"), values)

        self.assertContains(response, "Регистрация должна закончиться до начала хакатона.")
        self.assertFalse(Hackathon.objects.filter(title=values["title"]).exists())


class IndexViewTests(BaseFixtureMixin, TestCase):
    def test_home_lists_open_hackathons(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertIn(self.hackathon, response.context["hackathons"])
        self.assertContains(response, self.hackathon.title)

    def test_home_does_not_show_hackathons_missing_from_database(self):
        response = self.client.get(reverse("home"))

        for title in (
            "Neon Horizon 2026",
            "Ocean Byte",
            "Glitch Camp",
            "Vice Pay Hack",
            "Sunset UI Sprint",
        ):
            self.assertNotContains(response, title)

    def test_home_search_filters_by_title(self):
        response = self.client.get(reverse("home"), {"q": "Hacapon"})

        self.assertIn(self.hackathon, response.context["hackathons"])

    def test_home_search_does_not_match_other_title(self):
        response = self.client.get(reverse("home"), {"q": "No such event"})

        self.assertNotIn(self.hackathon, response.context["hackathons"])


class DashboardAndProfileTests(BaseFixtureMixin, TestCase):
    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            response,
            f'{reverse("login")}?next={reverse("dashboard")}',
            fetch_redirect_response=False,
        )

    def test_logged_in_user_can_edit_profile(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("edit_profile"),
            {
                "first_name": "Ivan",
                "specialization": "backend",
                "github_url": "https://github.com/ivan",
                "bio": "Python developer",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Ivan")
        self.assertEqual(self.user.specialization, "backend")

    def test_add_and_delete_skill(self):
        self.client.force_login(self.user)

        self.client.post(reverse("add_skill"), {"skill": "Django"})
        self.user.refresh_from_db()
        self.assertIn("Django", self.user.skills)

        self.client.post(reverse("delete_skill", args=["Django"]))
        self.user.refresh_from_db()
        self.assertNotIn("Django", self.user.skills)


class TeamWorkflowTests(BaseFixtureMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)

    def test_register_hackathon_creates_registration(self):
        response = self.client.post(
            reverse("register_hackathon"),
            {
                "hackathon_id": str(self.hackathon.id),
                "track_id": str(self.track.id),
                "about_role": "Backend developer",
            },
        )

        self.assertEqual(response.status_code, 200)
        registration = HackathonRegistration.objects.get(
            user=self.user,
            hackathon=self.hackathon,
        )
        self.assertEqual(registration.track, self.track)
        self.assertEqual(registration.about_role, "Backend developer")

    def test_create_team_adds_leader_as_member(self):
        response = self.client.post(
            reverse("create_team"),
            {
                "hackathon_id": str(self.hackathon.id),
                "team_name": "Alpha",
                "track_id": str(self.track.id),
            },
        )

        self.assertEqual(response.status_code, 200)
        team = Team.objects.get(hackathon=self.hackathon, name="Alpha")
        self.assertTrue(TeamMember.objects.filter(team=team, user=self.user).exists())
        self.assertEqual(team.leader, self.user)

    def test_join_team_by_code_adds_member(self):
        team = Team.objects.create(
            hackathon=self.hackathon,
            name="Alpha",
            leader=self.user,
        )
        joining_user = User.objects.create_user(
            username="joining",
            password="Secure-test-password-123",
        )
        self.client.force_login(joining_user)

        response = self.client.post(
            reverse("join_team_by_code"),
            {
                "hackathon_id": str(self.hackathon.id),
                "invite_code": team.invite_code,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(TeamMember.objects.filter(team=team, user=joining_user).exists())

    def test_join_request_acceptance_adds_sender_to_team(self):
        leader_team = Team.objects.create(
            hackathon=self.hackathon,
            name="Alpha",
            leader=self.user,
        )
        TeamMember.objects.create(team=leader_team, user=self.user)
        sender = User.objects.create_user(
            username="sender",
            password="Secure-test-password-123",
        )
        join_request = JoinRequest.objects.create(
            sender=sender,
            team=leader_team,
            message="I want to join",
        )

        response = self.client.post(
            reverse("handle_join_request", args=[join_request.pk, "accept"])
        )

        self.assertEqual(response.status_code, 200)
        join_request.refresh_from_db()
        self.assertEqual(join_request.status, "accepted")
        self.assertTrue(TeamMember.objects.filter(team=leader_team, user=sender).exists())

    def test_join_request_rejection_does_not_add_sender(self):
        leader_team = Team.objects.create(
            hackathon=self.hackathon,
            name="Alpha",
            leader=self.user,
        )
        sender = User.objects.create_user(
            username="sender",
            password="Secure-test-password-123",
        )
        join_request = JoinRequest.objects.create(sender=sender, team=leader_team)

        response = self.client.post(
            reverse("handle_join_request", args=[join_request.pk, "reject"])
        )

        self.assertEqual(response.status_code, 200)
        join_request.refresh_from_db()
        self.assertEqual(join_request.status, "rejected")
        self.assertFalse(TeamMember.objects.filter(team=leader_team, user=sender).exists())

    def test_ask_organizer_question_creates_question(self):
        response = self.client.post(
            reverse("ask_organizer_question"),
            {
                "hackathon_id": str(self.hackathon.id),
                "question_text": "Когда начинается чек-ин?",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            HackathonQuestion.objects.filter(
                hackathon=self.hackathon,
                user=self.user,
                question_text="Когда начинается чек-ин?",
            ).exists()
        )


class PasswordAndEmailTests(BaseFixtureMixin, TestCase):
    def test_change_password_updates_password_and_preserves_session(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("change_password"),
            {
                "old_password": "Secure-test-password-123",
                "new_password1": "Changed-password-456!",
                "new_password2": "Changed-password-456!",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Changed-password-456!"))
        self.assertIn("_auth_user_id", self.client.session)

    def test_change_password_rejects_wrong_old_password(self):
        self.client.force_login(self.user)
        form = CustomPasswordChangeForm(
            self.user,
            {
                "old_password": "wrong-password",
                "new_password1": "Changed-password-456!",
                "new_password2": "Changed-password-456!",
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("old_password", form.errors)
