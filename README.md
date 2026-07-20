# Scholarships

A scholarship discovery dashboard for Indian students applying to Masters programs abroad. Focused on Canada and USA. No entrance test scholarships only.

Public read (list of scholarships, filters, deadlines, official links). Owner-only login unlocks personal document downloads and applied tracking.

## Stack

- Static frontend (`index.html`) served by Vercel
- Vercel Serverless Functions in `api/` for auth and personal document proxying
- Python pipeline in `pipeline/` runs daily via GitHub Actions to refresh scholarship data
- Personal files (resume, SOPs) live in a separate private GitHub repo, fetched at request time via GitHub API when the user is logged in

Zero recurring cost. GitHub free + Vercel Hobby free.

## Local development

```bash
npm install
npx vercel dev
```

Then visit http://localhost:3000.

## Manual pipeline run (local)

```bash
cd pipeline
pip install -r requirements.txt
python pipeline.py            # merge + freshness + publish (no network)
python pipeline.py --fetch    # also check every source URL
```

## Deployment

See `DEPLOY.md`.
