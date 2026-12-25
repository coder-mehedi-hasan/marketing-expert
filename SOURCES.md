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
| Google Search Console exports | Clicks, impressions, queries and pages for the user's own site | Free. Download from the site's property. The screen exports at most 1,000 rows, and the Pages table and the Queries table are counted differently. | Official for the limits: Google's post on performance data limits and the Performance report help page. The exact column names in the files are not documented, so tools find columns by keyword. |
| Google Search Console API | The same data by API, plus URL inspection | Free, with the owner's Google sign-in. Per site: 1,200 search analytics queries a minute and 2,000 URL inspections a day. | Official: Google's usage limits page. |
| PageSpeed Insights API | Lab speed results for a URL | Free API key. A call with no key was refused on 2026-12-25 (HTTP 429, daily limit 0). | Official, plus one live call. Google's page says it plans to stop including real-user data in this API, and points to the Chrome UX Report API for that. |
| Chrome UX Report API | Real-user speed data for popular pages and sites | Free Google Cloud API key | Official: key requirement confirmed. Daily quota not confirmed. |
| Bing Webmaster Tools API | Keyword statistics, and link counts for the user's verified site | Free account, one key per user | Reported. Microsoft's documentation is reported to have retired the older SOAP and POX endpoints on 2026-08-31, so use the current methods. |
| Autocomplete suggestions (Google, YouTube) | What people type after a seed phrase | No key. The address a browser's search box calls is undocumented: no published limits, and it can change without notice. Keep requests few and slow. | Official for what a suggestion is: Google's help page says predictions reflect real searches, and that autocomplete does not simply show the most common queries, so the order of suggestions is not a measure of demand. The endpoint itself: one live call, and its host publishes no robots rules. The YouTube one is used by `youtube-topic-plan`, the web one by `content-topic-research-plan`. |
| Stack Exchange API | Questions on the Stack Exchange network's public Q&A sites (one site per subject, such as cooking or gardening), with votes, views and whether an answer was accepted | No key needed for light use. A call without a key reported a daily allowance of 300. A reply can ask the caller to wait (`backoff`), and the same request should not be sent more than once a minute. | Official: the API's throttle page, plus live calls. Content is under CC BY-SA, so a quoted question keeps its link. Views are views of that question page, not searches. |
| Wikimedia page views API | Monthly readers of any Wikipedia article since July 2015 | Free, no key. Wikimedia's policy asks scripts to send a User-Agent with contact information (an email or a website), and may block ones that do not. | Official: the page views reference and the User-Agent policy, plus live calls. Readers of one article stand in for interest over the year. They are not searches. |
| Google Trends website | Relative interest over time, as a CSV export | Free, by hand | Memory |
| Google Trends API | Five years of scaled interest data | Alpha. Access by application only. | Official: still an application-only alpha on Google's developer page. |
| Common Crawl web graphs | Which hosts and domains link to which | Free download over HTTPS, no account needed. The files are large: the release covering April to June 2026 has 121.1 million domains and 3.9 billion links between them. | Official: Common Crawl's blog post for that release. |

**Not available: a free Google search results API.** Google's Custom Search JSON API is closed to new customers and Google's own overview page gives 2027-01-01 as the date the service ends. Tools that need search results use the agent's own web search, or pages the user pastes.

**Not fetched: Reddit and DuckDuckGo suggestions.** On 2026-12-25 Reddit's robots.txt closed the whole site to automated agents, and DuckDuckGo's closed query addresses below the root, which covers its suggestion address. Tools here do not call either. A user can paste questions they collected by hand.

**Not available: exact Google search volumes.** No free source publishes them. Tools report ranges, relative interest or the user's own impressions, and say which.

### Google's documented rules that the tools rely on

Read on Google's own pages on 2026-12-25. The tools treat these as facts. Every other threshold in a tool is called a rule of thumb.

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

### YouTube

| Source | What it gives | Access | Checked |
|---|---|---|---|
| YouTube Data API v3 | Public data on channels and videos: titles, descriptions, dates, length, views, likes, comments | Free key. Searches have their own allowance: 100 a day. Every other call shares 10,000 units a day, and most reads cost 1 unit. | Official: Google's quota page. Older guides say a search costs 100 of the 10,000 units. That was the earlier rule. |
| `contentDetails.caption` on a video | Whether captions are available for the video | Part of the API above | Official: the field and its two values. This repository reads it as "an uploaded caption track exists". That reading was not confirmed against a live channel. |
| `paidProductPlacementDetails` on a video | Whether the creator declared paid promotion | Part of the API above | Official: the field is in the reference. Whether an API key gets it back for every public video was not confirmed. |
| Caption tracks and their languages | The list of caption tracks for a video | Needs the channel owner's sign-in. An API key is not enough. Costs 50 units a call. | Official |
| YouTube Studio exports | Retention, click rate, traffic sources and revenue for the user's own channel | Free, by hand | Memory |

**Not available: another channel's private numbers.** Click rate, retention, revenue and sponsorship fees are never public.

### Ads, social and communities

| Source | What it gives | Access | Checked |
|---|---|---|---|
| Meta Ad Library website | Ads a page is running now | Free to browse | Memory |
| Meta Ad Library API | Ads by API | Needs a developer account and identity confirmation. Outside political ads, it is reported to return commercial ads only when they reached people in the EU. | Reported. Check Meta's documentation before building. |
| Google Ads Transparency Center | Ads an advertiser runs on Google | Free to browse. No official API is known. | Memory |
| Reddit Data API | Posts, comments and communities | A free tier for non-commercial use is reported at 100 requests a minute with sign-in. Reports disagree on whether new sign-ups are still open. | Reported, with conflicts. Check Reddit's terms before building. |
| Podcast Index API | Podcasts and episodes by search term | Free account with a key and a secret | Reported: the project's documentation and several client libraries agree. No rate limit was found. |

### AI answers

No free API returns what the public versions of ChatGPT, Gemini or Perplexity answer. A tool can only read answers the user collected by hand, or the answer of the one model the agent itself runs on. Both are small samples, and the tools say so.

## Reading list

Books and sites whose ideas the tools use or will use. This is a list to learn from, under the rules at the top of this file.

### Official documentation

| Topic | Where |
|---|---|
| YouTube data | [YouTube Data API reference](https://developers.google.com/youtube/v3/docs) |
| YouTube features and limits | YouTube Help, and the listing limits recorded in [platform-rules.md](youtube/skills/youtube-seo-pack/references/platform-rules.md) |
| How Google Search works | [Google Search Central documentation](https://developers.google.com/search/docs) |
| Search Console limits | [Usage limits](https://developers.google.com/webmaster-tools/limits) |
| Page speed | [PageSpeed Insights API](https://developers.google.com/speed/docs/insights/v5/get-started), [Chrome UX Report API](https://developer.chrome.com/docs/crux/api) |
| Google Trends API | [Alpha access page](https://developers.google.com/search/apis/trends) |
| Bing | [Bing Webmaster Tools API](https://learn.microsoft.com/en-gb/bingwebmaster/) |
| Link graphs | [Common Crawl blog](https://commoncrawl.org/blog) |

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
