# SEO

Tools for search: whether a search engine can reach, read and index the pages of a site, which searches each page should aim at, how the pages of a subject belong together, and which links between the pages are missing.

- **4 built**: the technical SEO audit, keyword research, the topic cluster map and the internal linking plan, below.
- **Open**: the redirect chain audit, the llms.txt builder and the backlink gap report. They are in [ROADMAP.md](../ROADMAP.md).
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
| Turn a keyword list into topics, with one page for each group of searches | [seo-topic-cluster-map](workflows/seo-topic-cluster-map/) |
| Decide whether two searches need two pages or one | [seo-topic-cluster-map](workflows/seo-topic-cluster-map/): it compares the results pages you write down |
| See which links are missing between a hub page and the pages of its topic | [seo-topic-cluster-map](workflows/seo-topic-cluster-map/), its `links-to-add.csv` |
| Plan the structure of a site that does not exist yet | [seo-topic-cluster-map](workflows/seo-topic-cluster-map/), run without a site |
| Know which internal links to add, down to the page, the sentence and the words | [seo-internal-linking-plan](workflows/seo-internal-linking-plan/) |
| Find the pages that nothing links to | [seo-internal-linking-plan](workflows/seo-internal-linking-plan/): it also reads the pages that your exports and lists name |
| Help a page that is stuck on page two | [seo-internal-linking-plan](workflows/seo-internal-linking-plan/), with a Search Console export |
| Clean up links that say "click here", carry nofollow or go through a redirect | [seo-internal-linking-plan](workflows/seo-internal-linking-plan/), its `links-to-fix.csv` |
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

### [seo-topic-cluster-map](workflows/seo-topic-cluster-map/)

Groups a keyword list into clusters and topics, checks each cluster against the site, and ends in a map: one page per cluster, a hub page per topic, and the links between them.

- **You give**: a keyword list. The run folder of `seo-keyword-research` is the best start. A list of searches, a Keyword Planner download or a Search Console export work too. Better with the site's address, the topics you care about and your brand names.
- **You get**: `topic-cluster-map.md` with the report, `cluster-map.csv` with every page and the searches it should answer, `clusters.csv` and `topics.csv` with every decision, `links-to-add.csv`, one sheet per topic, and a diagram of the map as a Mermaid file.
- **How it groups**: by the words of the searches. A longer form of a search joins it, so "standing desk converter for laptop" stands with "standing desk converter". A word such as "best" or "price" says what the searcher wants, not what the search is about, so "best standing desk converter" stands there too. A search with enough longer forms heads a cluster, and the clusters below one head make a topic.
- **What words cannot tell**: whether two names mean one thing. "Converter" and "riser" may need one page, "oak desk" and "pine desk" two, and the words look alike in both cases. The tool lists the pairs worth a look: clusters for which Google shows the same page of yours, and small clusters below a covered one.
- **Results pages, written down**: for those pairs, you or an agent with a search tool write down the first ten results of each search. Three or more shared addresses say one page, one or two say related, none says apart. The tool asks for 20 searches at most, not for hundreds. It never sends a search to Google itself.
- **Coverage**: every cluster is covered, partly covered, a gap, or has a page that Google does not show, from your own Search Console figures and the pages of the site.
- **A decision for every cluster**: new page, improve, keep, merge, later or skip, and for every topic whether it is core to the business and which page is its hub. The script refuses a plan with two clusters on one page, a hub that is no page of its topic, a page the site does not have, or a first priority that says nothing about its results page.
- **Links**: for each topic it checks both directions between the hub page and every other page: in the text, only in the menu, nofollow, or missing. It also names a link with a text such as "read more" and a link that goes through a redirect.
- **What Google says, and what the trade says**: Google's pages say that links help it find pages and judge what they are about, and that the links to a page inside a site hint at its importance. "Topic cluster", "pillar page" and "cannibalisation" are words of the trade. The tool uses them as a way of planning and says so.
- **Works with the other tools**: it takes the run folder of keyword research, with its decisions, and the crawl of the technical SEO audit or the blog audit, so a site is not crawled twice.
- **After the work**: run it again with the earlier folder and it shows, page by page, what moved and which links were added.
- **Cost**: nothing. No key and no account.
- **What it will not do**: fetch results pages, score difficulty, add up monthly search figures, or promise that a cluster will rank.

### [seo-internal-linking-plan](workflows/seo-internal-linking-plan/)

Reads the whole site, counts the links to every page, names the pages that need links, and finds for each one the sentence on another page where the link fits.

