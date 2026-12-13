from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('login/', views.login, name='login'),
    path('registration/', views.register, name='registration'),
    path('logout/', views.logout_view, name='logout'),

    # CRUD профиля и навыков
    path('dashboard/profile/edit/', views.edit_profile, name='edit_profile'),
    path('dashboard/skills/add/', views.add_skill, name='add_skill'),
    path('dashboard/skills/delete/<str:skill>/', views.delete_skill, name='delete_skill'),
    path('dashboard/delete-account/', views.delete_account, name='delete_account'),

    path('dashboard/organizer-request/', views.send_organizer_request, name='send_organizer_request'),

    path('dashboard/create-hackathon/', views.create_hackathon, name='create_hackathon'),

     # Смена пароля в кабинете
    path('dashboard/change-password/', views.change_password, name='change_password'),
    # Смена через забыли пароль?
    path('password-reset/', views.password_reset_temp, name='password_reset'),

]
