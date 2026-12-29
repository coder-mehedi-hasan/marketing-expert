# SEO

Tools for search: whether a search engine can reach, read and index the pages of a site, which searches each page should aim at, how the pages of a subject belong together, which links between the pages are missing, where the redirects of a site lead, and what an `llms.txt` for the site should hold.

- **6 built**: the technical SEO audit, keyword research, the topic cluster map, the internal linking plan, the redirect chain audit and the llms.txt builder, below.
- **Open**: the backlink gap report. It is in [ROADMAP.md](../ROADMAP.md).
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
| Know where every old address leads after a site move, a new domain or a switch to https | [seo-redirect-chain-audit](workflows/seo-redirect-chain-audit/) |
| Find redirect loops, long chains and redirects that end on an error page | [seo-redirect-chain-audit](workflows/seo-redirect-chain-audit/) |
| Check a migration map against what the server really does | [seo-redirect-chain-audit](workflows/seo-redirect-chain-audit/), with `--map` |
| Find out whether a redirect drops the `gclid` or the UTM parameters of a campaign link | [seo-redirect-chain-audit](workflows/seo-redirect-chain-audit/), with `--landing` |
| Look at one address, hop by hop | [seo-redirect-chain-audit](workflows/seo-redirect-chain-audit/), its `trace` step |
| Write an `llms.txt` for a site, with one checked line for each page | [seo-llms-txt-builder](workflows/seo-llms-txt-builder/) |
| Check an `llms.txt` that a plugin or a platform made | [seo-llms-txt-builder](workflows/seo-llms-txt-builder/), its `check` step |
| Decide whether a site needs an `llms.txt` at all | [seo-llms-txt-builder](workflows/seo-llms-txt-builder/): it says first what the file can and cannot do |
| Keep an `llms.txt` current after the site changed | [seo-llms-txt-builder](workflows/seo-llms-txt-builder/), with `--previous` |
| Know which AI crawlers may read the site | [ai-visibility-site-audit](../ai-visibility/workflows/ai-visibility-site-audit/), in the AI visibility pack |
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

### [seo-redirect-chain-audit](workflows/seo-redirect-chain-audit/)

Follows every redirect of a site hop by hop, says which are broken, long or weak, and writes the map that sends each old address straight to its final page.

