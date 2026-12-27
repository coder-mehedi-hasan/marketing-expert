# Search Console export and speed test

Both are optional and free. Each answers a question the crawl cannot: which pages earn clicks, and how fast the pages are.

## The Search Console export

Search Console is Google's free tool for site owners. Its clicks are real clicks from Google search on the user's own site, not estimates. The user needs access to the site there.

Names of buttons change, so look for the meaning:

1. Set the interface to English. The script finds the columns by their English names. Renaming them in the file works too.
2. Open the performance report for search results and choose the last three months.
3. Set no filter on query, country or device. Such a filter hides clicks.
4. Open the table of pages below the chart.
5. Export it as CSV. The download is a zip with several files, or `Pages.csv` inside it. The script takes either.

```bash
python3 "SKILL_DIR/scripts/tech_audit.py" checks --out seo-audit-out --gsc Pages.csv
```

**The 1,000-row limit.** The screen exports 1,000 rows at most. On a large site, a page missing from a full file may still have clicks. For a large site filter by one folder at a time, export each, and join the files under one header in a spreadsheet. The report says when a file is that long.

**What the script does with it**

- It adds the clicks and impressions of the affected pages to every finding and sorts by them.
- It puts pages with clicks first among the examples.
- It picks the pages for the speed test by clicks.
- It lists addresses that earn clicks and that the crawl never met. Either nothing links to them, or they are gone. Open a few.

Matching ignores http or https, `www.` and a last slash. Clicks of an address that redirects count for the page it leads to. The script prints how many rows matched. If few did, the export is for another site or another folder, or the crawl was cut short.

Clicks show what is at stake, not what a fix will bring. The file stays on the user's machine.

Search Console also knows what a crawl cannot: which pages are indexed, and why others are not. If the user can open the page indexing report, ask for the reasons it lists and their counts. For a single page, URL Inspection gives the answer.

## The speed test

The `speed` step sends sample pages to Google's PageSpeed Insights API. It needs a free key.

**Written from the documentation, not tried with a key.** The client follows Google's documentation as read on 2026-12-26 and is tested against canned answers only. If an answer looks different, the script records what it finds and leaves the rest empty. Say so if something looks odd.

### Getting a key

1. Sign in to Google Cloud and make a project, or use one that is there.
2. Find the PageSpeed Insights API in the list of APIs and enable it for the project.
3. Create an API key under the project's credentials. Limit it to this one API, so it is of little use to anybody else.

A call without a key was refused when it was tried on 2026-12-25. Google's pages, as read, name no quota. When the quota is used up, the script stops and keeps what it has.

### Giving the script the key

The key goes into an environment variable for one terminal session. It never goes into the chat, a file or a command that holds the script's name. The user types this in their own terminal. The key does not appear on the screen or in the history. The line is for macOS and Linux:

```bash
read -rs PAGESPEED_API_KEY && export PAGESPEED_API_KEY
```

Then they run the step in the same terminal:

```bash
python3 "SKILL_DIR/scripts/tech_audit.py" speed --out seo-audit-out
```

The variable is gone when the terminal is closed. An agent that runs commands in a shell of its own does not see it, so the user may have to run this step. The files it writes hold no key and can be read by the agent. If a key was pasted into a chat, tell the user to delete it and make a new one.

### Options

| Option | What it does |
|---|---|
| `--url` | Test this page. Can be repeated. Without it the script takes the start page and one page of each section, the largest sections first |
| `--max-urls` | Most pages to test (8) |
| `--strategy` | `mobile` (default), `desktop` or `both`. Google indexes the phone version, so start there |
| `--gsc` | Pick the page with the most clicks in each section, instead of the one with the most links |
| `--key-env` | The name of another environment variable |

Google opens the pages from its own servers. A site on `localhost`, in a private network or behind a password cannot be tested.

### Two kinds of figures

| | Lab figures | Field figures |
|---|---|---|
| Come from | One simulated load on Google's side | Real visits in Chrome, collected over 28 days |
| Good for | Finding what slows a page down | Knowing what visitors live with |
| Weak at | They change from run to run. They cannot measure INP | Only pages or sites with enough visits have them. A fix shows up slowly |
| In `speed.csv` | `lab_score`, `lcp`, `cls`, `tbt`, `fcp`, `speed_index` | columns that start with `field_` |

When a page has too few visits, the API may give figures for the whole site. The column `field_of` says which it is. Google has said it plans to take field figures out of this API. If none come back, the report says so, and only the lab figures are left.

Core Web Vitals are good at 2.5 seconds or less for LCP, 200 milliseconds or less for INP and 0.1 or less for CLS, for 75% of page loads (web.dev/articles/vitals, read 2026-12-26). The script does not judge the figures itself. It takes the category word the API gives. The figures are written as the API sends them: LCP and INP in milliseconds, and CLS possibly as a whole number, so go by the category.

Google says its ranking systems use Core Web Vitals. It also says it tries to show the most relevant content even when page experience is poor. Do not promise a better position for a faster page.
