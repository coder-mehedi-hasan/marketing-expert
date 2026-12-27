# Sources

What each input is, how to get it, and what it cannot show. The statements about Google and Bing were checked on their own pages between 25 and 27 December 2026. Screens change.

| Input | Good for | Cannot show |
|---|---|---|
| Keyword research folder | Everything the research found, with its decisions | More than its own sources did |
| A list of searches | The words | How often they are searched, or where the site stands |
| Search Console export | Where the site stands, and which page is shown | Searches the site never appeared for |
| Keyword Planner download | Google's own monthly figure | Exact counts, or how hard a place is to reach |
| The site's pages | What exists, and how the pages link to each other | Whether a page answers a search well |
| Results pages written down | Whether Google gives two searches the same pages | Anything about searches nobody looked up |

## Keyword research folder

`--research DIR` takes the run folder of `seo-keyword-research` after its `measure` step. Its keywords, figures, brand words and language come along, its seeds become the topics, and the pages it read are used when you give no site.

If that run was finished, its decisions are filled into the plan: page, page type, intent and the exclude entries. They are a start, not an order. A plan made before the last `measure` of that folder is left out, with a warning.

To add a Search Console export, give it to the keyword research and run its `measure` again. This tool refuses both together, so that one set of figures exists. Further lists can be added with `--keywords`.

## A list of searches

`--keywords [LABEL=]FILE`, as often as needed.

- `.txt`: one search per line.
- `.csv` or `.tsv`: the script looks for the header row and a keyword column. A column with a search figure is optional. The output says which columns were taken. Compare that line with the file once.
- The label names the source in every sheet. Without one, the name of the file is used.
- `google-ads=FILE` marks a download from Keyword Planner. Only that label's figure is called Google's. A figure from any other sheet carries the name of the sheet.

Keyword Planner is part of Google Ads and needs an account with billing details entered. Its figure is a rounded average that counts a keyword with its close variants. `seo-keyword-research` describes the way to the file.

## Search Console export

The whole site:

1. Open the performance report for search results and choose the period. Note it for the report.
2. Make sure no filter for a page or a query is set.
3. Export the report as a file. A zip, or the CSV with the queries, both work.

The whole-site export does not say which page was shown for which search. An export for one page does:

1. In the same report, add a filter for a page and give its full address.
2. Export, and keep the zip as it is. It records the filter, and the script reads the page from it. A bare CSV from inside that zip would be read as the whole site.

Do this for the five or ten pages that matter most, and give all files together. For this tool the page exports matter: they show when Google gives one page to two clusters. A file with a query and a page column in one table works too.

- **Position** is the topmost place of a link to the site, averaged over the searches.
- **An impression** is counted when the result is on a page of results the searcher opened. So they undercount for a site that stands far down.
- **1,000 rows** is the most the screen exports. With exactly that many, a missing search is unknown, not absent.

## The site's pages and links

| Way | Titles and headings | noindex | Links |
|---|---|---|---|
| `--site URL` | yes | yes | yes |
| `--audit DIR`, from `seo-technical-audit` | yes | yes | yes |
| `--audit DIR`, from `content-blog-audit` | yes | yes | yes, for the part of the site it read |
| `--pages FILE` | title, and H1 and headings if given | no | no |
| the keyword research | yes | yes | no |

The crawl reads one page at a time, a second apart, and obeys robots.txt. It does not run JavaScript. If a site builds its text or links that way, the script says that many pages look empty.

When the page limit is reached, some links are unknown and `links_in_site` counts too few. Raise `--max-pages`.

`--keep-pages` uses the pages of the last `measure` in this folder again.

## Results pages, written down

No free, official source gives results pages in bulk to a new user. Google's Custom Search JSON API is closed to new customers and ends on January 1, 2027. Microsoft retired the Bing Search APIs on August 11, 2025. So a person looks, or an agent with a search tool, and only for the searches where the decision is open.

**By hand, in a browser:**

1. Open a private window, so that you are not signed in.
2. Set the country and language of the buyers.
3. Type the search exactly as it stands in `to-look-up.csv`.
4. Write down the first ten unpaid results in order, one address per row. Leave out ads, the map box, the question box, and rows of pictures or videos.
5. Do both searches of a pair on the same day, in the same way.

**With a search tool:** ask for ten results for each search, with the same settings, and write the name of the tool as the source. It is not Google's first page. It still shows whether one set of pages answers both searches. Never write down a list from memory.

The file, as CSV or TSV:

```
keyword,position,url,looked_on,source
standing desk converter,1,https://a.example/converters,2026-12-27,Google private window
standing desk converter,2,https://b.example/desk-risers,,
sit stand riser,1,https://b.example/desk-risers,2026-12-27,Google private window
```

- `keyword` and `url` are needed. Without `position` the rows of a search count in file order.
- Day and source in the first row of a search count for the rows below it.
- Rows without an address are passed over, so an unfinished template does no harm.
- One list per search. When there are two, the one with the latest day counts.

Ten addresses are best, and fewer than five give no verdict.
