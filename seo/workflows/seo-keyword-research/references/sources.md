# Sources

What each source is, how to get its file, and what it cannot show. The statements about Google and Bing were checked on their own help pages on 25 and 26 December 2026. Screens change. Where this page describes what to look for and gives no name, the name was not confirmed.

| Source | Good for | Cannot show |
|---|---|---|
| Search Console | Where the site stands, and which page is shown | Searches the site never appeared for |
| Keyword Planner | Google's own monthly figure | Exact counts, or how hard a place is to reach |
| Google's suggestions | The words people type | How often they type them |
| Bing, keyword research | Search volumes on Bing | Anything about Google |
| Bing, search performance | Where the site stands on Bing | Searches it never appeared for |
| Google Trends | What is rising, and how related searches compare | Counts of searches |
| The user's own lists | The customers' words | How many others use them |

## Search Console: the whole site

1. Open the performance report for search results.
2. Choose the period. The default is the past three months, which is a good start. Note it for the report.
3. Look at the table under the chart and make sure no filter for a page or a query is set.
4. Export the report as a file. Look for the export control near the top of the report. A zip, or the CSV with the queries, both work.

Give the file with `--gsc-queries`.

## Search Console: one page

The whole-site export lists searches and pages in separate tables, so it does not say which page was shown for which search. An export for one page does.

1. In the same report, add a filter for a page and give the full address of that page.
2. Open the queries in the table under the chart.
3. Export, and keep the zip as it is. It records the filter, and the script reads the page from it. A bare CSV from inside that zip has lost the page and would be read as the whole site.

Do this for the five or ten pages that matter most, and give all files together with the whole-site export. A file from the API or a connector that has a query and a page column in one table works too, and saves the clicking.

What the figures mean:

- **An impression** is counted when a result is on the page of results the searcher opened. A result on a page nobody opened is not counted. So impressions undercount searches for a site that stands far down.
- **Position** is the topmost place of a link to the site, averaged over the searches. Ads do not hold a position.
- **By property and by page differ.** For the whole property, all results for a search count once. By page, each address counts separately. The script takes the figures from the whole-site file when it has one, and uses page files only to name pages.
- **1,000 rows** is the most the screen exports. When a file has exactly that many, a missing search is unknown, not absent.
- **Rare searches are left out** of the tables for privacy. They are in the totals of the chart only.

## Keyword Planner

A tool inside Google Ads, made for advertisers. It needs an account with billing details entered. Google's pages do not say that a campaign must run or that money must be spent, and they do not call it free. Tell the user both, and let them decide.

The round trip:

1. Step 1 writes `for-keyword-planner.csv`: one column with the header `Keyword`, as Google asks. It leaves out brand keywords, keywords that have a figure already, and those over Google's limits of 80 characters and 10 words.
2. In Keyword Planner, choose "Get search volume and forecasts" and upload the file. Google does not state how many keywords one file may hold. If it refuses a long one, split it.
3. Set location, language, network and months to match the buyers. All four change the figures, so note them for the report.
4. Download the result as a file. Look for the download control by the table of keywords.
5. Give it to step 2 with `--volumes google-ads=FILE`, as it is. Opening and saving it in a spreadsheet program first can change the figures.

Google does not document the layout of the download. The script looks for the header row, finds the columns by their words, accepts one figure or a range, and prints which columns it took. Compare that line with the file once. An export in another interface language may need its headers renamed to `Keyword` and `Avg. monthly searches`.

What the figures mean:

- **Avg. monthly searches** counts a keyword and its close variants, for the place, network and months chosen, 12 months by default. It is rounded. Two spellings can share one figure, so figures are never added.
- **Competition** is the number of advertisers on a keyword relative to all keywords across Google. It says nothing about the unpaid results.
- **Top of page bid** is what advertisers paid for a place at the top, low and high range, from the last 30 days.
- The indexed competition value and the change columns are passed on as they stand. Their definitions were not on the pages read.

"Discover new keywords" in the same tool gives ideas from words or from a website. If the screen lets the user download them, give that file to step 1 with `--volumes google-ads=FILE`, so that its keywords join the list.

## Google's search suggestions

The phrases Google offers while somebody types. Its help page says that predictions reflect real searches, that they also depend on language, place and trending interest, that some come from word patterns found across the web, that they do not simply show the most common searches, and that some are withheld under its policies. So a suggestion is evidence that a phrase is searched, and none about how often. A missing one proves nothing.

The script calls the address a browser's search box calls. Google does not document it, publishes no limits for it, and promises nothing. After three refusals in a row the script leaves it alone. Then rely on the other sources, or type the seeds into Google and copy the suggestions by hand into a list: `--list typed=FILE`.

## Bing: keyword research

A screen in Bing Webmaster Tools that shows phrases people search for in Bing, with their search volumes. It takes one root keyword at a time.

1. Enter a seed. Set country, language and device, and a period within the last six months.
2. It shows three lists: related keywords, question keywords, and newly discovered ones. "Newly discovered" means that they became relevant to the root keyword in the last 30 days. It does not mean that the searches are new.
3. Whether the lists can be downloaded was not confirmed. If there is no such control, copy rows by hand into a sheet with two columns, `Keyword` and `Search volume`, and save it as CSV.
4. Give it to step 1 with `--volumes bing=FILE`.

The screen also lists the top 10 addresses for the root keyword on Bing. That is a look at rivals on Bing, not on Google.

## Bing: the site's own figures

The Search performance report in Bing Webmaster Tools lists the unpaid searches that bring traffic to the site, with impressions, clicks and average position, for up to the past six months. Open the list of keywords and click the Download button. Give the CSV with `--bing-queries`.

Bing counts an impression for each page of the site that shows, so two pages in one result are two impressions. Google counts one for the property. The script keeps the two apart.

## Google Trends: related searches

On the Trends website, search for a seed and set the country and the period. Look for the box with related searches, which Google's help page now calls "associated searches". On a computer, the lists of top and rising searches can each be downloaded with a "Download CSV" button. Give a file with `--trends-related "standing desk=FILE"`. The name before the sign must be one of the seeds.

- **Top** values run from 0 to 100. 100 is the item with the highest interest, and 50 is one searched half as often.
- **Rising** is the growth against the period before. "Breakout" means 5,000% or more.
- These are shares from a sample, with some noise added by Google. They are not counts.

Google does not document the layout of the file. If the script cannot read it, copy the phrases into a text file and give it as `--list trends=FILE`. Google's own advice is to treat Trends as one data point among others, and not to write about something only because it is trending.

## The user's own lists

One phrase per line in a `.txt` file, or a table with a column called keyword, query, phrase, term, search, text or title. A column called count, times, frequency or n says how often it came up. Good places to look: subject lines of support mail, the words callers use, product names in the catalogue, the site's own search box.

The label becomes the name of the source: `--list calls=calls.txt`. Two lists with two labels count as two kinds of source, so do not split one list in two. A line of more than 12 words is dropped, because nobody searches like that.

## Not used

- **Bing's API** has methods for keywords. Too little about them is documented to rely on.
- **Paid keyword tools.** If the user has a sheet from one, `--volumes toolname=FILE` reads it as another sheet with a figure. Name it as that tool's estimate in the report.
