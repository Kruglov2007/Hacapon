from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('login/', views.login, name='login'),
    path('registration/', views.register, name='registration'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/hackathon/switch/<uuid:hackathon_id>/', views.switch_hackathon, name='switch_hackathon'),
    path('dashboard/hackathon/leave/<uuid:hackathon_id>/', views.leave_hackathon, name='leave_hackathon'),


    # CRUD профиля и навыков
    path('dashboard/profile/edit/', views.edit_profile, name='edit_profile'),
    path('dashboard/skills/add/', views.add_skill, name='add_skill'),
    path('dashboard/skills/delete/<str:skill>/', views.delete_skill, name='delete_skill'),
    path('dashboard/delete-account/', views.delete_account, name='delete_account'),

    path('dashboard/organizer-request/', views.send_organizer_request, name='send_organizer_request'),

    path('dashboard/create-hackathon/', views.create_hackathon, name='create_hackathon'),

    # Участие в хакатонах, команды и вопросы организаторам
    path('dashboard/hackathon/register/', views.register_hackathon, name='register_hackathon'),
    path('dashboard/team/create/', views.create_team, name='create_team'),
    path('dashboard/team/join-code/', views.join_team_by_code, name='join_team_by_code'),
    path('dashboard/team/request/<uuid:team_id>/', views.send_join_request, name='send_join_request'),
    path('dashboard/team/request/<int:req_id>/<str:decision>/', views.handle_join_request, name='handle_join_request'),
    path('dashboard/hackathon/ask/', views.ask_organizer_question, name='ask_organizer_question'),
 
     # Смена пароля в кабинете
    path('dashboard/change-password/', views.change_password, name='change_password'),
    # Смена через забыли пароль?
    path('password-reset/', views.password_reset_temp, name='password_reset'),
]
