# Sources

Where the tools in this repository get their data and their ideas.

Two parts:

1. **Free data sources**: what each one gives, how to get access, and when it was last checked.
2. **Reading list**: official documentation, books and sites whose ideas shape the tools.

## Rules for using a source

1. **Take the idea, write the words yourself.** Never paste or closely rephrase a passage from a book, a blog, a course or another product.
2. **Credit the idea.** When a tool leans on a named framework, say whose it is in that tool's reference notes.
3. **Prefer the official page.** A platform's own documentation beats any blog post about it. Record the date you checked.
4. **Mark what you did not check.** A fact from memory or from a third-party article is labelled as such until someone confirms it.
5. **Respect each site's terms.** Read public pages the way a person would. Do not collect data a site's terms forbid collecting, and do not get around logins or blocks.

## Free data sources

Checked on 2026-12-25. "Official" means the platform's own page was read. "Reported" means third-party articles were read and the platform's page was not. "Memory" means nobody checked it for this file yet.

### Search and SEO

| Source | What it gives | Access | Checked |
|---|---|---|---|
| A crawl with Python's standard library | Any public page: status, redirects, tags, links, robots.txt, sitemaps | None needed. It does not run JavaScript. | Not a service |
| Rival sites' sitemaps and public pages | What another site published: addresses, titles, headings, lengths and the dates its pages state | None needed. Read one request at a time, within the site's robots.txt and its crawl-delay, under a User-Agent that says what the reader is. It shows nothing about rankings, traffic or readers. Sitemap dates are whatever the site wrote. | Not a service. The sitemap and robots.txt rules are the official ones listed below. |
| Rival sites' feeds and sitemaps, read again over time | What another site published, changed and removed between two looks: addresses, titles and the dates the site states | None needed. RSS and Atom feeds and sitemaps are published for programs to read. Read within robots.txt and the crawl-delay, at most once in 20 hours, with conditional requests so that an unchanged file need not be sent again. A feed shows only its latest items. | Not a service. The format rules are listed below. |
| Google Search Console exports | Clicks, impressions, queries and pages for the user's own site | Free. Download from the site's property. The screen exports at most 1,000 rows, and the Pages table and the Queries table are counted differently. | Official for the limits: Google's post on performance data limits and the Performance report help page. The exact column names in the files are not documented, so tools find columns by keyword. |
| Google Search Console API | The same data by API, plus URL inspection | Free, with the owner's Google sign-in. Per site: 1,200 search analytics queries a minute and 2,000 URL inspections a day. | Official: Google's usage limits page. |
| PageSpeed Insights API | Lab speed results for a URL, and real-user figures when Google has enough visits for the page or the site | Free API key. A call with no key was refused on 2026-12-25 (HTTP 429, daily limit 0). Google's pages name no quota. | Official, read again on 2026-12-26, plus that one live call. Google's page says it plans to stop including real-user data in this API, and points to the Chrome UX Report API for that. The client in the [technical SEO audit](seo/workflows/seo-technical-audit/) was written from the documentation and has not been tried with a key. |
| Chrome UX Report API | Real-user speed data for popular pages and sites, collected over 28 days | Free Google Cloud API key. 150 queries a minute for each project. | Official, read on 2026-12-26. No tool here calls it yet. |
| Google Ads Keyword Planner | Google's own average monthly searches for a keyword, with advertiser competition and top of page bids. A list of keywords can be uploaded and the result downloaded | Free to use inside Google Ads, by hand. Google asks for an account with billing details entered. Its pages do not say that an ad has to run. An uploaded keyword may have 80 characters and 10 words at most. | Official, read on 2026-12-26: Google Ads help. The figure counts a keyword together with its close variants, is averaged over the months chosen (12 by default) and is rounded, so two spellings can carry the same figure and figures are never added. Competition counts advertisers and says nothing about the unpaid results. Google does not document the layout of the download, so [keyword research](seo/workflows/seo-keyword-research/) finds the columns by their words and prints which it took. It has not read a real download yet. |
| Bing Webmaster Tools, keyword research | Phrases people search for in Bing, with Bing's search volumes, for one root keyword at a time: related, question and newly discovered keywords | Free account, by hand. Country, language, device and a period within the last six months can be set. | Official, read on 2026-12-26: Bing Webmaster Tools help. The page does not say whether the lists can be downloaded, so a user may have to copy rows into a sheet. The figures are for Bing, not for Google. |
| Bing Webmaster Tools, search performance | Impressions, clicks and average position of the user's own site on Bing, by keyword, for up to six months, as a CSV | Free account. Download from the report. | Official, read on 2026-12-26. Bing counts an impression for each page of the site that shows, where Google counts one for the property, so the two are kept apart. |
| Bing Webmaster Tools API | Keyword statistics, and link counts for the user's verified site | Free account, one key per user | Official, read on 2026-12-26. On that day the landing page still said that the legacy SOAP and POX APIs "will be retired on August 31, 2026", and pointed to the REST APIs. The keyword methods are listed with their parameters, but with no description of the fields they return, no sample answer and no limits. No tool here calls it for that reason. |
| Autocomplete suggestions (Google, YouTube) | What people type after a seed phrase | No key. The address a browser's search box calls is undocumented: no published limits, and it can change without notice. Keep requests few and slow. | Official for what a suggestion is: Google's help page says predictions reflect real searches, and that autocomplete does not simply show the most common queries, so the order of suggestions is not a measure of demand. The endpoint itself: one live call, and its host publishes no robots rules. The YouTube one is used by `youtube-topic-plan`, the web one by `content-topic-research-plan` and `seo-keyword-research`. |
| Stack Exchange API | Questions on the Stack Exchange network's public Q&A sites (one site per subject, such as cooking or gardening), with votes, views and whether an answer was accepted | No key needed for light use. A call without a key reported a daily allowance of 300. A reply can ask the caller to wait (`backoff`), and the same request should not be sent more than once a minute. | Official: the API's throttle page, plus live calls. Content is under CC BY-SA, so a quoted question keeps its link. Views are views of that question page, not searches. |
| Wikimedia page views API | Monthly readers of any Wikipedia article since July 2015 | Free, no key. Wikimedia's policy asks scripts to send a User-Agent with contact information (an email or a website), and may block ones that do not. | Official: the page views reference and the User-Agent policy, plus live calls. Readers of one article stand in for interest over the year. They are not searches. |
| Google Trends website | Relative interest over time, and the top and rising searches related to a term, each as a CSV download | Free, by hand | Official, read on 2026-12-26: Google Trends help. Values are shares of a sample, scaled from 0 to 100, with some noise added. They are not counts of searches. "Breakout" means growth of 5,000% or more. Google does not document the layout of the download. |
| Google Trends API | Five years of scaled interest data | Alpha. Access by application only. | Official: still an application-only alpha on Google's developer page. |
| Common Crawl web graphs | Which hosts and domains link to which | Free download over HTTPS, no account needed. The files are large: the release covering April to June 2026 has 121.1 million domains and 3.9 billion links between them. | Official: Common Crawl's blog post for that release. |

**Not available: a free search results API.** Google's Custom Search JSON API is closed to new customers and Google's own overview page gives 2027-01-01 as the date the service ends. Microsoft retired the Bing Search APIs on 2025-08-11, with no new sign-ups (its lifecycle announcement, read on 2026-12-27). So a new user has no free, official way to fetch results pages in bulk from Google or Bing. Tools that need search results use the agent's own web search, pages the user pastes, or results pages a person writes down, as the [topic cluster map](seo/workflows/seo-topic-cluster-map/references/sources.md) does for the few searches where a decision is open.

**Not fetched: Reddit and DuckDuckGo suggestions.** On 2026-12-25 Reddit's robots.txt closed the whole site to automated agents, and DuckDuckGo's closed query addresses below the root, which covers its suggestion address. Tools here do not call either. A user can paste questions they collected by hand.

**Not available: exact Google search volumes.** No free source publishes them. The closest is Keyword Planner's rounded monthly average, which a user with a Google Ads account can download. Tools here read that download when the user has it and never add its figures. Otherwise they report the user's own impressions or relative interest, and say which.

### Google's documented rules that the tools rely on

Read on Google's own pages on 2026-12-25, the rows from "Redirects" down on 2026-12-26, and the last six rows on 2026-12-27. The tools treat these as facts. Every other threshold in a tool is called a rule of thumb.

