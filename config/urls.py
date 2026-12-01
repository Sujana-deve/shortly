from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token

from links.views import dashboard, link_detail, redirect_link, signup

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api-auth/", include("rest_framework.urls")),
    path("api/token/", obtain_auth_token),
    path("api/", include("links.urls")),
    path("", dashboard, name="dashboard"),
    path("link/<int:pk>/", link_detail, name="link_detail"),
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/signup/", signup, name="signup"),
    path("<slug:slug>/", redirect_link),
]