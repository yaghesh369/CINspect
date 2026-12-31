# CINspect project instructions

## Stack

- `frontend/`: React, Vite, JavaScript (no TypeScript), Tailwind CSS via its Vite plugin. No UI component library.
- `backend/`: Django, Django REST Framework, Gunicorn, Neon Postgres (pooled connection string).
- Frontend on Vercel, backend on Render free tier. Use `VITE_API_URL`, CORS limited to the Vercel domain, and `ALLOWED_HOSTS`.
- No LLM API. Secrets only in environment variables.

## Rules

- All format logic lives in `backend/decoder/` as pure Python. React only displays results.
- CIN (21 characters): L or U (listed/unlisted), 5-digit industry code, 2-letter state/RoC code, 4-digit year, 3-letter company type, 6-digit registration number.
- LLPIN: `AAA-1234`. No state, year or listing status is encoded. Say so.
- Types: PLC public, PTC private, OPC one-person, GOI union government, SGC state government, NPL not-for-profit (Section 8), FTC subsidiary of a foreign company, FLC public financial lease, ULL public unlimited, ULT private unlimited, GAP general association public, GAT general association private. Do not guess public/private for GOI, SGC or NPL.
- State/RoC codes, to be verified by me: AN AP AR AS BR CH CT DL DN DD GA GJ HP HR JH JK KA KL LH MH ML MN MP MZ NL OD OR PB PY RJ SK TG TS TN TR UP UR UT WB PN TZ, and the 2026 codes DC MR ME UW WR.
- Year: 1850 to the current year in Asia/Kolkata.
- L with PTC or OPC is a warning, not an error.
- Valid means the format is correct, not that the company exists. Show this on screen.
- Return every error per line with a stable code and character positions. Trim and uppercase, flag other tidying, never silently fix O/0 or I/1.
- Detect duplicates and a GSTIN or PAN pasted by mistake. Limit 5,000 lines, never cut silently.
- `POST /api/check` must not use the database. Do not log or store pasted numbers unless the user clicks Share. Shared reports expire in 30 days.

## UI

Feel: a precise registry tool. Calm, fast, readable. The one memorable element is the CIN anatomy.

Tokens (define in the Tailwind theme):

- page #F6F7F9, surface #FFFFFF, ink #14213D, muted #5B6478, line #D9DDE5, accent #1F4FD8
- valid #0F7B4F, warning #9A5B00, invalid #B42318
- IBM Plex Sans for text, IBM Plex Mono for identifiers only

Layout, one page, left aligned, max width about 1100px:

1. Header: "CIN & LLPIN Checker" and one plain sentence.
2. Anatomy: a sample CIN split into six colour-tinted segments, each labelled in plain words. On a phone the labels become a list below.
3. Large input with line count, "Check numbers" button, "Try an example", "Clear". Ctrl/Cmd+Enter checks.
4. Summary as filter buttons: All, Valid, Invalid, Warnings, with counts.
5. Results: table from `md` upwards, stacked cards below. Status first. Expanding a row shows the same segmented anatomy, with wrong characters highlighted and the reason beside it.
6. Toolbar: search, Copy, Download CSV (escape formula injection), Share. 50 rows per page.

States to design: empty, checking, "Waking the server" after 3 seconds, network error with Retry (keep the input), no filter matches, very long list, very long single line (wrap or truncate, never break the layout).

Quality bar: no sideways scrolling at 360px, 44px touch targets, visible focus, labelled controls, status shown by icon + word + colour, motion only when a row expands and respecting reduced motion. No gradients, no emoji, no all-caps labels, no grid of identical cards.

## Sharing and feedback

- Load the pooled `DATABASE_URL` from the root `.env` locally and from Render environment variables. The GitHub Actions `DATABASE_URL` secret uses the direct Neon connection for migrations. Keep `.env` ignored and never print or log either value.
- Do not store input until the user creates a share link. Store only input text and timestamps with a UUID; shared reports expire after 30 days and are decoded again when read.
- Return 404 for expired or unknown share IDs. Expired reports are inaccessible immediately and deleted at the next cleanup.
- Feedback is submitted per result and stores only that identifier, the message (maximum 1,000 characters), and creation timestamp. Delete feedback older than 90 days.
- Cleanup uses the free daily GitHub Actions workflow and `DATABASE_URL` repository secret; do not add paid cron or `pg_cron`.
- Use global database-backed limits: 20 reports and 50 feedback messages per hour, with at most 200 unexpired reports. Limits are not per user; do not use or store client IP addresses.
- Return `429 RATE_LIMITED` or `503 STORAGE_FULL` for the relevant limits. Share and feedback return `503 STORAGE_UNAVAILABLE` when storage is unavailable; `/api/check` and `/api/health` remain database-independent.
- Tests must always use isolated in-memory SQLite and must never connect to Neon. Never log request bodies.
