# Search Queries for Job Scraper

/setup writes this file from the candidate's lanes, places and titles. `/scrape` reads it. The board sweep (`scripts/find.py run`) reads the same titles and places from `[find]` in `config/controls.toml`.

## Search Sites
- LinkedIn Jobs (signed in, in the candidate's Chrome)
- The public ATS boards in `config/boards/` (no sign-in, `scripts/find.py run`)
- TBD - ask: any local job board the candidate uses

## Regions
- TBD - ask, in priority order

## Query Categories

### Priority 1: Lane 1
- TBD - ask: 3 to 8 exact titles

### Priority 2: Lane 2
- TBD

### Priority 3: Lane 3
- TBD

### Domain keywords (combine with any category)
- TBD - ask: 3 to 5 skills that appear in postings

## Filters

### Values filter
The `[values]` switches in `config/controls.toml`, as `04-job-evaluation.md` says.

### Location filter
TBD - ask.

### Seniority filter
TBD - ask.

## Date Filter
Roles posted in the last `find.posted_within_days` days.

## Adapting Queries
When a week of results is thin, widen the titles before the places. Suggest adjacent titles the candidate may not have considered, once, and add only the ones they keep.
