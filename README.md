# Dublin City Handball (DCH) Website

A fast, zero-cost (`$0/month`) static website for **Dublin City Handball Club**, replacing the legacy WordPress hosting with GitHub-hosted static files.

## What's Included

- **Club & Squad Showcase**: Men's Senior, Women's Senior, DCH Academy (ages 9–12), club timeline, community photos, and player voices.
- **Training Information**:
  - **Tuesdays & Thursdays at 7:00 PM** — St. Laurence O'Toole Recreation Centre, Mariners Port (Off Sheriff St), Dublin 1, `D01 PD89` ([Google Maps](https://maps.app.goo.gl/ekSeGpg2u1uW7Dk16))
  - **Wednesdays at 7:00 PM** — Sheriff Youth Club, Commons St, Dublin 1, `D01 W897` ([Google Maps](https://maps.app.goo.gl/RxPCHpEZcPCXT3QX8))
  - One-click Google Maps directions & copyable Eircodes.
- **Match Centre (Fixtures, Results & Standings)**:
  - Grouped by season (`2026/27`, `2025/26`, `2024/25`, `2023/24`)
  - Filterable by competition (**OHI Senior League** / **Celtic Cup**) and squad (**Men's** / **Women's**)
  - Backed by a single human-readable JSON file: `data/fixtures.json`
  - Sources of truth:
    - [OHI Senior League](https://www.olympichandball.org/olympic-handball-senior-league) (and official MyGameDay feeds)
    - [OHI Celtic Cup](https://www.olympichandball.org/celtic-cup)
- **Social Links**: Instagram (`@dublincityhandball`), Facebook (`DublinCityHandball`), YouTube, LinkedIn, Email, and Official Spreadshop Merch.
- **Self-Contained Assets**: Club logo, crest, and photography are stored locally in `assets/images/` so shutting down the old WordPress server will not break any images.

---

## Hosting for $0 / Month

### Option 1: GitHub Pages (Already Configured — $0)
This repo includes `.github/workflows/deploy.yml`, which automatically publishes the site to GitHub Pages whenever you push to `main`.

- **Free URL (total cost $0/year):** `https://<your-github-username>.github.io/dublin-city-handball/`
- **With your own domain (`dublincityhandball.com`):**
  1. In GitHub repo **Settings → Pages → Custom domain**, enter `dublincityhandball.com` (and check **Enforce HTTPS**).
  2. At your DNS provider (or free **Cloudflare DNS**), add these DNS records:
     - `A` records for `@`: `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`
     - `CNAME` record for `www` → `<your-github-username>.github.io`
  3. Cancel your old WordPress hosting plan once DNS propagates!

### Option 2: Cloudflare Pages (Also $0)
Connect this same GitHub repo in Cloudflare Dashboard → **Workers & Pages** → **Create** → **Pages** → **Connect to Git** (no build command, output directory `/`). Unlimited bandwidth, automatic previews, free HTTPS.

### Cheaper Domain Renewal Options
If your current domain registrar overcharges for `dublincityhandball.com`:
- **Keep `dublincityhandball.com` for less:** Transfer it to **Cloudflare Registrar** (at-cost pricing, ~€10/year for `.com`, $0 markup) or **Porkbun**.
- **Alternative short domain ideas:** `dchhandball.com`, `dublincityhandball.org`, `dchclub.ie` (or use the free `*.github.io` URL for literally `$0/year`).

---

## Updating Fixtures & Results

1. **Manual edits (easiest for Celtic Cup & newly announced fixtures):** Edit `data/fixtures.json` directly in GitHub's web editor and commit to `main` — the site redeploys automatically in ~30 seconds.
2. **Weekly automated OHI sync (every Tuesday):** `.github/workflows/sync-fixtures.yml` runs automatically every **Tuesday at 07:00 UTC** (and can also be triggered manually anytime from the **Actions** tab). It fetches the latest OHI Senior League fixtures, results, and standings from GameDay, commits any changes to `data/fixtures.json`, and automatically redeploys GitHub Pages.

## Local Preview

```bash
python3 -m http.server 8000
```
Then open `http://localhost:8000`.
