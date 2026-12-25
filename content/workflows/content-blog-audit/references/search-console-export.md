# Getting the exports from Search Console

Search Console is Google's free tool for site owners. Its numbers are real clicks on the user's own site, not estimates. The user needs access to the site's property there. If they have none, whoever runs the website can add them.

Button names and layouts change. The steps below describe what to look for, not the exact words on the screen. **Set the interface to English before exporting**, because the script finds columns by their English names. Otherwise, rename the columns in the file.

## The Pages export (the one that matters)

1. Open the **Performance** report for search results.
2. Add a **Page** filter: addresses containing the blog's folder, such as `/blog/`. Do this first. The reason is below.
3. Set the date range to the last 3 months.
4. For two periods, open the date range again and choose **Compare**. Pick either the previous period or the same period last year.
5. Make sure all four numbers are switched on above the chart: clicks, impressions, CTR and position.
6. Open the **Pages** tab of the table below the chart.
7. Use **Export** and pick CSV. The download is usually a zip with several files. Give the script the zip as it is, or `Pages.csv` from inside it.

```bash
python3 "SKILL_DIR/scripts/blog_audit.py" inventory --out blog-audit-out --gsc-pages export.zip
```

If Compare gives trouble, export each period on its own and pass the earlier one as `--gsc-pages-previous`. The two files must cover periods of the same length, or the change between them means nothing.

Use no other filter. A filter on country, device or query hides clicks, and the script would read a post missing from the file as a post with no traffic. When the zip records its filters, the script prints them.

### Which comparison to choose

| Compare with | Answers | Watch out for |
|---|---|---|
| The previous period | What changed lately? | The season. A gift guide always falls in January |
| The same period last year | Is it better or worse than it was, season aside? | Slow to show a recent drop. Needs over a year of data |

If the blog has a clear season, use last year. If the user wants to know what a recent change did, use the previous period.

## Why the filter matters: the 1,000-row limit

The Search Console screen exports at most 1,000 rows. That is Google's documented limit. On a site with thousands of pages, product pages can fill the file and leave most blog posts out.

The script handles a missing post like this:

| Rows in the file | A post that is not in it |
|---|---|
| Under 1,000 | Had no impressions in the period. Counted as zero |
| 1,000 or more | Not known. Never counted as zero, and never suggested for removal because of its traffic |

Filtering the report to the blog's folder first means all 1,000 rows are blog posts. If a blog has more posts than that, export it in parts (`/blog/2023/`, `/blog/2024/`) and join the files under one header in a spreadsheet. The script counts the rows of the joined file, so it will then treat missing posts as not known, which is the safe side.

Google's API returns more: up to 50,000 rows a day for each site and search type. It needs a sign-in set up by a developer. This tool does not use it, but it reads a CSV made from it.

## Other exports

**Queries and pages in one file** (`--gsc-queries`). The Queries table on the screen has no page column, so its queries cannot be tied to posts. The script then only lists the top ones. A file with both columns comes from the API, from a Looker Studio table or from a spreadsheet add-on. With it, the script shows each post's top queries and the queries on which several posts appear. On screen, the user can also click a single post in the Pages tab and then open the Queries tab: enough for a close look at a few posts.

**Top linked pages** (`--gsc-links`). Open the **Links** report, find the table of top linked pages under external links, open it in full and export it. It says how many links from other sites point to each page. Worth getting before removing anything. A post that is not in the file stays blank, which means not known.

**Analytics** (`--analytics`). Any CSV with a page address or path in one column and views or sessions in another. Key events or conversions are read too. Posts that are not in the file stay blank.

## What the numbers mean

- **Clicks**: clicks from Google search results to the page.
- **Impressions**: how often the page was shown in results.
- **CTR**: clicks divided by impressions.
- **Position**: the average position of the page's topmost result.

And what to keep in mind:

- Totals differ between the Pages table and the Queries table, because Google counts one by page and the other for the property as a whole. This is not an error.
- Google leaves out queries asked by very few people. Their clicks are in the chart's totals and not in the table.
- A value shown as `-` or `~` on screen is a zero in the file. The script does not read a position of 0 as a position.

These points about limits and counting come from Google's own help and developer pages, read on 2026-12-25: "Performance report" (support.google.com/webmasters/answer/7576553), "Performance data deep dive" (developers.google.com/search/blog/2022/10/performance-data-deep-dive) and the Search Analytics API reference (developers.google.com/webmaster-tools/v1/searchanalytics/query).

## If the script cannot read a file

It stops and lists the headers it saw. The usual causes:

- **The interface was not in English.** Export again, or rename the columns to Page, Clicks, Impressions, CTR and Position.
- **It is an Excel file.** Save it as CSV.
- **It belongs to another property.** The script says so when no row is about the blog's host.
- **It is the wrong table**, such as Countries or Devices.

Commas, semicolons and tabs all work, and so do `1,234`, `1.234`, `4.4%` and `4,4%`.
