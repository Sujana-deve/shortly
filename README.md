# Shortly

A URL shortener with click analytics. Create short links, share them, and see how many people clicked, when, and from where.

## Features

- Short links with a random 6-character slug or a custom one
- Optional expiry date. Expired links return `410 Gone`
- Public redirect that logs every click and its referrer
- Per-link analytics: total clicks, clicks per day, top referrers
- Sign up, log in and log out
- REST API with token auth, plus a small server-rendered web UI
- Each user sees only their own links and stats
- Abuse protection: rate limits and a 50-link cap per user

## Tech stack

Python 3.13, Django 6.1, Django REST Framework, SQLite, Django templates.

## API

Base path `/api/`. Auth header: `Authorization: Token <key>`.

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| POST | `/api/register/` | Create an account | No |
| POST | `/api/token/` | Get an auth token | No |
| GET, POST | `/api/links/` | List your links, create a link | Yes |
| GET, PUT, PATCH, DELETE | `/api/links/<id>/` | Read, edit or delete a link | Owner |
| GET | `/api/links/<id>/analytics/` | Clicks total, per day, top referrers | Owner |

Public redirect: `GET /<slug>/` returns a 302 to the original URL.

### Example

The examples use bash. On Windows, run them in Git Bash.

```bash
BASE=http://127.0.0.1:8000

curl -X POST $BASE/api/register/ -H "Content-Type: application/json" \
  -d '{"username":"demo","email":"demo@example.com","password":"Str0ng-pass-99"}'

curl -X POST $BASE/api/token/ -H "Content-Type: application/json" \
  -d '{"username":"demo","password":"Str0ng-pass-99"}'

curl -X POST $BASE/api/links/ -H "Authorization: Token <token>" \
  -H "Content-Type: application/json" \
  -d '{"original_url":"https://github.com/Sujana-deve"}'

curl $BASE/api/links/1/analytics/ -H "Authorization: Token <token>"
```

## Web UI

| Path | Page |
|---|---|
| `/` | Dashboard: create links and see your list with click counts |
| `/link/<id>/` | Analytics for one link |
| `/accounts/signup/` | Sign up |
| `/accounts/login/` | Log in |

## Run locally

```bash
git clone https://github.com/Sujana-deve/shortly.git
cd shortly
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000/ for the web UI or http://127.0.0.1:8000/api/links/ for the browsable API.

## Tests

```bash
python manage.py test
```

Covers auth, validation, ownership isolation, the link cap, redirects, expiry, analytics and the web UI.

## Design decisions

- **Random slugs, not hashes.** Slugs come from `secrets` (62 characters, 6 long, about 56.8 billion combinations). A unique constraint guarantees no duplicates, and a retry loop handles collisions.
- **302, not 301.** Browsers cache a 301 permanently, so repeat visits would skip the server and never be counted.
- **410 for expired links.** The link existed and is gone, which is more accurate than 404.
- **Aggregation in the database.** Click counts and daily totals use `annotate` and `GROUP BY`, not Python loops. An index on `(link, clicked_at)` keeps analytics fast.
- **Explicit ordering on annotated queries.** Django ignores `Meta.ordering` when a query aggregates, so list views call `order_by` to keep pagination stable.
- **Ownership by queryset.** Other users' links return 404, so their existence isn't leaked.
- **Server-set owner.** `owner` is not a serializer field, so clients cannot assign it.
- **Scoped throttling.** Strict limits on register and token endpoints, general limits elsewhere.

## Known limitations

- The web login form is not rate limited. The API endpoints are.
- The public redirect is unthrottled. Each click is one database write.
- Throttle counters are per process, so limits loosen with multiple workers.
- No URL scanning. A public shortener can be abused for phishing.
- `Referer` headers can be spoofed, so referrer stats are indicative only.
- Link edit and delete exist in the API only, not in the web UI.