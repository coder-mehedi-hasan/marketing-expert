# Two worked cases

Both companies, their sites and all figures are invented. They show how findings become decisions.

## Case 1: a shop after a move to https

**Lindenhof Lamps**, `https://www.lindenhof-lamps.example`, sells lamps. It moved to https and a new theme six weeks ago, and clicks have fallen since. A developer makes the changes. The user gave a Search Console export of the last three months and said that cart, account and internal search should stay out of search.

### What the crawl read

412 addresses: 318 HTML pages with status 200, 61 redirects, 33 client errors. The page limit was not reached. The export had 290 rows, and 271 matched a crawled page.

### What the checks found

| Check | Level | Count | Pages affected | Clicks on them |
|---|---|---|---|---|
| `canonical-many-to-one` | blocker | 204 pages | 204 | 3,900 |
| `canonical-to-http` | problem | 38 pages | 38 | 240 |
| `broken-internal-links` | problem | 33 addresses | 97 | 1,150 |
| `sitemap-bad-urls` | problem | 318 addresses | whole site | |
| `links-to-redirects` | improve | 58 addresses | 318 | 5,200 |
| `http-links` | improve | 55 addresses | 318 | 5,200 |
| `images-no-alt` | improve | 120 pages | 120 | 900 |
| `noindex-pages` | note | 14 pages | 14 | 85 |
| `canonical-elsewhere` | note | 242 pages | 242 | 4,140 |
| `title-length` | note | 71 pages | 71 | 1,300 |

90 of 318 HTML pages (28%) carried no blocker and no problem.

### How the agent judged

**`canonical-many-to-one`.** The agent opened three product pages. Each named the home page as its canonical. The new theme had the home page's address typed into the product template. This asks search engines to drop 204 products in favour of the home page. Decision: fix, priority 1, developer. It is one line in one template, so it counts as one job and not as 204.

The check is a rule of thumb, because no search engine publishes "5 pages". What a canonical does is documented. The report says both.

**`canonical-to-http`, `sitemap-bad-urls`, `http-links`, `links-to-redirects`.** One cause: the site address in the shop's settings still began with `http://`. The agent wrote this into the note of each finding and gave them all to the developer. The first two got priority 1, because the canonicals and the sitemap named the insecure address. The two link findings got priority 2. In the report they are one entry.

**`broken-internal-links`.** 33 addresses on 97 pages. `broken-links.csv` showed that one of them, an old page about delivery, stood in the footer text of 80 blog posts. Decision: fix, priority 1, content. The other 32 were old products. They have the same decision, and the note says to begin with the delivery page.

**`noindex-pages`.** 14 pages. 13 were cart, account and internal search, as the user had said. The fourteenth was `/collections/desk-lamps/`, with 85 clicks. Decision: fix, priority 1, seo, with the 13 others in `intended_urls` and the user's words in `intended_note`. The fix list then shows one page.

**`images-no-alt`.** Fix, priority 3, content. Product pictures first.

**`canonical-elsewhere`.** Left open. The list held the 204 products and the 38 http canonicals again and no other page, so there was nothing more to decide.

**`title-length`.** Left open. It is listed under "Good to know". The titles were cut at the end, after the product name, and nothing on this site asked for a change.

### The top of the report

> **Do first**
>
> 1. Developer: let the product template name each product's own address as its canonical. At the moment 204 products name the home page.
> 2. Developer: change the site address in the shop settings from http to https, then write the sitemap again. This corrects 38 canonicals and all entries of the sitemap.
> 3. Shop team: take the noindex off the desk lamps collection.

The report did not say that these faults caused the fall in clicks. They fit the date of the move, and that is all the data shows.

### Four weeks later

The developer had changed the template and the setting. A new crawl with `--previous` counted 204 of 204 canonicals as fixed. Of the 33 broken addresses, 29 were fixed, 3 were still there, and 1 was not seen, because the server gave no answer for it this time. The agent opened that one by hand before saying anything about it.

## Case 2: a small site where most findings are notes

**Brookfield Joinery**, `https://brookfield-joinery.example`, has 19 pages. The owner edits them in a site builder. No export, no speed test, no developer. They had a report from a paid tool with 140 "issues" and asked which ones matter.

### What the checks found

| Check | Level | Count |
|---|---|---|
| `host-not-single` | problem | 2 addresses |
| `broken-internal-links` | problem | 1 address, on 19 pages |
| `description-missing` | improve | 11 pages |
| `sitemap-missing-pages` | improve | 2 pages |
| `images-no-alt` | improve | 9 pages |
| `thin-pages` | note | 4 pages |
| `h1-multiple` | note | 19 pages |
| `noindex-pages` | note | 1 page |
| `robots-crawl-delay` | note | 1 line |
| `hsts-missing` | note | 19 pages |

### How the agent judged

**`host-not-single`.** The site answered both with and without `www.`. Decision: fix, priority 1, hosting. In this site builder it is a setting for the main domain.

**`broken-internal-links`.** All 19 pages linked to `/brochure-2024/`, which was gone. One link in the footer. Decision: fix, priority 1, content. Two minutes of work.

**`description-missing`.** Fix, priority 2, content, for the home page and the four service pages only. The six other pages are project galleries. The agent put them in `intended_urls` with the `intended_note` "Galleries are found through the service pages. Google can show text from the page when there is no description."

**`images-no-alt`.** Later, with the note "Real, but the photos show finished work that the text beside them describes. Add it when a page is edited anyway."

**`sitemap-missing-pages`.** Intended: the two pages were the imprint and the privacy notice. Google's own page says that a small site whose pages are all linked may not need a sitemap at all.

**The notes.** `noindex-pages` was the thank-you page after the contact form: on purpose. `thin-pages` were the contact page and three galleries: fine. `h1-multiple` came from the logo in the theme, and the owner cannot change it. No rule about the number of h1 headings was found on Google's pages. None of the notes became a job.

### The answer

> Three things are worth your time, about an hour in all. The rest of the list does your site no harm.

The report went through the paid tool's largest groups in one paragraph each and said on what they rest. Most were rules of thumb about title length, word count and headings. It did not mention crawl budget, because Google's guide on it is written for sites thousands of times larger.

### Why this is a good result

A list of 140 issues had kept the owner from doing any of them. An audit is useful when it is honest about what can stay as it is.
