from django import forms
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from rest_framework import permissions, viewsets
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.decorators import action
from rest_framework.generics import CreateAPIView
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from .models import MAX_LINKS_PER_USER, Click, Link, has_link_quota
from .serializers import RESERVED_SLUGS, LinkSerializer, RegisterSerializer


def link_stats(link):
    clicks = link.clicks.all()
    per_day = (
        clicks.annotate(day=TruncDate("clicked_at"))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    )
    referrers = (
        clicks.exclude(referrer="")
        .values("referrer")
        .annotate(count=Count("id"))
        .order_by("-count")[:5]
    )
    return {
        "slug": link.slug,
        "total_clicks": clicks.count(),
        "clicks_per_day": list(per_day),
        "top_referrers": list(referrers),
    }


# ---------- API ----------


class RegisterView(CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"


class TokenView(ObtainAuthToken):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "token"


class LinkViewSet(viewsets.ModelViewSet):
    serializer_class = LinkSerializer

    def get_queryset(self):
        return (
            Link.objects.filter(owner=self.request.user)
            .annotate(click_count=Count("clicks"))
            .order_by("-created_at")
        )

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @action(detail=True, methods=["get"])
    def analytics(self, request, pk=None):
        return Response(link_stats(self.get_object()))


# ---------- Public redirect ----------


def redirect_link(request, slug):
    link = get_object_or_404(Link, slug=slug)
    if link.is_expired:
        return HttpResponse("This link has expired.", status=410)
    Click.objects.create(
        link=link,
        referrer=request.META.get("HTTP_REFERER", "")[:500],
    )
    return HttpResponseRedirect(link.original_url)


# ---------- Template UI ----------


class LinkForm(forms.ModelForm):
    class Meta:
        model = Link
        fields = ["original_url", "slug", "expires_at"]
        widgets = {"expires_at": forms.DateTimeInput(attrs={"type": "datetime-local"})}
        help_texts = {"slug": "Leave blank for a random one."}

    def clean_original_url(self):
        value = self.cleaned_data["original_url"]
        if not value.lower().startswith(("http://", "https://")):
            raise forms.ValidationError("Only http and https URLs are allowed.")
        return value

    def clean_slug(self):
        value = self.cleaned_data["slug"]
        if value.lower() in RESERVED_SLUGS:
            raise forms.ValidationError("This slug is reserved.")
        return value

    def clean_expires_at(self):
        value = self.cleaned_data["expires_at"]
        if value is not None and value <= timezone.now():
            raise forms.ValidationError("Expiry must be in the future.")
        return value


@login_required
def dashboard(request):
    form = LinkForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if has_link_quota(request.user):
            link = form.save(commit=False)
            link.owner = request.user
            link.save()
            return redirect("dashboard")
        form.add_error(None, f"Link limit reached ({MAX_LINKS_PER_USER}).")
    links = (
        Link.objects.filter(owner=request.user)
        .annotate(click_count=Count("clicks"))
        .order_by("-created_at")
    )
    return render(request, "links/dashboard.html", {"form": form, "links": links})


@login_required
def link_detail(request, pk):
    link = get_object_or_404(Link, pk=pk, owner=request.user)
    return render(
        request, "links/detail.html", {"link": link, "stats": link_stats(link)}
    )


def signup(request):
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        return redirect("dashboard")
    return render(request, "registration/signup.html", {"form": form})