| Rule | Where it is documented |
|---|---|
| robots.txt: 500 KiB size limit; `user-agent`, `allow`, `disallow` and `sitemap` are the supported fields; the longest matching rule wins and allow wins a tie; a 4xx answer (except 429) means no restrictions; a 5xx or 429 answer stops crawling for the first 12 hours | "How Google interprets the robots.txt specification" |
| Googlebot reads the first 2MB of an HTML file and the first 64MB of a PDF | "What is Googlebot" |
| Google's crawlers follow up to 10 redirect hops; 301 is a strong signal and 302 a weak one; a 4xx page is treated as not existing | "How HTTP status codes affect Google's crawlers" |
| One sitemap file holds at most 50MB uncompressed or 50,000 URLs; URLs must be absolute; `priority` and `changefreq` are ignored | "Build and submit a sitemap" |
| Canonical signals, strongest first: redirects, `rel="canonical"`, sitemap inclusion. A canonical can be a link element or an HTTP header. | "How to specify a canonical with rel=canonical and other methods" |
| `noindex` works only if the page is not blocked in robots.txt. When robots rules conflict, the more restrictive one applies. | "Block Search indexing with noindex" and "Robots meta tags specifications" |
| hreflang: every version lists itself and all others, with absolute URLs and return links; language codes from ISO 639-1 and region codes from ISO 3166-1 Alpha 2 | "Localized versions of your pages" |
| No length limit for a title or a meta description. Google cuts them to fit the screen. | "Influencing title links" and "How to write meta descriptions" |
| Dates: show a labelled date, give `datePublished` or `dateModified` in structured data, keep the two the same, no future dates | "Add a byline date to Google Search results" |
| No preferred word count. E-E-A-T is not itself a ranking factor. | "Creating helpful, reliable, people-first content" |
| Changing a page's date when its content has not substantially changed is named as a sign of content made for search engines. Adding or removing content only to seem fresh does not help. | "Creating helpful, reliable, people-first content" |
| Core Web Vitals, good values: LCP within 2.5 seconds, INP under 200 milliseconds, CLS under 0.1 | "Understanding Core Web Vitals and Google search results" |
| Search Console: position is the average of the topmost result; anonymized queries are left out of tables; the API returns up to 25,000 rows a request and 50,000 a day per site and search type | "Performance report" help page, "A deep dive into Search Console performance data filtering and limits", and the Search Analytics API reference |
| Redirects: 301, 308 and a meta refresh of 0 seconds are permanent, and a signal that the target is the canonical. 302, 303, 307 and a refresh with a delay are temporary, and Google keeps the source in results. The page gives no number of hops | `developers.google.com/search/docs/crawling-indexing/301-redirects` |
| Status codes, more: 5xx and 429 slow Google's crawling, and a URL is dropped from the index when the error persists. A 2xx answer does not guarantee indexing. A 2xx page that is empty or reads like an error is a soft 404 | `developers.google.com/crawling/docs/troubleshooting/http-status-codes` |
| Links: Google can generally crawl a link only when it is an `a` element with an `href` that resolves to an address. A link without text is given as a bad example. For an image that is a link, the `alt` text is the anchor text | `developers.google.com/search/docs/crawling-indexing/links-crawlable` |
| URLs: they are case-sensitive. Fragments are generally not supported to change the content of a page. Hyphens between words and few parameters are recommended, not required. Filters, session parameters and endless calendars are named as causes of crawling trouble | `developers.google.com/search/docs/crawling-indexing/url-structure` |
| Robots meta tag: the rules Google supports, among them `noindex`, `nofollow`, `none`, `nosnippet` and `unavailable_after`. `noarchive`, `nocache` and `nositelinkssearchbox` are ignored. `X-Robots-Tag` takes the same rules and is the way to keep a file that is not HTML out of the index | `developers.google.com/search/docs/crawling-indexing/robots-meta-tag` |
| Google indexes the phone version of a site, crawled with its smartphone agent. The page does not name the viewport tag | `developers.google.com/search/docs/crawling-indexing/mobile/mobile-sites-mobile-first-indexing` |
| hreflang, more: a region code alone is not valid. Codes outside the two standards are not supported. `x-default` is the value for a fallback page. Tags in the HTML, in an HTTP header and in a sitemap count the same | `developers.google.com/search/docs/specialty/international/localized-versions` |
| Page experience: Core Web Vitals are used by Google's ranking systems. There is no single page experience signal, and Google tries to show the most relevant content even when page experience is poor | `developers.google.com/search/docs/appearance/page-experience` |
| Structured data: JSON-LD, Microdata and RDFa are accepted, and JSON-LD is recommended. An item needs every property Google lists as required for its type to be eligible for a rich result, and correct markup does not guarantee one | The introduction to structured data and the general guidelines, Google Search Central |
| Images: Google finds images in the `src` of an `img` element and does not index images set through CSS. The page calls `alt` the most important attribute for an image's metadata | `developers.google.com/search/docs/appearance/google-images` |
| Sitemaps, more: a sitemap helps discovery and guarantees nothing. A site of about 500 pages or fewer that is well linked may not need one | The sitemaps overview and "Build and submit a sitemap", Google Search Central |
| Googlebot, more: the 2MB limit applies to the uncompressed file. gzip, deflate and Brotli are supported. Crawling over HTTP/2 brings no ranking boost. `ETag` and `Last-Modified` are supported for caching | `developers.google.com/search/docs/crawling-indexing/googlebot` and `developers.google.com/crawling/docs/crawlers-fetchers/overview-google-crawlers` |
| Crawl budget: Google's guide says it is meant mainly for sites with about 1 million pages or more, or 10,000 or more that change daily. For other sites an up-to-date sitemap and a look at the page indexing report are enough | `developers.google.com/crawling/docs/crawl-budget` |
| Speed figures: Core Web Vitals are judged at the 75th percentile of page loads. For time to first byte, 0.8 seconds or less is a rough guide and more than 1.8 seconds is poor; it is not a Core Web Vital. A Lighthouse performance score of 90 or more is good, and below 50 is poor | `web.dev/articles/vitals`, `web.dev/articles/ttfb` and `developer.chrome.com/docs/lighthouse/performance/performance-scoring` |
| Links inside a site: Google uses links to find pages and as a signal of relevancy. Every page the owner cares about should have a link from at least one other page of the site. There is no ideal number of links. Anchor text should be descriptive and reasonably concise, generic text such as "click here" is a bad example, and stuffing it with keywords is against the spam policies | `developers.google.com/search/docs/crawling-indexing/links-crawlable` |
| Site structure: Google works out how pages relate from the links between them, and can use the number of links to a page inside a site to infer its importance relative to the other pages. It generally does not read the structure of a site from its URLs. The page is written for shops, and its statements on links are general | `developers.google.com/search/docs/specialty/ecommerce/help-google-understand-your-ecommerce-site-structure` |
| Organising a site: a logical organisation can help search engines and users understand how pages relate, and the guide says not to rush into reorganising a site. Grouping pages in directories is advised for sites of more than a few thousand URLs, as a help for crawling | `developers.google.com/search/docs/fundamentals/seo-starter-guide` |
| Links report of Search Console: a sample of the links Google found, inside the site and from other sites, with at most 1,000 rows in a table. Pages are grouped by their canonical address, and the same link from one page to another counts once. It holds links found over time that may be gone, and does not say whether a link is marked nofollow. The names of the columns in its downloads are not documented | `support.google.com/webmasters/answer/9049606` |
| Link analysis: Google names PageRank as one of its core ranking systems and says that how it works has evolved a lot since the original paper. So a score worked out from a crawl with the formula of that paper is not Google's PageRank | `developers.google.com/search/docs/appearance/ranking-systems-guide` |
| nofollow: links marked `nofollow`, `sponsored` or `ugc` will generally not be followed. For links inside your own site the page points to a disallow rule in robots.txt instead | `developers.google.com/search/docs/crawling-indexing/qualify-outbound-links`, last updated 2025-12-10 |

**Not documented by Google: topic clusters, pillar pages and keyword cannibalisation.** The four pages read for the topic cluster map on 2026-12-27 (links, the SEO Starter Guide, site structure for shops and breadcrumb markup) hold no rule that the pages on one subject should be grouped around a central page, no statement that linking related pages to each other improves ranking, no recommended number of internal links, and nothing on two pages of one site competing for one search. These are words and methods of the trade. The topic cluster map uses them as a way of planning and calls them rules of thumb. Its measure for "two searches, one page", three or more shared addresses among the first ten results, is a convention of the trade too.

**Not documented by Google: where a link helps most.** The pages read for the internal linking plan on 2026-12-27 give no position range in which a link helps most, no number of clicks from the start page that is too many, no number of internal links a page should have, no statement that a link in the text counts more than one in a menu, and nothing on how often the same words may be used as link text. Position 4 to 20, three clicks and "fewer links than the median" are conventions of the trade. The internal linking plan uses them and marks each as a rule of thumb.

### Rules on redirects that the redirect chain audit relies on

Read on the pages named on 2026-12-28. The redirect chain audit calls a finding "documented" only when it rests on one of these rows, or on the rows on redirects and status codes in the table of Google's rules above. What it reads from the site itself, such as a chain that ends on an error page, is called a fact. Its own thresholds are called this tool's choice.

