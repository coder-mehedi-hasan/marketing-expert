# Roadmap

The aim: a free tool for every job that paid marketing workflow products do, with results as close to the paid ones as free data allows.

This file is the build list. It shows each job, the free tool that does it here, and how far free data can take it. Pick any row marked "Not built" and open an issue to claim it.

## How to read the tables

**Status**

- **Built**: in the repository, with tests.
- **Partly**: an existing tool covers some of the job. The row says what is missing.
- **Not built**: open for anyone.

**Free data**: how close a free version can get to one built on paid data.

- **Full**: the data is public or the user's own. A free tool can do the whole job.
- **Partial**: free data covers the user's own site or account well, and competitors or search volumes less well. The tool must say which numbers are missing.
- **Weak**: the key data has no free source. The tool works from what the user collects by hand, and says so.

The names in the "Free tool here" column are proposals. The notes on free data are a plan: each source is checked again when its tool is built. [SOURCES.md](SOURCES.md) records what was checked and when.

## Where the list comes from

The reference is the public catalog of MarketSplash (marketsplash.com), read on 2026-12-25: 33 paid workflows and a library of 388 skills in 12 groups. Only its public pages were read. The names of its tools tell us which jobs marketers pay for. Every method, script and sentence in this repository is written from scratch. Nothing from that product is copied or downloaded, and [CONTRIBUTING.md](CONTRIBUTING.md) holds every contributor to the same rule.

The list will grow past this one catalog. Any marketing job with a free data source belongs here.

## The 33 workflow jobs