- **You give**: the address of a site you own or may work on. Better with the pages that matter most, Search Console exports (the Pages table, and the searches of your important pages), a list of all published pages, and your brand names.
- **You get**: `internal-linking-plan.md` with the report, `link-sheet.csv` with one row for each link to add (the page to edit, the sentence, the words to link, and an empty column for the editor), `links-to-fix.csv` with existing links that need a change, and `page-inventory.csv` with every address, its links and its figures.
- **Which pages need links**: pages no page links to, pages that rank 4 to 20 for a search and have fewer links from the text than the site's median, pages more than three clicks from the start page, pages linked only with words such as "read more", and the pages you name. Every reason says what it rests on: the first and the fourth on Google's documentation, the second and the third on habits of the trade.
- **Pages a crawl cannot find**: a page that nothing links to is not met by following links. So every address from your Pages export, your list of published pages and your priority list is read too. A page that Google shows and no page links to is the best find of a run.
- **Text links and menu links kept apart**: a link in a menu or a footer stands on every page and says little about one page. The tool counts the pages that link from their text on their own, and treats a link inside the main content as a template link when the same words lead to the same page from many pages.
- **Down to the sentence**: for each page it looks for sentences on other pages that hold the words people search with, from your export, or the page's name, and proposes the words to link. It marks a sentence that is probably about another page, and words that are a link already.
- **You decide, the script checks**: the agent reads each sentence and takes it, changes it, writes a new one, or leaves the page out with a reason. The script then checks every sentence against the page it should stand on, and refuses a plan with a link that exists already, words such as "click here", or a sentence that is not on the page.
- **Links to fix**: links to error pages, links with `nofollow` inside the site, links with no words or generic words, and links that go through a redirect. They are grouped, so that one menu link is one row.
- **After the work**: run it again with the earlier folder and it shows for every link whether it was added, and with which words.
- **No link score**: it counts links, and clicks from the start page. Google says that how PageRank works has evolved a lot since the first paper, so a home-made score would only look like Google's.
- **Cost**: nothing. No key and no account.
- **What it will not do**: change the site, promise that a link moves a ranking, or see links that a script adds in the browser.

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
| Clusters by the words of the searches, and by the results pages you write down for the pairs where the answer is open | Google's first ten results for every search. No free, official source gives them in bulk to a new user |
| The links between your own pages, from the crawl: in the text, in the menu only, nofollow or missing | Links from other sites |
| The sentence on another page that holds the words of a search, found by its words | Whether a link helps the reader there. That is a judgment, and the tool leaves it to you |
| For every page, the pages that link to it and its clicks from the start page | A link score. Google's own has changed since the paper that describes it, and a home-made one would only look like it |

Paid site auditors add three things the audit cannot: a browser that runs JavaScript, crawls on a schedule from their own servers, and link data from other sites. The checks themselves need none of that. They read what any crawler reads.

Paid keyword tools add two things keyword research cannot: a search figure for every phrase, estimated from their own data, and a difficulty score built on their own index of links. This tool gives Google's own figure where you can get it, and says plainly where it has none.

Paid cluster tools add one thing the cluster map cannot: they buy Google's results for hundreds of searches and group by shared results from the start. The cluster map groups by words first, which costs nothing and can be checked by eye, and asks for results pages only where a decision hangs on them.

Paid linking tools add two things the linking plan cannot: positions for every page from their own data, where this tool has only your exports, and a browser that sees the links a script adds. Finding the sentence needs neither.

## Honest limits

- **The speed step was not tried with a real key.** Its client was written from Google's documentation and is tested against canned answers. The tool says so where it matters. Everything else was run end to end on a test site with planted faults.
- **Keyword research has not read a real Keyword Planner, Trends or Bing file.** Google and Microsoft do not document the layout of those downloads. The reader looks for the header row, finds the columns by their words and prints which it took. It is tested on invented files. If it misreads yours, open an issue with the header row of the file.
- **Google's suggestion address is not documented.** It can stop answering at any time. Keyword research then goes on with the files it was given. In testing, the address was replaced by a stand-in and never called.
- **The cluster map groups by words, so it cannot see that two names mean one thing.** It lists the pairs worth a look and waits for the results pages. A pair it does not list stays apart. Read the list of clusters once with that in mind.
- **The cluster map has not crawled a real site or read a real export.** It was run end to end on an invented shop with planted clusters, links and results pages, and its answers were compared with a key made by hand. The readers for exports and the crawler are the same files as in the other tools.
- **The internal linking plan has not crawled a real site or read a real export either.** It was run end to end on an invented shop of 37 pages with planted links, sentences and exports, and its answers were compared with a key made by hand. Google does not document the column names of the two Links report downloads, so the reader finds them by their words and prints which it took.
- **The linking plan finds sentences by their words.** It cannot tell whether a sentence is about the page. "Keep the compost away from the bin" holds the words of "compost bin" and is about slugs. Every proposed link is a candidate until someone has read it.
- **Topic clusters are a way of planning, not a rule of Google's.** Nothing on Google's pages says that grouping pages around a hub improves ranking. What they do say about links is listed in [SOURCES.md](../SOURCES.md).
- **Rules of thumb are marked.** Thresholds such as 100 words for a thin page or three clicks for a deep page are habits of the trade. They are constants at the top of the script and can be changed.
- **Documentation changes.** Each documented rule carries the day it was read. [SOURCES.md](../SOURCES.md) lists them. If a rule has changed, open an issue.

## The shared parts

[sitecrawl.py](workflows/seo-technical-audit/scripts/sitecrawl.py) is the same file as in the content tools. It is copied into each tool so that every folder installs on its own, and `./run_tests.sh` fails when the copies differ. It is written with Python's standard library, fetches one address at a time, waits between requests and obeys robots.txt.

[gscexport.py](workflows/seo-keyword-research/scripts/gscexport.py) reads Search Console exports, and is shared in the same way. It finds columns by their words and never reads a missing number as zero.

The topic cluster map carries both files, and follows the same rules for words, spellings, figures and demand as keyword research, so both tools say the same about one list. The internal linking plan carries both files too.
