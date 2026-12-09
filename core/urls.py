from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("coming-soon/", views.coming_soon, name="coming_soon"),
    path("admin-dashboard/", views.admin_dashboard, name="admin_dashboard"),
]