- **You give**: the address of a site you own or may work on. Better with a migration map (old address, new address), a list of old addresses, your campaign landing pages, and two Search Console exports: the Pages table and the "top linked pages" table of the Links report.
- **You get**: `redirect-audit.md` with the fixes in order, `redirect-map.csv` with one row for each address whose redirect should change, `needs-a-target.csv` with each address that ends nowhere and what was decided for it, `links-to-update.csv`, `sitemap-to-update.csv` and `tags-to-update.csv` for the editor, `chains.csv` and `hops.csv` with every chain and every hop, and `fixes.csv` with an empty column for the developer.
- **Where the addresses come from**: an audit of redirects is only as good as its list of old addresses, and a crawl of today's site does not find an address that no page links to any more. So the tool follows the sitemaps and the internal links of a crawl, and every address that your own files name. Old addresses that only other sites link to come from your Search Console exports. That is what free data gives.
- **What is broken**: loops, chains that end in an error, chains of more than 10 hops (Google's crawlers follow up to 10 by default), redirects whose target cannot be used, chains that go from https back to http, listed addresses that answer with an error and no redirect, and an ad address that fails as soon as it carries campaign parameters.
- **What is longer or weaker than it has to be**: two hops or more, temporary redirects (302, 303, 307), refresh tags and script redirects. Whether a temporary redirect is meant is your call, so the tool asks and does not call it wrong.
- **Where a chain ends**: many old addresses that end on one page (Google's page on site moves warns that this might be treated as a soft 404 when the page does not fit), a final page that is `noindex`, names another address as its canonical or reads like an error page, and a chain that leaves the site.
- **The front door**: the four forms of the start address, http and https, with and without www, are followed one by one. The report shows which of them need more than one permanent hop, and whether the site sends an HSTS header.
- **Campaign links**: every landing address that redirects is followed once more with test parameters, the test Google Ads describes. The report names each redirect that drops or changes `gclid` or a UTM parameter, and the redirect map tells the developer where to pass the query string on.
- **A migration map, checked**: each row of your map gets a word: as mapped, by a chain, temporary, elsewhere, not redirected, loop, error, or a new address that fails or has moved on. A row you decide to carry out goes into the new redirect map.
- **What each finding rests on**: every finding says `documented` (and names the page), `fact`, `rule of thumb` or `this tool's choice`. The 10 hops are what Google's crawlers follow by default, the 20 redirects are the limit the Fetch standard sets for a browser, and two redirects are where Lighthouse fails a page.
- **You decide, the script checks**: every group of chains gets a decision (fix, keep or ask), and every address that ends nowhere gets a target, the word `gone`, or a question for the owner. A temporary redirect you keep on purpose keeps its links. The script refuses a target that redirects itself or did not answer with a page, and a plan that leaves a problem undecided.
- **Pages that a script moves**: the tool runs no script, so it marks a page that may redirect by JavaScript as a suspect. When the agent has a browser, it opens the page, and the `look` step stores where it landed.
- **After the changes**: run it again with the first folder. Each row of the last map is done, partly done, not done, different or broken, and each chain that got shorter, longer or broke is named.
- **Cost**: nothing. No key and no account.
- **What it will not do**: change the server, write server configuration, give a figure for ranking lost in a redirect (no official page read for it gives one), or ask for a page under the name of a search engine's crawler.

### [seo-llms-txt-builder](workflows/seo-llms-txt-builder/)

Builds an `llms.txt` for a site: a short Markdown file that says what the site is and lists its most useful pages, each with one plain line. It also checks a file that exists.

- **You give**: the address of a site you own or may work on, or of one part of it, such as the documentation. Better with the pages that have to be in, the paths to leave out, the Pages export of Search Console, a sentence or two on what people get wrong about the business, and five questions customers ask.
- **You get**: `llms.txt`, `llms-full.txt` if you want it, `llms-txt-report.md`, `page-choices.csv` with every page and why it is listed or left out, `changes.csv` with what the new file changes against the one that is live, and `04_build.md` with the cautions to read before the upload and the steps to put the file live.
- **What it says first**: llms.txt is a proposal. Google's guide says that Search does not use it. No page of an AI operator that was read says that its assistant reads the file of other sites, and in one vendor's study most files got no request in a month. The proposal itself says that the file is used most for software documentation. The tool tells the owner this before it runs, and promises no citation and no ranking.
- **Which pages**: it crawls the site and leaves out what does not belong in such a file: sign-in and search pages, job posts, listings, pages in another language, thin pages, duplicates, pages marked `noindex`, and everything you name. The rest get points from the site's own links, the sitemap, the current file and, with your export, search clicks. Up to 60 pages go into sections and 20 more into a last section. The points order the pages and do not rate them, and the reasons of each page stand in words beside it.
- **You decide, the script checks**: the agent renames and merges sections, drops pages and brings pages back, each with a reason. The script refuses a plan that drops a page of the sections without a reason, and one that lists a page which answers an error.
- **One line for each page, from the page**: the `read` step gives the agent the text of each page, so the line says what the page holds and not what its description tag claims. The last step refuses a line that is empty, too long, only repeats the title, or holds a figure the page does not hold. It warns when a line shares few words with its page.
- **A test before the upload**: at least five questions are written down before any line is. Then, with only the names and lines in view, the agent names the link it would follow for each. A question with no link means that a page is missing or a line is unclear. The proposal advises a test of this kind.
- **Markdown copies**: when pages offer their text as Markdown, named by a link tag or at the addresses that follow from the proposal, the file links the copies. The tool asks for each copy once, and says how many pages it tried.
- **A file that exists, checked**: 39 findings on how the file is served (8), its format (21) and its links (10). Among them: a web page where the file should be, a section with no links, entries that the proposal's own parser drops, dead links, links to pages that robots.txt closes, and a file that reads like a sitemap. Each says what it rests on: the proposal, a fact read from the site, or this tool's choice. The `check` step works by itself on any file, also on a draft that is not live.
- **What robots.txt says**: when robots.txt closes listed pages to a crawler by name, such as `GPTBot`, the report gives the name and the count, and asks the owner whether the rule is meant. The tool changes nothing and gives no advice on the rule.
- **A later run**: run it again with the first folder when products, prices or the menu change. Lines of pages that did not change are carried over, a page whose text changed has to be read again, and pages that are gone or new are named.
- **Cost**: nothing. No key and no account.
- **What it will not do**: upload the file, promise that any assistant reads it, write a line without the text of the page, list a page behind a login, or ask for a page under the name of another crawler.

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
| Every redirect that the sitemaps, the internal links and your own lists lead to, followed hop by hop | Old addresses that only other sites link to, unless your Search Console export names them |
| What one client gets, from your machine, with no cookies | A redirect that depends on the device, the country, a login or a script, unless someone opens the page in a browser |
| The pages of a site, their text and how they link to each other, for an `llms.txt` | Which pages people ask AI tools about. The order rests on the site's links and your own clicks |
| Whether an `llms.txt` is served and formed as the proposal describes | Whether any assistant reads it. No operator page that was read says that its assistant does |

Paid site auditors add three things the audit cannot: a browser that runs JavaScript, crawls on a schedule from their own servers, and link data from other sites. The checks themselves need none of that. They read what any crawler reads.

Paid keyword tools add two things keyword research cannot: a search figure for every phrase, estimated from their own data, and a difficulty score built on their own index of links. This tool gives Google's own figure where you can get it, and says plainly where it has none.

Paid cluster tools add one thing the cluster map cannot: they buy Google's results for hundreds of searches and group by shared results from the start. The cluster map groups by words first, which costs nothing and can be checked by eye, and asks for results pages only where a decision hangs on them.

Paid linking tools add two things the linking plan cannot: positions for every page from their own data, where this tool has only your exports, and a browser that sees the links a script adds. Finding the sentence needs neither.

Paid redirect audits add one thing the redirect chain audit cannot: old addresses that other sites still link to, taken from a paid index of links. Here they come from your own Search Console exports, which show a sample. Following the redirects themselves needs no paid data.

A paid llms.txt builder adds one thing this one cannot: it orders the pages partly by search traffic from a paid source. Here the order rests on the site's own links and, when you give it, your Search Console export. Reading the pages and checking the lines needs no paid data.

## Honest limits

- **The speed step was not tried with a real key.** Its client was written from Google's documentation and is tested against canned answers. The tool says so where it matters. Everything else was run end to end on a test site with planted faults.
- **Keyword research has not read a real Keyword Planner, Trends or Bing file.** Google and Microsoft do not document the layout of those downloads. The reader looks for the header row, finds the columns by their words and prints which it took. It is tested on invented files. If it misreads yours, open an issue with the header row of the file.
- **Google's suggestion address is not documented.** It can stop answering at any time. Keyword research then goes on with the files it was given. In testing, the address was replaced by a stand-in and never called.
- **The cluster map groups by words, so it cannot see that two names mean one thing.** It lists the pairs worth a look and waits for the results pages. A pair it does not list stays apart. Read the list of clusters once with that in mind.
- **The cluster map has not crawled a real site or read a real export.** It was run end to end on an invented shop with planted clusters, links and results pages, and its answers were compared with a key made by hand. The readers for exports and the crawler are the same files as in the other tools.
- **The internal linking plan has not crawled a real site or read a real export either.** It was run end to end on an invented shop of 37 pages with planted links, sentences and exports, and its answers were compared with a key made by hand. Google does not document the column names of the two Links report downloads, so the reader finds them by their words and prints which it took.
- **The linking plan finds sentences by their words.** It cannot tell whether a sentence is about the page. "Keep the compost away from the bin" holds the words of "compost bin" and is about slugs. Every proposed link is a candidate until someone has read it.
- **The redirect chain audit has not followed the redirects of a real site or read a real export.** It was run end to end on an invented shop served from a local address over http and https, with 101 planted start addresses, and its answers were compared with a key made by hand. A second state of the shop tested the comparison with the last audit.
- **The redirect chain audit sees what one client gets.** A redirect that depends on the device, the country, a login or a script stays unseen unless someone opens the page in a browser. It marks the pages where that is likely.
- **The llms.txt builder has not read a real site.** It was run end to end on the site of an invented software company served from a local address, with a planted old file, and its answers were compared with a key made by hand. A second state of the site tested the later run.
- **Nobody can show that an llms.txt is read.** The file is a proposal. Google Search does not use it, and no operator page that was read says that its assistant reads the file of other sites. The tool checks that the file is well formed and that the figures of its lines stand on the pages. It cannot check whether the file does anything.
- **The lines of an llms.txt are the agent's.** The script checks the figures of a line against the page and warns when a line shares few words with it. It cannot tell whether a claim is true, so read the file before it goes live.
- **Topic clusters are a way of planning, not a rule of Google's.** Nothing on Google's pages says that grouping pages around a hub improves ranking. What they do say about links is listed in [SOURCES.md](../SOURCES.md).
- **Rules of thumb are marked.** Thresholds such as 100 words for a thin page or three clicks for a deep page are habits of the trade. They are constants at the top of the script and can be changed.
- **Documentation changes.** Each documented rule carries the day it was read. [SOURCES.md](../SOURCES.md) lists them. If a rule has changed, open an issue.

## The shared parts

[sitecrawl.py](workflows/seo-technical-audit/scripts/sitecrawl.py) is the same file as in the content tools. It is copied into each tool so that every folder installs on its own, and `./run_tests.sh` fails when the copies differ. It is written with Python's standard library, fetches one address at a time, waits between requests and obeys robots.txt.

[gscexport.py](workflows/seo-keyword-research/scripts/gscexport.py) reads Search Console exports, and is shared in the same way. It finds columns by their words and never reads a missing number as zero.

The topic cluster map carries both files, and follows the same rules for words, spellings, figures and demand as keyword research, so both tools say the same about one list. The internal linking plan, the redirect chain audit and the llms.txt builder carry both files too.
