from django.db.models import Count
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from rest_framework import permissions, viewsets
from rest_framework.generics import CreateAPIView

from .models import Click, Link
from .serializers import LinkSerializer, RegisterSerializer


class RegisterView(CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]


class LinkViewSet(viewsets.ModelViewSet):
    serializer_class = LinkSerializer

    def get_queryset(self):
        return Link.objects.filter(owner=self.request.user).annotate(
            click_count=Count("clicks")
        )

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


def redirect_link(request, slug):
    link = get_object_or_404(Link, slug=slug)
    if link.is_expired:
        return HttpResponse("This link has expired.", status=410)
    Click.objects.create(
        link=link,
        referrer=request.META.get("HTTP_REFERER", "")[:500],
    )
    return HttpResponseRedirect(link.original_url)
