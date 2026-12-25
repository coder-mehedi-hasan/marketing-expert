# Content

Workflows for auditing, planning and improving the written content on a website: the blog first.

- **4 built**: the blog audit, the content refresh plan, the topic research plan and the content gap analysis, below.
- **2 planned next**, in build order: rival content tracker, social content calendar. They are listed in [ROADMAP.md](../ROADMAP.md).

## Start here

| If you want to | Use |
|---|---|
| Know which blog posts to keep, refresh, merge or remove | [content-blog-audit](workflows/content-blog-audit/) |
| Know which pages to rework first, why each one fell, and what to change on it | [content-refresh-plan](workflows/content-refresh-plan/) |
| Know what to write next, with evidence that people ask for it | [content-topic-research-plan](workflows/content-topic-research-plan/) |
| Know what rival sites have written that you have not, and which of it is worth a page | [content-gap-analysis](workflows/content-gap-analysis/) |

The first two work in a row. The audit looks at the whole blog and gives every post one decision. The refresh plan takes the posts that get work, finds out what happened to each, and writes the brief a writer needs. Give the refresh plan the audit's run folder and it reuses the pages and the decisions. It also runs on its own, from a Search Console export or a list of pages.

The topic research plan looks the other way: at what the blog does not have yet. It can use the audit's run folder too, so no page is fetched twice, and when a topic belongs on a page that exists it says so instead of planning a second page.

The content gap analysis looks sideways: at what rival sites have published. It can use the audit's run folder for your pages and the topic research plan's run folder for what your own customers asked, so a gap that customers also ask about stands out from one that only rivals write about.

## Workflows

### [content-blog-audit](workflows/content-blog-audit/)

Reads every post on a blog and gives each one its facts, its search traffic and one decision.

- **You give**: the blog's address. Optional, and worth the two minutes: a Search Console export of the blog's pages, for one period or two.
- **You get**: `blog-audit-report.md` with what to do first, `blog-audit.csv` with one row and one decision per post, and `redirects.csv` for every merge and removal.
- **The decisions**: keep, refresh, expand, retitle, merge, remove, or review.
- **What it finds**: posts losing clicks, posts on the edge of page one, posts with an old year in the title, posts nobody links to, groups of posts on one topic, near-duplicates, thin posts, missing dates and authors, broken links.
- **Cost**: nothing. No key and no account. A crawl of 500 pages takes five to ten minutes.
- **How it decides**: scripts collect and count, then suggest. The agent reads the posts and decides. Every threshold is listed in [method.md](workflows/content-blog-audit/references/method.md), marked as either a rule Google documents or a rule of thumb.

### [content-refresh-plan](workflows/content-refresh-plan/)

Finds the pages that lost search clicks or sit just short of the top results, says what happened to each, and writes one brief per page.

- **You give**: a Search Console export of your pages for two periods. Better with a second one against last year, and with the searches of the pages it picks. Or the run folder of a blog audit, or a list of pages.
- **You get**: `content-refresh-plan.md` with what to do this week, one brief per page in `briefs/`, and `refresh-plan.csv` with the schedule and today's numbers to compare with later.
- **What happened to a page**: lost position, fewer searches, fewer clicks in the same place, or gone from the results. With last year's numbers it also says when a fall may be the season, and it finds pages that fade a little every quarter, which two recent periods alone do not show.
- **What a brief holds**: the changes to make, the searches the page is shown for and does not answer, the sentences with old years and prices to check, the links to mend, the title before and after, what must stay, and the day to look again.
- **The decisions**: update, expand, rewrite, retitle, leave, or investigate. Pages that are doing well are listed as ones to leave alone, and pages with a fault such as noindex, a canonical elsewhere or a 404 go to whoever runs the site before a writer spends time on them.
- **Cost**: nothing. No key and no account. It fetches only the pages it picked, 20 at most unless you ask for more.
- **What it will not do**: forecast clicks, or change a page's date for a new title alone. Google names changing a date without a real change to the content as a sign of content made for search engines.

### [content-topic-research-plan](workflows/content-topic-research-plan/)

Finds the questions people ask about your subject, groups them into topics, checks each against the pages you already have, and writes one brief per topic.

