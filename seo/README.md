# SEO

Tools for search: whether a search engine can reach, read and index the pages of a site, and which searches each page should aim at.

- **2 built**: the technical SEO audit and keyword research, below.
- **Open**: the redirect chain audit, the internal linking plan, the llms.txt builder, the topic cluster map and the backlink gap report. They are in [ROADMAP.md](../ROADMAP.md).
- Tools for the content of a site live in [content/](../content/).

## Start here

| If you want to | Use |
|---|---|
| Know what is technically wrong with a site and what to fix first | [seo-technical-audit](workflows/seo-technical-audit/) |
| Find out why a page is not indexed | [seo-technical-audit](workflows/seo-technical-audit/), its `indexability.csv` |
| Check a site before a launch, or after a move or a redesign | [seo-technical-audit](workflows/seo-technical-audit/) |
| See what the last round of fixes changed | [seo-technical-audit](workflows/seo-technical-audit/), with `--previous` |
| Make sense of a long issue list from another SEO tool | [seo-technical-audit](workflows/seo-technical-audit/): every check names what it rests on |
| Know which searches to aim each page at | [seo-keyword-research](workflows/seo-keyword-research/) |
| Find the searches where the site is close behind page one | [seo-keyword-research](workflows/seo-keyword-research/): its order starts with them |
| See why two of your pages show for one search | [seo-keyword-research](workflows/seo-keyword-research/), "Two pages for one search" |
| Use a Keyword Planner or Search Console export without a paid tool | [seo-keyword-research](workflows/seo-keyword-research/) |
| Get article ideas from the questions customers ask | [content-topic-research-plan](../content/workflows/content-topic-research-plan/), in the content pack |

The audit and the content tools share one crawler. The [blog audit](../content/workflows/content-blog-audit/) asks which posts are worth keeping. This audit asks whether a search engine can get to the pages at all. On a site with blockers, run this one first.

## Workflows

### [seo-technical-audit](workflows/seo-technical-audit/)

Crawls a site the way a search engine's crawler does, runs 94 checks, and ends in a short fix list in order.

- **You give**: the address of a site you own or may test. Better with a Search Console export of your pages, what should stay out of search, and who will make the fixes.
- **You get**: `technical-seo-audit.md` with the report, `fix-list.csv` with the jobs in order, `fix-urls.csv` with every address behind each job, and one sheet each for indexability, redirects, broken links and language versions.
- **What it checks**: access (robots.txt, status codes, https, the www and non-www versions), links (broken links, redirect chains and loops, orphan and deep pages), indexing (noindex, canonicals, duplicates, pages that need JavaScript), sitemaps, page tags (titles, descriptions, headings, structured data that does not parse), language versions (hreflang) and speed.
- **Rules and habits kept apart**: every check says what it rests on. 63 rest on Google's own documentation, with the page and the day it was read. 27 are rules of thumb of the trade and say so. 3 rest on the HTTP standard and 1 on a wide report. A title of 64 characters breaks no rule, and the audit does not pretend it does.
- **A decision for every finding**: fix (with a priority and who does it), on purpose, ask the owner, or later. A `noindex` on a cart page is a decision somebody made, not a fault, and it leaves the fix list. The script refuses a plan that leaves a blocker, a problem or an improvement undecided.
- **Ordered by your own clicks**: with a Search Console export, each finding shows the clicks of the pages it touches, and the list is sorted by them. It also names addresses that earn clicks and that the crawl never met.
- **After the fixes**: crawl again and it compares the two audits address by address: fixed, still there, new, or not seen this time. Not seen is never counted as fixed.
- **Speed**: response time and file sizes come from the crawl. Lab and field figures come from Google's PageSpeed Insights API in an optional step that needs a free key. The key stays in an environment variable on your machine.
- **Cost**: nothing. No account and no paid tool. The crawl sends one request at a time, half a second apart, and obeys robots.txt.
- **What it will not do**: give a health score, promise a ranking, or change anything on the site.

### [seo-keyword-research](workflows/seo-keyword-research/)

Collects the searches around a subject, puts every free figure beside the name of its source, and maps the searches to the pages of the site.

