# Lexpat NewFed — Federal contract intelligence

This independent dashboard screens newly signed contracts and task orders for potential Lexpat teaming, staffing, advisory and program delivery opportunities. It uses USAspending's public API with no API key.

## Use the dashboard
- Open the GitHub Pages deployment from Settings → Pages (source: GitHub Actions).
- Filter by agency, capability, award amount, score, reported business designation and personal outreach status.
- Sort by relevance, newest award, obligations or small business first.
- Download [the ranked 100-company CSV](data/companies.csv) or [the outreach brief](data/weekly.md). Export any filtered dashboard results to CSV.
- Outreach status stays in your own browser; it is not synchronized or published.

## Data and refresh
- 180-day rolling window; $1M minimum reported obligations by default.
- Broad searches include mission support, program delivery, strategic communications, international operations, technical assistance, training, investigations, compliance, technology and security.
- Up to 100 highest-ranked unique recipient UEIs have award details retrieved: business designation, parent name, base and all options, set-aside, subcontracting plan and reported subaward count when available.
- The daily refresh workflow is scheduled at 11:17 UTC. Run it manually under Actions → Refresh Lexpat contract leads → Run workflow. Configure LOOKBACK_DAYS, MIN_AWARD and MAX_PAGES through environment variables. The publish workflow deploys on a successful refresh.
- Locally, run python refresh.py then python -m http.server 8000.

## Interpretation and limitations
Ranking is deterministic contract-scope screening, not verified demand for Lexpat services. Reported obligations are not subcontracting budgets, and potential value includes options that may not be exercised. Business designation may vary by award and is not an employee count. Detail retrieval is optional; missing data remain unknown. Company websites, staffing needs and contact names are not independently verified. Search links support manual diligence. DoD contracts can lag 90 days. A capped search is flagged, and failed search refreshes preserve the previous snapshot. Recipient UEI deduplication is not ultimate-parent consolidation. GitHub Pages and this repository may be public; do not store sensitive BD notes here.

This repository is separate from all other award and solicitation trackers.
