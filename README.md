# Lexpat Contract Intelligence

Independent USAspending contract-award tracker. No API key required. Searches new contracts over the last 180 days, $1M+ reported obligations, and filters out expired performance periods. It executes targeted searches, deduplicates awards by USAspending's unique award ID, scores scope evidence and timing, and generates a top-20 company brief.

## Preview now
Download and extract the ZIP. From the extracted directory, run `python -m http.server 8000` and open http://localhost:8000. The supplied snapshot works without making live API calls. For new data, run `python refresh.py`.

## Deploy to GitHub
1. Create a NEW repository named `NewFed`. Do not overwrite existing dashboards.
2. Upload all files **including the hidden .github/workflows directory** to the root of the main branch. Use GitHub Desktop or git if browser upload omits dot folders.
3. In Settings → Actions → General, allow workflows and read/write workflow permissions if required. Branch protection must permit the refresh job's bot commit or be adapted to use PRs.
4. In Settings → Pages, choose **GitHub Actions** as the source. Run Actions → Publish dashboard → Run workflow. In Actions → Refresh Lexpat contract leads, use Run workflow to test data retrieval.
5. After successful deployment, use the Pages URL shown in Settings → Pages. The refresh runs daily at 11:17 UTC; the Pages workflow republishes after successful refresh. GitHub may delay scheduled jobs, and inactive public repos may have schedules disabled. Check Actions for failures.

**Privacy:** GitHub Pages may be public even for a private repository on some plans. Only enable Pages if you are comfortable making this screening methodology and ranked leads public, or if your organization provides private Pages access. Alternatively keep the repository private and download the daily data / view locally.

## Output
- `data/awards.json`: verified API records plus calculated screening scores; metadata shows coverage and capped searches.
- `data/weekly.md`: continually refreshed top 20 unique recipient outreach brief.
- Dashboard: filters by capability area, agency, keyword, value and score; CSV export; award links and outreach drafts.
- `refresh.py`: Python standard library only. Configure LOOKBACK_DAYS, MIN_AWARD and MAX_PAGES with environment variables.

## Limits
Ranking is a deterministic heuristic, not an AI-enriched company assessment. It does not establish size, actual staffing needs, subcontract eligibility, incumbent subcontractors, hiring, or potential contract ceiling. Follow award links, review the SOW and validate company details before outreach. The dashboard uses the USAspending API only; links to SAM.gov and DoD announcements are manual research resources. DoD's 90-day data delay requires supplementary review. Broad/short descriptions can cause both false positives and missed leads. A capped query is flagged. Failed refreshes preserve the last complete snapshot. Do not treat total reported obligations as total available subcontracting funds. Recipient UEI is used for deduplication, not ultimate parent corporate affiliation.
