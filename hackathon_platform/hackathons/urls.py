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
]
