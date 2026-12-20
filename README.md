# FitBox MVP

A learning MVP for one gym workspace: plain HTML/CSS/JavaScript in the browser, a FastAPI backend, and MySQL storage. It includes admin sign-in, a dashboard, member records, progress entries, and admin-only announcements.

## Run locally

1. Install Python 3.11 or newer and MySQL 8.0 or newer.
2. Create a MySQL database and a dedicated database user. For example, in the MySQL shell:

   ```sql
   CREATE DATABASE fitbox CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'fitbox_app'@'localhost' IDENTIFIED BY 'replace-with-a-unique-password';
   GRANT ALL PRIVILEGES ON fitbox.* TO 'fitbox_app'@'localhost';
   ```

3. Copy `.env.example` to `.env`; set the database URL, a random secret key of at least 32 characters, and a strong initial admin password. Keep `.env` private; it is ignored by Git.
4. Create and activate a virtual environment, then install packages:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

5. Create the first admin account and start the local server:

   ```powershell
   python -m app.bootstrap_admin
   uvicorn app.main:app --reload
   ```

6. Open [http://127.0.0.1:8000](http://127.0.0.1:8000). API docs are at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

On a production HTTPS host, set `COOKIE_SECURE=true`, use a production-grade random `APP_SECRET_KEY`, and do not run with `--reload`. A reverse proxy should serve HTTPS and forward requests to the app. See [LEARNING_GUIDE.md](LEARNING_GUIDE.md) for the connection walkthrough and production concepts.

## Current MVP boundaries

- One admin role; announcements are admin-only.
- Membership has start/end dates but no plan, price, payment ledger, or renewal workflow.
- Progress records weight in kilograms and waist circumference in centimeters.
- There is no member portal or automated messaging.
- Tables are created automatically at startup to keep local learning simple. Use Alembic migrations and a backup/restore plan before production use.
