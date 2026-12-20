# How FitBox connects: browser, API, and MySQL

This guide follows one button click from the screen all the way to a database row. It also explains how to run this starter and what needs to change as it becomes a real production service.

## 1. The three parts

```text
Browser (HTML + CSS + JavaScript)
       │ HTTP request / JSON response
       ▼
FastAPI application (Python routes + validation + auth)
       │ SQLAlchemy database session
       ▼
MySQL (durable tables and rows)
```

- **Frontend:** `app/static/index.html` describes the controls; `app/static/app.css` styles them; `app/static/app.js` reacts to clicks and calls the API.
- **Backend:** `app/main.py` defines API routes. It checks the request, applies business rules, and uses SQLAlchemy to read/write records.
- **Database:** `app/models.py` maps Python classes (`Member`, `ProgressEntry`, etc.) to MySQL tables. MySQL keeps the data after the server stops.

The frontend and API are served from the same FastAPI origin in this starter. That means the browser can call `/api/members` without a separate frontend server or a CORS configuration. A later deployment may put a reverse proxy in front of both.

## 2. Example: adding a member

1. An admin fills the HTML form. The form lives in `index.html` and the event handler is in `app.js`.
2. JavaScript turns the form values into JSON and sends `POST /api/members` using `fetch`.
3. FastAPI matches that URL to `create_member` in `main.py`.
4. The `MemberInput` schema in `schemas.py` validates the fields and date order. Invalid data gets a `422` response before it is saved.
5. `CurrentAdmin` checks the signed, HTTP-only session cookie. Without a valid admin session the route returns `401`.
6. The route constructs a `Member` SQLAlchemy model. `db.commit()` sends the database transaction; `db.refresh()` reads database-generated values such as the new id.
7. FastAPI serializes the result to JSON. JavaScript receives it, closes the dialog, and refreshes the list.

The read path is similar in reverse: the browser requests `GET /api/members`, SQLAlchemy issues a parameterized query, and FastAPI returns JSON for the page to render.

## 3. Set up MySQL and Python locally

### Create a database and limited app user

Log into MySQL as an administrator and run:

```sql
CREATE DATABASE fitbox CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'fitbox_app'@'localhost' IDENTIFIED BY 'a-long-unique-password';
GRANT ALL PRIVILEGES ON fitbox.* TO 'fitbox_app'@'localhost';
```

The app user is distinct from your MySQL administrator. In a deployed environment, grant only the permissions required by the migration and application process.

### Configure the connection

Copy `.env.example` to `.env`. Set `DATABASE_URL` to a SQLAlchemy URL:

```text
mysql+pymysql://fitbox_app:your-password@127.0.0.1:3306/fitbox?charset=utf8mb4
```

The pieces are dialect+driver, username, password, host, port, and database name. If a password contains URL-reserved characters, percent-encode them in the URL. Do not put production credentials in source code or commit `.env`.

`app/database.py` reads the URL, creates an SQLAlchemy engine (the connection manager), and exposes a session factory. Each API request gets a short-lived session through `get_db()` and closes it at the end. A session groups database work into transactions; `commit()` saves, while an uncommitted transaction is rolled back when closed.

### Install and start

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m app.bootstrap_admin
uvicorn app.main:app --reload
```

`bootstrap_admin` hashes the initial admin password with Argon2 and stores only the hash. It refuses to overwrite an existing account. Visit `http://127.0.0.1:8000`; the interactive API documentation is at `/docs`.

## 4. How sign-in protects the API

The login request checks the submitted password against the stored Argon2 hash. A successful login sets a signed session value in an `HttpOnly` cookie. JavaScript cannot read that cookie; the browser sends it with same-origin API calls. Protected routes depend on `CurrentAdmin` in `auth.py` and reject requests without a valid session.

For local HTTP, `COOKIE_SECURE=false` lets the cookie work. On HTTPS, set `COOKIE_SECURE=true`; browsers then send it only over encrypted HTTPS. `SameSite` is set to `strict` by default to reduce cross-site cookie sending. Use TLS in transit, keep the signing key private, and review session expiration, login throttling, recovery, and audit needs before inviting real users.

## 5. What each backend file does

- `database.py`: loads `.env`, configures the SQLAlchemy engine and per-request sessions.
- `models.py`: defines database tables and relationships. Deleting a member deletes that member's progress rows.
- `schemas.py`: validates incoming JSON and shapes outgoing API data.
- `auth.py`: hashes/verifies passwords and checks the admin session cookie.
- `main.py`: defines routes and membership status/dashboard logic.
- `bootstrap_admin.py`: creates the first admin from environment values.

FastAPI uses HTTP methods to express intent: `GET` reads, `POST` creates, `PUT` replaces an existing member record, and `DELETE` removes a record. Validation errors are returned as structured HTTP responses. The browser displays them so the admin can correct the form.

## 6. Membership status rule

The dashboard considers a membership active today when `membership_start <= today <= membership_end`. A membership is expiring when its end date is from today through `EXPIRY_WINDOW_DAYS` days ahead, inclusive. Expired memberships have an end date before today. The window is configured in `.env` and defaults to five days. Status is calculated from the dates rather than stored as a second, potentially stale value.

## 7. Production concepts to learn next

This project is a runnable learning MVP. Production readiness requires more work:

1. **Schema migrations:** `create_all()` is used for convenience. It creates missing tables but does not safely evolve an existing schema. Add Alembic migrations, review each migration, and apply them as a controlled deployment step.
2. **Secrets:** create a strong random signing key and database password in a secrets manager/environment configuration. Rotate any real credentials that were ever committed; deleting them from a new version does not remove them from Git history.
3. **HTTPS and cookies:** deploy behind HTTPS, set `COOKIE_SECURE=true`, and configure trusted proxy headers correctly. Never expose the development server directly to the public internet.
4. **Backups:** schedule encrypted MySQL backups, restrict who can restore/read them, and practice restoring one. A backup you have never restored is unproven.
5. **Database access:** use a dedicated account, restrict network access to the database, and avoid granting broad admin rights to the application.
6. **Operational controls:** add structured logs, error monitoring, health checks, rate limits for login, dependency updates, and a deployment rollback procedure.
7. **Privacy and business rules:** decide retention, consent, member contact use, roles, plan/payment records, and whether progress data needs stricter access controls before using real member information.
8. **Testing:** add API tests for sign-in, validation, authorization, membership boundary dates, deletion, and member-scoped progress. Use a separate test database; do not test against production data.

## 8. Good experiments

- Open browser developer tools → Network, add a member, and inspect the `POST /api/members` request and JSON response.
- Try calling a protected route in `/docs` after signing out. It should return `401`.
- Submit an end date earlier than the start date and observe the validation response.
- Add a membership ending today, one ending inside the configured window, and one already expired. Compare the list statuses and dashboard counts.
- Stop and restart the FastAPI process. The member should remain because it was saved in MySQL, not held only in browser memory.
