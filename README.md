# Uncle Sam Rugby: draft static site

Current host: **GitHub Pages** at **https://unclesamrugby.com** — built HTML lives on the `gh-pages` branch of github.com/BlueG8/uncle-sam-rugby. Rebuild with `SITE_URL=https://unclesamrugby.com python3 build.py` and push `dist/` (including the `CNAME` file the build writes) to `gh-pages`. The old `https://blueg8.github.io/uncle-sam-rugby/` URL should keep working as a GitHub Pages project URL.

A trip-planning tracker and weekly newsletter for Canadian and US fans travelling to the 2027 men's World Cup in Australia (Oct 1 – Nov 13, 2027).
Independent fan site. Do not use tournament trademarks or logos in the brand.

## Structure
```
data/site.json   All facts (fixtures, ticket phases, packages, flights, cities, entry, sources). Edit this, or have a script update it.
build.py         Zero-dependency Python 3 builder. Turns data/site.json into HTML in dist/
static/          style.css, _headers (Cloudflare Pages headers), robots.txt, llms.txt, IndexNow key files. Copied into dist/
dist/            Generated output (don't edit by hand)
```
Every fact in `site.json` has a `sources` list of keys into `sources`. Pages render these as numbered citations. If you add an item with an empty `sources` list, it shows as **TBD**. Put the literal word `TBD` in any text you haven't verified.

## Build and preview locally
```bash
python3 build.py                              # writes dist/
python3 -m http.server 8787 --directory dist  # open http://localhost:8787
```
No npm or pip packages are needed. Python 3.8+ is enough.

## Deploy to Cloudflare Pages (free plan)
1. Push this folder to a GitHub repo (it can be public; GitHub Actions is free on public repos).
2. In the Cloudflare dashboard, go to **Workers & Pages → Create → Pages → Connect to Git** and pick the repo.
3. Build settings:
   - Framework preset: **None**
   - Build command: `python3 build.py`
   - Build output directory: `dist`
   - (Optional) environment variable `PYTHON_VERSION` = `3.11`
4. Save and deploy. You'll get a `*.pages.dev` URL.
5. Custom domain: register `unclesamrugby.com` in **Cloudflare Registrar** (at cost, about US$10.46/yr today, about $11.17 after Nov 1, 2026). Then go to **Pages project → Custom domains → Set up a custom domain**. DNS is configured automatically because the domain is on Cloudflare.

Alternative with no Git: `npx wrangler pages deploy dist --project-name unclesamrugby`. This needs a Cloudflare login.

## Wire up the newsletter (Kit free plan)
1. Create a Kit account, then go to **Grow → Landing Pages & Forms → New form (Inline)**.
2. Copy the HTML embed code.
3. In `build.py`, replace the `<form>…</form>` inside the `SIGNUP` constant (marked `KIT EMBED PLACEHOLDER`) with the embed code, then rebuild.

## Updating data later
A scheduled GitHub Action (or the assistant) can edit `data/site.json` and commit it. Cloudflare Pages rebuilds on every push. Keep `meta.last_verified` current. Re-check ET/PT if a kickoff changes. Conversions were done with Python `zoneinfo`; see the note on Fiji v Canada in the data.

## Rules for content
- Cite a source for every fact. Never invent prices or times. If you can't verify something, write TBD.
- Link only to official ticket channels. No resale links, ever.
- Don't copy text or logos from official or competitor sites.
- Before launch, fill in the contact email (privacy and affiliate pages currently say TBD).