| Rule | Where it is documented |
|---|---|
| Chains: Google's crawlers follow up to 10 hops by default, and the advice is to redirect straight to the final address. Where that is not possible, the chain should stay short: "ideally no more than 3 and fewer than 5". Redirects should be kept as long as possible, generally at least 1 year. Many old addresses sent to one page that does not fit might be treated as a soft 404, and pages that were merged are the exception. After a move the internal links, the sitemaps, the canonical tags and the hreflang tags should name the new addresses | `developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes` |
| Kinds of redirect: a server redirect first, a meta refresh when a server redirect is not possible, and a JavaScript redirect only when neither is, because rendering may fail and then Google may never see it. 307 is treated like 302, and 308 like 301. Whatever content a redirecting address sends is ignored | `developers.google.com/search/docs/crawling-indexing/301-redirects` and `developers.google.com/crawling/docs/troubleshooting/http-status-codes` |
| Search Console: "Page with redirect" is an address that redirects, and it will not be indexed. "Redirect error" stands for one of four things: a chain that was too long, a loop, a redirect address that grew longer than the maximum length, or a bad or empty address in the chain. No number is given for either limit. "Not found (404)" is an address that returned a 404 when Google asked for it. The table of examples for a reason does not necessarily show every address and is limited to 1,000 rows | `support.google.com/webmasters/answer/7440203` |
| Bing: a 301 for a permanent change, and a 302 only for a change of less than 2 days. Redirected addresses should be taken out of the sitemap promptly | Bing Webmaster Guidelines, guidelines 3 and 7 |
| HTTP: 301 and 308 say that the new address is permanent, 302 and 307 that it is temporary, and 303 points to another resource. A 301 or a 308 may be stored by a client without a header that says so. A client should notice a loop. A `Location` may be a relative address | RFC 9110, sections 10.2.2, 15.1 and 15.4 |
| Browsers: a redirect status is 301, 302, 303, 307 or 308. The standard lets a browser follow 20 redirects, and the next one fails. A redirect without a `Location` header is not followed | The Fetch standard, `fetch.spec.whatwg.org` |
| Speed: Lighthouse fails a page that has two or more redirects, and one redirect does not fail it. Each redirect is one more request. Redirect time is the first part of time to first byte. With HSTS a browser that knows the host uses https at once and skips the http hop | Lighthouse's page on multiple page redirects, `web.dev/articles/optimize-ttfb`, and RFC 6797 |
| Campaign links: when a landing page redirects, the click identifier `gclid` and UTM parameters are lost unless the redirect passes them on. Google's own test is to add a test parameter to the address and see whether it is still there on the final page | Google Ads help, answers 14452452, 14681508 and 3095550 |
| Ads: a destination that returns an HTTP error code to Google's AdsBot crawlers leads to disapproval ("Destination not working"). The audit is not that crawler: it shows only that an address fails for the audit once it carries the test parameters | Google Ads policy, `support.google.com/adspolicy/answer/6368661` |

**Not documented: what a redirect costs.** No official page read for the redirect chain audit gives a figure for ranking signals lost in a redirect, a number of hops below 10 that Google treats as an error, what Google does with a chain that mixes permanent and temporary redirects, whether one single address sent to the start page counts as a soft 404, a number of characters for the longest address, whether upper and lower case in a click identifier matter, a rule from Bing on chains, or which of the forms with and without www is better. The tool gives none of these as a rule. The two hops from which it calls a chain long are where Lighthouse fails a page, and it says so.

### Rules for landing pages, forms and rates that the conversion tools rely on

Read on the pages named on 2026-12-28. The landing page audit calls a check "documented" only when it rests on one of these rows. A check that rests on something read or tried on the page itself, such as a button whose address answers with an error, is called a fact. Everything else is a rule of thumb.

| Rule | Where it is documented |
|---|---|
| A landing page should closely match the ad and the keywords, and mirror the ad's call to action. Google's example: an ad that promises shoes at 20% off leads to a page where those shoes cost that. Important information goes towards the top, the wanted action is quick and easy, and the page is not cluttered with pop-ups. The page gives no number for any of this | Google Ads Help, "Optimize your ads and landing pages" (answer 6238826) |
| Quality Score is a diagnostic figure from 1 to 10 for a keyword, with landing page experience as one of three parts, each shown as above average, average or below average. Google says it is not an input in the ad auction. Only the advertiser sees it | Google Ads Help, "About Quality Score" (answer 6167118) |
| An ad's destination is disapproved when it returns an error to AdsBot, cannot be crawled by AdsBot, or redirects from the final address to another domain. Links that start a download or lead to an email address are named under destination experience | Google Ads policy, "Destination requirements" (answer 6368661) |
| `AdsBot-Google` and `AdsBot-Google-Mobile` ignore the `*` group of robots.txt. Only a group that names the token applies to them | "Google's special-case crawlers", Google's crawling documentation |
| Do not obscure the whole page with an interstitial: use a banner that takes a small part of the screen. Interstitials that the law requires are exempt | "Avoid intrusive interstitials and dialogs", Google Search Central |
| Never lazy-load the largest picture of the first screen. Give pictures and video a `width` and a `height`, or reserve the space with `aspect-ratio`. Several redirects are a common cause of a slow first byte | `web.dev/articles/optimize-lcp`, `web.dev/articles/optimize-cls` |
| Lighthouse flags as render-blocking a `script` in the `head` with neither `defer` nor `async` | "Eliminate render-blocking resources", Chrome for Developers |
| Forms: describe every control with a `label`; use the fitting `type`, such as `email` or `tel`; use `autocomplete` values wherever possible; do not ask for the same contact detail twice; avoid vague wording on the sign-up button | `web.dev/learn/forms/form-fields`, `web.dev/articles/sign-up-form-best-practices` |
| WCAG 2.2: labels or instructions where input is required (3.3.2, Level A); the purpose of a link can be told from its text or context (2.4.4, Level A); the purpose of a field for personal data can be read by a program (1.3.5, Level AA); a target for a pointer is at least 24 by 24 CSS pixels, with exceptions (2.5.8, Level AA) | `w3.org/TR/WCAG22`. WCAG is a standard of the W3C. Whether a law makes it binding depends on the country, so the tool says "WCAG 2.2 asks for" |
| A rate from a count: the Wilson interval gives the range that fits it. Two rates: a pooled test of two proportions for large samples, Fisher's exact test for small ones | NIST/SEMATECH e-Handbook of Statistical Methods, sections 7.2.4.1 and 7.3.3. The tool's code is tested against the handbook's worked examples |

**Not documented: how long, how many and where.** No official page read for the landing page audit gives a number of form fields, links, words or calls to action that is too many, a length for a headline, a place where a button must stand, or a figure for how much any change raises a conversion rate. The tool gives none of these as a rule. Where it uses a threshold of its own, such as the first 100 words as "the top" or 300 KB for a heavy picture, it calls it a rule of thumb. The handbook does not say where a "large" sample begins either: using the exact test when one of the four cells is below 5, and the 5% level, are conventions of textbooks. Two periods of one page are not two random samples, so the tool never calls a before-and-after comparison a test.

### What the operators of AI crawlers document

Read on the pages named on 2026-12-28. The site audit for AI answer engines calls a check "documented" only when it rests on one of these rows. Its register of 24 crawler names, with the page behind each row, is in the tool's [crawlers.md](ai-visibility/workflows/ai-visibility-site-audit/references/crawlers.md). These pages change often, so the tool says when its register is more than 180 days old.

| Rule | Where it is documented |
|---|---|
| OpenAI uses a different crawler for each job: `OAI-SearchBot` for ChatGPT's search, `GPTBot` for content that may be used in training, `ChatGPT-User` for a page a user asks for. Each can be allowed or disallowed on its own. A change of robots.txt takes about 24 hours for search. The rules of robots.txt may not apply to `ChatGPT-User`, because a user started the fetch | OpenAI, "Overview of OpenAI Crawlers" |
| Anthropic: `ClaudeBot` collects content that could go into training, `Claude-SearchBot` crawls for search answers, `Claude-User` fetches when a user asks. All three honour robots.txt. An opt-out has to be made on every subdomain | Anthropic's help article 8896518 |
| Perplexity: `PerplexityBot` shows and links sites in its results and is not used for foundation models. `Perplexity-User` fetches for a user and generally ignores robots.txt | Perplexity's page on its crawlers |
| Google: to be a supporting link in AI Overviews or AI Mode a page must be indexed and eligible for a snippet, and that guarantees nothing. No llms.txt and no special markup is needed. `nosnippet`, `max-snippet` and `data-nosnippet` also limit what these features may use. An owner can exclude a property under Settings, Search generative AI, in Search Console. `Google-Extended` covers training and grounding outside Search, and does not affect Search | Google Search Central: the guide to generative AI features, the page on generative AI controls and the robots meta tag page; Search Console help, answer 16908024 |
| Bing: Copilot rests on the same crawl and index as Bing search. Titles and descriptions that are missing, duplicate or very short may reduce eligibility for citations. Content is more likely to be chosen when it stands on its own, with explicit facts. Structured data must reflect the visible content and guarantees nothing. `noindex`, `nosnippet`, `noarchive` and `nocache` each limit Copilot in a stated way | Bing Webmaster Guidelines, and Bing's help pages on robots meta tags |
| Microsoft's new values `ai-training` and `ai-grounding`, set on a page for `Bingbot`, count from 2027-02-01. After 2027-03-01 `noarchive` and `nocache` are no longer read as a wish about training or grounding, and sooner on a site where Microsoft finds the new values | Bing's blog post "Your content, your choice" of 2026-10-30, and its FAQ |
| The shared training signal is an ordinary robots.txt group for the name `__usage_ai-training`. A `*` group never counts as that group. It is an individual Internet-Draft with no formal standing. Anthropic has begun to read it, Microsoft will from 2027-02-01, and Google plans to in 2027 | `draft-kelley-aipref-training-preference-signal-01`, and the three operators' own pages |
| Apple, Amazon, Meta, Mistral, DuckDuckGo and Common Crawl each name their crawlers and say what each is for. Apple's `Applebot` follows the rules for Googlebot when robots.txt names Googlebot and not Applebot | Each operator's own page, listed in the tool's crawlers.md |
| robots.txt: a crawler follows the group that names it, and the `*` group only when none does. The most specific rule wins. When the file answers with a server error or not at all, a crawler must assume that everything is disallowed. When it answers with a 4xx status, everything may be fetched. The rules are not a form of access control | RFC 9309 |
| llms.txt is a proposal. Its only required part is a first heading with the name of the site | `llmstxt.org` |
| `Content-Signal` and `Content-Usage` lines in robots.txt are proposals. No operator was found that says it honours them | `contentsignals.org`, and the drafts of the IETF's AI Preferences working group |
| The Combined Log Format, which nginx writes by default under the name `combined` | Apache's documentation on log files, and nginx's log module |

