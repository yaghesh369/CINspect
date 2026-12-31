# CINspect deployment guide

This guide deploys the React/Vite frontend to Vercel, the Django API to Render, and PostgreSQL to Neon. Deploy in this order: GitHub repository, Neon, Render, GitHub migration/cleanup workflow, then Vercel.

## Architecture and important limits

- The browser calls the Render API using the public `VITE_API_URL`. The browser must never receive a database URL or other database credential.
- Render's runtime `DATABASE_URL` is the Neon **pooled** connection string. The API uses it only for creating/reading shares and saving feedback. `/api/health` and `POST /api/check` do not use the database.
- The GitHub Actions repository secret is also named `DATABASE_URL`, but use Neon's **direct** connection string there. The workflow applies Django migrations, and Neon recommends direct connections for schema migrations. The secret points to the same Neon project, branch, database, and role as Render's pooled URL.
- Share links expire after 30 days. Expired links return 404 immediately; expired records and feedback older than 90 days are removed by the daily workflow, normally within a day. Creating a share or feedback record also triggers cleanup.
- The daily cleanup is a GitHub Actions workflow, not a Render Cron job or Neon `pg_cron`. No paid scheduled service is configured.

### Free-tier behavior to understand before going live

Free does not mean always-on or production-grade:

- Render currently documents Free web services as unsuitable for production. A Free web service spins down after 15 minutes without traffic and can take about a minute to wake. Free services have shared monthly instance-hour, bandwidth, and build-pipeline allowances, no shell access, and an ephemeral filesystem. CINspect stores persistent data in Neon, not on Render's filesystem. Review Render's current usage and billing pages before deploying.
- Neon Free currently has per-project compute, storage, and network-transfer limits, and its compute scales to zero after five minutes of inactivity. The first database request after idle may need to wake it. Review Neon's current plan limits in the Console.
- GitHub Actions scheduled runs can be delayed during high load and use the repository/account's Actions allowance. The daily cleanup is normally within a day, not guaranteed to run at an exact minute.
- Vercel and DNS features/quotas depend on the account and plan. Do not enable paid add-ons if the deployment must remain free.

Provider limits and pricing change. Check the linked official provider documentation before relying on a particular allowance.

## 0. Put the project in GitHub

Render Blueprints and Vercel's Git integration deploy from a Git repository.

1. Create a GitHub repository and push the CINspect project to its default branch (usually `main`).
2. Ensure the pushed branch includes `render.yaml`, `frontend/vercel.json`, and `.github/workflows/cleanup-expired.yml`.
3. Before pushing, inspect the files selected for commit. Do **not** add the root `.env`, `frontend/.env`, database URLs, or other credentials. The repository `.gitignore` excludes environment files; `.env.example` contains placeholders only.
4. Keep write access to the repository limited to trusted collaborators. A person who can change and run the workflow can access its database secret.

## 1. Create the Neon database

