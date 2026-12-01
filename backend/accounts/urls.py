from django.urls import path

from . import views

urlpatterns = [
    path("signup/", views.Signup.as_view()),
    path("login/", views.Login.as_view()),
    path("google/", views.GoogleLogin.as_view()),
    path("demo-seller/", views.DemoSeller.as_view()),
    path("logout/", views.Logout.as_view()),
    path("me/", views.Me.as_view()),
    path("password/", views.ChangePassword.as_view()),
    path("phone/send/", views.SendPhoneCode.as_view()),
    path("phone/verify/", views.CheckPhoneCode.as_view()),
]
