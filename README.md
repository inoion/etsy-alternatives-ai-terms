# Fine Print Index: what Etsy alternatives say about AI training

## Results (as of 9 Dec 2026)

**4 of 51 alternatives confirmed by a person; the rest AI-checked** (Claude compared each proposal with the saved
page). Etsy is a reference row and is not counted.

| 51 alternatives whose terms we could read | count |
|---|---|
| say they may use seller content to train or develop AI | 1 of 51 |
| promise not to train AI on seller content | 3 of 51 |
| opt-out | none found in the terms read |
| take a broad licence over seller content and do not mention AI training | 34 of 51 (plus 4 with a limited or unclear licence) |
| readable, but no seller-content licence or AI-training clause found | 9 of 51 |

The sortable page is `dist/index.html` (open it locally in a browser; no server or internet connection needed).

- **Not covered:** 10 more sites could not be checked (blocked, login-walled or unreadable). They are listed on the
  page and are not counted.
- **Opt-out scope:** we searched the terms we read for opt-outs. Help-centre pages and account settings were not
  checked.

## Screenshots

The page, with the headline counts and the table (data as of 9 Dec 2026):

![The results page: headline counts and the sortable table](docs/screenshots/01-results-page.png)

Filtered to group D, the sites that promise not to train AI on seller content:

![The table filtered to group D: Fybe, Carrd and ArtStation with their quotes](docs/screenshots/02-table-filtered-group-D.png)

## What this is

From 16 December 2026, Etsy's terms let Etsy and its partners use seller content to train AI. This project reads the
published terms of Etsy alternatives (marketplaces, print-on-demand sites and shop builders) and records what each one
says about AI training, the licence it takes over seller content, and opt-outs. Every row has an exact quote and a
link to the page it came from.

A short write-up is in [`dist/summary.md`](dist/summary.md).

## Files

| path | what it is |
|---|---|
| `dist/index.html` | the published page: sortable, filterable table; History of rule changes; method |
| `dist/terms.csv` | one row per site: group, licence strength, key quote, source URL, copy date, review |
| `dist/changes.csv` | quiet changes found in old copies of the terms (for example a word removed) |
| `dist/README.md` | column-by-column description of the two CSV files |
| `dist/summary.md` | short summary with the counts and five example rows |
| `data/pilot_sites.csv` | the site list, legal-page URLs and manual overrides |
| `data/failures.csv` | every fetch that failed, and why |
| `data/diffs/` | paragraph-level diffs behind each change in History |
| `review/*.csv` | review decisions (comma-separated, UTF-8): clauses, sites, changes |
| `tracker/` | the Python pipeline |

## How it works

![Pipeline: discover, fetch, clean, extract, history, review, publish](docs/screenshots/03-pipeline.png)

## Method

1. **Find legal pages.** For each site, follow the links in the home-page footer, then linked pages, then the
   sitemaps in robots.txt. URLs are never guessed. Manual overrides in `data/pilot_sites.csv` are marked "manual".
2. **Fetch politely.** Each request first goes directly to the site. A proxy (ScrapeOps) is used only for pages that
   fail, and JavaScript rendering only for a few listed sites. The fetcher respects robots.txt, waits at least 2
   seconds between requests to the same domain, sends a clear User-Agent (`FinePrintIndexBot/1.0`) and caches every
   page. Pages with under 1,500 characters of text count as failures.
3. **Extract clauses.** Keyword rules flag paragraphs about AI, training, content licences and opt-outs. Each clause
   gets a topic: AI training, promise not to train, opt-out or licence. Anti-scraping rules that apply to users never
   count as AI training.
4. **Group each site:**
   - A: trains and says so
   - B: broad licence, no AI-training clause
   - C: opt-out available
   - D: promise not to train
   - E1: terms not readable
   - E2: readable, nothing found

   Only seller-content clauses in the terms or seller agreement decide the group. AI wording in privacy policies does
   not.
5. **Licence strength.**
   - *Broad*: worldwide and at least one of perpetual, irrevocable, sublicensable or transferable.
   - *Limited*: tied to a narrow stated purpose with none of those words, or called "limited".
   - *Unclear*: anything else.
6. **History.** Wayback Machine snapshots of terms and seller pages since 2023-01-01 (yearly, quarterly for groups A and D) are compared paragraph by
   paragraph to catch quiet edits. A change is dated by the two copies it falls between.
7. **Review.** A person or Claude checks every row against the saved page. Quotes start at a sentence start and are
   at most 40 words. If nothing is found, the row says "not found", never "none".

## Limits

- This shows what published terms **said on the dates shown**. It says nothing about what any company actually does
  with seller content.
- **This is not legal advice.** It does not say whether a clause is enforceable or what it means for you.
- It says nothing about terms we could not read, private contracts, app-only terms, help-centre pages or account
  settings.
- Counts are "X of N sites checked", never a share of all marketplaces.
- Rows marked "AI-checked" have not been confirmed by a person.

## How to re-run

Requires Python 3.11+ (built with 3.12).

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt     # macOS/Linux: .venv/bin/pip
cp .env.example .env                              # then fill in the values (never commit .env)
python -m tracker check-env                       # shows set/missing and length only, never the value
```

`.env` needs `SCRAPEOPS_API_KEY` (proxy for blocked pages) and `USER_AGENT_CONTACT` (a contact URL or address for the
User-Agent). `ANTHROPIC_API_KEY` is optional and can stay empty.

Pipeline (each step caches its results; `--sites a,b` limits a step to some sites):

```bash
python -m tracker seed          # read data/pilot_sites.csv, find legal-page URLs from home-page footers
python -m tracker collect       # fetch the pages (plain -> proxy -> render where allowed)
python -m tracker extract       # find and label clauses
python -m tracker recall        # second pass for seller-content licences
python -m tracker wayback       # Wayback Machine history (1 request per second)
python -m tracker verify-diffs  # paragraph diffs between copies -> data/diffs/
python -m tracker review        # local review page at 127.0.0.1 (confirm / fix / reject)
python -m tracker publish       # -> dist/index.html, terms.csv, changes.csv, README.md, summary.md
```

What the end of `publish` looks like:

![Terminal output of python -m tracker publish](docs/screenshots/05-publish-run.png)

Other commands:

- `recheck --sites ...`: re-fetch selected pages.
- `ingest-manual <site> <type> <url> <file>`: add a page you saved by hand from a browser.
- `publish --preview`: draft page that includes unreviewed rows.

On Windows, set `PYTHONIOENCODING=utf-8` if the console shows encoding errors.

## What is not in this repository

- `data/raw/` (317 MB of saved pages) and `data/tracker.db` (3.5 MB) are left out. Together they are over 50 MB, and
  they hold full copies of other companies' pages.
  - To check a quote, open its `source_url`, which highlights the quoted words where the browser supports it.
    (`terms.csv` has no saved-copy paths; `changes.csv` lists them in `from_saved` / `to_saved` for reference.)
  - Running the pipeline again rebuilds both.
- `data/manual/` (pages saved by hand from a browser) is left out for the same reason.
- `.env` (keys), `data/backups/`, and the generated `out/` and `publish/` folders are also left out.