1. Sign in to the [Neon Console](https://console.neon.tech/) and create a PostgreSQL project on the Free plan.
2. Choose a region near the Render service's region where possible. Use the project's default branch and database, unless you deliberately create a separate production branch/database.
3. Open **Connect** in the Neon Console and select the branch, database, and role that CINspect will use.
4. Turn **Connection pooling** on and copy the pooled connection string for the Render service. Confirm the hostname contains `-pooler`. Keep the generated TLS parameters (such as `sslmode` and `channel_binding`) intact.
5. Also copy the direct (unpooled) connection string for the same branch, database, and role. This is for the GitHub Actions migration/cleanup workflow only; its hostname does not contain `-pooler`.
6. Treat both connection strings as passwords. Do not put either in source code, a Vercel variable, a ticket, or a terminal command that will be saved in shell history.

The root `.env.example` shows the local variable name. For local app development, copy it to `.env` and use a Neon connection string only in that ignored local file. Prefer a separate development branch/database for local work. The app runtime can use that branch's pooled URL; use the branch's direct URL for schema migrations. If you omit `.env`, Django uses local SQLite while `DEBUG` is enabled. Tests use in-memory SQLite regardless of `.env` and do not connect to Neon.

## 2. Add the GitHub Actions database secret

The included workflow uses the GitHub secret named `DATABASE_URL` for migrations and cleanup. The secret value should be Neon's **direct/unpooled** connection string, not Render's pooled URL.

1. In GitHub, open the repository's **Settings**.
2. Select **Secrets and variables** > **Actions** > **New repository secret**.
3. Set the name to `DATABASE_URL`.
4. Paste the direct Neon connection string for the same production database used by Render, then save it.
5. Do not print the value or add it to workflow YAML. The workflow passes the secret through the step environment.

After the workflow file is present on the default branch and the secret is configured:

1. Open the repository's **Actions** tab.
2. Select **Clean up expired CINspect data**.
3. Select **Run workflow**, choose the default branch, and start it.
4. Confirm the run succeeds. It installs backend dependencies, applies migrations, and runs `cleanup_expired`.
5. After that first successful run, the scheduled trigger runs daily at **06:00 UTC (11:30 Asia/Kolkata)**. GitHub may delay scheduled workflows; check the Actions run history if cleanup has not run.

The same workflow applies migrations before cleanup on each daily run. If it fails, check that the secret is for the correct Neon project/branch and is the direct connection string. Do not paste the secret or an unredacted connection error into an issue.

## 3. Deploy the API to Render

### Recommended: use the repository Blueprint

The root [render.yaml](../render.yaml) already defines the API service.

1. Sign in to Render and connect the GitHub account that has access to the repository.
2. From the Render Dashboard, choose **New** > **Blueprint** (or **New Blueprint Instance**), select the CINspect repository and its default branch, and continue.
3. Review the Blueprint plan before applying it. It defines a Free Python web service named `cinspect-api`, with `backend/` as its root directory.
4. When Render prompts for the `DATABASE_URL` value declared with `sync: false`, enter Neon's **pooled** connection string from step 1. Do not enter the GitHub Actions direct URL here.
5. Apply the Blueprint and wait for the first build and deploy to finish.

The Blueprint configures:

| Setting | Value |
| --- | --- |
| Root directory | `backend` |
| Runtime | Python |
| Python version | `3.13.4` |
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn cinspect_project.wsgi:application --bind 0.0.0.0:$PORT` |
| Health check | `/api/health` |
| `DEBUG` | `false` |
| `ALLOWED_HOSTS` | `cinspect-api.onrender.com` |
| `CORS_ALLOWED_ORIGINS` | `https://filesure.in` |
| `SECRET_KEY` | Generated by Render |
| `DATABASE_URL` | Manually provided pooled Neon connection string |

Render's `sync: false` is a prompt for the initial Blueprint setup; later Blueprint syncs do not overwrite that secret. To change it later, edit the service's environment in the Render Dashboard and redeploy.

### Manual alternative

If you do not use the Blueprint, create a **Web Service** from the same GitHub repository and configure:

- **Root Directory:** `backend`
- **Runtime:** Python
- **Plan:** Free (if you accept the limitations above)
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `gunicorn cinspect_project.wsgi:application --bind 0.0.0.0:$PORT`
- **Health Check Path:** `/api/health`

Add these environment variables in the Render service's **Environment** settings:

| Key | Value |
| --- | --- |
| `PYTHON_VERSION` | `3.13.4` |
| `SECRET_KEY` | Generate a new secret in Render |
| `DEBUG` | `false` |
| `ALLOWED_HOSTS` | `cinspect-api.onrender.com` |
| `CORS_ALLOWED_ORIGINS` | `https://filesure.in` |
| `DATABASE_URL` | Neon pooled connection string |

Save changes and deploy. If you choose a different Render service name or add an API custom domain, update `ALLOWED_HOSTS` to include the actual API hostname.

### Confirm the Render API

1. In the Render service page, wait for the deploy to report **Live**.
2. Copy the service's public `https://...onrender.com` URL. With the provided Blueprint it should be `https://cinspect-api.onrender.com`.
3. Open `https://cinspect-api.onrender.com/api/health`. It should return `{"status":"ok"}`. This check does not require the database migration to be complete.
4. Do not add a trailing slash or `/api` to the base URL that will go into Vercel; the frontend appends `/api/...` itself.

## 4. Deploy the frontend to Vercel

1. Sign in to Vercel and choose **Add New** > **Project**.
2. Import the same GitHub repository and authorize Vercel to read it if prompted.
3. Set **Root Directory** to `frontend`. Leave **Include files outside the root directory** disabled; this frontend does not need sibling project files to build.
4. Select the Vite framework preset if Vercel does not detect it automatically. Use:
   - Install command: `npm install` (or Vercel's detected default)
   - Build command: `npm run build`
   - Output directory: `dist`
5. In **Environment Variables**, add:
   - Name: `VITE_API_URL`
   - Value: the Render service origin, for example `https://cinspect-api.onrender.com`
   - Environment: **Production**

   This is a public API base URL, not a secret. Never put `DATABASE_URL` or `SECRET_KEY` in Vercel. Vite embeds `VITE_` values into browser assets at build time, so redeploy after changing it.
6. Deploy the project. Open the assigned `*.vercel.app` URL and confirm the page loads.

### Attach `filesure.in`

1. In the Vercel project, open **Settings** > **Domains** and add `filesure.in`.
2. Vercel will show the DNS records required for your apex domain and, if selected, `www.filesure.in`. Add the exact records it shows at the DNS provider for `filesure.in`. Do not copy generic IP addresses from old instructions, and do not remove unrelated mail or verification records.
3. Wait for Vercel to verify DNS and provision HTTPS. The project deployment page should show the domain as configured.
4. Choose one canonical origin. The current Render CORS setting allows only `https://filesure.in`. If you want visitors to use `https://www.filesure.in`, configure Vercel to redirect `www` to the apex domain, or change `CORS_ALLOWED_ORIGINS` in Render to include the exact additional origin and redeploy the API.
5. In Vercel project settings, confirm the production branch is the repository's intended default/production branch. A push to that branch triggers a new production deployment.

`frontend/vercel.json` rewrites app routes to `index.html`, so refreshing a route such as `/share/<uuid>` should load the React app and then fetch the report from Render.

### Preview deployments

Vercel Preview deployments have their own origins. The API CORS allowlist is intentionally restricted to the production origin `https://filesure.in`, so a preview deployment can load but browser API requests from its preview origin will be blocked. Do not change production CORS to `*`. For a temporary preview test, add only that exact preview origin in Render and remove it afterward, or test on the production domain.

## 5. End-to-end smoke test

Use synthetic sample values only. A shared report remains available until its 30-day expiry, and submitted feedback is retained for up to 90 days.

### API health and database-independent check

From PowerShell, substitute the actual Render API URL if it differs:

```powershell
$api = 'https://cinspect-api.onrender.com'
Invoke-RestMethod -Uri "$api/api/health"

$payload = @{ text = 'U12345DL2024PLC123456' } | ConvertTo-Json -Compress
Invoke-RestMethod `
  -Uri "$api/api/check" `
  -Method Post `
  -ContentType 'application/json' `
  -Body $payload
```

The health response should be `status: ok`. The check response should contain one result and summary counts. `/api/check` should work even if Neon is unavailable.

### Browser checks on `https://filesure.in`

1. Check the sample CIN and confirm the results appear.
2. Select **Share**. Confirm the warning says anyone with the link can view the numbers and the link expires in 30 days.
3. Select **Create link**. Confirm a read-only link and expiry are shown without a redirect or automatic clipboard copy.
4. Open the link in a private/incognito window. Confirm the shared report and expiry display. Reload `/share/<uuid>` directly; it should still load.
5. Open an expanded result, submit synthetic feedback, and confirm the saved state. Do not submit a real client's full list or personal information.
6. Try an unknown share ID, such as `/share/00000000-0000-0000-0000-000000000000`. It should show that the report expired or does not exist and offer **Check your own list**.
7. Test a narrow viewport (360 px) and browser console/network errors. There should be no horizontal page overflow and no CORS failure for the production domain.

### Confirm cleanup and limits

- In GitHub Actions, confirm the daily workflow finishes successfully.
- `POST /api/share` stores only when the user explicitly creates a link. Shared reads re-run the decoder; expired or unknown IDs return 404.
- The database-backed global limits are 20 reports/hour and 50 feedback submissions/hour, with no more than 200 unexpired reports. Limits are shared across all users, not per user; a single abusive user could use them up.
- No client IP is used or stored. `/api/check` does not use or write to the database.
- Share and feedback return `503 STORAGE_UNAVAILABLE` if the database is unavailable; a full share store returns `503 STORAGE_FULL`; exceeded hourly limits return `429 RATE_LIMITED`.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Render deploy fails during install | Confirm `backend/requirements.txt` is in the pushed commit and the Render root directory is `backend`. |
| Render deploy fails to start | Confirm the start command binds to `0.0.0.0:$PORT`, `DEBUG=false`, and the service logs do not show an import/configuration error. |
| Health check fails | Use the exact Render service URL and confirm `/api/health` is configured as the health-check path. |
| First API request is slow | Render Free can be asleep after inactivity; Neon Free also scales its compute to zero. Allow the wake-up request to finish and retry. |
| Share/feedback responds with `STORAGE_UNAVAILABLE` | Confirm Render has the pooled `DATABASE_URL`, the GitHub workflow has run successfully, and the correct database branch is configured. |
| GitHub migration workflow fails | Confirm the repository secret is named `DATABASE_URL`, is the direct/unpooled Neon URL for the right branch, and GitHub Actions is enabled. Never print the URL while troubleshooting. |
| Browser reports a CORS error | Confirm the page is opened at `https://filesure.in` and Render `CORS_ALLOWED_ORIGINS` is exactly that origin (no path or trailing slash). |
| Frontend calls `127.0.0.1:8000` in production | Set `VITE_API_URL` in the Vercel **Production** environment and redeploy. |
| Refreshing `/share/<uuid>` gives Vercel 404 | Confirm Vercel's Root Directory is `frontend` and `frontend/vercel.json` is present in the deployed commit. |
| Custom domain is not verified | Compare the domain's DNS records with the current values Vercel displays; DNS propagation and certificate issuance can take time. |

Do not paste unredacted provider logs or connection strings into chat or public issues.

## Local checks

From the repository root:

```powershell
python -m pip install -r backend\requirements.txt
python backend\manage.py migrate
python backend\manage.py test
```

Run `migrate` only against local SQLite or a development database. For Neon, use the direct URL for the development branch; never point local migrations at production. Tests always use in-memory SQLite, regardless of `.env`, and must never connect to Neon. For local backend development, run `python backend\manage.py runserver`; for the frontend, run these commands from `frontend\`:

```powershell
npm install
npm run dev
npm run build
```

The local Vite origins `http://localhost:5173` and `http://127.0.0.1:5173` are allowed only while Django `DEBUG` is enabled. The root `.env` configures backend database settings; `frontend/.env` can set `VITE_API_URL=http://127.0.0.1:8000`.

## Official provider documentation

- [Render: Deploy a Django app](https://render.com/docs/deploy-django)
- [Render: Blueprints / infrastructure as code](https://render.com/docs/infrastructure-as-code)
- [Render: Blueprint YAML reference](https://render.com/docs/blueprint-spec)
- [Render: Free services and limitations](https://render.com/docs/free)
- [Vercel: Vite](https://vercel.com/docs/frameworks/frontend/vite)
- [Vercel: Environment variables](https://vercel.com/docs/environment-variables)
- [Vercel: Add a custom domain](https://vercel.com/docs/domains/working-with-domains/add-a-domain)
- [Neon: Connection pooling](https://neon.com/docs/connect/connection-pooling)
- [Neon: Secure connections](https://neon.com/docs/connect/connect-securely)
- [Neon: Plans and limits](https://neon.com/docs/introduction/plans)
- [GitHub Actions: Using secrets](https://docs.github.com/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions)
- [GitHub Actions: Workflow schedule and triggers](https://docs.github.com/actions/writing-workflows/choosing-when-your-workflow-runs/events-that-trigger-workflows)
