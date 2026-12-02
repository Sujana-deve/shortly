from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Click, Link

User = get_user_model()
GOOD_URL = "https://example.com/page"
PASSWORD = "Str0ng-pass-99"


def make_link(owner, **kwargs):
    return Link.objects.create(owner=owner, original_url=GOOD_URL, **kwargs)


class AuthApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.api = APIClient()

    def test_register_hashes_password_and_token_login_works(self):
        res = self.api.post(
            "/api/register/",
            {"username": "ana", "email": "ana@example.com", "password": PASSWORD},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        self.assertNotIn("password", res.data)
        self.assertTrue(User.objects.get(username="ana").check_password(PASSWORD))

        res = self.api.post(
            "/api/token/", {"username": "ana", "password": PASSWORD}, format="json"
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn("token", res.data)

    def test_register_rejects_weak_password(self):
        res = self.api.post(
            "/api/register/",
            {"username": "ana", "email": "ana@example.com", "password": "12345678"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_register_rejects_duplicate_email(self):
        User.objects.create_user("first", "dup@example.com", PASSWORD)
        res = self.api.post(
            "/api/register/",
            {"username": "second", "email": "dup@example.com", "password": PASSWORD},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_links_require_auth(self):
        self.assertEqual(self.api.get("/api/links/").status_code, 401)


class LinkApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("ana", "ana@example.com", PASSWORD)
        self.other = User.objects.create_user("bob", "bob@example.com", PASSWORD)
        self.api = APIClient()
        self.api.force_authenticate(self.user)

    def test_create_with_random_slug(self):
        res = self.api.post("/api/links/", {"original_url": GOOD_URL}, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(len(res.data["slug"]), 6)
        self.assertEqual(Link.objects.get(slug=res.data["slug"]).owner, self.user)
        self.assertIn(f"/{res.data['slug']}/", res.data["short_url"])

    def test_create_with_custom_slug(self):
        res = self.api.post(
            "/api/links/", {"original_url": GOOD_URL, "slug": "my-link"}, format="json"
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["slug"], "my-link")

    def test_duplicate_slug_rejected(self):
        make_link(self.other, slug="taken")
        res = self.api.post(
            "/api/links/", {"original_url": GOOD_URL, "slug": "taken"}, format="json"
        )
        self.assertEqual(res.status_code, 400)

    def test_bad_input_rejected(self):
        past = (timezone.now() - timedelta(days=1)).isoformat()
        bad_payloads = {
            "ftp url": {"original_url": "ftp://example.com"},
            "reserved slug": {"original_url": GOOD_URL, "slug": "admin"},
            "slug with space": {"original_url": GOOD_URL, "slug": "bad slug"},
            "past expiry": {"original_url": GOOD_URL, "expires_at": past},
        }
        for name, payload in bad_payloads.items():
            with self.subTest(name):
                res = self.api.post("/api/links/", payload, format="json")
                self.assertEqual(res.status_code, 400)

    def test_client_cannot_set_owner(self):
        res = self.api.post(
            "/api/links/",
            {"original_url": GOOD_URL, "owner": self.other.id},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(Link.objects.get(slug=res.data["slug"]).owner, self.user)

    def test_other_users_links_are_invisible(self):
        link = make_link(self.other)
        listing = self.api.get("/api/links/")
        self.assertEqual(listing.data["count"], 0)
        self.assertEqual(self.api.get(f"/api/links/{link.pk}/").status_code, 404)
        self.assertEqual(
            self.api.patch(
                f"/api/links/{link.pk}/", {"original_url": GOOD_URL}, format="json"
            ).status_code,
            404,
        )
        self.assertEqual(self.api.delete(f"/api/links/{link.pk}/").status_code, 404)
        self.assertTrue(Link.objects.filter(pk=link.pk).exists())

    @patch("links.models.MAX_LINKS_PER_USER", 2)
    def test_link_cap(self):
        make_link(self.user)
        make_link(self.user)
        res = self.api.post("/api/links/", {"original_url": GOOD_URL}, format="json")
        self.assertEqual(res.status_code, 400)


class RedirectTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ana", "ana@example.com", PASSWORD)

    def test_redirect_logs_click_and_referrer(self):
        link = make_link(self.user, slug="abc123")
        res = self.client.get("/abc123/", HTTP_REFERER="https://www.google.com/")
        self.assertRedirects(res, GOOD_URL, fetch_redirect_response=False)
        click = Click.objects.get(link=link)
        self.assertEqual(click.referrer, "https://www.google.com/")

    def test_expired_link_returns_410_and_logs_nothing(self):
        link = make_link(
            self.user, slug="old", expires_at=timezone.now() - timedelta(minutes=1)
        )
        res = self.client.get("/old/")
        self.assertEqual(res.status_code, 410)
        self.assertEqual(Click.objects.filter(link=link).count(), 0)

    def test_unknown_slug_returns_404(self):
        self.assertEqual(self.client.get("/nope123/").status_code, 404)


class AnalyticsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("ana", "ana@example.com", PASSWORD)
        self.other = User.objects.create_user("bob", "bob@example.com", PASSWORD)
        self.api = APIClient()
        self.api.force_authenticate(self.user)
        self.link = make_link(self.user)
        Click.objects.create(link=self.link, referrer="https://google.com/")
        Click.objects.create(link=self.link, referrer="https://google.com/")
        Click.objects.create(link=self.link, referrer="")

    def test_analytics_counts(self):
        res = self.api.get(f"/api/links/{self.link.pk}/analytics/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["total_clicks"], 3)
        self.assertEqual(len(res.data["clicks_per_day"]), 1)
        self.assertEqual(res.data["clicks_per_day"][0]["count"], 3)
        self.assertEqual(
            res.data["top_referrers"],
            [{"referrer": "https://google.com/", "count": 2}],
        )

    def test_click_count_on_list(self):
        res = self.api.get("/api/links/")
        self.assertEqual(res.data["results"][0]["click_count"], 3)

    def test_analytics_private_to_owner(self):
        self.api.force_authenticate(self.other)
        res = self.api.get(f"/api/links/{self.link.pk}/analytics/")
        self.assertEqual(res.status_code, 404)


class UiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ana", "ana@example.com", PASSWORD)
        self.other = User.objects.create_user("bob", "bob@example.com", PASSWORD)

    def test_dashboard_requires_login(self):
        res = self.client.get("/")
        self.assertRedirects(res, "/accounts/login/?next=/")

    def test_signup_then_create_link(self):
        res = self.client.post(
            "/accounts/signup/",
            {"username": "ui", "password1": PASSWORD, "password2": PASSWORD},
        )
        self.assertRedirects(res, "/")
        res = self.client.post(
            "/", {"original_url": GOOD_URL, "slug": "", "expires_at": ""}
        )
        self.assertRedirects(res, "/")
        self.assertEqual(Link.objects.filter(owner__username="ui").count(), 1)

    def test_detail_page_hides_other_users_links(self):
        link = make_link(self.other)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(f"/link/{link.pk}/").status_code, 404)

    def test_detail_page_shows_own_link(self):
        link = make_link(self.user, slug="mine")
        self.client.force_login(self.user)
        res = self.client.get(f"/link/{link.pk}/")
        self.assertContains(res, "mine")