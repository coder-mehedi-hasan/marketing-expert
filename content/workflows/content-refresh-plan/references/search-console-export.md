# The exports this plan needs

Google Search Console is free. The user needs access to the property of their site. Screens and button names change now and then, so the steps name what to look for.

Export with the interface in English. The script recognises columns by English words such as "Clicks" and "Position". In another language, export again in English or rename the headers in the file.

| Export | Option | Why it is worth the trouble |
|---|---|---|
| Pages, now against the previous period | `--gsc-pages` | Shows what fell |
| Pages, now against the same months last year | `--gsc-pages-last-year` | Shows whether the fall is the season |
| Queries of the picked pages | `--queries-for` or `--gsc-queries` | Shows what a page lost, and what it fails to answer |

Get the first two at the start. Get the queries after step 1, when it is clear which pages matter.

## 1. Pages, now against the previous period

1. Open the **Performance** report for search results.
2. To plan for one part of the site, add a **Page** filter such as "URLs containing `/blog/`". On a large site, do not skip this: see "The 1,000-row limit" below.
3. Open the date range, choose **Compare**, and pick the last 3 months against the previous period.
4. Switch on all four numbers above the chart: clicks, impressions, CTR and position. The diagnosis needs impressions and position. With clicks alone, the script sees a fall and cannot say why.
5. Choose the **Pages** tab in the table under the chart.
6. **Export** as CSV. Keep the zip as it arrives. The script reads the right table out of it.

Leave out filters on query, country and device. They hide part of the traffic, and a page would look worse than it is.

If comparing on screen does not work, export each period separately. Give the later file as `--gsc-pages` and the earlier one as `--gsc-pages-previous`. Both must cover the same number of days.

## 2. Pages, now against last year

Repeat the steps with one difference: in **Compare**, pick the same period last year. The recent dates must be the same as in the first export, because the script sets the two files side by side. It warns when they do not match.

A file with last year's period alone works as well.

Use the previous period for `--gsc-pages` and last year for the check, not the other way round. A comparison with last year alone hides a drop that began a month ago.

A page with no numbers last year is marked `no_last_year`. It may be newer than that.

## 3. The queries of one page

The Queries table on screen has no column that says which page a query belongs to. Filter the report to one page first:

1. In the Performance report, keep the same comparison as in export 1.
2. In the **Pages** tab, click the page. The report is now filtered to it.
3. Switch to the **Queries** tab.
4. **Export** as CSV and give the zip a name you will recognise, such as `queries-pump-seal.zip`.

```bash
python3 "SKILL_DIR/scripts/refresh_plan.py" read --out refresh-out --queries-for "https://example.com/blog/pump-seal/=queries-pump-seal.zip"
```

Repeat the option for each page. The script prints which page it matched each file to, and how. When the zip lists the page filter among its files, the address can be left out. Giving it is safer.

Five pages take the user about ten minutes. Start with the ones at the top of the picked list.

## 4. Queries of all pages in one file

A file with a page column and a query column saves the clicking. The screen cannot make one. It comes from the Search Console API, a Looker Studio table or a spreadsheet add-on. Give it as `--gsc-queries`. One period or two both work.

This is also the only file that shows two pages of the site appearing for the same search (the mark `shared`).

## The 1,000-row limit

An export from the screen stops at 1,000 rows. That matters here more than in most reports: a page that lost all its impressions has dropped to the bottom or out of the table, so it is the first to be cut.

- **Under 1,000 rows**, a page that is absent had no impressions. The script counts zero.
- **1,000 rows or more**, an absent page is not known. The script leaves its numbers blank, does not call it `gone`, and prints a warning.

Filter by folder to stay under the limit, and run the plan once for each folder.

## What each number means

**Clicks** are clicks from Google's results to the page. **Impressions** count how often it was shown there. **CTR** is clicks divided by impressions. **Position** is the average place of the page's topmost result, so lower is better.

The Pages table counts by page and the Queries table counts for the whole property, so their totals differ. Searches made by very few people are left out of the tables altogether. A `-` or `~` on screen becomes a zero in the file, and the script does not take a position of 0 for first place.

These points, and the 1,000-row limit, come from Google pages read on 2026-12-25: "Performance report" (support.google.com/webmasters/answer/7576553), "Performance data deep dive" (developers.google.com/search/blog/2022/10/performance-data-deep-dive) and the Search Analytics API reference (developers.google.com/webmaster-tools/v1/searchanalytics/query). The exact headers and the files inside the zip are not documented there. That is why the script prints what it recognised.

## When a file is refused

| Message | What to do |
|---|---|
| Lists the headers it saw | Wrong table (Countries, Devices), another language, or an Excel file. Export Pages or Queries as CSV |
| No row is about the site | The export belongs to another property, or `--site` names the wrong host |
| Does not say which page it is about | Put the address in front: `--queries-for URL=FILE` |
| Not one of the pages picked | Run step 1 again with that page after `--urls` |
| No column with pages | The file holds the queries of one page or of the whole site. Use `--queries-for` if it is one page |
