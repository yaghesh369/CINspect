# CINspect

CINspect checks CIN and LLPIN identifier formats. A valid format does not confirm that a company or LLP exists. See [the format reference](docs/FORMAT.md) and [deployment guide](docs/DEPLOYMENT.md).

## Use CINspect

Open the live site at [frontend-mu-fawn-25.vercel.app](https://frontend-mu-fawn-25.vercel.app/).

## Local development

1. For local Neon-backed development, copy `.env.example` to `.env` and use a **development** database/branch, not production. Use its pooled URL for the local app. Without `.env`, Django uses local SQLite in debug mode.
2. Install backend requirements and migrate only a local SQLite database or a disposable Neon development branch. For Neon migrations, use that branch's direct URL; do not point a local migration command at the production database.

   ```powershell
   python -m pip install -r backend\requirements.txt
   python backend\manage.py migrate
   ```

3. Start Django and the frontend:

   ```powershell
   python backend\manage.py runserver
   cd frontend
   npm install
   npm run dev
   ```

4. Run backend tests with `python backend\manage.py test health`. Django uses an in-memory SQLite database for test runs; tests never connect to `DATABASE_URL`.

The root `.env` is ignored and must never be committed. For schema migrations against Neon, use a direct/unpooled connection; the production GitHub Actions workflow uses that connection from its `DATABASE_URL` secret. Render's app runtime uses the pooled URL.

## Sharing and feedback

- Shared reports contain only the submitted input and timestamps. They are readable by anyone with the link for 30 days, then return not found immediately.
- Expired reports are deleted at the next cleanup, normally within a day. Expired reports and feedback older than 90 days are also deleted when a new report or feedback record is created.
- The daily GitHub Actions workflow applies migrations and runs `cleanup_expired`. Add `DATABASE_URL` as a repository Actions secret using Neon's direct (unpooled) URL for migrations; use the pooled URL in Render. Run the workflow manually after deployment to initialize the schema. Scheduled workflows run from the repository's default branch.
- Limits are global, not per user: 20 share reports and 50 feedback submissions per hour, with at most 200 unexpired reports. One abusive user could use up the shared limits. No client IP address is stored or used for limiting.
- Feedback stores only the submitted identifier, message, and creation timestamp. The full checked list is never attached to feedback.
- `POST /api/check` remains database-independent and does not store input.