- **You give**: two to five seeds in a customer's words, such as "standing desk". Better with the site's address, a Search Console queries export, your brand names, and a Keyword Planner download if you have a Google Ads account.
- **You get**: `keyword-research.md` with the report, `keyword-map.csv` with one main keyword per page, `keyword-sheet.csv` with every keyword and all its figures, `targets.csv` with every decision, and one brief for each page to build or improve.
- **Where the keywords come from**: Google's search suggestions, your Search Console and Bing exports, a Google Trends download of related searches, a Keyword Planner download, and your own lists of what customers say. Email addresses and long numbers in those lists are masked before anything is saved.
- **Monthly searches**: only Google's own figure, from the file you download in Keyword Planner. The tool writes the upload file for it. Google rounds these figures and counts a keyword together with its close variants, so the tool never adds them. Without the file there is no search figure, and none is made up.
- **Where the site stands**: position, clicks and impressions from Search Console, and the page Google shows for each search when the export names it. Every search gets a state: top, page one, close behind page one, far, or not seen.
- **No difficulty score**: that rests on link data nobody gives away. In its place the tool shows footing: for how many searches of a family the site already stands on page one. Footing describes the site's past, not its rivals. For those, the agent looks at the results page and writes down what it saw, with the date.
- **Families**: longer forms of a search are grouped under it, by their words. Your seeds come first. The order then starts with searches where the site is close behind page one, because the page exists and Google shows it already. It is a sort, not a score.
- **One page, one target**: the agent decides for every family: new page, improve, keep, merge, later or skip. The script refuses a plan with a keyword in two places, two targets for one page, a "new" page that already exists, or a first priority that says nothing about its results page. "Not looked" is accepted there, and the summary then opens with that warning. Each target's figures count only the keywords that target ends with, so a page never looks strong on the figures of another page.
- **Two pages for one search**: named when a second page takes a quarter of the impressions.
- **After the work**: run it again with the earlier folder and it shows, target by target, what moved: better, worse, level, appeared or gone.
- **Cost**: nothing, and no key. The optional Keyword Planner figures need a Google Ads account with billing details entered. Google's pages do not say that an ad has to run.
- **What it will not do**: forecast traffic, look up positions by sending searches to Google, or show anything about a rival's site.

## What free data can and cannot do here

| This tool has | This tool does not have |
|---|---|
| Every page a crawler can reach from the start page and the sitemaps, with its status, headers, tags and links | Pages built by JavaScript in the browser. The crawler does not run scripts. It says when a page looks empty without them |
| The rules Google documents, each with the page it stands on and the day it was read | Google's index. Whether a page is indexed stands only in Search Console |
| Your own clicks, from the Search Console export | Clicks of other sites, or search volumes |
| One crawl, from your machine, with one user agent | A crawl from several countries, or a comparison of the phone version with the desktop version |
| Lab and field speed figures from Google's free API, with a free key | A speed test of a site that Google cannot reach, such as one on `localhost` |
| Google's own rounded monthly searches, when you download them from Keyword Planner | A search figure for every phrase without your own Google Ads account |
| Your position, clicks and impressions for the searches your site appeared for | A position for a search your site never appeared for, and any figure for a rival |
| Footing: for how many searches of a family the site already stands on page one | A difficulty score. It rests on link data nobody gives away |

Paid site auditors add three things the audit cannot: a browser that runs JavaScript, crawls on a schedule from their own servers, and link data from other sites. The checks themselves need none of that. They read what any crawler reads.

Paid keyword tools add two things keyword research cannot: a search figure for every phrase, estimated from their own data, and a difficulty score built on their own index of links. This tool gives Google's own figure where you can get it, and says plainly where it has none.

## Honest limits

- **The speed step was not tried with a real key.** Its client was written from Google's documentation and is tested against canned answers. The tool says so where it matters. Everything else was run end to end on a test site with planted faults.
- **Keyword research has not read a real Keyword Planner, Trends or Bing file.** Google and Microsoft do not document the layout of those downloads. The reader looks for the header row, finds the columns by their words and prints which it took. It is tested on invented files. If it misreads yours, open an issue with the header row of the file.
- **Google's suggestion address is not documented.** It can stop answering at any time. Keyword research then goes on with the files it was given. In testing, the address was replaced by a stand-in and never called.
- **Rules of thumb are marked.** Thresholds such as 100 words for a thin page or three clicks for a deep page are habits of the trade. They are constants at the top of the script and can be changed.
- **Documentation changes.** Each documented rule carries the day it was read. [SOURCES.md](../SOURCES.md) lists them. If a rule has changed, open an issue.

## The shared parts

[sitecrawl.py](workflows/seo-technical-audit/scripts/sitecrawl.py) is the same file as in the content tools. It is copied into each tool so that every folder installs on its own, and `./run_tests.sh` fails when the copies differ. It is written with Python's standard library, fetches one address at a time, waits between requests and obeys robots.txt.

[gscexport.py](workflows/seo-keyword-research/scripts/gscexport.py) reads Search Console exports, and is shared in the same way. It finds columns by their words and never reads a missing number as zero.
