# Sources

What each input is, how to get it, and what it cannot show. The statements about Google were checked on its own pages between 25 and 27 December 2026. Screens and button names change, so the steps describe what to look for.

| Input | Good for | Cannot show |
|---|---|---|
| The site itself | Pages, links, link text, sentences | Links that a script adds in the browser |
| Priority pages | What the owner cares about | |
| A list of published pages | Pages nothing links to | Whether a page still matters |
| Pages export | Where each page stands, and pages the crawl missed | Which searches it stands for |
| Searches with their page | The words people use for a page | Rare searches, which Google leaves out |
| Links report | Links from other sites, and what Google has counted | A full or current list |

## The site itself

`--site URL`. The start page is enough. The crawl follows links and reads the sitemap, obeys robots.txt, and waits between requests.

If another run holds a crawl made with the text of the pages, `--crawl DIR` uses it and sends no request for those pages. A run of `content-blog-audit` does, but it may have read only the blog. The crawl must be of the same site. A crawl without the text, such as that of `seo-technical-audit`, is refused, because no sentence can be found in it.

## Priority pages

`--priority`: addresses, or a file. The order counts. From a cluster map, give `topics.csv`: its `hub_page` column is read, and topics without a hub are passed over.

## A list of published pages

`--pages FILE`, as often as needed. Most content systems can export their pages and posts.

- `.txt`: one address per line. Lines that start with `#` are passed over.
- `.csv` or `.tsv`: a column whose header has "url", "page" or "address" in it. The output says which one was taken.

Leave out drafts. An Excel file has to be saved as CSV first.

## Search Console: the Pages export

1. Open the performance report for search results, and choose the period. Note it for the report.
2. Make sure no filter for a page or a search is set.
3. Open the table of pages, and export the report. The zip, or the CSV with the pages, both work.

The zip records the period. A bare CSV does not.

- **Position** is the topmost place of a link to the page, averaged over the searches.
- **An impression** is counted when the result is on a page of results the searcher opened. A page that stands far down gets few.
- **1,000 rows** is the most the screen exports. With that many, a missing page is unknown, not absent.

## Search Console: searches with their page

The table of searches for the whole site does not say which page was shown, so it is refused here. There are three free ways to a file that does.

1. **One zip for each page.** In the performance report, add a filter for a page and give its full address. Export, and keep the zip as it is: it records the filter, and the script reads the page from it. A CSV taken out of the zip does not. Five or ten pages that matter are enough.
2. **A file from a reporting tool.** If the user has a report connected to Search Console with a table of query and page, export that table as CSV. It needs a column for the query and one for the page, and works best with clicks, impressions and position.
3. **The API**, through any client the user already has. Ask for the dimensions query and page. It needs a sign-in, and this tool does not do it. Never ask for the user's token.

Give all files together with `--gsc-queries`. When two hold the same search for the same page, the first file counts.

Searches asked by very few people are left out of these tables, so the searches of a page add up to less than the page's own row.

## Search Console: the Links report

1. Open the Links report.
2. Open the table of top linked pages under internal links, and export it: `--gsc-links-internal`.
3. Do the same under external links: `--gsc-links-external`.

What to know:

- It is a sample, and a table has at most 1,000 rows.
- It holds links Google found over time. They may be gone.
- It does not say which links carry nofollow.
- Pages are grouped by their main address, and the same link from one page to another counts once.
- The names of the columns are not documented. The script finds them by their words and prints which it took. Compare that line with the file once.

These figures are shown in the inventory. Links from other sites also help to order the places to link from. They change no reason, and a page is never called unlinked because of them.

## What this tool does not use

- **Ranking data from a paid service.** The user's own export has real figures for their own site.
- **A link score.** See `method.md`.
- **Results pages.** Nothing is sent to a search engine.
