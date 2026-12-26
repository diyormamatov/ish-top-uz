from django.urls import path
from . import views

urlpatterns = [
    path("", views.job_list, name="job_list"),
    path("register/", views.register_view, name="register"),
    path("verify-sms/", views.verify_sms_view, name="verify_sms"),
    path("set-password/", views.set_password_view, name="set_password"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("create/", views.job_create, name="job_create"),
    path("jobs/<int:pk>/call/", views.job_call_click, name="job_call_click"),
    path("jobs/<int:pk>/close/", views.job_close, name="job_close"),
    path("api/districts/<int:region_id>/", views.districts_by_region, name="districts_by_region"),
]