**Not documented: what gets a page cited.** No operator page read for this tool gives a length for an answer, or says that question headings, FAQ sections, lists or tables raise the chance of a citation. None says that it reads the llms.txt of other sites. Only Google, Bing and Apple say that their crawler can render a page that a script builds. No way was found to read Google's Search generative AI control from outside the owner's account. No operator page could be read for Bytespider, so the tool leaves that name out. The tool gives none of these as a rule, and where it uses a threshold of its own it says so.

### What is documented about llms.txt

Read on the pages named between 2026-12-25 and 2026-12-29. The llms.txt builder calls a finding "documented" only when it rests on one of these rows. llms.txt is a proposal, so "documented" means here that the proposal or one of these pages speaks of the point. It does not mean that any assistant acts on it.

| Rule | Where it is documented |
|---|---|
| The file is a proposal, and calls itself one. It stands at `/llms.txt` in the root of a site or at any path within it, and covers the addresses under its path. Its only required part is an H1 with the name of the site. After it come a quoted line with a short summary, an optional `Base URL:` line, free Markdown with more detail, and sections that each open with an H2 and hold a list of links, each `[name](address)` with optional notes after a colon. H1 and H2 are reserved | `llmstxt.org`, version 2.1 |
| What changed: version 2 (August 2026) defined the place below the root and took the special meaning from a section named `Optional`. Version 2.1 (November 2026) allowed relative addresses with the `Base URL:` line, headings of level 3 and deeper in the top part, and a short summary paragraph at the start of a section | `llmstxt.org/changes.html` |
| Markdown copies: a page can offer its text as Markdown at its own address with `.md` added or in place of the extension, and at `index.html.md` or `index.md` for a folder. A page can name its copy with `rel="alternate" type="text/markdown"` and the file that covers it with `rel="describedby"`, as a tag or as a `Link` header. The links of the file should point to content that suits a language model | `llmstxt.org` |
| Size and use: the file "stays small enough to fit in context", and the page gives no number. It is used most for software documentation, and the same structure can serve other sites. It can add context for content that robots.txt allows. The page advises a test: ask an agent questions about the content, with only the file to start from | `llmstxt.org` |
| The proposal's own Python parser reads one summary line that begins with `>`, splits sections at lines that begin with `##`, takes as an entry only a line marked with `-`, reads notes only after a colon directly after the link, and drops a line of a section that holds no link | `llmstxt.org/core.html` and `llmstxt.org/intro.html` |
| Lighthouse has an experimental check for the file. When the address answers 404, the check is not applicable, because the file is optional at the moment. A server error while the file is fetched is flagged. Nothing is said about a check of the content | Chrome's page on the llms.txt audit of Lighthouse, `developer.chrome.com` |
| Google Search does not use llms.txt. Making one for other services neither helps nor harms Search | Google's guide to generative AI features in Search |
| Generators: Mintlify writes `/llms.txt` and `/llms-full.txt` for a documentation site, and splits the file when it would pass 100,000 characters. Yoast SEO and Wix each write the file for a site and keep it current | Each vendor's own page |
| One study of server logs, by a vendor among its own customers: of 137,210 domains with traffic in May 2026, 28% had a file. 97% of the domains with a valid file got no request for it in that month. Of about 22,000 requests that were measured, 19.5% came from AI systems and 21.7% from SEO audit tools. A request is no proof that anything read the file | Ahrefs, study of 2026-06-15. A vendor's study, not an official source |

**Not documented: who reads the file, and what it brings.** No page of OpenAI, Anthropic, Perplexity, Microsoft or Google that was read says that its crawler or assistant reads the llms.txt of other sites, and a web search on 2026-12-29 found no such statement either. No page read says that the file changes rankings, citations or how often an assistant names a site. The proposal gives no size limit, no number of links and no content type, and it does not hold `llms-full.txt`: that file is a convention of documentation platforms. The tool promises none of this. Its limits of 60 and 20 pages are its own choice.

### What is documented about prices on a page

Read on the pages named on 2026-12-29. One finding of the pricing page benchmark rests on a rule of Google's: markup that names a price which the page does not show. The rules on showing prices are context only. The tool is no legal check, and none of its findings says that a page breaks a rule.

| Rule | Where it is documented |
|---|---|
| `Offer` has `price`, `priceCurrency`, `priceSpecification` and `priceValidUntil`. A price is written with "." as the decimal point and digits only, with no currency sign and no separators, and the currency as an ISO 4217 code such as USD. `UnitPriceSpecification` adds `billingDuration`, `billingIncrement`, `billingStart`, `referenceQuantity`, `unitCode` and `unitText`. `AggregateOffer` has `lowPrice`, `highPrice` and `offerCount` | schema.org, version 30.1 |
| Do not mark up content that the page does not show to the reader. Structured data must be a true representation of the page's content | Google's structured data policies |
| Software app markup: `name` and `offers.price` are required, with a rating or a review. A free app has the price 0, and a paid app also needs `offers.priceCurrency`. The page says nothing about subscription prices. Product rich results support only pages that focus on a single product or on variants of one | Google's pages on software app markup and on product snippets |
| EU: a consumer has to be clearly informed about the total price, including all taxes and additional charges. An extra payment needs consent, and a pre-ticked box is none. Prices may differ between the country versions of a website | Your Europe, "Pricing and payments", last checked by its owner on 2026-01-27. The page is about consumers and says nothing about business customers |
| UK: hiding fees, taxes or charges that the customer must pay until later in the purchase is illegal. The total price should normally include unavoidable charges, VAT among them. A rolling monthly contract shows the total monthly price. A contract with a minimum term shows the price of the whole term, or the monthly price with the number of months | The Competition and Markets Authority's "Price transparency" (CMA209), its landing page and its summary. The full guidance of 58 pages was not read |
| US: the rule on unfair or deceptive fees is in effect from 2025-05-12. It covers live-event tickets and short-term lodging, and nothing else | The Federal Trade Commission's questions and answers on the rule, May 2025. They say nothing about software subscriptions |
| Four abstracts. An added option that one item dominates can raise the share of that item (Huber, Payne and Puto, 1982). A brand gains share when it becomes the middle option of a set (Simonson, 1989). A price that ends in 9 is seen as smaller than a price one cent higher only when the leftmost digit changes (Thomas and Morwitz, 2005). Over 50 experiments, the mean effect of offering more options was virtually zero (Scheibehenne, Greifeneder and Todd, 2010) | The Journal of Consumer Research, the abstracts on the publisher's pages: [1982](https://doi.org/10.1086/208899), [1989](https://doi.org/10.1086/209205), [2005](https://doi.org/10.1086/429600), [2010](https://doi.org/10.1086/651235). None is about a software pricing page. The tool names them as a reason to test, never as proof |

**Not documented: the right price, and the right page.** No page read gives a number of plans that is right, a place where the highlighted plan must stand, a size of yearly discount that is usual, or a figure for what a change to a pricing page brings. No Google feature was found for a page that lists several subscription plans. No page says which currency sign stands for which currency. The tool's reading of signs is its own choice, and so is "most" as more than half of the rivals.

### What is documented about job posts, company markup and naming a rival

Read on the pages named on 2026-12-30. One signal of the competitor teardown rests on a rule of Google's: a job posting in a page's markup whose end date has passed. The pages on advertising are context only. The tool is no legal check, and none of its signals says that a page breaks a rule.

