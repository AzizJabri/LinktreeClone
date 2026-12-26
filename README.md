# Pinboard

All your links on one poster. A link-in-bio app built with Django: pick an address, pin up
websites, emails and phone numbers, choose your colours, and share it online or print it as an
A4 poster with a QR code and tear-off tabs.

**Live:** https://linktree-qkoj.onrender.com

## What it does

- Boards at `/<your-address>/`, as many as you like per account
- Links that accept `example.com`, `me@example.com` or `+216 71 000 000` as typed
- Reorder, hide, or print a link loud
- Six ink sets or your own mix, with a readability check
- View and click counts (one per visitor per 12 hours; your own visits and bots are skipped)
- Printable poster with QR code and tear-off tabs
- No JavaScript required, no third-party requests, no trackers

## Run it

```sh
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver
```

Tests: `python manage.py test --parallel`. Production image with Postgres: `docker compose up --build`.

## Deploying

The `Dockerfile` is all a host needs. It migrates on start, then serves on `$PORT`.
Set `DJANGO_SECRET` and `DATABASE_URL`; see `.env.example` for the rest. The app refuses to start
without a database rather than quietly losing data.

Production runs on Render (free web service) with Neon Postgres. Free Render services sleep when
idle, so the first visit after a quiet spell takes up to a minute.

## Credits

Type: [Bowlby One](https://fonts.google.com/specimen/Bowlby+One) and
[Familjen Grotesk](https://fonts.google.com/specimen/Familjen+Grotesk), both SIL Open Font License.
