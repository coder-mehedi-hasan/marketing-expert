# How the audit works

What every check counts, how the script gets its facts, and what each statement rests on.

## Contents

1. [What a finding carries](#what-a-finding-carries)
2. [The levels](#the-levels)
3. [The four kinds of basis](#the-four-kinds-of-basis)
4. [How the facts are worked out](#how-the-facts-are-worked-out)
5. [The checks](#the-checks)
6. [The comparison with an earlier audit](#the-comparison-with-an-earlier-audit)
7. [The plan and its rules](#the-plan-and-its-rules)
8. [What the tool does not check](#what-the-tool-does-not-check)
9. [Sources](#sources)

## What a finding carries

- **Count and unit.** How many addresses, links, pages, files, groups, lines or methods. For duplicates it is the number of groups.
- **Pages affected.** The pages somebody has to open to fix it. For a broken link these are the pages that carry the link, not the page that is gone. A finding about the whole site, such as one in robots.txt, has none. The lists then say "whole site".
- **Share.** Pages affected out of the HTML pages that answered 200.
- **Clicks and impressions.** Sums over the pages affected, only with a Search Console export. They show what is at stake. They do not show what a fix will bring. A finding about the whole site carries no clicks, because it is not tied to pages.
- **Sections.** The five parts of the site with the most affected pages.
- **Examples.** Up to ten, those with the most clicks first, else those with the most links. For duplicates each example is one group: up to four of its pages, how many more there are, and what they share.
- **Could not be checked.** Addresses the crawl met and could not judge, such as a link target that was not fetched. The number comes with its reasons, such as "3 (2 blocked by robots.txt, 1 over the page limit)".

A check that finds nothing is listed under "Passed". One that could not run, or that cannot apply to this site, is listed under "Not run" with the reason.

**The order.** `03_findings.md` goes by level: blocker, problem, improve, note. Inside a level, findings about the whole site come first, then those with the most clicks, then those with the most pages affected, then those with the highest count. The fix list in `04_summary.md` and `fix-list.csv` goes by the priority from the plan first, and inside a priority by the same order. Points added by hand (`extra`) come last in their priority.

## The levels

| Level | Meaning |
|---|---|
| blocker | Pages that should be found cannot be crawled or indexed |
| problem | Visitors are lost, or search engines get mixed signals |
| improve | Worth tidying, with a small gain |
| note | A fact to know, often on purpose |

The level belongs to the check, not to the site. The plan can give a problem a low priority, or fix a note.

## The four kinds of basis

- **Documented by Google**: the point stands on a page of Google's documentation that was read on the date given under Sources.
- **Web standard**: it follows from HTTP or from a file format.
- **Widely reported**: many in the trade say so, and it was not found on the page read for this tool.
- **Rule of thumb**: a habit of the trade or a number chosen for this tool. No search engine publishes it. Do not present it as a rule.

One check can rest on both. The basis is that of the main point, and the text names the part that is a rule of thumb.

## How the facts are worked out

**Addresses** are compared after a clean-up: host in small letters, no default port, no `#` part, one form of percent-encoding. Capital letters in the path and a last slash stay, because they can lead to different pages.

**Can be indexed.** A page counts as indexable when all of this is true. Otherwise `indexability.csv` lists every reason.

| Reason | When |
|---|---|
| `redirect` | It answered 3xx |
| `client_error`, `server_error` | It answered 4xx, or 5xx or 429 |
| `network_error` | No answer, or one that broke off |
| `other_status` | Another status in the 200s, such as 204 |
| `not_html` | It is not an HTML page |
| `noindex` | A robots or googlebot tag, or an `X-Robots-Tag` header for everybody or for Googlebot, says `noindex` or `none` |
| `meta_refresh` | A meta refresh of 0 seconds leads to another address. Google reads it as a permanent redirect. A refresh with a delay does not count |
| `canonical_elsewhere` | Its canonical is another address. The one in the HTML counts first, then the one in the header |
| `blocked_for_googlebot` | robots.txt closes it to Googlebot |

This is what the page asks for. Whether Google has indexed it cannot be known from a crawl. Only URL Inspection in Search Console says that.

**The link graph.** For each address, the pages that link to it, with the words of the link. Links of a page to itself do not count. Nofollow links count as links and are marked.

**Redirects** are followed through the pages the crawl fetched. `redirects.csv` has a row for every one. The checks `redirect-chains` and `redirect-broken` list a redirect only when something other than a redirect leads to it: the start address, a link, a sitemap, a canonical, a language tag or a meta refresh. So one long chain is one finding, and a loop is listed twice only when both ends are in use.

| Kind | Meaning |
|---|---|
| `ok` | One hop to a page that answers 200 |
| `chain` | 2 to 10 hops to a page that answers 200 |
| `too_long` | More than 10 hops, the number Google's crawlers follow by default |
| `loop` | It comes back to an address it passed |
| `to_error` | It ends in an error, or names no target |
| `leaves_site` | It leads to another site, so the end is not known |
| `not_followed` | The target was not fetched, so the end is not known |

**Section.** The first folder of the address, such as `/blog/`. Pages at the top level are in `/`.

**Traffic.** Rows of the Search Console export are matched to crawled pages, whatever the scheme, the `www.` and the last slash. Clicks of an old address that redirects are added to the page it leads to. Addresses with clicks that no crawled page or sitemap names are listed at the end of `03_findings.md` and in `04_summary.md`. The line about the export gives the clicks of all its rows, matched or not.

**The share without a blocker or a problem.** HTML pages that answered 200 and are not among the affected pages of any blocker or problem. It is a plain count and not a score. Faults of the whole site are not in it.

## The checks

### Access: can the site be reached and crawled

The four host forms are not checked when the crawl skipped them: an IP address, a port, or `localhost`.

| Check | Level | What it counts | Basis |
|---|---|---|---|
| `robots-unreachable` | blocker | robots.txt answered 5xx or 429, or gave no answer | Documented by Google: robots.txt specification |
| `robots-blocks-all` | blocker | `/` is closed to Googlebot or to everybody (`*`) | Documented by Google: robots.txt specification |
| `robots-redirect-limit` | problem | robots.txt was not reached within five redirect hops | Documented by Google: robots.txt specification |
| `robots-is-html` | problem | robots.txt answered 200 with an HTML page | Rule of thumb |
| `robots-too-big` | problem | The file is over 500 KiB | Documented by Google: robots.txt specification |
| `robots-unknown-lines` | improve | Lines with a field other than user-agent, allow, disallow, sitemap and crawl-delay, or a line that could not be read. `noindex` lines are counted apart | Documented by Google: robots.txt specification |
| `robots-crawl-delay` | note | `crawl-delay` lines | Documented by Google: robots.txt specification |
| `robots-missing` | note | robots.txt answered 4xx, except 429 | Documented by Google: robots.txt specification |
| `blocked-in-sitemap` | problem | Sitemap addresses that robots.txt closes to Googlebot | Documented by Google: Build and submit a sitemap |
| `blocked-linked` | note | Linked addresses that robots.txt closes to Googlebot, with the rules that block most | Documented by Google: Consolidate duplicate URLs |
| `blocked-assets` | problem | Scripts and stylesheets closed to Googlebot. Blocked images are only mentioned | Documented by Google: JavaScript SEO basics |
| `host-not-single` | problem | Of http, https, www and non-www, two or more end at different addresses with status 200 | Documented by Google: Consolidate duplicate URLs |
| `host-variant-error` | problem | A form of the host that gives an error or no answer. For a subdomain, a missing `www.` form is only mentioned | Web standard. HTTP: a status of 400 or more, or no answer, is a failed request |
| `host-redirect-weak` | improve | A form reaches the main host by a temporary redirect or in 2 hops or more | Documented by Google: Redirects and Google Search |
| `soft-404-site` | problem | The crawler asked for one address that cannot exist and got 200, directly or after redirects | Documented by Google: HTTP status codes and Google's crawlers |
| `needs-javascript` | note | Pages with markup of a JavaScript app and under 50 words | Documented by Google: JavaScript SEO basics |

### Links, status codes and redirects

| Check | Level | What it counts | Basis |
|---|---|---|---|
| `broken-internal-links` | problem | Linked pages of this site that answered 4xx (not 429) or gave no answer | Documented by Google: HTTP status codes and Google's crawlers |
| `server-errors` | problem | Fetched addresses with 5xx or 429 | Documented by Google: HTTP status codes and Google's crawlers |
| `links-to-redirects` | improve | Linked addresses that redirect, with the number of links | Rule of thumb |
| `redirect-chains` | improve | Redirects of 2 hops or more. A hop that only another redirect leads to is not counted again | Rule of thumb. No number of hops is published as a limit below 10. Page: HTTP status codes and Google's crawlers |
| `redirect-broken` | problem | Redirects that loop, take more than 10 hops, or end in an error. A hop that only another redirect leads to is not counted again | Documented by Google: HTTP status codes and Google's crawlers |
| `redirect-temporary` | improve | Redirects with 302, 303 or 307 | Documented by Google: Redirects and Google Search |
| `meta-refresh` | improve | Pages with a refresh tag that leads to another address, at once or after a delay | Documented by Google: Redirects and Google Search |
| `broken-assets` | problem | Checked images, scripts and stylesheets that answered 4xx (not 429) or 5xx, or gave no answer | Web standard. HTTP: a status of 400 or more, or no answer, is a failed request |
| `broken-external-links` | improve | Checked links to other sites with 404, 410, 5xx or an unknown host | Web standard. HTTP: 404 and 410 say that the page is missing, 5xx that the server failed |
| `mixed-content` | problem | https pages that load files over http. Not run when the site itself runs on http | Documented by Google: Consolidate duplicate URLs |
| `http-links` | improve | Links to this site written with http while the site runs on https | Rule of thumb |
| `empty-anchor-links` | improve | Linked addresses with at least one link that has no words, and no alt text on its image | Documented by Google: Link best practices |
| `nofollow-internal` | note | Linked addresses of this site with at least one nofollow link | Rule of thumb |

### Indexing: what the pages ask search engines to do

| Check | Level | What it counts | Basis |
|---|---|---|---|
| `noindex-in-sitemap` | problem | Sitemap addresses that carry noindex | Documented by Google: Build and submit a sitemap |
| `noindex-pages` | note | Every page with noindex, with links and clicks when known | Documented by Google: Block search indexing with noindex |
| `noindex-blocked` | problem | Pages with noindex that robots.txt closes to Googlebot. When the crawl left out addresses because of robots.txt and found no such page, the check counts as not run: a noindex on those addresses cannot be seen | Documented by Google: Robots meta tag |
| `robots-meta-conflict` | note | The robots tag, the googlebot tag and the header allow and forbid the same thing | Documented by Google: Robots meta tag |
| `robots-meta-unused` | note | Rules that Google ignores or that are not on its list | Documented by Google: Robots meta tag |
| `canonical-missing` | improve | Pages that can be indexed and have no canonical in the HTML or the header | Documented by Google: Consolidate duplicate URLs |
| `canonical-multiple` | problem | Pages with canonicals to different addresses, HTML and header together | Documented by Google: Consolidate duplicate URLs |
| `canonical-outside-head` | problem | Pages with a canonical that a parser finds in the body | Widely reported. It does not stand on the documentation page read for this tool |
| `canonical-relative` | improve | Pages whose canonical has no scheme or host | Documented by Google: Consolidate duplicate URLs |
| `canonical-fragment` | improve | Pages whose canonical contains `#` | Documented by Google: Consolidate duplicate URLs |
| `canonical-broken` | problem | Pages whose canonical redirects, also by an immediate meta refresh, answers 4xx or 5xx, has noindex or is closed to Googlebot | Documented by Google: HTTP status codes and Google's crawlers |
| `canonical-chain` | problem | Page A names B, and B names C | Rule of thumb |
| `canonical-to-http` | problem | https pages whose canonical is the same address with http. Not run when the site itself runs on http | Documented by Google: Consolidate duplicate URLs |
| `canonical-other-host` | note | Pages whose canonical is on another host | Documented by Google: Consolidate duplicate URLs |
| `canonical-many-to-one` | blocker | At least 5 pages name one other page. Copies of that page, with the same visible text, and pages that differ from it only in the query string are not counted. When the other page was not read or does not answer 200, all of them count | Rule of thumb |
| `canonical-elsewhere` | note | Every page that answers 200 and names another address of this site as canonical. The detail says whether the text is the same as there. Other hosts are under `canonical-other-host` | Documented by Google: Consolidate duplicate URLs |
| `canonicalised-in-sitemap` | improve | Sitemap addresses that name another page as canonical | Documented by Google: Consolidate duplicate URLs |
| `duplicate-pages` | problem | Groups of pages that can be indexed, with the same visible text of 50 words or more | Rule of thumb. No search engine publishes this word count. Consolidating duplicates is advised. Page: Consolidate duplicate URLs |
| `duplicate-main-content` | improve | Groups with the same main text of 50 words or more, not counted above | Rule of thumb |
| `url-variants` | improve | Groups of pages that differ only in capital letters, a last slash, or `index.html` or `index.php` | Documented by Google: URL structure |
| `parameter-urls` | note | Pages that can be indexed and have a query string, with the parameters used most | Documented by Google: URL structure |
| `orphan-pages` | improve | Pages that can be indexed and that no crawled page links to | Documented by Google: sitemaps overview page |
| `deep-pages` | note | Pages more than 3 clicks from the start page, with the count at each depth up to 8 and one count for all beyond | Rule of thumb |
| `http-pages` | problem | Pages that answered 200 over http while the site runs on https | Documented by Google: Page experience |

### Sitemaps

All but the first need a sitemap that could be read.

| Check | Level | What it counts | Basis |
|---|---|---|---|
| `sitemap-none` | note, or improve above 500 pages | No sitemap in robots.txt or at the usual address | Documented by Google: sitemaps overview page |
| `sitemap-not-in-robots` | note | A sitemap was found at the usual address only | Documented by Google: Build and submit a sitemap |
| `sitemap-errors` | problem | Files that are missing or cannot be read, an index inside an index, more than 50,000 addresses or more than 50MB | Documented by Google: Build and submit a sitemap |
| `sitemap-bad-urls` | problem | Entries without a full address, or on another host or scheme | Documented by Google: Build and submit a sitemap |
| `sitemap-non-200` | problem | Entries that answered with a redirect, 4xx or 5xx | Documented by Google: Build and submit a sitemap |
| `sitemap-missing-pages` | improve | Pages that can be indexed and stand in no sitemap, with the share. Addresses with a query string are left out: they are under `parameter-urls` | Rule of thumb |
| `sitemap-lastmod` | note | No date at all, one same date on 10 entries or more, a date after today, or a wrong form | Documented by Google: Build and submit a sitemap |

### Tags: what each page says about itself

Only pages that can be indexed are counted, except in the last row.

| Check | Level | What it counts | Basis |
|---|---|---|---|
| `title-missing` | problem | Pages with no title or an empty one | Documented by Google: title links page |
| `title-duplicate` | improve | Groups of pages with the same title, whatever the capital letters and spaces | Documented by Google: title links page |
| `title-multiple` | improve | Pages with more than one title element, or with the title outside the head | Rule of thumb |
| `title-length` | note | Titles over 60 or under 15 characters | Rule of thumb. Google sets no limit and cuts titles to fit the screen. Page: title links page |
| `description-missing` | improve | Pages with no meta description or an empty one | Documented by Google: snippets page |
| `description-duplicate` | improve | Groups of pages with the same description | Documented by Google: snippets page |
| `description-length` | note | Descriptions over 160 or under 50 characters | Rule of thumb. Google sets no limit and cuts the text to fit the screen. Page: snippets page |
| `h1-missing` | improve | Pages without an h1, or with empty ones | Rule of thumb. Google names the first visible h1 as one example of a clear main title. Page: title links page |
| `h1-multiple` | note | Pages with two h1 or more | Rule of thumb. No rule about the number of h1 headings was found on any page read for this tool |
| `lang-missing` | note | Pages whose html element has no `lang` | Documented by Google: Localized versions of your pages |
| `viewport-missing` | improve | Pages without the viewport tag | Rule of thumb. The tag is not named there, but the phone version is the one indexed. Page: Mobile-first indexing |
| `images-no-alt` | improve | Pages with at least one image that has no `alt` attribute. An empty one is not counted | Documented by Google: Image best practices |
| `images-no-dimensions` | note | Pages with at least one image without width and height | Rule of thumb |
| `thin-pages` | note | Pages with under 100 words | Rule of thumb. Google says it has no preferred word count. Page: Creating helpful, reliable, people-first content |
| `structured-data-invalid` | problem | Pages with a JSON-LD block that is not valid JSON | Documented by Google: Introduction to structured data |
| `open-graph-missing` | note | Pages without `og:title` or `og:image` | Rule of thumb |
| `url-form` | note | Addresses with capital letters, with underscores, or longer than 115 characters, counted apart | Documented by Google: URL structure |
| `html-too-big` | blocker | HTML pages over 2MB uncompressed, or cut off by the crawler at 5MB | Documented by Google: Googlebot |

### International: hreflang

These run only when a page, a header or a sitemap uses hreflang. Alternates are gathered from all three places. A value may be `x-default`, or a language, then an optional script of four letters, then an optional region.

| Check | Level | What it counts | Basis |
|---|---|---|---|
| `hreflang-invalid-code` | problem | Pages with a value that is not a language, or a language and a region, from the ISO lists | Documented by Google: Localized versions of your pages |
| `hreflang-no-self` | problem | Pages that list other versions and not themselves | Documented by Google: Localized versions of your pages |
| `hreflang-no-return` | problem | Pages that name a version which does not name them | Documented by Google: Localized versions of your pages |
| `hreflang-broken-target` | problem | Versions that redirect, also by an immediate meta refresh, answer an error, have noindex or name another canonical | Rule of thumb |
| `hreflang-relative` | problem | Pages with a language tag that has no scheme and host | Documented by Google: Localized versions of your pages |
| `hreflang-duplicate-code` | problem | Pages that give one code two addresses | Rule of thumb |
| `hreflang-no-x-default` | note | Groups of versions without `x-default` | Documented by Google: Localized versions of your pages |
| `hreflang-mixed-methods` | note | Methods in use, when it is more than one of HTML, header and sitemap | Documented by Google: Localized versions of your pages |

### Speed

The last two need the speed step.

| Check | Level | What it counts | Basis |
|---|---|---|---|
| `slow-response` | improve | HTML pages that took more than 800 ms to the first byte. Also how many took more than 1,800 ms, the median and the 90th percentile | Documented by Google: Time to First Byte |
| `no-compression` | improve | HTML pages, scripts and stylesheets of 1,024 bytes or more that came without a content encoding | Rule of thumb. These encodings are supported: gzip, deflate and Brotli. Page: Googlebot |
| `large-images` | improve | Checked images over 200,000 bytes, largest first | Rule of thumb |
| `large-scripts-styles` | note | Checked scripts and stylesheets over 300,000 bytes | Rule of thumb |
| `no-cache-headers` | note | Checked files without a `Cache-Control` header | Rule of thumb |
| `hsts-missing` | note | https pages without the `Strict-Transport-Security` header. Not run when the site itself runs on http | Rule of thumb. A security habit, not a search rule |
| `cwv-field-not-good` | problem | Tested pages, or the whole site, with a Core Web Vital whose category is not FAST. LCP and INP are in milliseconds. CLS stands as the API sends it | Documented by Google: Web Vitals |
| `lab-performance-poor` | improve | Tested pages with a Lighthouse performance score under 50. Scores from 50 to 89 are listed as facts | Documented by Google: Lighthouse performance scoring |

The structured data types on the site are listed as a fact, with the number of pages. The tool checks that JSON-LD can be read. It does not check whether a type has the properties it needs. Google's Rich Results Test does that.

## The comparison with an earlier audit

`checks --previous OLD_RUN` matches findings by check and address.

| Change | Meaning |
|---|---|
| `new` | Found now, not found then |
| `still` | Found both times |
| `fixed` | Found then, not now, and this crawl got an answer from the address or from a page that carried the problem |
| `not_seen` | Found then, not now, and nothing can be said: the address was not read, the server failed this time, or the check did not run |

Speed findings count as fixed only when the same page was tested again. An old audit of another host is refused. The comparison names checks that are new in this version of the tool, because their findings are not a step back.

Two crawls with different settings do not compare well. Use the same page limit and the same options.

## The plan and its rules

`finalize` refuses a plan until it is complete, and lists every problem at once:

- It was written for other findings (`findings_id`), or a finding is missing, unknown or listed twice.
- A blocker, problem or improve has no decision. A note may stay open.
- `fix` lacks a priority (1, 2 or 3) or an owner (`developer`, `content`, `hosting`, `seo`). Other decisions take no priority.
- `ask` has no question, or `later` has no reason, in the note.
- A blocker is not priority 1, or a blocker or problem is not to be fixed, and the note is shorter than 15 characters. Nobody should wave one through by accident.
- An address in `intended_urls` is not part of the finding, or all of them are. Then the decision is `intended`.
- `intended_note` is filled and `intended_urls` is empty. The field itself may be missing. When it is empty, the summary gives `note` as the reason.
- An entry in `extra` lacks its title, what it is, a priority or an owner.

The fix list is sorted by priority. Inside a priority it goes by level, then findings about the whole site, then clicks, then pages affected, then the count, as under [What a finding carries](#what-a-finding-carries).

## What the tool does not check

- **Pages as a browser builds them.** The crawler does not run JavaScript.
- **The phone version against the desktop version.** The crawl uses one user agent and sees one version. Google indexes the phone version.
- **What Google has indexed.** See Search Console.
- **Server logs, links from other sites, and the view from other countries.**
- **Whether pages with similar text are duplicates.** Only identical text is found.
- **What Google does after a timeout or a failed connection.** No page read for this tool says it, so the tool does not either.
- **Crawl budget.** Google's guide on it is meant for very large sites: roughly a million pages that change weekly, or ten thousand that change daily, or a large share of pages that Search Console shows as "Discovered - currently not indexed". Those figures are Google's rough estimates. A site of a few hundred pages does not have this problem. (developers.google.com/crawling/docs/crawl-budget, read 2026-12-26)

## Sources

Pages of Google's documentation, with the date each was read. Pages change: read the page again before you quote it.

- robots.txt specification (developers.google.com/crawling/docs/robots-txt/robots-txt-spec, read 2026-12-25).
- HTTP status codes and Google's crawlers (developers.google.com/crawling/docs/troubleshooting/http-status-codes, read 2026-12-26).
- Redirects and Google Search (developers.google.com/search/docs/crawling-indexing/301-redirects, read 2026-12-26).
- Consolidate duplicate URLs (developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls, read 2026-12-25).
- Build and submit a sitemap (developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap, read 2026-12-26).
- sitemaps overview page (read 2026-12-26).
- Robots meta tag (developers.google.com/search/docs/crawling-indexing/robots-meta-tag, read 2026-12-26).
- Block search indexing with noindex (read 2026-12-25).
- Link best practices (developers.google.com/search/docs/crawling-indexing/links-crawlable, read 2026-12-26).
- URL structure (developers.google.com/search/docs/crawling-indexing/url-structure, read 2026-12-26).
- JavaScript SEO basics (developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics, read 2026-12-25).
- Localized versions of your pages (developers.google.com/search/docs/specialty/international/localized-versions, read 2026-12-26).
- title links page (read 2026-12-26).
- snippets page (read 2026-12-26).
- Image best practices (developers.google.com/search/docs/appearance/google-images, read 2026-12-26).
- Introduction to structured data (read 2026-12-26).
- Googlebot (developers.google.com/search/docs/crawling-indexing/googlebot, read 2026-12-26).
- Page experience (developers.google.com/search/docs/appearance/page-experience, read 2026-12-26).
- Time to First Byte (web.dev/articles/ttfb, read 2026-12-26).
- Web Vitals (web.dev/articles/vitals) and Page experience (developers.google.com/search/docs/appearance/page-experience), read 2026-12-26.
- Lighthouse performance scoring (developer.chrome.com/docs/lighthouse/performance/performance-scoring, read 2026-12-26).
- Creating helpful, reliable, people-first content (developers.google.com/search/docs/fundamentals/creating-helpful-content, read 2026-12-25).
- Mobile-first indexing (developers.google.com/search/docs/crawling-indexing/mobile/mobile-sites-mobile-first-indexing, read 2026-12-26).

The language and region codes come from the IANA Language Subtag Registry (iana.org/assignments/language-subtag-registry), file dated 2026-12-19, read 2026-12-26. A code that is not in the script's lists is reported as such, because lists change.
