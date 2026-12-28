# Sources

What goes in, how to get it, and what it cannot show. Only the address of the site is required.

| Input | Option | What it adds |
|---|---|---|
| The site | `--site` | The front door, and through the crawl its links, sitemaps and tags |
| Old addresses | `--urls` | Addresses that no page links to any more |
| A migration map | `--map` | Whether each old address does what was planned |
| Landing addresses | `--landing` | Whether ads and emails lose their tracking on the way |
| Performance report | `--gsc` | Clicks, so that addresses people use come first |
| Links report | `--linked` | Addresses that other sites link to, and how many sites |
| Other hosts | `--also-host` | An old domain counts as the user's own |

## The site

Give the live address. The script reads robots.txt, the sitemaps and up to `--max-pages` pages, and takes up every address on the user's hosts that they point at. Links to other sites are not followed.

What it cannot show: pages that neither a link nor a sitemap names, and links that only a script adds.

If `--site` itself leads to another host, that host counts as the user's for this run, and "Read this first" says so. Check that this is right.

## Old addresses

A text file with one address in each line, or a CSV with a column named by a word such as `url`, `address` or `page`. Lines that start with `#` are skipped. A path such as `/old-page` is read as a page of `--site`. An address with a host and no scheme is read as https, so write `http://` where you mean it.

Where old addresses are found:

- **The sitemap from before the move**, from a backup or from the developer.
- **Search Console, Page indexing.** Open "Page with redirect", "Redirect error" or "Not found (404)" and export the list. The CSV and the zip both work. The list is a sample of at most 1,000 addresses: Search Console says that it does not necessarily show all of them.
- **Analytics.** The landing pages of a year ago.
- **The server's log**, cut down to addresses.
- **The content system**, which often keeps a list of redirects.

Google's page on site moves names sitemaps, analytics, server logs and the content system as places to look for them.

What it cannot show: an old address that is in none of these.

## A migration map

A CSV with the old address and the new one. With a header, the columns are found by words such as `old`, `from`, `new` and `to`. Without one, the first two columns count. When an old address stands there twice with two targets, the first counts and the script says so.

## Landing addresses

A list in the same form as old addresses: what stands in ads, newsletters and the profiles on social networks. Short links belong here too. The script follows them on hosts that are not the user's, up to 200 requests in a run and with robots.txt of those hosts obeyed.

## Search Console: the performance report

1. Open Performance, then Search results, and choose a long period.
2. Open the Pages tab and export it.
3. Give the zip or the file with the pages to `--gsc`.

What to know: the screen exports at most 1,000 rows. It lists pages that were shown in results in the period you chose, so an old address may be missing. It counts each address by itself, so an address gets only its own clicks. Those of the https form do not count for the http form.

## Search Console: the Links report

1. Open Links.
2. Under external links, open the top linked pages and export the table.
3. Give the file to `--linked`.

What to know:

- It is a sample, and a table has at most 1,000 rows.
- It holds links Google found over time. They may be gone by now.
- It groups pages by their canonical address. The figures of an address can include links to other forms of it, and an old address may be missing because its links are counted for the new one.
- The names of the columns are not documented. The script finds them by their words and prints which it took. Compare that line with the file once.

## Other hosts

Name each old domain with `--also-host`. Only then are its addresses followed without the limit for outside hosts, taken from the exports, and given rows in the map when they stand in the middle of a chain.

## What this tool does not use

- **A paid index of links.** It would find old addresses that other sites link to. The Links report is the free stand-in, and it is a sample.
- **A crawling service.** The script reads the site itself, slowly.
- **Results pages.** Nothing is sent to a search engine.
