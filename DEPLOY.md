# Deploying to GitHub + Vercel (first time)

Run these once. They set up two GitHub repos and one Vercel project, then Vercel serves the site.

Everything below is free tier only. No credit card required for any of it.

## 0. Prerequisites

- A GitHub account (sign in at github.com)
- Vercel account (sign in with GitHub — free)
- `gh` CLI installed on your Mac: `brew install gh` (once). Then `gh auth login`.
- `vercel` CLI installed: `npm i -g vercel` (once). Then `vercel login`.
- Node installed. If not: `brew install node`.

## 1. Create the PUBLIC repo and push

From this folder (`public-repo/`):

```bash
cd "public-repo"
npm install                                    # installs bcryptjs
git init
git add .
git commit -m "Initial commit"
gh repo create scholarships --public --source=. --remote=origin --push
```

You now have a public GitHub repo at `github.com/<your-username>/scholarships`.

## 2. Create the PRIVATE repo for personal files

From the SIBLING `private-repo/` folder:

```bash
cd "../private-repo"
git init
git add .
git commit -m "Initial commit"
gh repo create scholarships-private --private --source=. --remote=origin --push
```

Your resume, SOPs, and `applied.json` now live in a private repo that only you can see.

## 3. Create a GitHub Personal Access Token (PAT)

The Vercel serverless functions need this token to read files from the private repo.

1. Visit https://github.com/settings/tokens?type=beta  (fine-grained tokens)
2. Click "Generate new token"
3. Name: `scholarships-vercel`
4. Expiration: 1 year
5. Repository access: "Only select repositories" → pick `scholarships-private`
6. Permissions:
   - Repository → Contents → **Read and write**  (write needed for `applied.json` updates)
   - Repository → Metadata → Read (auto)
7. Generate. Copy the token (`github_pat_...`). You will paste it into Vercel in step 6.

## 4. Generate your password hash and session secret

Back in `public-repo/`:

```bash
cd "../public-repo"
node scripts/hash-password.js
# type your chosen password, copy the printed hash
```

Also generate a random session secret:

```bash
node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"
# copy the printed hex string
```

Keep both handy for step 6.

## 5. Import the repo into Vercel

```bash
vercel link                                    # from public-repo/, creates .vercel/
vercel deploy                                  # first preview deploy
```

Follow the prompts. Vercel detects it's a static + serverless project automatically.

Alternatively, on vercel.com: New Project → Import → pick `scholarships` → Deploy.

## 6. Set environment variables in Vercel

On the Vercel dashboard for your project → Settings → Environment Variables. Add these four for all three environments (Production, Preview, Development):

| Key                   | Value                                                       |
|-----------------------|-------------------------------------------------------------|
| `LOGIN_PASSWORD_HASH` | (paste the bcrypt hash from step 4)                         |
| `SESSION_SECRET`      | (paste the random hex string from step 4)                   |
| `GITHUB_OWNER`        | Your GitHub username (the account that owns the repos)       |
| `PRIVATE_REPO`        | `scholarships-private`                                      |
| `GITHUB_PAT`          | (paste the fine-grained token from step 3)                  |

Redeploy so the new env vars are picked up:

```bash
vercel deploy --prod
```

## 7. Verify

Open the URL Vercel gave you (e.g. `scholarships.vercel.app`).

- Logged-out view: table shows scholarships, no Actions column, "Log in" button visible.
- Click "Log in" → enter your password → the Actions column and Documents dropdown appear.
- Click Documents → Resume (PDF). The file downloads (streamed from your private repo through the serverless function).
- Click "Log out" → back to public view.

## 8. Turn on the daily refresh

The workflow at `.github/workflows/daily-refresh.yml` already runs at 10 AM IST daily. To trigger it manually the first time:

```bash
gh workflow run daily-refresh.yml
```

Watch it: `gh run watch`. When it finishes, `scholarships.json` and `index.html` get committed and Vercel auto-deploys the updated dashboard.

## 9. Add a custom domain (optional, later)

Buy a domain on Cloudflare or Namecheap (~₹800/year). In Vercel → Settings → Domains → Add.

---

## Troubleshooting

**"Wrong password" but I typed correctly.** Check that `LOGIN_PASSWORD_HASH` in Vercel matches what `hash-password.js` printed. Also make sure you set the env var for the Production environment and redeployed.

**"Server not configured" error.** One of the required env vars is missing. Vercel dashboard → Settings → Environment Variables should show all five listed in step 6.

**Documents 404 or 502.** The `GITHUB_PAT` doesn't have access to the private repo, or the file paths in `api/docs/[file].js` don't match your private-repo layout. The default file paths are `docs/Karthick_Ravisankar_Resume.pdf`, `sops/master-template/SOP.pdf`, `sops/master-template/SOP.docx`.

**Daily refresh workflow fails.** Open the Actions tab on GitHub, click the failed run, read the log. Most likely cause: a URL in `pipeline/sources.json` timed out. Non-blocking; the next day's run tries again.

## Costs

All ₹0 unless you buy a domain.
- GitHub free (public + private repos, unlimited public Actions minutes, 2000 free private minutes/month)
- Vercel Hobby free (100GB bandwidth, 100k serverless invocations)
- No third-party API keys required for the base app

## Security notes

- `LOGIN_PASSWORD_HASH` and `SESSION_SECRET` never leave Vercel env vars. Never commit them.
- `GITHUB_PAT` grants read+write only to your one private repo. If leaked, revoke it and generate a new one.
- Session cookies are HTTPS-only, HttpOnly, SameSite=Lax, 30-day expiry.
- Bcrypt cost factor 10 is standard for password hashing.
- The public repo has a strict `.gitignore` — running `git status` before every push will show if any personal file accidentally got staged.
