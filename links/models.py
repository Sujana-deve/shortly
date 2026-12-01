import secrets
import string

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

ALPHABET = string.ascii_letters + string.digits
MAX_LINKS_PER_USER = 50


def has_link_quota(user):
    return user.links.count() < MAX_LINKS_PER_USER


def generate_slug(length=6):
    while True:
        slug = "".join(secrets.choice(ALPHABET) for _ in range(length))
        if not Link.objects.filter(slug=slug).exists():
            return slug


class Link(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="links",
    )
    original_url = models.URLField(max_length=2000)
    slug = models.CharField(
        max_length=30,
        unique=True,
        blank=True,
        validators=[RegexValidator(r"^[A-Za-z0-9_-]+$", "Letters, numbers, - and _ only.")],
    )
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generate_slug()
        super().save(*args, **kwargs)

    @property
    def is_expired(self):
        return self.expires_at is not None and self.expires_at <= timezone.now()

    def __str__(self):
        return self.slug


class Click(models.Model):
    link = models.ForeignKey(Link, on_delete=models.CASCADE, related_name="clicks")
    clicked_at = models.DateTimeField(auto_now_add=True)
    referrer = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-clicked_at"]
        indexes = [models.Index(fields=["link", "clicked_at"])]

    def __str__(self):
        return f"{self.link} @ {self.clicked_at:%Y-%m-%d %H:%M}"