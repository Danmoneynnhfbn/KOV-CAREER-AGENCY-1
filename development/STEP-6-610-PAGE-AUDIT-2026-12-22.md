# Step 6 — Existing content ecosystem: 610-page audit and P0 triage

**Audit date:** 22 December 2026  
**Audit run:** GitHub Actions run `50928869997` — commercial content audit  
**Artifact:** `kov-commercial-content-audit.zip` (page-level audit CSV, 610-row staging review, and summary)  
**Production sitemap baseline:** 1,424 URLs

## Outcome

The 610-route review has been reconciled and the highest-priority 47 pages have been individually triaged. The audit is read-only: it did not rewrite public page copy, canonical links, robots directives, the sitemap, redirects or structured data.

**Step 6 is not fully editorially complete.** The P0 queue is now itemised and Google inspection has been performed for all 47 P0 routes, but their actual subjects are not specified. The routes are numbered programme slots (for example, “Country Market Guide 139” and “Industry Career Guide 32”), not approved briefs identifying the actual country, industry, job family, competency, salary jurisdiction or research topic. Writing supposedly complete articles from those labels would require inventing the subject and sources. The safe next action is to obtain/approve the subject map and source brief, then author and review the pages individually.

## 610-page reconciliation

The latest read-only audit reconciled every sitemap route to the source coverage register and source HTML:

| Check | Result |
|---|---:|
| Sitemap URLs | 1,424 |
| Published coverage rows | 1,424 |
| Source HTML files read | 1,424 |
| Missing source files | 0 |
| Reconciliation warnings | 0 |
| Routes with staged/draft/internal-planning disclosure while coverage says published and sitemap=yes | 610 |
| Routes within that 610 with possible-placeholder flag | 458 |
| Routes within that 610 without the possible-placeholder flag | 152 |
| Routes with fewer than 180 visible words across the whole sitemap | 140 |
| P0 routes: placeholder flag plus fewer than 180 visible words | 47 |

The 610 rows all have `coverage_eligibility=published` and `coverage_sitemap=yes` in the audit extract. Their source HTML contains a staging/draft/internal-planning disclosure. This is a repository publication-status consistency problem; it is not proof that each URL is currently indexed by Google.

The source-robots extract for the 610 rows contains:
- 574 rows with two observed robots declarations, both `index, follow`.
- 36 rows with one `index, follow` declaration.

The source therefore appears to permit indexing in all 610 rows at the audit snapshot. Noindex changes were not applied by this report.

## P0 priority families

The 47 P0 items are the intersection of (1) a possible-placeholder/staging signal and (2) fewer than 180 visible words. The exact paths, measured word counts, Google last-crawl state, canonical-selection note and recommended next action are in:

`development/STEP-6-P0-EDITORIAL-QUEUE-2026-12-22.csv`

| Family | P0 routes |
|---|---:|
| Board and non-executive career guides | 2 |
| Comparison educational guides | 2 |
| Country-market guides | 6 |
| Executive-career guides | 4 |
| Industry-specific career guides | 14 |
| Role-specific interview guides | 1 |
| Leadership skills and competencies | 3 |
| International career mobility guides | 13 |
| Salary and compensation guides | 2 |
| **Total** | **47** |

## Search Console inspection of all 47 P0 routes

Each of the 47 P0 URLs was inspected individually in the connected property `sc-domain:kovcareeragency.org`.

The inspected Google state was consistent at the time of the last crawl:
- Coverage: **Excluded by ‘noindex’ tag**.
- Verdict: **NEUTRAL**.
- robots.txt: **ALLOWED**.
- Page fetch: **SUCCESSFUL**.
- Rich results: none found.
- Last crawl dates: **25–27 November 2026**.

This crawl window is before the **29 November 2026** release and is stale relative to the current production source. It must not be presented as the current deployed robots/index state. The Google-selected canonical also varies: some inspections selected the newer `/directory/...` URL, some selected the older `/career-resources/<slug>/` alias, and one P0 industry guide inspection returned a null Google canonical. The submitted/user canonical was generally the older alias. The route-level selections are recorded in the P0 CSV.

