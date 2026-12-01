from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import LinkViewSet, RegisterView

router = DefaultRouter()
router.register("links", LinkViewSet, basename="link")

urlpatterns = [
    path("register/", RegisterView.as_view()),
    path("", include(router.urls)),
]