- **You give**: two to five subjects in your customers' words. Better with questions your own customers asked (support, sales), your site's address, and a Search Console queries export.
- **You get**: `topic-research-plan.md` with what to do first, one brief per topic in `briefs/`, and `topics.csv` with every topic, its decision, its dates and its evidence.
- **Where the questions come from**: Google's search suggestions, a Stack Exchange site on the subject, your own lists, and the searches your site already appears for.
- **What a brief holds**: the main question, the questions the page must answer and where each was seen, what the site already has on the subject, pages to link to and from, the time of year when one shows, and what to check before writing.
- **The decisions**: new page, add to an existing page, merge, or skip. A plan with a missing or contradictory entry is refused with the list of what to fix.
- **Cost**: nothing. No key and no account. About 14 requests to Google's suggestions per subject, a second apart.
- **What it will not do**: give a search volume, a difficulty score or a traffic forecast. No free source publishes them, so it shows where each question was seen and keeps those counts side by side. It does not read Reddit, whose rules forbid it.

### [content-gap-analysis](workflows/content-gap-analysis/)

Reads what rival sites have published, groups it into topics, checks each against your own pages, and writes one brief per topic you choose.

- **You give**: your site's address and two to five rival sites, chosen by you: the sites your customers would read instead of yours. Better with a finished topic research plan and a Search Console queries export.
- **You get**: `content-gap-analysis.md` with what to do first, one brief per topic in `briefs/`, `gap-plan.csv` with every topic, its decision and its dates, and `pages.csv` with every page that was compared.
- **What it compares**: titles, headings, lengths and the dates pages state. For each topic: how many of the rivals have a page on it, what your site has (a page, a part of a page, a mention, nothing), and whether your own customers asked.
- **What a brief holds**: what your page adds that the rivals' pages lack, which rival pages exist and what their headings lead a reader to expect, what your site already has, the questions your own audience asked, and the day to look again.
- **The decisions**: new page, add to an existing page, merge, or skip. Every page to write needs a sentence on what you add of your own. A plan without it is refused.
- **How it reads a rival**: slowly, one request at a time, two seconds apart or longer when the site asks for it. Always within the site's robots.txt, under a name that says what it is, 150 pages for each rival unless you set another number, and it stops when a site refuses. It keeps no sentence of a rival's text.
- **Cost**: nothing. No key and no account. About five minutes for each rival with 150 pages.
- **What it will not do**: say what a rival ranks for, how much traffic a page gets or how many people search for a topic. No free source shows that for another site. "Three of three rivals have a page on it" says the topic is common among the sites you chose, not that people ask for it.

## What free data can and cannot do here

| These tools have | These tools do not have |
|---|---|
| Every public page on your site, read the way a browser reads it before JavaScript runs | Pages that build their text with JavaScript. They read as empty, and the tools say so. |
| Your real clicks, impressions and positions, from your own Search Console export | Search volumes, and the keywords your competitors rank for |
| Links between your own pages | Links from other sites, unless you add Search Console's "Top linked pages" export |
| Questions people ask, with where each one was seen | How many people ask. Google says its suggestions are not a ranking of the most common searches |
| What happened to each of your pages between two periods | The results page itself. A fall in position says that others moved ahead, not who or why |
| What rival sites published: titles, headings, lengths and stated dates | What rivals rank for, their traffic, and whether anyone reads a page |

Real clicks from your own Search Console are better than the traffic estimates paid tools show for your site. The gap is on the competitor side. The content gap analysis covers the part of it that public pages can show: what rivals published, not what works for them.

## The shared parts

Every tool that reads a website uses [sitecrawl.py](workflows/content-blog-audit/scripts/sitecrawl.py), written with Python's standard library. It makes one request at a time with a pause, obeys robots.txt, sends no cookies and submits no forms. Each tool carries its own identical copy so that every folder installs alone; `./run_tests.sh` fails if the copies differ.

It follows Google's documented rules for robots.txt, redirects and sitemaps. [SOURCES.md](../SOURCES.md) lists each rule and the page it was read on.

Every tool that takes a Search Console or analytics export uses [gscexport.py](workflows/content-blog-audit/scripts/gscexport.py). It finds columns by the words in their headers, tells two periods apart, reads the zip as Search Console delivers it, and keeps "not known" apart from zero: an export from the screen stops at 1,000 rows, so a page missing from a full file is never counted as having no traffic.

Crawl only a site you own or have permission to audit. The content gap analysis is the one tool here that reads other people's sites, and it does so under stricter rules of its own: [reading-rivals.md](workflows/content-gap-analysis/references/reading-rivals.md).