| Rule | Where it is documented |
|---|---|
| `JobPosting` describes a job opening. `datePosted` is the day the listing went online, and `validThrough` the day after which it no longer holds. `jobLocationType` has the example value TELECOMMUTE. `totalJobOpenings` is a figure for one posting, not for a company | schema.org, `schema.org/JobPosting`, version 30.1 of 2026-09-16 |
| Job posting markup: `datePosted`, `description`, `hiringOrganization`, `jobLocation` and `title` are required, and `validThrough` is recommended and left out when a job does not expire or the date is not known. The markup belongs on the page of a single job, not on a page that lists jobs. A job that is no longer open has to be expired: with a `validThrough` in the past, with an answer of 404 or 410, or by taking the markup away | Google Search Central, `developers.google.com/search/docs/appearance/structured-data/job-posting`. About three quarters of the page were read as written |
| `Organization` has `numberOfEmployees`, `foundingDate`, `slogan` and `award`. A page that carries one states it about its own company | schema.org, `schema.org/Organization`, read in part |
| United States: the Commission encourages advertising that names competitors, and asks for clarity and, where needed, disclosure, so that consumers are not deceived. Such advertising is judged like any other | Federal Trade Commission, "Statement of Policy Regarding Comparative Advertising", 13 August 1979, `ftc.gov/legal-library/browse/statement-policy-regarding-comparative-advertising`. No later revision and no enforcement practice was read |
| European Union: comparative advertising is permitted only when it is not misleading. A comparison should be between goods or services for the same need or purpose, be objective about features that are material, relevant, verifiable and representative, avoid confusion, and not discredit or take advantage of a competitor's trade mark or name | The summary of Directive 2006/114/EC, last update 24 October 2016, `eur-lex.europa.eu/EN/legal-content/summary/misleading-and-comparative-advertising.html`. It does not say how each country applies it |
| United Kingdom: advertising must be accurate and honest and must not make misleading comparisons with competitors. The page's two examples are using a competitor's logo or trademark, or something very similar, and comparing with a product that is not the same | GOV.UK, "Marketing and advertising: the law", the part on regulations that affect advertising, `gov.uk/marketing-advertising-law/regulations-that-affect-advertising`. No date on the page |

**Not documented: what job posts and a changelog mean.** No page read says how to tell a company's plans from its job posts, how many posts stand for growth, how long a post stays up, how complete a changelog is or what a gap in it means. No page read gives a way to work out revenue, traffic, headcount, ad spend, funding or market share from a company's public pages, and the teardown states none of them. The nine sections of the teardown, the nine kinds of pages, the 90 days of signal S4 and the "more than half" of at least four roles in signal S5 are this tool's own choices. So is taking an answer of 401, 403 or 429 as a no. A code of ethics of an association for competitive intelligence was looked for and not found: two addresses answered 404. A job board's documented interface for reading jobs by program was read and is not used, because the vendor's terms for others were not read.

### What is documented about customer reviews

Read on the pages named on 2026-12-30. The review mining report reads files only, and that choice rests on the first nine rows. The rows on fake reviews are context only. The tool is no legal check, and it does not say whether a review may be copied, quoted or published.

| Rule | Where it is documented |
|---|---|
| G2. Review pages are not closed to a tool with no name of its own. They are closed to a group of named AI crawlers. The terms forbid automated reading without G2's written consent. They forbid publishing or commercially exploiting site content, and using it to train, test or benchmark a model. Nobody may copy or use the content without G2's written consent, and that sentence is not limited to tools. The reviewer keeps ownership of a review. The terms say that they cover Capterra, Software Advice and GetApp as well | `g2.com/robots.txt`. G2 Terms of Use, last updated 5 November 2026, sections 2, 8 and 9, `legal.g2.com/terms-of-use` |
| Capterra. No rule of its robots.txt names review pages. The file came with its lines run together, so that reading is less sure. Its own terms could not be read | `capterra.com/robots.txt` |
| Trustpilot. The whole site is closed to a tool with no group of its own. The terms bar collecting content by any means, automated or otherwise, unless the platform provides it or Trustpilot approves it. Text mining and data mining for any purpose need express permission. Copying or using content in ways that are not expressly permitted is barred. The reviewer owns the review | `trustpilot.com/robots.txt`. Terms of Use for Consumers, version 8.0, in effect from 1 October 2026, sections 4, 6, 7 and 8, `corporate.trustpilot.com/legal/for-reviewers/terms-of-use-for-consumers/oct-2026` |
| Yelp. The whole site is closed to a tool with no group of its own. The terms bar automated reading unless Yelp expressly permits it, and bar reproducing content other than one's own without authorisation. Users own their own content | `yelp.com/robots.txt`. Terms of Service, effective 1 January 2026, sections 5.3 and 7.2, `terms.yelp.com/tos/en_us/` |
| Amazon. Some review paths are closed. Product review pages are not closed by a general rule. Its terms were not read | `amazon.com/robots.txt` |
| Google. Automated access against robots.txt is barred. A review that a user writes is that user's own content. Another person's content may not be used without permission unless the law allows it. For Maps: no bulk downloading | Google Terms of Service, effective 30 July 2026, `policies.google.com/terms`. Google Maps additional terms, `google.com/intl/en/help/terms_maps/` |
| Google Play. The paths that fetch reviews are closed. The Play terms license content for personal, non-commercial use, and say that the Google Terms of Service apply as well | `play.google.com/robots.txt`. Google Play Terms of Service, 17 November 2026, `play.google.com/intl/en_us/about/play-terms/` |
| Apple App Store. App pages are not closed, `/api/` and `/v1/` are. Apple's website terms bar robots, spiders, page scraping and any similar manual process for accessing, copying or monitoring the site. They do not name the App Store's host | `apps.apple.com/robots.txt`. Apple Website Terms of Use, no date printed, `apple.com/legal/internet-services/terms/site.html` |
| TrustRadius. Nothing was read: the terms page refused the reader | No page |
| The Play Console export of an app's own reviews: one CSV for each app and month, named `reviews_[package_name]_YYYYMM.csv`, with 16 columns from `Package Name` to `Review Link`. `Review Title` and `Review Text` are optional, so a row can hold stars and no words | Play Console Help, "Download and export monthly reports", `support.google.com/googleplay/android-developer/answer/6135870` |
| A review in the Google Business Profile API has `reviewId`, `reviewer`, `starRating`, `comment`, `createTime`, `updateTime` and `reviewReply`. `starRating` is a word from `ONE` to `FIVE`, or `STAR_RATING_UNSPECIFIED` | `developers.google.com/my-business/reference/rest/v4/accounts.locations.reviews` |
| Personal data is any information about an identified or identifiable living person. A name, a home address and an email address are among the examples. The page does not say whether the text of a review is personal data | European Commission, "Data protection explained", no date printed, `commission.europa.eu/law/law-topic/data-protection/data-protection-explained_en` |
| United States: the rule on consumer reviews and testimonials took effect on 21 October 2024. A business can be liable when it writes or creates fake reviews, or buys reviews it knew or should have known were false. Giving something for a review is allowed unless a particular sentiment is required. A review by an insider needs a clear disclosure. The questions and answers are not binding | Federal Trade Commission, "The Consumer Reviews and Testimonials Rule: Questions and Answers", `ftc.gov/business-guidance/resources/consumer-reviews-testimonials-rule-questions-answers`. Part of the page was read only as a summary |
| United Kingdom: fake reviews, incentivised reviews whose incentive is concealed, and false or misleading review information are banned | Competition and Markets Authority, "Fake reviews" (CMA208), published 4 April 2025: the landing page and the short guide. The full guidance of 29 pages was not read |
| Fisher's exact test for two proportions from small samples, with the probability of one table | The row on statistics for a rate, above: NIST/SEMATECH e-Handbook, sections 7.2.4.1 and 7.3.3. The handbook sections do not give the 5% line, which is a convention, and which tables are added up for a two-sided result is the tool's own choice |

**Not documented: a site that lets a tool read its reviews, and how many reviews are enough.** No page read says that a tool may read a site's review pages. No official page was found that describes a plain export of a business's own reviews for G2, Capterra, TrustRadius, Trustpilot, Yelp, Amazon, Google Business Profile or the App Store. Only Google Play's export was read with its columns. No page gives a number of reviews that is enough, a number of themes, or a length for a quote: the 20 reviews for a share, the 3 to 40 words of a quote and every other limit are the tool's own choices. No page says how a difference between two sets of reviews is to be tested. Beyond the terms above, no official word was found on whether a company may quote a review of a rival in its own marketing. No study on who writes reviews was read. That reviewers are not a sample of all customers is plain reasoning, not a finding. The EU page on unfair commercial practices that was read says nothing on reviews, and neither the FTC's nor the CMA's page says anything on shortening or editing the text of a review.

### What is documented about ad libraries

Read on the pages named on 2026-12-30. The competitor ad teardown rests on these lines for three things: who may open a library, what a library promises to show, and what none of them publishes. The tool is no legal check.

