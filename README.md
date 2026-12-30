# marketing-expert

Free, open-source marketing skills and workflows for AI agents. Each one packages how an experienced marketer does a job, so an agent can do it the same way every time.

Everything here is free to use, runs on free data sources, and is original work under the MIT license.

The aim is a free tool for every job that paid marketing workflow products do. [ROADMAP.md](ROADMAP.md) is the build list, and [SOURCES.md](SOURCES.md) lists the free data sources and the reading behind the tools.

## What is here

| Area | Built | Mapped |
|---|---|---|
| [Content](content/) | 5 workflows | The content list is built |
| [Social](social/) | 1 workflow | [What comes next](ROADMAP.md#build-order) |
| [SEO](seo/) | 6 workflows | [1 more SEO job](ROADMAP.md) |
| [Conversion](conversion/) | 1 workflow | [What comes next](ROADMAP.md#build-order) |
| [AI visibility](ai-visibility/) | 1 workflow | [4 more jobs](ROADMAP.md#5-ai-answers) |
| [Research](research/) | 3 workflows | The research list is built |
| [Ads](ads/) | 2 workflows | All ads jobs of the roadmap are built |
| [YouTube](youtube/) | 5 workflows, 8 skills | [81 needs](youtube/NEEDS.md) |
| [Facebook](facebook/) | Not started | [80 needs](facebook/NEEDS.md) |
| [Brand](brand/) | 1 workflow | The brand list is built |
| [Outreach](outreach/) | 3 workflows | All three outreach jobs of the roadmap are built |
| [Reddit](reddit/) | 2 workflows | [2 more Reddit jobs](ROADMAP.md#4-reddit) |

**Skill**: expert method for one job, such as writing titles or reading a retention curve. A folder with a `SKILL.md` and, where useful, reference notes and a helper script.

**Workflow**: a skill that also collects data. Scripts gather and count, the agent judges, and you get finished files: a report, a sheet and briefs.

## The content pack

| Name | Type | What you get |
|---|---|---|
| [content-blog-audit](content/workflows/content-blog-audit/) | Workflow | Every blog post with its facts, its search traffic and one decision: keep, refresh, expand, retitle, merge or remove |
| [content-refresh-plan](content/workflows/content-refresh-plan/) | Workflow | The pages that lost search clicks or sit just short of the top, what happened to each, one brief per page for the writer, and a week-by-week schedule |
| [content-topic-research-plan](content/workflows/content-topic-research-plan/) | Workflow | What to write next: the questions people ask about your subject, grouped into topics, checked against the pages you already have, with one brief per topic and a schedule |
| [content-gap-analysis](content/workflows/content-gap-analysis/) | Workflow | What rival sites have published that your site has not: their pages grouped into topics, checked against yours, with what only you have, one brief per chosen topic and a schedule |
| [content-rival-tracker](content/workflows/content-rival-tracker/) | Workflow | What rival sites published, changed and removed since your last look, the themes several of them wrote on, how often each publishes, and a one-page digest with what to act on, watch or ignore |

Content tools were built first. Details are in the [content catalog](content/README.md), and what comes next is in the [build order](ROADMAP.md#build-order).

## The social pack

| Name | Type | What you get |
|---|---|---|
| [social-content-calendar](social/workflows/social-content-calendar/) | Workflow | A month of posts for any network, each one written and dated, from your own dates, pages, themes and past results. With a sheet for whoever posts, a list of pictures and videos to make, a calendar file, and a check after the month of what went out |

It takes the run folders of the content tools and turns their pages into posts. Details are in the [social catalog](social/README.md).

## The SEO pack

| Name | Type | What you get |
|---|---|---|
| [seo-technical-audit](seo/workflows/seo-technical-audit/) | Workflow | A crawl of your site and 94 technical checks, each marked as documented by Google or as a rule of thumb. Every finding gets a decision: fix, on purpose, ask or later. You get a short fix list in order, every address behind it, and after the fixes a comparison with the last audit |
| [seo-keyword-research](seo/workflows/seo-keyword-research/) | Workflow | The searches around your subject, each with every free figure beside the name of its source: Google's own monthly figure when you download it from Keyword Planner, and your position, clicks and the page Google shows, from Search Console. Grouped into families, checked against your pages, and ending in a keyword map with one main keyword per page and a brief for each page worth the work. No invented volumes and no made-up difficulty score |
| [seo-topic-cluster-map](seo/workflows/seo-topic-cluster-map/) | Workflow | A keyword list turned into topics, with one page for each group of searches. Shows which groups your site covers, which page Google shows for each, and which pairs may be one page under two names. For those you write down the results pages, and it compares them. Ends in a decision for every group (new page, improve, keep, merge, later or skip), a hub page for each topic, the links to add between the pages, and a diagram |
| [seo-internal-linking-plan](seo/workflows/seo-internal-linking-plan/) | Workflow | The internal links your site should add, down to the sentence. Reads the whole site, counts the links to every page from the text and from menus, and names the pages that need links: pages nothing links to, pages that rank 4 to 20 with few links, pages many clicks from the start page, and pages linked only with words like "read more". For each one it finds the page, the sentence and the words to link. Ends in a link sheet an editor works down row by row, a list of existing links to fix, and after the work a check of which links were added. No made-up link score |
| [seo-redirect-chain-audit](seo/workflows/seo-redirect-chain-audit/) | Workflow | Where every old address of your site leads today, hop by hop. It follows each redirect from your sitemaps, your internal links and the lists you give it: a migration map, old addresses, Search Console exports, campaign landing pages. It names what is broken (loops, chains that end in an error, chains longer than a crawler follows, redirects with no usable target, chains that drop from https to http) and what is weaker than it has to be (two hops or more, temporary redirects, refresh tags, script redirects). 23 findings, each marked with what it rests on: a page of Google, Bing or a standard, a fact read from the site, a rule of thumb, or a choice of this tool. It also tests whether campaign parameters survive a redirect, names an ad address that fails once it carries them, and checks a migration map against the server. You get a redirect map a developer can carry out, a list of addresses that need a target from you, and the links, sitemap entries and tags to update. No figure for ranking lost in a redirect, because no official page gives one |
| [seo-llms-txt-builder](seo/workflows/seo-llms-txt-builder/) | Workflow | An `llms.txt` for your site: a short Markdown file that says what the site is and lists its most useful pages, each with one plain line. The tool reads the site, proposes which pages to list and in which sections, and gives the agent the text of each page, so that every line is written from the page and its figures are checked against it. It also checks a file you already have: 39 findings on how it is served, its format and its links, each marked with what it rests on. You get the file, an optional `llms-full.txt`, a sheet with every page and why it is in or out, a comparison with the file that is live today, and a report. It says first what the file cannot do: llms.txt is a proposal, Google Search does not use it, and no operator page that was read says that its assistant reads the file of other sites. No promise of citations or rankings |

All six run on the same crawler as the content tools. Details are in the [SEO catalog](seo/README.md).

## The conversion pack

| Name | Type | What you get |
|---|---|---|
| [conversion-landing-page-audit](conversion/workflows/conversion-landing-page-audit/) | Workflow | One to five pages read closely, for the visitor: what the first screen says, every call to action and whether it works, the proof, every form field, the match with the ad or email that sent the visitor, and the speed. 53 checks, each marked as documented, as a fact read from the page, or as a rule of thumb. You get the fixes in order, a sheet with every check, three rewrites for each headline or button whose wording failed, and an honest reading of your own conversion counts. No score and no forecast |

It reads the pages you name and nothing else. Details are in the [conversion catalog](conversion/README.md).

## The AI visibility pack

| Name | Type | What you get |
|---|---|---|
| [ai-visibility-site-audit](ai-visibility/workflows/ai-visibility-site-audit/) | Workflow | Whether the AI answer engines may read your site, and whether they find on it what an answer needs. robots.txt is read for 24 crawler names of 11 operators, sorted by what each is for (search, a page a user asked for, training) and held against what you want. Then the tags that limit how a page may be used, the text that only a script adds, markup that says something else than the page, your own facts that stand nowhere, and passages that make no sense on their own. 39 checks, each marked with what it rests on: an operator's own page (27 of them), a fact read from the site, a rule of thumb, or a choice of this tool. You get the fixes in order, a sheet with one row for each crawler, a sheet of every page, and new wording for passages that failed. No score, no forecast, and no request under another crawler's name |

It asks no AI tool anything. Whether they cite you is a different job, in [group 5 of the roadmap](ROADMAP.md#5-ai-answers). Details are in the [AI visibility catalog](ai-visibility/README.md).

## The research pack

| Name | Type | What you get |
|---|---|---|
| [research-pricing-page-benchmark](research/workflows/research-pricing-page-benchmark/) | Workflow | Your pricing page beside those of two to five rivals: every plan and add-on in both billing views, the yearly saving worked out from the two listed prices, the limits lined up, free plans, trials, units and what each page puts first. Every plan name, price, limit and term in the sheet is checked against the text of its page, and a row that the page does not hold is refused. 24 findings say what your own page leaves out and where it differs from most rivals, each with its counts, and up to ten moves are tied to the rows they rest on. A later run lists the prices, limits and plans that changed. Prices are never converted and never estimated. No recommended price, no score and no forecast |
| [research-competitor-teardown](research/workflows/research-competitor-teardown/) | Workflow | One rival, or up to five, torn down from their own public pages: what each claims and to whom, what it shows as proof, what it sells and how it packages it, what it announced month by month, which roles it advertises team by team, what that adds up to, and up to ten moves of your own. Every quote names its page, its line and the words that stand there, and a quote that the page does not hold is refused. The agent's conclusions are kept apart from the quotes and name the lines and counts they rest on. Two sites or more stand side by side, and with your own site in the run it shows where a rival names you. A later run lists what changed. Revenue, traffic, headcount, ad spend, funding and market share are never estimated. No score and no forecast |
| [research-review-mining](research/workflows/research-review-mining/) | Workflow | What customers say in the reviews of your product and of up to five rivals, in their own words and with counts: what they praise, fault and wish for theme by theme, what they compare you with and which side each comparison favours, and who switched from what to what, with the reason when the review gives one. You bring the reviews as files: an export of your own account, a sheet, or text that a person copied by hand. The tool asks no site for anything. The agent reads and codes every review, and the script refuses a quote that does not stand word for word in the stored review. Reviewers' names are never stored. A share is shown only from 20 coded reviews on, a difference between your product and a rival is marked clear only when Fisher's exact test passes the 5% line, and every report says what that test assumes and how many pairs were tested. Up to ten moves, each tied to the counts behind it. A later run carries the coding over and shows what changed. No score, no sentiment number, no invented review and no rewritten one |

The benchmark and the teardown read public pages and obey robots.txt. The review mining report reads only the files you give it. Details are in the [research catalog](research/README.md).

## The ads pack

| Name | Type | What you get |
|---|---|---|
| [ads-competitor-ad-teardown](ads/workflows/ads-competitor-ad-teardown/) | Workflow | The ads that one to five rivals run, in one sheet: the words of each ad, its offer, button, format, dates, the days it has run and where it leads. A person, or for Google's Center the agent's browser, looks at the public ad library and saves what it shows. The agent writes one row for each ad, and the script looks up every copied headline, date, offer and address in the saved text and refuses a row that the text does not hold. 23 findings say what each advertiser repeats, where your own ads differ from most rivals and whether a landing page holds what its ad promises, each with its counts. Up to ten moves are tied to the ads they rest on. A later run lists what is new, changed or no longer seen. No spend and no results: no page read for this tool names them for an ordinary ad. Reach only where a library publishes it, copied as shown. Nothing is estimated |
| [ads-google-campaign-plan](ads/workflows/ads-google-campaign-plan/) | Workflow | A Google Ads search campaign that you can type in: campaigns, ad groups, keywords with match types, negative keywords and responsive search ads. It works from files you already have: the search terms report of your account, its keyword, negative keyword and ads tables (or one export from Google Ads Editor in place of those three tables), and a Keyword Planner download if you want volumes and bid ranges. It shows which search terms cost money and brought no conversion, which converting searches are no keyword yet, and which negative keywords block one of your own keywords. The agent decides the structure and writes the ads. The script then counts every line against Google's limits, works out what each negative would have blocked in your own file, and refuses a price or a date in an ad that stands on no saved page and in no claims file. With no account it works from a keyword list and gives no figure at all. No bid, no budget, no forecast, and no check against Google's advertising policies |

The teardown's script opens no ad library. Meta's library is closed to tools, so you open it yourself and save the page. The campaign plan reads files only. It never opens the account, and nobody signs in. Details are in the [ads catalog](ads/README.md).

## The brand pack

| Name | Type | What you get |
|---|---|---|
| [brand-positioning-evidence](brand/workflows/brand-positioning-evidence/) | Workflow | Whether your positioning rests on what customers say. What customers value, in their own words, is set beside what your pages claim and what rivals' pages claim, theme by theme. Each theme gets a mark: backed by customer words, thin, no customer words, or said by customers and claimed by no page of yours. You see where a rival claims the same thing, and what that rival's own customers say about it. You bring the customer words as files: a run of the review mining report, and notes of interviews, sales calls, support threads and survey answers. The claims come from a run of the competitor teardown, from a page that a person pasted, or from a draft that is not published yet. The agent names the themes and sorts both sides, and the script refuses a customer quote that the stored note does not hold word for word, and a quote from your own side's part of a transcript. Names of a list you give, email addresses and phone numbers are replaced in the stored copies, and the notes are sent nowhere by the script. A salesperson's account of a call is counted apart and counts in no mark. There are counts of sources and never a share of customers. Up to ten moves, each tied to the finding, the quote or the page line it rests on. A later run carries the sorting over and shows which marks changed. No score, no positioning statement, no legal check, and no invented quote |

It reads only the files you give it and sends no request. Details are in the [brand catalog](brand/README.md).

## The outreach pack

| Name | Type | What you get |
|---|---|---|
| [outreach-podcast-shortlist](outreach/workflows/outreach-podcast-shortlist/) | Workflow | Podcasts where you could be a guest: for each show when it last published and how often, which recent episodes named a guest and whom, how often your subject comes up, and where the show itself says how to pitch. Every guest, quote and address in the list is looked up in the show's own text, and a row that the text does not hold is refused. It finds shows through the free Podcast Index (free key) or reads the feeds you give it with no key. It writes no pitch, sends nothing, builds no email address and gives no audience size |
| [outreach-prospect-pack](outreach/workflows/outreach-prospect-pack/) | Workflow | One pack for each site you want to write to, made from that site's own public pages: what it is, who writes there on your subject, what it published on it, each way to reach it that it publishes, what it asks of a sender and what it says it does not want, then an angle and a verdict of pitch, hold or drop. Every quote names its page and its line, and a quote or an address that the page does not hold is refused. No address is guessed or built, no page behind a sign-in is read, and nothing is sent. A later run lists what changed. It finds no prospects, and it gives no verified address, no decision maker, no score and no legal check |
| [outreach-listicle-plan](outreach/workflows/outreach-listicle-plan/) | Workflow | A plan to get your product onto the "best of" pages of its category, made from those pages themselves: which products each page lists and in what order, where your product and each rival you named stand on it, what the page says about how it chooses, about money and about suggestions, the date it shows, and each way to ask that the site publishes. Then a verdict for each list (pitch, hold, drop or already listed) and an order for the ones to go for. Every entry, quote, date and address names its page and its line, and one that the page does not hold is refused. It finds no lists by itself, gives no rank in a search engine and no figure for traffic or authority, guesses no address, sends nothing, and is no legal check |

The podcast shortlist reads feeds and up to three pages of a show's own site. The prospect pack reads a few public pages a site. The listicle plan reads the list pages you name and a few pages each links to. All three go slowly and obey robots.txt, and none sends anything. Details are in the [outreach catalog](outreach/README.md).

## The Reddit pack

| Name | Type | What you get |
|---|---|---|
| [reddit-listening-report](reddit/workflows/reddit-listening-report/) | Workflow | What people on Reddit say about a topic, a brand or a problem, from the threads you bring: the themes, how often each comes up as a problem, a question, a wish, praise, a complaint or advice, in how many threads and communities, and what is said about your brand and up to five rivals. You bring the threads as files: your own notes, passages a person copied by hand, or text you hold with a permission. No tool opens Reddit, not the script and not the agent's browser, because Reddit's builder policy asks for its approval before an app reaches Reddit data through its services, and names AI agents as apps. The agent reads and codes every post and comment, and the script refuses a quote that does not stand word for word in the stored text. Lines and columns that name a writer are not stored, and a mention such as `u/name` is stored as `[user]`. A share is shown only from 20 coded threads on. Up to ten moves, each tied to the counts behind it, and none of them is advice on posting. A later run carries the coding over and shows what the new threads say, and `forget` removes a thread or every stored text. No sentiment score, no fetching, no API |
| [reddit-thread-opportunities](reddit/workflows/reddit-thread-opportunities/) | Workflow | Which of the Reddit threads you bring deserve an answer from somebody at your company. You bring the threads, the rules of each community as a person read them, and a file of your company's own facts. Each thread gets one status: ready, one step away with the step named, or not now. The agent judges whether a real question is asked, whether a useful answer is still missing, what the rules say and what the company can add, and copies the passage behind each judgment. The script looks up every passage and refuses the file until each one is found. A thread in a community whose rules nobody brought is never put forward. The tool finds no thread, opens nothing on Reddit, posts nothing and writes no comment: a person gets notes, and writes the answer in their own words |

Both read only the files you give them and send no request. What Reddit's own help pages say about access to its data is in the [Reddit catalog](reddit/README.md).

## The YouTube pack

| Name | Type | What you get |
|---|---|---|
| [youtube-topic-plan](youtube/workflows/youtube-topic-plan/) | Workflow | The videos worth making next, with a report, a sheet and up to ten briefs |
| [youtube-competitor-channel-audit](youtube/workflows/youtube-competitor-channel-audit/) | Workflow | What works for competing channels, and the moves to make |
| [youtube-outlier-topic-finder](youtube/workflows/youtube-outlier-topic-finder/) | Workflow | Topics that beat the usual result on several small channels |
| [youtube-sponsorship-tracker](youtube/workflows/youtube-sponsorship-tracker/) | Workflow | Which kinds of brands sponsor channels in a niche, with the words that prove it |
| [youtube-caption-audit](youtube/workflows/youtube-caption-audit/) | Workflow | Your videos with no captions, ranked, and a first batch to caption |
| [youtube-channel-strategy-brief](youtube/skills/youtube-channel-strategy-brief/) | Skill | A one-page channel strategy the other skills read |
| [youtube-title-writer](youtube/skills/youtube-title-writer/) | Skill | Ten scored titles and three to test |
| [youtube-thumbnail-brief](youtube/skills/youtube-thumbnail-brief/) | Skill | Three thumbnail concepts a designer can build |
| [youtube-hook-writer](youtube/skills/youtube-hook-writer/) | Skill | Three versions of the first 30 seconds |
| [youtube-script-writer](youtube/skills/youtube-script-writer/) | Skill | A full script with spoken lines and visuals |
| [youtube-seo-pack](youtube/skills/youtube-seo-pack/) | Skill | A complete listing, checked against YouTube's limits |
| [youtube-retention-analysis](youtube/skills/youtube-retention-analysis/) | Skill | Where viewers leave and what to change |
| [youtube-repetition-audit](youtube/skills/youtube-repetition-audit/) | Skill | Where your videos repeat each other, and what to film instead |

Details for each are in the [YouTube catalog](youtube/README.md).

## Install

Each skill and workflow is a self-contained folder. Copy the folders you want into your agent's skills folder.

**Claude Code**, for all your projects:

```bash
git clone https://github.com/coder-mehedi-hasan/marketing-expert.git
```

```bash
mkdir -p ~/.claude/skills && cp -R marketing-expert/content/workflows/* marketing-expert/social/workflows/* marketing-expert/seo/workflows/* marketing-expert/conversion/workflows/* marketing-expert/ai-visibility/workflows/* marketing-expert/research/workflows/* marketing-expert/ads/workflows/* marketing-expert/brand/workflows/* marketing-expert/outreach/workflows/* marketing-expert/reddit/workflows/* marketing-expert/youtube/skills/* marketing-expert/youtube/workflows/* ~/.claude/skills/
```

For one project only, copy them into that project's `.claude/skills/` folder instead.

**Claude apps**: zip a single folder, such as `youtube-title-writer`, and upload it in the Skills section of the app's settings.

**Other agents**: any agent that reads the `SKILL.md` format can use these folders as they are. For one that does not, give it the `SKILL.md` file as instructions and keep the `scripts/` and `references/` folders beside it.

Then ask in plain words, for example:

- "Audit our blog and tell me which posts to refresh, merge or remove"
- "These posts used to do well. Make a refresh plan with a brief for each one"
- "What should we write next about home composting? We have no keyword tool"
- "What are these three competitors writing about that we are not?"
- "Keep track of these four blogs and tell me each month what they published and changed"
- "Plan next month's posts for LinkedIn and Instagram from our launch dates and these blog posts"
- "Run a technical SEO audit of our site and tell me what to fix first"
- "Check where our old addresses redirect after the site move, and give me a redirect map for the developer"
- "Write an llms.txt for our site, and tell me what is wrong with the one our plugin made"
- "Do keyword research for standing desks and tell me which page should aim at which search"
- "Group our keyword list into topics and tell me which pages to build, which to merge and which links are missing"
- "Audit our pricing page and tell me what stops people from signing up"
- "Compare our pricing page with these four competitors and tell me what ours leaves out"
- "Tear down this competitor from its website: what are they claiming, what did they ship and who are they hiring?"
- "Here is the export of our app reviews. What do customers praise, what do they complain about and why do they switch?"
- "What ads are these three competitors running? I saved their ad library pages as text"
- "Plan a Google Ads search campaign from these exports of our account, and tell me which search terms cost money and brought no conversion"
- "Is our messaging backed by what customers say? Here are our interview notes and the run of the review mining report"
- "Find podcasts where our founder could be a guest, and tell me where each show says how to pitch"
- "Research these ten sites before I pitch them: who writes there, and how does each one want to be contacted?"
- "Here are twelve best-of pages for our kind of software. Which leave us out, and which should we ask first?"
- "What are people on Reddit saying about booking software for studios? Here are my notes on the threads I read"
- "Which of these Reddit threads should somebody from our team answer? Here are the threads, the rules of each community and our fact sheet"
- "Can ChatGPT, Claude and Perplexity read our site? Check robots.txt and tell me what to fix"
- "Find video topics for our podcast editing software"
- "Audit these three YouTube channels against ours"
- "Write titles for a video about fixing echo in podcast audio"
- "Which of our videos have no captions?"
- "Who sponsors channels like ours?"

## Requirements

| What | Needed for |
|---|---|
| Python 3.8 or later, standard library only | The helper scripts. Nothing to install with pip. |
| A free YouTube Data API key | The five YouTube workflows. [Setup takes five steps](youtube/workflows/youtube-topic-plan/references/api-key-setup.md). |
| An export of your past posts | Optional for the social content calendar, to learn from your own results: [where each network keeps it](social/workflows/social-content-calendar/references/exports.md). |
| A Search Console export | Optional for the blog audit, to add real clicks and positions: [how to export it](content/workflows/content-blog-audit/references/search-console-export.md). The refresh plan is built on it: [which exports it reads](content/workflows/content-refresh-plan/references/search-console-export.md). Keyword research reads the queries export to show where the site stands: [which exports help](seo/workflows/seo-keyword-research/references/sources.md). The topic cluster map reads the same exports. The exports for single pages matter most there, because they show when Google gives one page to two groups of searches: [how to make them](seo/workflows/seo-topic-cluster-map/references/sources.md). The internal linking plan reads the Pages export to find pages that rank 4 to 20, the exports for single pages for the words people search with, and the two "top linked pages" tables of the Links report: [which files and how](seo/workflows/seo-internal-linking-plan/references/sources.md). The redirect chain audit reads the Pages export and the "top linked pages" table to put its work in order, and takes any list of old addresses, such as the export of "Page with redirect": [which files](seo/workflows/seo-redirect-chain-audit/references/sources.md). The llms.txt builder reads the Pages export to put the pages in order: [which file](seo/workflows/seo-llms-txt-builder/references/sources.md). |
| A Keyword Planner download | Optional for keyword research, and its only source of Google's monthly search figures. Keyword Planner is a tool inside Google Ads, and Google asks for an account with billing details entered: [the round trip](seo/workflows/seo-keyword-research/references/sources.md). Without it the tool gives no search figure and invents none. The Google Ads campaign plan reads the same download for volumes and bid ranges, and works without it: [which files it reads](ads/workflows/ads-google-campaign-plan/references/sources.md). |
| Exports of a Google Ads account | Optional for the Google Ads campaign plan, and its only source of clicks, cost and conversions: the search terms report, the keyword table, the negative keywords table and the ads table, each downloaded as CSV. One export from Google Ads Editor can stand in for the last three tables, never for the search terms report, and it holds statistics if they were downloaded in Editor first. The user downloads them. The tool never opens the account: [how to make them](ads/workflows/ads-google-campaign-plan/references/sources.md). |
| A server access log | Optional for the site audit for AI answer engines. It is the only thing that shows what the AI crawlers really got from your server: [how to get one](ai-visibility/workflows/ai-visibility-site-audit/references/sources.md). The log stays on your computer, and the tool writes down counts for crawlers only. |
| A free PageSpeed Insights API key | Optional for the speed test of the technical SEO audit and of the landing page audit: [how to get one and where to put it](seo/workflows/seo-technical-audit/references/search-console-and-speed.md). The technical audit also takes the Search Console export of your pages, to order its fix list by clicks. |
| A free Podcast Index key and secret | The search for shows in the podcast shortlist: [how to get them and where to put them](outreach/workflows/outreach-podcast-shortlist/references/api-key-setup.md). Without a key the tool still reads the feed addresses you give it. |

The five content workflows, the social content calendar, the six SEO workflows, the landing page audit, the site audit for AI answer engines, the pricing page benchmark, the competitor teardown, the review mining report, the competitor ad teardown, the Google Ads campaign plan, the positioning evidence report, the outreach prospect pack, the listicle plan, the Reddit listening report, the Reddit thread opportunities and the eight YouTube skills need no key and no account. Only the optional speed test of the two audits needs a key. Only the optional Keyword Planner figures, and the optional clicks, cost and conversions of the Google Ads campaign plan, need a Google Ads account: they come from files that the user downloads there. The podcast shortlist needs a free Podcast Index key and secret only for its search. With feed addresses alone it needs none. The caption audit and the sponsorship tracker also run from your own spreadsheet, with no key.

Keep your API key in the `YOUTUBE_API_KEY` environment variable, and a PageSpeed key in `PAGESPEED_API_KEY`. The scripts read it from there and never print or save it. The Podcast Index key and secret go in `PODCASTINDEX_API_KEY` and `PODCASTINDEX_API_SECRET`. Do not put a key in a file in this repository.

## Tests

Every script has tests that run with no network and no API key:

```bash
./run_tests.sh
```

The YouTube workflows are tested against a stand-in for the YouTube API that returns canned responses in the real API's shape. The site crawler is tested against a stand-in website. The PageSpeed client is tested against canned answers and has not been tried with a real key. Keyword research is tested against a stand-in for Google's suggestion address and against invented files in the shape of a Keyword Planner, Trends and Bing download. It has not read a real one of those three files yet. The topic cluster map is tested on an invented shop served from a local address, with planted groups, links and results pages. It has not crawled a real site or read a real export yet. The internal linking plan is tested the same way, on an invented shop with planted links, sentences and exports, and its answers were compared with a key made by hand. It has not crawled a real site or read a real export yet either. The landing page audit is tested on five invented pages served from a local address, with planted faults and a key made by hand, and the script that looks at a page was run in a real browser on those pages. It has not read a real website yet. The site audit for AI answer engines is tested on an invented site of 16 pages served from a local address, with a planted robots.txt, planted tags and an invented server log, against a key made by hand, and its script for looking at a page was run in a real browser on that site. It has not read a real website or a real server log yet. The redirect chain audit is tested on an invented shop served from a local address over http and https, with 101 planted start addresses (chains, loops, error ends, refresh and script redirects, an old domain, lost campaign parameters), against a key made by hand. A second state of the shop, after part of the map was carried out, tested the comparison with the last audit, and two of its pages were opened in a real browser to test the step that stores what a browser shows. A fresh agent then ran the whole audit from the instructions alone, and what it met became eleven changes. It has not followed the redirects of a real website or read a real Search Console export yet. The llms.txt builder is tested on the site of an invented software company, 74 pages served from a local address over https, with a planted old llms.txt in which the check has to find 20 things, against a key made by hand. 18 hand-made files with format faults tested the checker, 56 plans that were each changed in one place tested what the last step refuses and what it lets through, and a second state of the site, three months later, tested the later run. A fresh agent then built a file from the instructions alone, and an independent reader held every claim in the texts against the pages that were read. What the two met became 35 changes. It has not read a real website yet, and no test can show whether any assistant reads the finished file. The pricing page benchmark is tested on invented pricing pages, 17 hosts served from a local address over http and https, against a key made by hand: 215 points, from the price of each plan to the findings that must stay silent. 72 filled-in files that were each changed in one place tested what the last step refuses and what it lets through, 26 lines with odd price forms tested how a price is read, and a second state of the pages, three months later, tested the later run. A fresh agent then ran the benchmark from the instructions alone and matched the key on 143 of 148 points, and an independent reader held every outside claim in the texts against the pages that were read. What the key, the fresh agent and the reader found became 50 changes, and the changed instructions were not tried by a second fresh agent. It has not read a real pricing page yet, and nobody has stored a look from a real browser with it. The competitor teardown is tested on 13 invented hosts served from this computer, against an answer key written by hand: 993 points compared and none differs, 96 changed agent files of which 81 are refused and 14 accepted as the key says and 1 was judged by eye, 245 unit tests on Python 3.13 and 3.9, and a fresh agent on a smaller model whose run from the instructions alone agreed with the key on all 157 points that the key fixes. No real website, no real browser, no page in another language than English and no Python 3.8 was tried, and the instructions as changed in the second round of fixes were tried by no second fresh agent. The review mining report is tested on invented review files against a key made by hand: 422 points on three runs and 111 files and commands changed in one place, with no difference left, on Python 3.13 and 3.9, and with a guard that showed that no step tried to reach another computer. A fresh agent ran it from the instructions alone and an independent reader checked its outside claims, but no real export, no text from a real review site and no review in another language than English has gone through it. The competitor ad teardown was tested on invented ads and invented landing pages only: 462 points against a key made by hand, of which 5 differ and all 5 are traced to the key, 75 filled-in files that were each changed in one place (63 refused and 12 accepted, as they must be), 42 command lines and 24 probes of odd input, beside 125 tests of its own, on Python 3.13.3 and 3.9.6. A fresh agent ran it from the instructions alone and an independent reader held 202 outside claims against the record; what they found was changed and was not tried again by a second fresh agent, and the tool has not yet been given a page saved from a real ad library or read a real landing page. The positioning evidence report is tested on invented reviews, notes and page lines against a key made by hand: 2,210 points on four runs and 146 files and commands changed in one place, with no difference left, on Python 3.13 and 3.9, and with a guard that showed that no step tried to reach another computer. A fresh agent ran it from the instructions alone and an independent reader checked its outside statements, but no real transcript, no real run of the competitor teardown and no note in another language than English has gone through it. The podcast shortlist is tested against an answer key written by hand, on invented shows served from one computer with a stand-in for the Podcast Index API: 783 points and 53 changed agent files agree, on two Python versions. The real API, a real feed and a real site were never asked, so the first real run is the first test of those. The outreach prospect pack is tested on 23 invented hosts served from this computer, against an answer key written by hand: 602 points compared and none differs, 104 changed agent files of which 82 are refused and 20 accepted as the key says and 2 were judged by eye, 301 unit tests on Python 3.13 and 3.9, and a fresh agent on a smaller model whose run from the instructions alone agreed with the key on all 40 points that do not depend on judgement, while its verdicts were those of the key of that time for 3 of 7 sites. No real website, no real browser, no page in another language than English and no Python 3.8 was tried, and the instructions as changed after the first fresh agent were tried by no second one. The Reddit listening report is tested on invented Reddit threads against a key made by hand: 5,818 points on five runs and 126 files and commands changed in one place, with no difference left, on Python 3.13 and 3.9, and with a guard that showed that no step tried to reach another computer. A fresh agent ran it from the instructions alone and an independent reader checked its statements on Reddit's rules, but no real thread, no text copied from Reddit and no thread in another language than English has gone through it. The listicle plan is tested on 14 invented hosts served from this computer, against an answer key written by hand: 1,104 points compared and none differs, 43 changed agent files of which 31 are refused and 12 accepted as the key says, 269 unit tests on Python 3.13 and 3.9, and a fresh agent on a smaller model whose run from the instructions alone gave the key's verdict for 8 of 8 lists and differed from the key in 3 of 88 points that need no judgement. No real website, no real browser, no page in another language than English and no Python 3.8 was tried, and the instructions as changed after the fresh agent were tried by no second one. The Google Ads campaign plan is tested on the invented exports of one invented account and on invented keyword lists, against a key made by hand: 947 points compared, 0 differ, with 85 changed plans, 33 command lines and 50 points on other shapes of file, on Python 3.13 and 3.9. No export of a real Google Ads account and no real Keyword Planner download has gone through it, and nobody has imported its file into Google Ads Editor. The thread opportunities tool is tested on invented Reddit threads, rules texts and company facts against a key made by hand: 13,307 points on seven runs and 201 files, reviews and commands changed in one place, with no difference left, on Python 3.13 and 3.9, and with a guard that showed that no step tried to reach another computer. A fresh agent ran it from the instructions alone on 18 threads and an independent reader held 232 statements against the pages that were read, but no real thread, no real rules page and no text copied from Reddit has gone through it, and the instructions that were changed after that trial were not tried again.

## Principles

1. **Free to run.** Official free APIs, public pages and your own exports. No paid data tools.
2. **Honest about the data.** Each skill says what its numbers can and cannot show. Nothing invents search volumes or estimates a competitor's private metrics.
3. **Scripts count, the agent judges.** Limits, timings and medians are computed by tested code. Fit, relevance and what to do next are judgment.
4. **Original work.** Written from practice, not copied from paid products.
5. **A deliverable every time.** Each run ends in a file someone can act on.

## Contributing

Contributions are welcome, from marketers as well as developers. The full guide is in [CONTRIBUTING.md](CONTRIBUTING.md), and everyone taking part follows the [code of conduct](CODE_OF_CONDUCT.md). In short:

1. Pick an unbuilt item from [ROADMAP.md](ROADMAP.md) or a `NEEDS.md` file, or propose one in an issue.
2. Copy the layout of an existing skill: `SKILL.md`, then `references/` and `scripts/` if they are needed.
3. Start the folder and the `name` with the area, such as `content-`, `seo-`, `social-`, `conversion-`, `ai-visibility-`, `research-`, `ads-`, `brand-`, `outreach-`, `reddit-`, `youtube-` or `facebook-`.
4. Write the `description` to say what the skill does and when to use it. Agents choose a skill from that text alone.
5. Give every script a test file that runs offline, and run `./run_tests.sh`.
6. Use free data sources only, and keep keys out of the repository.

## License

[MIT](LICENSE). Use it, change it, and share it.
