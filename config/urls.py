from django.contrib import admin
from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token

from links.views import redirect_link

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api-auth/", include("rest_framework.urls")),
    path("api/token/", obtain_auth_token),
    path("api/", include("links.urls")),
    path("<slug:slug>/", redirect_link),
]