The current source audit snapshot says the same 610 routes have an `index, follow` directive and a `/directory/...` canonical. This mismatch is temporal: Google last crawled these P0 routes before the later production release. It is not a basis for a blind index/noindex change. No attempt to request indexing was made; the connected Search Console integration does not expose an indexing-request action.

## Why the P0 copy has not been replaced yet

The current page labels are placeholders, not sufficient topic briefs. Examples include:
- `Board Guide 11`
- `Comparison Guide 14`
- `Country Market Guide 139`
- `Executive Career Guide 97`
- `Industry Career Guide 32`
- `Interview Guide 30`
- `Leadership Competency Guide 23`
- `Mobility Guide 06`
- `Salary Compensation Guide 19`

The source candidate register classifies these as programme-register-mapped routes that are approved for unpublished staging development only, with publication status recorded as not published and sitemap status as excluded. The programme route register supplies the numbered slot and broad family, not the particular subject that a reader needs. For example, a country market guide needs the country; an industry guide needs a specific sector/subsector and professional problem; a mobility guide needs an origin/destination or a clearly defined mobility question; salary content needs a jurisdiction, role/level, applicable year and primary data sources. The same is true of interview and leadership competency guides.

A generic rewording of the existing template would leave the actual information gap unresolved and compound repeated content. P0 work should start only when each URL has an approved topic brief and source pack. For changing material such as compensation, migration, licensing, tax or employment law, use current primary jurisdictional sources and date-stamp the research.

## Wider content-quality observations from the same audit

Across the 1,424 sitemap pages, the read-only audit also found:
- 140 pages below 180 visible words.
- 45 pages with no H2.
- 470 pages with a possible-placeholder flag.
- 610 pages with a staging disclosure/source-publication conflict.
- 158 shared paragraphs of 180+ characters. The audit reports 12,849 within-role/within-industry comparisons of exact contiguous eight-word passages; zero comparisons exceeded 30% Jaccard overlap.

These flags are review aids, not automatic rewrite, deletion, canonical or noindex instructions. Taxonomy/reference pages have a different purpose from commercial pages and should remain factual references rather than being forced into service copy.

## Step 6 completion ledger

| Work item | Status |
|---|---|
| Reconcile the 1,424-page sitemap and source inventory | Complete: 1,424/1,424, no missing sources or reconciliation warnings. |
| Identify and count the 610 publication-status conflicts | Complete: 610 rows itemised in the CI audit artifact. |
| Quantify placeholders and short pages | Complete: 458/610 placeholders; 47 P0 intersections; 140 short pages across the full sitemap. |
| Inspect Google state for all P0 routes | Complete: 47/47 inspected; results are pre-29-November crawl state and require refresh after Google recrawls. |
| Produce a persistent P0 editorial queue | Complete: `STEP-6-P0-EDITORIAL-QUEUE-2026-12-22.csv`. |
| Replace all 47 P0 page bodies with researched, page-specific content | **Open:** actual page subjects, jurisdictions and approved source briefs are missing. |
| Complete all remaining 563 pages in the 610-route queue | **Open:** requires page-level content decisions and sources; no bulk template rewrite is appropriate. |

## Step 6 decision

The audit, reconciliation, risk triage and P0 route-level inspection are complete. The content-production stage remains open until the owner-approved programme register supplies a genuine subject for each route. No new public editorial copy, index/noindex changes, canonical rewrites, sitemap changes or redirects were made during this stage.

**Primary evidence**
- CI run: `https://github.com/Danmoneynnhfbn/KOV-CAREER-AGENCY-1/actions/runs/50928869997`
- Read-only audit script: `scripts/audit-commercial-content.py`
- Page-level audit artifact: `kov-commercial-content-audit.csv`
- 610-row review artifact: `kov-staging-routes-review.csv`
- Register: `development/CANDIDATE-REGISTER.csv`
- Staging HTML inventory: `development/STAGING-HTML-INVENTORY.csv`
- Installed route mapping: `development/INSTALLED-PROGRAMME-ROUTES.csv`