Twenty-three built, 10 open. They are grouped by the data they need, because that decides how close a free version can get. The order to build them in is under [Build order](#build-order): content tools come first.

### 1. Site crawl

The shared crawler, [sitecrawl.py](content/workflows/content-blog-audit/scripts/sitecrawl.py), is built: it is written with Python's standard library and reads any public site, so these can match a paid version. Copy it into a new tool unchanged. One limit applies to all six: the standard library does not run JavaScript, so pages that build their content in the browser are read as empty.

| Job | Free tool here | Status | Free data | What free data can and cannot do |
|---|---|---|---|---|
| Technical SEO audit | [seo-technical-audit](seo/workflows/seo-technical-audit/) | Built | Full | Crawls the site and runs 94 checks on access, links, indexing, sitemaps, page tags, language versions and speed. Each check says whether it rests on Google's documentation or on a rule of thumb. Every finding gets a decision, and the fix list is ordered by the user's own Search Console clicks when an export is given. A second audit shows what was fixed. It does not run JavaScript and crawls from one place. The optional speed test calls the PageSpeed Insights API with a free key; that client was written from the documentation and not yet tried with a key. |
| Redirect chain audit | [seo-redirect-chain-audit](seo/workflows/seo-redirect-chain-audit/) | Built | Full | Follows every redirect hop by hop: from the sitemaps and internal links of a crawl, and from the lists the user gives (a migration map, old addresses, Search Console exports, campaign landing pages). 23 findings in four kinds: broken (loops, error ends, more than 10 hops, no usable target, https back to http), longer or weaker than needed (two hops or more, temporary redirects, refresh and script redirects, lost campaign parameters), a final page that may not fit (many addresses to one page, a page that is noindex or names another canonical), and the site's own links, sitemap entries and tags that still point at redirects. Each says what it rests on. It tests whether campaign parameters survive, checks a migration map row by row, and writes a redirect map, a list of addresses that need a target from the owner, and after the changes a comparison with the last audit. A paid version adds old addresses that other sites link to, from a paid index of links. Here they come from the owner's own Search Console exports. No figure for what a redirect costs in search is given, because no official page gives one. |
| Internal linking plan | [seo-internal-linking-plan](seo/workflows/seo-internal-linking-plan/) | Built | Full | Crawls the site and counts, for every page, the pages that link to it from their text and from the template. Names the pages that need links, each with what the reason rests on: no link at all and generic link words are documented by Google, position 4 to 20 with fewer links than the median and more than three clicks from the start page are rules of thumb. Addresses from the user's exports and lists are read too, because a crawl cannot find a page that nothing links to. For each page it finds sentences on other pages that hold the words people search with, from the user's Search Console exports, or the page's name. Every link gets a decision, and the script checks each sentence against the page. A second run shows which links were added. It works out no link score, sees no link that a script adds in the browser, and has rankings only from the user's own exports. |
| llms.txt builder | [seo-llms-txt-builder](seo/workflows/seo-llms-txt-builder/) | Built | Full | Crawls the site and leaves out what does not belong in the file: sign-in and search pages, job posts, listings, other languages, thin and duplicate pages, pages marked noindex, and what the owner names. Proposes up to 60 pages in sections and 20 more, in an order that rests on the site's own links, the sitemap and, with a Search Console export, on clicks. The agent writes one line for each page from the page's text, and the last step refuses a line whose figures the page does not hold. Finds Markdown copies of pages and links them. Checks a file that exists: 39 findings on how it is served, its format and its links, each with what it rests on (the proposal at llmstxt.org, a fact read from the site, or this tool's choice). Writes `llms.txt`, an optional `llms-full.txt`, a sheet with every page, a comparison with the live file and, on a later run, what changed on the site. A paid version orders the pages partly by search traffic from a paid source. Here the order comes from the site's links and the owner's own export. It promises no citation and no ranking: llms.txt is a proposal, Google Search does not use it, and no operator page that was read says that its assistant reads the file of other sites. |
| Landing page audit | [conversion-landing-page-audit](conversion/workflows/conversion-landing-page-audit/) | Built | Full | Reads one to five named pages closely, for the visitor: what the top says, every call to action and whether its target works, the proof, every form field, the match with the ad or email that sent the visitor, and the speed. 53 checks, each marked as documented (Google, web.dev or WCAG 2.2), as a fact read from the page, or as a rule of thumb. The first screen is an estimate from the HTML until the agent looks at the page in a browser, with a script the tool brings. Paid versions rent a rendering service for that step. Conversion rates come only from the user's own counts, with the range that fits them. No score and no forecast. |
| Site audit for AI answer engines | [ai-visibility-site-audit](ai-visibility/workflows/ai-visibility-site-audit/) | Built | Full | Reads robots.txt for 24 crawler names of 11 operators, sorted by what each is for (search, a fetch a user asked for, training), and holds the result against what the owner wants. Then 39 checks: tags that limit how a page may be used, text that only a script adds, structured data that says something else than the page, the owner's facts, and passages that make no sense on their own, which the agent judges and rewrites. Each check says what it rests on: an operator's own page, a fact read from the site, a rule of thumb, or a choice of this tool. What the real crawlers got shows only in the owner's server log, which the tool reads when it is given. It never asks for a page under another crawler's name. A paid version rents a rendering service. Here the agent looks at pages in a browser, with a script the tool brings. Whether AI tools cite the site is a different job: see group 5. |

### 2. The user's own search data

Search Console shows clicks and queries for the user's own site at no cost. No free source shows a competitor's traffic or exact Google search volumes, so every tool in this group says which numbers it lacks.

| Job | Free tool here | Status | Free data | What free data can and cannot do |
|---|---|---|---|---|
| Blog audit | [content-blog-audit](content/workflows/content-blog-audit/) | Built | Partial | Joins a crawl of the blog with the Search Console export and gives every post one decision: keep, refresh, expand, retitle, merge, remove or review. Finds posts losing clicks, thin and old posts, near-duplicates and posts competing for one query. No search volumes, and links from other sites only when the user adds the linked pages export. |
| Content refresh plan | [content-refresh-plan](content/workflows/content-refresh-plan/) | Built | Partial | Compares two periods of the Search Console export, and last year when given, says what happened to each falling page (lost position, fewer searches, fewer clicks in the same place, gone, or a slow fade over the year), reads the pages and writes one brief per page plus a schedule. No rival pages, no search volumes, no forecast. |
| Keyword research | [seo-keyword-research](seo/workflows/seo-keyword-research/) | Built | Partial | Collects searches from Google's suggestions, the user's Search Console and Bing exports, a Google Trends download and the user's own lists, and maps them to the site's pages: one main keyword per page, and a brief for each page worth the work. Monthly search figures come only from the user's own Keyword Planner download, rounded as Google gives them, and are never added or invented. No difficulty score, because that rests on link data nobody gives away. It shows the site's footing and the page Google already lists instead. |
| Topic cluster map | [seo-topic-cluster-map](seo/workflows/seo-topic-cluster-map/) | Built | Partial | Groups a keyword list into clusters and topics by the words of the searches, and checks each cluster against the site: the page Google shows, the position, and the links between the pages. Paid tools group by the results pages of every search, bought in bulk. No free, official source gives those to a new user, so this tool names the pairs where the answer is open, a person or an agent writes down those results pages, and it compares them. Each cluster gets a decision, each topic a hub page, and the links to add are listed. Same volume limit as keyword research. |
| Topic research plan | [content-topic-research-plan](content/workflows/content-topic-research-plan/) | Built | Partial | Collects the questions people ask from Google's search suggestions, Stack Exchange, the user's own support and sales questions and their Search Console queries. Groups them into topics, compares each with the pages the site already has, and writes one brief per topic plus a schedule. No search volumes and no difficulty scores: it shows where each question was seen instead. |
| Content gap analysis | [content-gap-analysis](content/workflows/content-gap-analysis/) | Built | Partial | Reads up to five rival sites from their sitemaps and public pages, slowly and within their robots.txt, groups their pages into topics, and checks what the user's site has on each. Lists what only the user has, and writes one brief per chosen topic plus a schedule. It shows what rivals published, not what they rank for or how much traffic they get: no free source shows either. |
| Social content calendar | [social-content-calendar](social/workflows/social-content-calendar/) | Built | Full | Plans and writes a month of posts for any network from the user's own dates, pages, themes and weekly capacity. Reads each network's export of past posts and shows what did clearly better or worse than the user's own usual post. Checks every text against the limit its network publishes, and compares the plan with what went out. It has no figures from other accounts, names no best time to post, and publishes nothing. |

### 3. Public web research

These work from what anyone can open. Most read public pages themselves. The review mining report and the positioning evidence report read only files the user brings, and the competitor ad teardown reads no ad library: it takes what a person or the agent's browser saved. There is no free search results API (see [SOURCES.md](SOURCES.md)), so steps that need a search use the agent's own web search, or pages the user pastes.

| Job | Free tool here | Status | Free data | What free data can and cannot do |
|---|---|---|---|---|
| Competitor teardown | [research-competitor-teardown](research/workflows/research-competitor-teardown/) | Built | Partial | Reads the home page of one to five rivals and up to nine pages each links to (pricing, product, customers, comparison, integrations, changelog, careers, about), twenty a site with the pages the user names, within robots.txt, two seconds between requests. The agent writes one line for each statement, one row for each release and one for each open role, and the script refuses a quote, a title, a date or a place that the named line of the page does not hold. Quotes and the agent's conclusions are kept apart, and a conclusion rests on quote lines, counts and signals. It counts releases by time and theme and roles by team and place, fires nine signals that each say what they rest on, sets the user's own site beside the rivals, and ties up to ten moves to the lines behind them. A later run lists what changed. One paid version whose product page was read says that it reads the pages as a visitor from a country picked from a list, and that it reads Google's results and reviews with their ratings. Here the HTML is read from one place, a page that a script draws is stored from the agent's browser or pasted by a person, reviews come in only as text the user pastes, and no search results are read. It reads a changelog and job posts, which that product page does not name. Revenue, traffic, headcount, ad spend, funding and market share are never estimated. No score, no forecast, and no legal check. |
| Pricing page benchmark | [research-pricing-page-benchmark](research/workflows/research-pricing-page-benchmark/) | Built | Full | Reads the user's pricing page and those of two to five rivals, eight at most: one page a site, within robots.txt, two seconds between requests. The agent writes one row for each plan in each billing view, and the script refuses a row whose plan name, price, limit or term the page does not hold. It works out the yearly saving from the two listed prices and sets it beside the saving the page states, lines up limits under one label, and compares entry prices only in the same currency, unit and billing view. 24 findings: 11 on what the user's page leaves out and 13 on where it differs from most rivals, each with its counts and what it rests on. Up to ten moves, each tied to the rows or findings behind it. A later run lists the prices, limits and plans that changed. A paid version opens each page in a real browser as a visitor from a country the user picks, and flips the billing switch itself. Here the HTML is read, and a price that a script draws or a second billing view is stored from the agent's browser or pasted by a person, for one country. It converts no price, estimates no hidden price, names no right price and is no legal check. |
| Competitor ad teardown | [ads-competitor-ad-teardown](ads/workflows/ads-competitor-ad-teardown/) | Built | Partial | Works from what a person, or for Google's Ads Transparency Center the agent's browser, saw in a public ad library and saved as text or HTML. The script opens no library: Meta's, LinkedIn's and TikTok's are closed to tools by robots.txt. Meta's API needs a token, and TikTok's an application and a key. The agent writes one row for each ad, and the script refuses a row whose headline, body, button, offer, date or address the saved text does not hold. It counts the days each ad has run from the library's own dates, what each advertiser repeats and where the user's ads differ from most rivals: 23 findings, each with its counts and what it rests on. An optional step reads the landing pages on the advertiser's own site, within robots.txt, and says whether a page holds the figures its ad names. Up to ten moves, each tied to the ads or findings behind it. A later run lists what is new, changed or no longer seen. The one paid product page that was read names up to 120 Google search ads for each company from the last 30 days, and does not say how the libraries are read. Here a run holds what somebody saw: one moment, one country, as far as they scrolled, and no search terms. No page read names spend or results for an ordinary ad. Some libraries publish reach or a number of recipients for certain places, and that is copied as shown. The tool estimates none of them. |
| Rival content tracker | [content-rival-tracker](content/workflows/content-rival-tracker/) | Built | Full | Keeps a folder between runs and takes a snapshot of what up to ten rival sites list in their sitemaps and feeds, slowly and within their robots.txt. Two snapshots compared show what each rival published, changed and removed, the themes several of them wrote on, and how often each publishes. Decisions (act, watch, ignore) are remembered for the next look. It shows what rivals published, not traffic, rankings, shares or links: no free source shows those. |
| Review mining report | [research-review-mining](research/workflows/research-review-mining/) | Built | Partial | Reads review files the user brings: an export of the user's own account (Google Play Console's monthly CSV was read with its 16 columns), a sheet, a JSON file, or text that a person copied by hand, which is checked line by line against the untouched copy. It reads no review site. Nine review sites and app stores were checked: none says that a tool may read its review pages, G2, Trustpilot and Yelp forbid it in their terms, Google's and Apple's terms bar automated access in narrower words, and for three sites the terms could not be read. The agent codes each review into praise, complaint, wish, comparison and switch, each with a theme and a quote, and the script refuses a quote that the stored review does not hold word for word. A review counts once for a theme, a share is shown only from 20 coded reviews, and a difference between the own product and a rival is tested with Fisher's exact test at the 5% line, with the number of pairs tested printed beside it. Names are never stored. Missing against a paid report: it collects up to 110 reviews a product from three review sites by itself, and this tool collects nothing. |
| Positioning evidence report | [brand-positioning-evidence](brand/workflows/brand-positioning-evidence/) | Built | Partial | Sets the customer words that the user brings beside the claims of pages, theme by theme. The customer side is a run of the review mining report and notes of interviews, sales calls, support threads and survey answers, as text files. The claim side is a run of the competitor teardown, a page that a person pasted, or a draft. The tool reads no web page and sends no request. The agent names the themes and sorts both sides, and the script refuses a quote that the stored note or the page line does not hold word for word, and a quote from the own side's part of a transcript. A theme is marked `backed` when 3 or more sources say it in their own words: that line is the tool's own, and the one official US page that was read on a basis for claims names no number of customers. A salesperson's account of a call counts apart and in no mark. Names of a list, email addresses and phone numbers are replaced in the stored copies, and a name that nobody listed stays. Missing against a paid report: that one reads the sites by itself and takes the buyers' side from searches, the questions Google shows and public forums, and this tool has none of that. |
| Podcast guest shortlist | [outreach-podcast-shortlist](outreach/workflows/outreach-podcast-shortlist/) | Built | Full | Finds shows through the free Podcast Index API, with the terms, exact titles and names the user gives, and reads feeds the user gives with no key. For each show it counts from the latest 20 episodes: the date of the last one, the gap between episodes, the episodes that name a guest by tag, by title or by words, and the episodes with a subject word. It reads up to three pages of a show's own site for its words on guests and contact, within robots.txt. The agent decides which shows fit, and the script refuses a guest, a quote, an address or a number that the stored text does not hold. No source read for this tool gives how many people listen. Free data also holds no email that the show does not publish, and does not say whether a show is open to pitches when the show does not say so. The tool estimates none of these. Missing against a paid service: one of this kind may look up host and contact emails, write a question for the host and a first note, and search a library of its own, and this tool does none of the three. At most 120 calls to the index in one run, which is the tool's own choice. |
| Outreach prospect pack | [outreach-prospect-pack](outreach/workflows/outreach-prospect-pack/) | Built | Partial | Reads the home page of 1 to 25 sites the user names and at most eleven more pages each links to (the pages for contributors, contact, press, advertising and about, the listing page, the feed and up to three articles on the subject), fifteen a site with the pages the user names, within robots.txt, two seconds between requests. The agent writes one row for each route, writer and article and one line for each statement, and the script refuses a quote that the named line does not hold and an address that the tool did not list for that site. Addresses are kept only from the pages where a site says how to reach it, and are masked on articles, listing pages and in feeds. Thirteen signals each say what they rest on, and every pack ends in a verdict of pitch, hold or drop that rests on rows. A later run lists what changed. Partial, because it finds no prospects and gives no verified contact details: the user names the sites, and the pack holds only what each site publishes for contact and says where nothing was found. No address is guessed, no page behind a sign-in is read, nothing is sent, and it is no legal check. |
| Plan to get onto "best of" lists | `outreach-listicle-plan` | Not built | Partial | List pages found with the agent's own web search, or pasted by the user. |
| Google Ads campaign plan | `ads-google-campaign-plan` | Not built | Partial | Structure, match types, negatives and ad copy from the user's own account exports. Bid and volume figures need a Google Ads account. |

### 4. Reddit

Reddit's help pages were read on 2026-12-30. The Responsible Builder Policy covers developers, moderators, researchers and apps that reach or use Reddit's services, with automation or without. It names bots and AI agents as apps, and asks for Reddit's explicit approval before reaching any Reddit data through those services. The rule on breaking the site lists scraping without an authorised agreement among the things that may break it. The Data API is for approved developers: its free access has a limit of 100 queries a minute for each OAuth client id, none of the developer tools may be used for commercial purposes without Reddit's permission, and any use by or for a business counts as commercial. So no tool in this group opens Reddit, uses the API or sends an agent's browser there. A person looks, and brings what they read. The User Agreement, the Data API Terms and the Developer Terms could not be read, so the tools take the strictest reading of what was read. The record is in [SOURCES.md](SOURCES.md#what-is-documented-about-reddit).

| Job | Free tool here | Status | Free data | What free data can and cannot do |
|---|---|---|---|---|
| Reddit listening report | [reddit-listening-report](reddit/workflows/reddit-listening-report/) | Built | Weak | Reads the threads a person brings as files: notes in their own words, passages copied by hand, or text held with a permission that the user names. It opens nothing on Reddit. Two routes were left out after Reddit's help pages were read. The Data API with the user's own credentials, because it is for approved developers, and none of Reddit's developer tools may be used for commercial purposes without Reddit's permission, where any use by or for a business counts as commercial. And the agent's own browser, because Reddit's builder policy names AI agents as apps and asks for approval before an app reaches Reddit data through its services. Whether a person may copy passages by hand for a company's own research is not settled by the pages that were read: the tool shows what they say, records the user's own decision and prints it. The agent codes each post and comment into problem, question, wish, praise, complaint and advice, each with a theme and a quote, and the script refuses a quote that the stored text does not hold word for word. Lines and columns that name a writer are not stored, a share is shown only from 20 coded threads, and `forget` removes a thread or every stored text. Weak, because no free source lets a tool collect threads: the tool works from what a person brings by hand, and every report says that the threads are no sample. Missing against a paid report: that one finds the threads by itself, and its page speaks of up to 100 threads read with up to 100 comments each. This tool finds none. |
| Reddit thread opportunities | `reddit-thread-opportunities` | Not built | Partial | Threads that a person found and brought, where a useful answer is still missing. It is meant to read the listening report's `threads.csv` and `points.csv`. Each community may set its own rules, so they come from the community's page, opened by a person. No rule of Reddit's that was read gives a figure for how much self-promotion is allowed: one of ten submissions stands only in the users' Reddiquette, as a rule of thumb. A person posts, never a program. |
| Subreddit map | `reddit-subreddit-map` | Not built | Weak | Communities where the audience talks. No free source was found that a tool may read for member counts and activity. Reddit Pro's Trends shows an eligible business the communities that talk about its keywords, with their member count and the count of mentions, and its page bars downloading that information, by hand or by tool. So the tool can only take what a person reads and writes down. |
| Reddit AI citation report | `reddit-ai-citation-report` | Not built | Weak | Which threads AI tools cite cannot be measured for free. It needs nothing from Reddit: it counts the Reddit links in AI answers that the user pastes. Same method as group 5. |

### 5. AI answers

No free API returns what ChatGPT, Gemini or Perplexity say to the public. The free method: the user runs a fixed set of prompts by hand and pastes the answers, and the tool counts mentions, facts and cited sources. It is slower than a paid tracker and covers fewer prompts.

| Job | Free tool here | Status | Free data | What free data can and cannot do |
|---|---|---|---|---|
| AI prompt set | `ai-visibility-prompt-set` | Not built | Full | Writes the prompts from customer questions, Search Console queries and sales notes. Needs no outside data. |
| AI visibility audit | `ai-visibility-audit` | Not built | Weak | Counts brand mentions and citations in pasted answers. |
| AI brand facts audit | `ai-visibility-brand-facts` | Not built | Weak | Checks pasted answers against a fact sheet the user supplies. |
| Citation gap analysis | `ai-visibility-citation-gap` | Not built | Weak | Lists the sources AI answers cite for competitors and not for the user, from pasted answers. |

### 6. Links

| Job | Free tool here | Status | Free data | What free data can and cannot do |
|---|---|---|---|---|
| Backlink gap report | `seo-backlink-gap` | Not built | Weak | No free index matches the paid link indexes. Common Crawl publishes a free graph of which domains link to which, so a free version can list domains that link to competitors and not to the user. It cannot show pages, anchor text or link quality. Bing Webmaster Tools adds link data for the user's own verified site. |

### 7. YouTube

| Job | Free tool here | Status | Free data | What free data can and cannot do |
|---|---|---|---|---|
| YouTube topic plan | [youtube-topic-plan](youtube/workflows/youtube-topic-plan/) | Built | Partial | YouTube publishes no search volumes. Demand is read from the views of the videos that rank. |

## YouTube and video

The reference catalog has 18 video skills and two more YouTube skills filed under research. Six of the 18 are covered here, and both of the research ones.

| Job | Free tool here | Status |
|---|---|---|
| Topics that did unusually well on several small channels | [youtube-outlier-topic-finder](youtube/workflows/youtube-outlier-topic-finder/) | Built |
| Where a channel's videos repeat themselves | [youtube-repetition-audit](youtube/skills/youtube-repetition-audit/) | Built |
| Which kinds of brands sponsor channels in a niche | [youtube-sponsorship-tracker](youtube/workflows/youtube-sponsorship-tracker/) | Built |
| Which published videos have no captions | [youtube-caption-audit](youtube/workflows/youtube-caption-audit/) | Built |
| Competitor channels compared | [youtube-competitor-channel-audit](youtube/workflows/youtube-competitor-channel-audit/) | Built |
| Titles, descriptions and chapters for search | [youtube-seo-pack](youtube/skills/youtube-seo-pack/) | Built |
| Where viewers stop watching | [youtube-retention-analysis](youtube/skills/youtube-retention-analysis/) | Built |
| Video scripts | [youtube-script-writer](youtube/skills/youtube-script-writer/), [youtube-hook-writer](youtube/skills/youtube-hook-writer/) | Built |

Not built, all planning jobs that need no outside data:

| Job | Proposed name |
|---|---|
| Check what a video says with the sound off | `video-sound-off-check` |
| Plan dubbing, language by language | `video-dubbing-plan` |
| Split next month's videos between LinkedIn and YouTube | `video-b2b-channel-split` |
| Scene plan for an explainer video | `video-explainer-plan` |
| Review and sign-off process tied to the published file | `video-approval-process` |
| Split a budget between making videos and promoting them | `video-distribution-budget` |
| Turn an edit you like into a reusable template guide | `video-edit-template` |
| Decide which videos suit an AI avatar | `video-ai-avatar-fit` |
| Split a budget between AI and human creators | `video-ai-creator-budget` |
| Keep shots consistent across an AI-made product ad | `video-ai-continuity-plan` |
| Decide which product shots need real footage | `video-real-footage-plan` |
| Choose a video model for each shot, with costs | `video-generation-cost-plan` |

This repository also has four YouTube tools with no counterpart in the reference catalog: the [channel strategy brief](youtube/skills/youtube-channel-strategy-brief/), the [title writer](youtube/skills/youtube-title-writer/), the [thumbnail brief](youtube/skills/youtube-thumbnail-brief/) and the [hook writer](youtube/skills/youtube-hook-writer/). More YouTube needs are listed in [youtube/NEEDS.md](youtube/NEEDS.md).

## The 12 skill groups

The reference library's 388 skills, by group, and where the same jobs will live here. The skills are not listed one by one: each area gets its own `NEEDS.md`, written from marketers' real needs, as [youtube/NEEDS.md](youtube/NEEDS.md) and [facebook/NEEDS.md](facebook/NEEDS.md) were.

| Group | Skills in the reference | Folder here | Built here |
|---|---|---|---|
| Analytics | 79 | `analytics/` | 0 |
| Research | 47 | `research/` | 3 workflows (the pricing page benchmark, the competitor teardown and the review mining report). Two YouTube research tools live in `youtube/` |
| Outreach | 37 | `outreach/` | 2 workflows (the podcast shortlist and the prospect pack) |
| Conversion | 33 | `conversion/` | 1 workflow (the landing page audit) |
| Content | 29 | `content/` | 5 workflows (the blog audit, the content refresh plan, the topic research plan, the content gap analysis and the rival content tracker) |
| Ads | 28 | `ads/` | 1 workflow (the competitor ad teardown) |
| AI visibility | 27 | `ai-visibility/` | 1 workflow (the site audit for AI answer engines) |
| SEO | 25 | `seo/` | 6 workflows (the technical SEO audit, keyword research, the topic cluster map, the internal linking plan, the redirect chain audit and the llms.txt builder) |
| Brand | 25 | `brand/` | 1 workflow (the positioning evidence report) |
| Email | 21 | `email/` | 0 |
| Social | 19 | `facebook/`, `social/` | 1 workflow (the social content calendar, in `social/`). 80 Facebook needs mapped |
| Video | 18 | `youtube/`, `video/` | 6 covered, 12 open |

## Build order

Content comes first. The content tools are the ones a marketer uses every week, so they are built before the technical ones.

1. **Content tools.** In this order: blog audit (built), content refresh plan (built), topic research plan (built), content gap analysis (built), rival content tracker (built), social content calendar (built). All six are done. The blog audit brought two parts that the later tools reuse: the site crawler (`sitecrawl.py`) that reads the posts, and the reader for Search Console exports (`gscexport.py`).
2. **Site crawl group.** The technical SEO audit (built), the internal linking plan (built), the landing page audit (built), the site audit for AI answer engines (built), the redirect chain audit (built) and the llms.txt builder (built). The group is done. They run on the same crawler, and free data matches paid data.
3. **The rest of the own search data group.** Keyword research (built) and the topic cluster map (built). The group is done.
4. **Public web research group.** The pricing page benchmark (built), the competitor teardown (built), the review mining report (built), the competitor ad teardown (built), the positioning evidence report (built), the podcast guest shortlist (built) and the outreach prospect pack (built) are done. Each tool stands alone, so several people can build at once.
5. **Reddit group.** The Reddit listening report (built) is done. Reddit's help pages on access were read on 2026-12-30, and the record is in [SOURCES.md](SOURCES.md#what-is-documented-about-reddit). The thread opportunities, the subreddit map and the AI citation report are open. They build on the same record: a person looks on Reddit, and no tool opens it.
6. **AI answers group.** Start with the prompt set, which needs no data.
7. **Backlink gap report**, last: the most work for the weakest data.

## Claim an item

1. Open an issue named after the tool, so two people do not build the same one.
2. Read [CONTRIBUTING.md](CONTRIBUTING.md) and copy the layout of an existing tool.
3. Check the tool's free data sources against their official pages, and record the date in [SOURCES.md](SOURCES.md).
4. Send a pull request that changes the row's status here.