| Rule | Where it is documented |
|---|---|
| The group for `*` is `Disallow: /`. No group opens `/ads/library`. A notice at the top forbids collecting data by automated means without express written permission | [robots.txt of www.facebook.com](https://www.facebook.com/robots.txt) |
| The Ad Library holds all active ads shown across Meta technologies, and anyone can view and search it. A Country selector shows the ads from one country. Age-restricted creative is not shown to people who are underage or not logged in | Meta's help page ["About the Meta Ad Library"](https://www.facebook.com/business/help/2405092116183307). The page carries no date |
| Ads about social issues, elections or politics stay visible whether active or not, for seven years, with impressions and the amount spent as ranges. Ads that deliver to Brazil, the EU and its associated territories or the United Kingdom are shown while active and archived for one year after their last impression, with the dates they ran, the advertiser's targeting choices and their reach. For Brazil this covers ads created on or after 22 October 2026 | The same page |
| For an ordinary ad the page names no spend, no impressions and no result. For an ordinary active ad outside Brazil, the EU and the United Kingdom it names the creative, the copy and the details, and no date. It does not say how long such an ad stays visible after it stops | The same page: what it does not say |
| The Ad Library API takes an access token | [The reference page of the endpoint](https://developers.facebook.com/docs/graph-api/reference/ads_archive/) |
| Do not use automated means to access content from a Google service against the machine-readable instructions on its pages, such as robots.txt. The host of the Ads Transparency Center has no robots.txt: the address answers 404 | [Google's Terms of Service](https://policies.google.com/terms), effective 30 July 2026, and `adstransparency.google.com/robots.txt` |
| The Center may be used to view, search and query ads, for your or your organization's information or research purposes only. No part of it may be sold or monetized. The content belongs to Google's advertising customers | [The Center's additional terms](https://adstransparency.google.com/terms). They say nothing about automated means |
| The Center holds ads from verified advertisers served across Search, Play, Maps, Shopping and YouTube, for one year from the date an ad was last displayed, and also ads from unverified advertisers in Europe, Türkiye and Brazil. An ad may not be found because it needs a sign-in for age-restricted content, was taken down for a policy violation, has a format that is not supported yet, was not served in the past 365 days, has not appeared yet, which can take 48 to 72 hours, or is one of many variations: up to 5 common ones are shown. Dates are in Pacific Time. Ranges of times shown are published after 90 days. An ad in the Center cannot be clicked to see its landing page | [The Center's FAQ](https://adstransparency.google.com/faq). The page carries no date |
| The Center covers all advertisers, those not yet verified included. For ads served in certain countries or regions it adds the total number of recipients for each ad | Google's policy page ["Ads transparency"](https://support.google.com/adspolicy/answer/13733850). It and the FAQ do not say the same about unverified advertisers, so the tool states neither as a rule |
| Very large online platforms and search engines that present advertisements keep a public repository of them, for the time an ad is presented and one year after. It holds at least the content, on whose behalf it was presented, who paid, the period and the total number of recipients reached | [Regulation (EU) 2022/2065](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32022R2065), Article 39. It names no spend and no result |
| The whole site is closed to every agent the file does not name, and to the named assistants that act for a user. No group has a rule for the ad library. A notice at the top says that automated access without LinkedIn's express permission is prohibited | [robots.txt of www.linkedin.com](https://www.linkedin.com/robots.txt). No other page of LinkedIn was read |
| The host of TikTok's library is closed to every agent. The Commercial Content API needs an application and a client key, and holds data from EU countries only "in this phase" | [robots.txt of library.tiktok.com](https://library.tiktok.com/robots.txt) and TikTok's [product page of the API](https://developers.tiktok.com/products/commercial-content-api/) |

**Not documented: spend, results, and what a good set of ads looks like.** No page read publishes the spend, the clicks, the sales or any other result of an ordinary commercial ad. Reach or a number of recipients is published only for certain places, and Google publishes times shown as ranges after 90 days. No official page read for this tool says that an ad which has run for a long time works: the tool calls that a rule of thumb. No page gives a number of ads, a mix of formats or a length of run that is usual or right. That a browser which an agent drives counts as an "automated means" is this tool's reading of Meta's notice. The terms of Meta, LinkedIn and TikTok were not read, so what they say on saving a page is not known here. Nothing official was read from LinkedIn, and what `library.tiktok.com` shows was not read. No free, official search results API was found for a new user, as the part on search results above says, so the searches a rival buys ads on are out of reach.

### Format rules the tools rely on

Read on the pages named on 2026-12-26. They are rules of the formats themselves, not of a search engine. Two were read from a summary of the page and not word for word: the 304 answer and the feed link.

| Rule | Where it is documented |
|---|---|
| RSS 2.0: every part of an item is optional, but an item needs a title or a description; `pubDate` is the day the item was published; `guid` identifies an item | RSS 2.0 specification, RSS Advisory Board |
| Atom: every entry has an `id`, a `title` and an `updated`; `updated` is the last change the publisher considers significant; `published` is optional | RFC 4287 |
| HTTP: a server may send `ETag` and `Last-Modified` with a file. A request that sends them back can be answered with 304 and no body when nothing changed. Whether a given server does so is not known before it is tried | RFC 9110 |
| A `link` element with `rel="alternate"` and the type `application/rss+xml` or `application/atom+xml` points to a page's feed | HTML standard (WHATWG), link type "alternate" |
| Google asks that a news sitemap holds only articles of the last two days, each with a title and a publication date | "News sitemaps", Google Search Central |
| Google uses a sitemap's `lastmod` only when it is consistently and verifiably accurate | "Build and submit a sitemap", Google Search Central |
| iCalendar: a line ends with CRLF and should not be longer than 75 octets. An event needs `UID`, `DTSTAMP` and `DTSTART`. The `DTEND` of an all-day event is the day after it. A time without a zone means the same clock time wherever the reader is | RFC 5545 |
| Excel stores a date as a count of days. Counted from 30 December 1899 the count is right for every date from 1 March 1900 on, because Excel wrongly treats 1900 as a leap year. A second system counts from 1 January 1904 | Microsoft Support, "Date systems in Excel", and Microsoft Learn on the year 1900 |
| The two-letter language codes (184) and region codes (249) that the technical SEO audit accepts in an hreflang value | IANA Language Subtag Registry, the file dated 2026-12-19, read on 2026-12-26. The lists change, so the tool says which file it carries |
| HTTP: a status of 400 to 499 means the request failed on the client's side, 500 to 599 on the server's. 404 says the page was not found and 410 that it is gone | RFC 9110. Long-standing, and not read again for this tool |

Neither feed format sets how many items a feed holds. "The latest 10 to 20" is a rule of thumb.

### YouTube

| Source | What it gives | Access | Checked |
|---|---|---|---|
| YouTube Data API v3 | Public data on channels and videos: titles, descriptions, dates, length, views, likes, comments | Free key. Searches have their own allowance: 100 a day. Every other call shares 10,000 units a day, and most reads cost 1 unit. | Official: Google's quota page. Older guides say a search costs 100 of the 10,000 units. That was the earlier rule. |
| `contentDetails.caption` on a video | Whether captions are available for the video | Part of the API above | Official: the field and its two values. This repository reads it as "an uploaded caption track exists". That reading was not confirmed against a live channel. |
| `paidProductPlacementDetails` on a video | Whether the creator declared paid promotion | Part of the API above | Official: the field is in the reference. Whether an API key gets it back for every public video was not confirmed. |
| Caption tracks and their languages | The list of caption tracks for a video | Needs the channel owner's sign-in. An API key is not enough. Costs 50 units a call. | Official |
| YouTube Studio exports | Retention, click rate, traffic sources and revenue for the user's own channel | Free, by hand | Memory |

**Not available: another channel's private numbers.** Click rate, retention, revenue and sponsorship fees are never public.

### Social networks: length limits, and exports of your own posts

Read on each network's own page on 2026-12-26. The [social content calendar](social/workflows/social-content-calendar/) checks a text against these limits and against no others.

| Network | Limit | Where it is documented |
|---|---|---|
| X | 280 for a standard post. Every link counts 23, an emoji counts 2, and so does a character outside a few ranges that hold Latin and similar scripts | X's developer page on counting characters, and the configuration file it links to |
| LinkedIn | 3,000 characters for a post | LinkedIn Help, on posts |
| Instagram | 2,200 characters for a caption, and 30 hashtags | Meta's developer reference for Instagram media |
| Threads | 500 characters for a text post. An emoji counts as its number of bytes in UTF-8 | Meta's developer page on Threads posts |
| TikTok | 2,200 for a video's caption; for a photo post 90 for the title and 4,000 for the description, in UTF-16 units | TikTok's reference for its posting API. What the app itself allows was not found |
| YouTube | 100 characters for a title, 5,000 for a description | YouTube Data API reference, videos |
| Pinterest | 100 characters for a Pin's title, 800 for its description | Pinterest Help, on Pin specs |
| Bluesky | 300 characters as a reader sees them | Bluesky's published post format |
| Mastodon | 500 characters by default | Mastodon's documentation, on posting |

**Not confirmed, so no tool states it or checks it:** a text limit for Facebook and for Google Business Profile; the limit of X's longer posts for paying accounts; how many hashtags Instagram recommends (its developer page allows 30; a figure of 5 from its Help Center was reported once, and the page could not be opened a second time); whether a link in an Instagram caption can be tapped.

| Source | What it gives | Access | Checked |
|---|---|---|---|
| Your own export of past posts | One row for each post with what the network counted: times seen, likes, comments, shares, saves, clicks | Free, from the network's insights or analytics screen. [Where each one is](social/workflows/social-content-calendar/references/exports.md) | Official: the help pages of Meta Business Suite, LinkedIn, TikTok, YouTube and Pinterest were read. None lists the columns of its file. LinkedIn says the export of a Page is XLS, the old Excel format |
| X's export of post analytics | The same, for X | Not confirmed | No help page of X that describes an export was found |
| Threads, Mastodon, Bluesky, Google Business Profile | No file with results for each post | Threads shows insights on screen. Mastodon and Bluesky let you download your posts, without results. Google's report covers the profile as a whole | Official |

**Not available: other accounts' results.** How often another account's post was seen, saved or clicked is never public. A study of "the best time to post" describes other people's followers.

### Ads, social and communities

| Source | What it gives | Access | Checked |
|---|---|---|---|
| Meta Ad Library website | The active ads, with the creative and the copy, for a country you pick. More for two groups: ads about social issues, elections or politics, and ads that deliver to Brazil, the EU or the United Kingdom | Anyone can view and search it, by Meta's help page. Closed to tools: the robots.txt of `www.facebook.com` has `Disallow: /` in the group for `*`, no group opens `/ads/library`, and a notice forbids automated collection without written permission | Official, read on 2026-12-30: the robots.txt and Meta's help page "About the Meta Ad Library" |
| Meta Ad Library API | Ads by API | Needs an access token | Official for the token, read on 2026-12-30: the reference page of the endpoint. No tool here calls it |
| Google Ads Transparency Center | By its FAQ, ads from verified advertisers, and in Europe, Türkiye and Brazil also from unverified ones, served across Search, Play, Maps, Shopping and YouTube, for one year after an ad was last shown. Google's policy page speaks of all advertisers. Up to 5 variations of an ad. No landing page | The host has no robots.txt. Its terms allow viewing and searching for your own information or research and forbid selling | Official, read on 2026-12-30: the Center's terms and its FAQ, Google's Terms of Service and its policy page "Ads transparency" |
| LinkedIn's ad library | Not read | Closed to tools: the robots.txt of `www.linkedin.com` closes the whole site to every agent it does not name and to the named assistants that act for a user, and no group has a rule for the ad library. The competitor ad teardown leaves it to a person. Whether a login is needed was not read | The robots.txt, read on 2026-12-30. No other page of LinkedIn was read, so nothing is stated about what its library shows |
| TikTok's ad library and Commercial Content API | What the website shows was not read. The API holds, "in this phase", data from EU countries only | The robots.txt of `library.tiktok.com` closes the whole host to tools. The API needs an application and a client key | Official, read on 2026-12-30: the robots.txt, and the product page and the guide of the API. No tool here calls the API |
| Reddit Data API | Posts, comments and communities | A free tier for non-commercial use is reported at 100 requests a minute with sign-in. Reports disagree on whether new sign-ups are still open. | Reported, with conflicts. Check Reddit's terms before building. |
| Podcast Index API | Podcasts and episodes by search term | Free account with a key and a secret | Reported: the project's documentation and several client libraries agree. No rate limit was found. |

### AI answers

No free API returns what the public versions of ChatGPT, Gemini or Perplexity answer. A tool can only read answers the user collected by hand, or the answer of the one model the agent itself runs on. Both are small samples, and the tools say so.

Whether the crawlers of these tools may read a site is a different question, and it can be answered for free from the site itself: see [What the operators of AI crawlers document](#what-the-operators-of-ai-crawlers-document).

## Reading list

Books and sites whose ideas the tools use or will use. This is a list to learn from, under the rules at the top of this file.

### Official documentation

| Topic | Where |
|---|---|
| YouTube data | [YouTube Data API reference](https://developers.google.com/youtube/v3/docs) |
| YouTube features and limits | YouTube Help, and the listing limits recorded in [platform-rules.md](youtube/skills/youtube-seo-pack/references/platform-rules.md) |
| How Google Search works | [Google Search Central documentation](https://developers.google.com/search/docs) |
| Search Console limits | [Usage limits](https://developers.google.com/webmaster-tools/limits) |
| Links and site structure | Google's pages on [links](https://developers.google.com/search/docs/crawling-indexing/links-crawlable) and on [site structure for shops](https://developers.google.com/search/docs/specialty/ecommerce/help-google-understand-your-ecommerce-site-structure), and the [SEO Starter Guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide) |
| Search results by program | [Custom Search JSON API overview](https://developers.google.com/custom-search/v1/overview), and Microsoft's [announcement on the Bing Search APIs](https://learn.microsoft.com/en-us/lifecycle/announcements/bing-search-api-retirement) |
| Page speed | [PageSpeed Insights API](https://developers.google.com/speed/docs/insights/v5/get-started), [Chrome UX Report API](https://developer.chrome.com/docs/crux/api), [Web Vitals](https://web.dev/articles/vitals), [Time to first byte](https://web.dev/articles/ttfb), [Lighthouse performance scoring](https://developer.chrome.com/docs/lighthouse/performance/performance-scoring) |
| Google Trends API | [Alpha access page](https://developers.google.com/search/apis/trends) |
| Bing | [Bing Webmaster Tools API](https://learn.microsoft.com/en-gb/bingwebmaster/), [Keyword research](https://www.bing.com/webmasters/help/keyword-research-628070b6), [Search performance](https://www.bing.com/webmasters/help/search-performance-c680da36) |
| Keyword Planner | Google Ads help, answers [7337243](https://support.google.com/google-ads/answer/7337243), [3022575](https://support.google.com/google-ads/answer/3022575) and [6325025](https://support.google.com/google-ads/answer/6325025) |
| How Search Console counts impressions and positions | Search Console help, answers [7042828](https://support.google.com/webmasters/answer/7042828) and [7576553](https://support.google.com/webmasters/answer/7576553) |
| Google Trends | Trends help, answers [4365533](https://support.google.com/trends/answer/4365533), [4355000](https://support.google.com/trends/answer/4355000) and [4359550](https://support.google.com/trends/answer/4359550), and [Google's guide to Trends for site owners](https://developers.google.com/search/docs/monitor-debug/trends-start) |
| Search suggestions | [How Google autocomplete predictions work](https://support.google.com/websearch/answer/7368877) |
| Link graphs | [Common Crawl blog](https://commoncrawl.org/blog) |
| How X counts the characters of a post | [Counting characters](https://docs.x.com/fundamentals/counting-characters) |
| Calendar files | [RFC 5545](https://www.rfc-editor.org/rfc/rfc5545) |
| How Google crawls | [Google's crawling documentation](https://developers.google.com/crawling/docs/crawl-budget): crawl budget, status codes, robots.txt |
| Language and region codes | [IANA Language Subtag Registry](https://www.iana.org/assignments/language-subtag-registry) |
| Landing pages for ads | Google Ads help, answers [6238826](https://support.google.com/google-ads/answer/6238826) and [6167118](https://support.google.com/google-ads/answer/6167118), the ads policy on [destination requirements](https://support.google.com/adspolicy/answer/6368661), and [Google's special-case crawlers](https://developers.google.com/crawling/docs/crawlers-fetchers/google-special-case-crawlers) |
| Pop-ups | [Avoid intrusive interstitials and dialogs](https://developers.google.com/search/docs/appearance/avoid-intrusive-interstitials) |
| What the HTML shows about speed | web.dev on [the largest picture](https://web.dev/articles/optimize-lcp) and on [layout shift](https://web.dev/articles/optimize-cls), and Lighthouse on [render-blocking resources](https://developer.chrome.com/docs/lighthouse/performance/render-blocking-resources) |
| Forms | web.dev: [Learn Forms](https://web.dev/learn/forms/form-fields) and [sign-up form best practices](https://web.dev/articles/sign-up-form-best-practices) |
| Accessibility | [WCAG 2.2](https://www.w3.org/TR/WCAG22/) |
| Statistics for a rate | [NIST/SEMATECH e-Handbook of Statistical Methods](https://www.itl.nist.gov/div898/handbook/), sections 7.2.4.1 and 7.3.3 |
| AI crawlers, by operator | [OpenAI](https://developers.openai.com/api/docs/bots), [Anthropic](https://support.claude.com/en/articles/8896518), [Perplexity](https://docs.perplexity.ai/guides/bots), [Apple](https://support.apple.com/en-us/119829), [Amazon](https://developer.amazon.com/amazonbot), [Meta](https://developers.facebook.com/docs/sharing/webmasters/web-crawlers), [Mistral](https://docs.mistral.ai/robots), [Common Crawl](https://commoncrawl.org/ccbot), and DuckDuckGo's help page on DuckAssistBot |
| Google's AI features in Search | [The guide to generative AI features](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide), [generative AI controls](https://developers.google.com/search/docs/fundamentals/gen-ai-controls), and Search Console help, answer [16908024](https://support.google.com/webmasters/answer/16908024) |
| Bing and Copilot | [Bing Webmaster Guidelines](https://www.bing.com/webmasters/help/webmaster-guidelines-30fba23a), and the FAQ on [the new AI preferences](https://www.bing.com/webmasters/help/new-ai-preferences-2t1cc16d) |
| robots.txt | [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309) |
| Proposals for AI preferences | [llmstxt.org](https://llmstxt.org/), [contentsignals.org](https://contentsignals.org/), and the IETF drafts `draft-kelley-aipref-training-preference-signal`, `draft-ietf-aipref-attach` and `draft-ietf-aipref-vocab` |
| llms.txt | The [proposal](https://llmstxt.org/), its [list of changes](https://llmstxt.org/changes.html), the page on its [Python parser](https://llmstxt.org/core.html), and Chrome on [Lighthouse's llms.txt check](https://developer.chrome.com/docs/lighthouse/agentic-browsing/llms-txt) |
| Prices on a page | schema.org on [Offer](https://schema.org/Offer), [PriceSpecification](https://schema.org/PriceSpecification), [UnitPriceSpecification](https://schema.org/UnitPriceSpecification) and [AggregateOffer](https://schema.org/AggregateOffer). Google on [structured data policies](https://developers.google.com/search/docs/appearance/structured-data/sd-policies), [software app markup](https://developers.google.com/search/docs/appearance/structured-data/software-app) and [product snippets](https://developers.google.com/search/docs/appearance/structured-data/product-snippet). The EU's [Pricing and payments](https://europa.eu/youreurope/citizens/consumers/shopping/pricing-payments/index_en.htm), the UK's [Price transparency](https://www.gov.uk/government/publications/price-transparency-cma209) and the FTC's [questions and answers on its fees rule](https://www.ftc.gov/business-guidance/resources/rule-unfair-or-deceptive-fees-frequently-asked-questions) |
| Job posts, company markup and naming a rival | schema.org on [JobPosting](https://schema.org/JobPosting) and [Organization](https://schema.org/Organization). Google on [job posting markup](https://developers.google.com/search/docs/appearance/structured-data/job-posting). The FTC's [statement of policy on comparative advertising](https://www.ftc.gov/legal-library/browse/statement-policy-regarding-comparative-advertising), the EU's [summary of Directive 2006/114/EC](https://eur-lex.europa.eu/EN/legal-content/summary/misleading-and-comparative-advertising.html) and GOV.UK on [the regulations that affect advertising](https://www.gov.uk/marketing-advertising-law/regulations-that-affect-advertising) |
| Customer reviews | Play Console Help on [the monthly reports](https://support.google.com/googleplay/android-developer/answer/6135870), the [Review resource](https://developers.google.com/my-business/reference/rest/v4/accounts.locations.reviews) of the Google Business Profile API, the European Commission's [Data protection explained](https://commission.europa.eu/law/law-topic/data-protection/data-protection-explained_en), the FTC's [questions and answers on its reviews rule](https://www.ftc.gov/business-guidance/resources/consumer-reviews-testimonials-rule-questions-answers) and the UK's "Fake reviews" (CMA208). The terms of the review sites are named, each with its address, under [What is documented about customer reviews](#what-is-documented-about-customer-reviews) |
| Ad libraries | Meta's help page [About the Meta Ad Library](https://www.facebook.com/business/help/2405092116183307) and the [reference page of its Ad Library API](https://developers.facebook.com/docs/graph-api/reference/ads_archive/). Google's [Terms of Service](https://policies.google.com/terms), the [terms](https://adstransparency.google.com/terms) and the [FAQ](https://adstransparency.google.com/faq) of the Ads Transparency Center, and the policy page [Ads transparency](https://support.google.com/adspolicy/answer/13733850). [Regulation (EU) 2022/2065](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32022R2065), Article 39. TikTok's [product page of the Commercial Content API](https://developers.tiktok.com/products/commercial-content-api/) |
| Server logs | Apache on [log files](https://httpd.apache.org/docs/current/logs.html), and nginx's [log module](https://nginx.org/en/docs/http/ngx_http_log_module.html) |
| Redirects and site moves | Google on [redirects](https://developers.google.com/search/docs/crawling-indexing/301-redirects) and on [site moves](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes), Search Console help on the [page indexing report](https://support.google.com/webmasters/answer/7440203), and Lighthouse on [multiple page redirects](https://developer.chrome.com/docs/lighthouse/performance/redirects) |
| HTTP and browsers | [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110), [RFC 6797](https://www.rfc-editor.org/rfc/rfc6797) on HSTS, and the [Fetch standard](https://fetch.spec.whatwg.org/) |
| Campaign parameters and redirects | Google Ads help, answers [14452452](https://support.google.com/google-ads/answer/14452452), [14681508](https://support.google.com/google-ads/answer/14681508) and [3095550](https://support.google.com/google-ads/answer/3095550) |

### Books

**Strategy and positioning**

| Book | Author | The idea to take |
|---|---|---|
| Positioning | Al Ries, Jack Trout | A brand wins by owning one idea in the buyer's mind. |
| Obviously Awesome | April Dunford | Position against what the buyer would use instead of you. |
| Good Strategy Bad Strategy | Richard Rumelt | A strategy is a diagnosis, a guiding choice and actions that fit together. |
| How Brands Grow | Byron Sharp | Growth comes from reaching many light buyers and being easy to notice and buy. |
| The Long and the Short of It | Les Binet, Peter Field | Balance long-term brand building with short-term sales activity. |

**Customer research**

| Book | Author | The idea to take |
|---|---|---|
| The Mom Test | Rob Fitzpatrick | Ask about what people did, not what they think of your idea. |
| Competing Against Luck | Clayton Christensen and co-authors | People "hire" a product to get a job done. |
| Buyer Personas | Adele Revella | Build personas from interviews about a real buying decision. |

**Copy and persuasion**

| Book | Author | The idea to take |
|---|---|---|
| Breakthrough Advertising | Eugene Schwartz | Match the message to how aware the buyer already is. |
| Scientific Advertising | Claude Hopkins | Test every claim and measure the response. |
| Ogilvy on Advertising | David Ogilvy | Research first, then a specific promise with proof. |
| Influence | Robert Cialdini | The principles that make people say yes, and their honest use. |
| Made to Stick | Chip Heath, Dan Heath | Ideas last when they are simple, unexpected, concrete and told as stories. |
| Everybody Writes | Ann Handley | Clear, useful writing as a habit. |

**Content and SEO**

| Book | Author | The idea to take |
|---|---|---|
| They Ask, You Answer | Marcus Sheridan | Publish honest answers to the questions buyers ask, price included. |
| The Art of SEO | Eric Enge, Stephan Spencer, Jessie Stricchiola | A full reference on how search engines find and rank pages. |
| Product-Led SEO | Eli Schwartz | Build pages the user needs, and let search follow. |
| Content Strategy for the Web | Kristina Halvorson, Melissa Rach | Audit what exists before planning what to make. |

**Video**

| Book | Author | The idea to take |
|---|---|---|
| The YouTube Formula | Derral Eves | Plan for the viewer and read the channel's own data. |
| YouTube Secrets | Sean Cannell, Benji Travis | Answer specific questions, video by video. |

**Conversion and testing**

| Book | Author | The idea to take |
|---|---|---|
| Don't Make Me Think | Steve Krug | A page should be obvious without effort. |
| Making Websites Win | Karl Blanks, Ben Jesson | Find why visitors do not buy before changing anything. |
| Trustworthy Online Controlled Experiments | Ron Kohavi, Diane Tang, Ya Xu | How to run tests whose results can be believed. |

**Growth, measurement and pricing**

| Book | Author | The idea to take |
|---|---|---|
| Traction | Gabriel Weinberg, Justin Mares | Test many channels cheaply, then put effort into the one that works. |
| Lean Analytics | Alistair Croll, Benjamin Yoskovitz | Pick the one number that matters at this stage. |
| Monetizing Innovation | Madhavan Ramanujam, Georg Tacke | Learn what buyers will pay before building. |
| Contagious | Jonah Berger | Why people pass some things on and not others. |
| Email Marketing Rules | Chad S. White | Permission, relevance and deliverability practice for email. |

### Sites worth reading

- **Platform sources**: Google Search Central blog, web.dev, YouTube Help, Meta Business Help Center.
- **Search**: Search Engine Land, Search Engine Journal, and the blogs of Ahrefs, Moz and Backlinko.
- **Conversion and usability**: CXL, Nielsen Norman Group.
- **Content and email**: Content Marketing Institute, Litmus.

Tool vendors' blogs sell their own product. Use them for method and check their numbers elsewhere.

## Add a source

1. Add a row in the right table, with the date you checked it and whether the check was official, reported or from memory.
2. If a tool relies on the source, name it in that tool's reference notes too.
3. If a source stops being free, say so here and in every tool that uses it.
