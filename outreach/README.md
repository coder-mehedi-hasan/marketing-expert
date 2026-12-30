# Outreach

Tools for approaching other sites and podcasts, from what anyone can open: what a site or a show publishes, who writes or was a guest there, and how it says it wants to be contacted. They say where each fact stands, and none of them sends anything.

- **2 built**: the podcast shortlist and the prospect pack, below.
- **Open**: the plan to get onto "best of" lists. It is in [ROADMAP.md](../ROADMAP.md#3-public-web-research).
- The reference catalog has 37 outreach skills. A `NEEDS.md` for this area, written from marketers' real needs, is still to come.

## Start here

| If you want to | Use |
|---|---|
| Find podcasts to be a guest on | [outreach-podcast-shortlist](workflows/outreach-podcast-shortlist/) |
| Know whether a podcast still publishes, and how often | [outreach-podcast-shortlist](workflows/outreach-podcast-shortlist/): the date of its last episode and its rhythm, from the feed |
| Know who was a guest on a show lately | [outreach-podcast-shortlist](workflows/outreach-podcast-shortlist/), `guests.csv` |
| Know where a show says how to pitch it | [outreach-podcast-shortlist](workflows/outreach-podcast-shortlist/): the show's own words, with the address beside them and the place they stand in |
| See what changed on your list of shows since last month | [outreach-podcast-shortlist](workflows/outreach-podcast-shortlist/), with `--previous` |
| Know how a site says it wants to be contacted, before you write to it | [outreach-prospect-pack](workflows/outreach-prospect-pack/) |
| Know whether a site takes guest articles, and what it asks of a writer | [outreach-prospect-pack](workflows/outreach-prospect-pack/): each pack quotes what the site takes, what it asks and what it does not want |
| See what a site already published on your subject, and who wrote it | [outreach-prospect-pack](workflows/outreach-prospect-pack/): its article rows and writer rows |
| Know which sites say no, name a price, or already link to you | [outreach-prospect-pack](workflows/outreach-prospect-pack/): its signals S4, S5 and S7 |
| See what changed on those sites since the last round | [outreach-prospect-pack](workflows/outreach-prospect-pack/), with `--previous` |
| Plan the links inside your own site | [seo-internal-linking-plan](../seo/workflows/seo-internal-linking-plan/), in the SEO pack |

The podcast shortlist finds shows, and it writes no pitch. The prospect pack works on sites that you name. It does not look for sites, and it does not write the message.

## Workflows

### [outreach-podcast-shortlist](workflows/outreach-podcast-shortlist/)

Finds podcasts where a founder, an author or another expert could be a guest, and hands over a short list with the evidence for each show.

- **You give**: the guest's name, the subject in one line, three to eight search terms, shows you know by exact title, two or three people like the guest who appear on podcasts, the language, and any feed addresses you have. Better with the folder of an earlier run.
- **You get**: `podcast-shortlist.md` with the show to write to first, `shortlist.csv` with the shows to pitch in order and what to check first for each, `shows.csv` with every show considered and why it was kept or dropped, `guests.csv`, `episodes.csv`, `routes.csv` and, on a later run, `changes.csv`.
- **Counted, then judged**: the script reads the latest 20 episodes of each show and counts. The agent then decides which shows fit and writes one row for each. The script refuses the file until every guest stands in the episode named, every quote stands where the row says, and every address stands beside the show's own words.
- **Is it still publishing**: the date of the last full episode, the number of episodes in the last 90 days, and the usual gap between episodes. "Active", "slow", "silent" and the rhythm are this tool's own labels. "Ended" rests on a documented tag in the feed that says no more episodes will come. A feed that the index marks dead is also counted as ended. The index documents that flag as a long run of failed pulls, so this second case is the tool's own choice.
- **Does it have guests**: a person tag with the role guest, on an episode, is documented and names a guest of that episode. A name after "with" in a title, or the words "my guest" in a description, is a pattern of this tool, in English only, and the report calls it a hint.
- **How to pitch**: only what the show publishes itself, in its feed text or on up to three pages of its own site: its words on guests, or a general contact. The owner, editor and webmaster addresses of a feed are never read, because no page read describes them as a way to propose a guest. No address is built or guessed.
- **Sites closed to tools, and pages that a script draws**: a site that its robots.txt closes, or that refuses the tool, is opened by no tool, and the agent's browser is a tool. A person may open the page and save its text, and the report says who saw it and when. Where a script draws the home page, the agent may open it once in its browser, and one guest or contact page that it links to.
- **A later run**: run it again with the first folder. The rows are carried over. A show whose status, route lines or site changed has to be read again before the list is accepted, and `changes.csv` lists what changed.
- **Cost**: nothing. The search needs a free key and secret of the Podcast Index, kept in the environment and never printed or stored. Feed addresses alone need no key. At most 120 calls to the index in one run, one second apart, and at most three pages of a show's site, two seconds apart, GET only.
- **What it will not do**: write the pitch, send anything, fill in a form, find an email that the show does not publish, estimate listeners or downloads, score or rank the shows, or say that a show takes guests when nothing it publishes says so.
- **How far it was tested**: on an invented world of 18 shows in a stand-in of the index and 14 other hosts, served from one computer. 783 points were compared with an answer key written by hand, and 0 differ. 53 changed agent files were tried: 37 refused, 16 accepted, as expected. Both on Python 3.13 and 3.9. A fresh agent followed the instructions alone, and an independent reader held the texts against the recorded facts. Not tested: the real Podcast Index API (no key was made and no call was sent), a real feed, a real show site and a real browser.

### [outreach-prospect-pack](workflows/outreach-prospect-pack/)

Reads a few public pages of each site you name and hands over one pack a site: what it is, who writes there, what it published on your subject, how it says it wants to be contacted, and what it says no to.

- **You give**: what you want (a link, a guest article, a partnership or press), the subject as one to eight words or short phrases, and 1 to 25 sites, named or as a pasted list. Better with your own name and domain, a list of hosts and addresses that said no before, the country this computer is in, and the folder of an earlier run.
- **You get**: `prospect-packs.md` with the one thing to start with, one pack a site in `packs/`, `04_packs.md` with all of them on one page, and the sheets `prospects.csv`, `routes.csv`, `writers.csv`, `articles.csv`, `lines.csv` and `signals.csv`. A later run adds `changes.csv` and `since-last.csv`.
- **Quoted, then checked**: the agent writes one row for each route, each writer and each article, and one line for each statement, and copies the words from the stored text of the page. The script looks for the words on the line that is named, and refuses the file until every quote, title and address is found there. When the words stand elsewhere on the site it says where. It corrects nothing.
- **Only what a site publishes for contact**: an address is kept only from the home page and the pages for contact, contributors, press, advertising and about. On articles, on listing pages and in feeds every address is masked before anything is stored. An address anywhere in the agent's file that the tool did not list for that site is refused, so a guessed or built address does not pass.
- **Names**: a person is named only as the writer of an article that is in the pack, or where the site puts a name beside a route. There is no staff list and no decision maker. Links to personal LinkedIn profiles are not kept.
- **Quotes and conclusions apart**: a quote line carries a site's words. The angle, a caution and the verdict are the agent's and rest on rows, counts and signals. A figure in them has to stand behind them. A conclusion with no figure is not checked: the script cannot tell whether the rows support it.
- **What it reads**: the home page and at most eleven more pages a site: the pages for contributors, contact, press, advertising and about, the listing page, the feed, and up to three articles on the subject. Fifteen a site with the pages you name.
- **Thirteen signals**: no address, form or phone link found; only a form; no page for contributors; lines that may say no; lines with words on payment; a newest feed item older than 365 days; a site that already names you or links to you; how many links to other sites in its articles carry `nofollow`, `sponsored` or `ugc`; an address that may be one person's; a page for contact, contributors, press or advertising that the tool may not read; nothing on the subject; one writer on every feed item; a no-reply address. Each says what it rests on: a fact read from the pages, arithmetic, a documented rule, or this tool's own word list or threshold.
- **The verdict**: pitch, hold or drop, with the reason and the rows behind it. A pitch needs a route and a first step, and has to rest on every line where the site says no. SKILL.md has a short table of rules for the verdict, which is this tool's own choice. The script does not check a verdict against that table.
- **Pages a script draws, pages that said no, pages behind a sign-in**: when a script draws a page, the agent may open it once in a browser and store what it saw. A page that robots.txt closes, or that answered 403 or 429, is opened by no tool. A person may open it and paste the text, and the pack says which rows rest on that. A page behind a sign-in is stored by nobody, and the pack names it below the routes.
- **The leave-out list**: no host on it is asked for anything, its subdomains included, and an address on it is masked on every page. The run folder keeps how many entries the list has, not what is on it.
- **A later run**: run it again with the first folder. The rows are carried over and the verdicts are not, a quote that the page no longer holds is refused until the row is corrected, and `changes.csv` lists each route, each line where a site says no and each verdict that changed.
- **Cost**: nothing. No key and no account. At most twelve pages a site found by the tool, one request at a time, two seconds apart, GET only, within robots.txt. No form is sent and no mailto link is opened.
- **What it will not do**: find prospects, give a verified address or a decision maker, guess or build an address, read a page behind a sign-in, give a score or a measure of authority or traffic, write or send the message, or say whether a message is allowed by law.
- **How far it was tested**: on invented sites served from this computer, against an answer key written by hand. 602 points were compared with the key and none differs. Of 104 changed agent files, 82 are refused and 20 accepted as the key says, and 2 were judged by eye. A fresh agent on a smaller model then did the whole run from the instructions alone: `finalize` accepted its file at each of three tries, and its result agreed with the key on all 40 points that do not depend on judgement. Its verdicts were those of the key of that time for 3 of 7 sites, because the instructions then had no table of rules for the verdict. Its 19 stumbles, and what an independent reader found (31 statements and wordings that say more than the record or more than the tool does, and 6 groups of limits with no stated basis), went into a second round of fixes. Two wordings followed in a third, and every check was run again after each. No real website, no real browser and no page in another language than English has been read yet, and the instructions as changed in that second round, the new table of rules for the verdict among them, were tried by no second fresh agent.

## What free data can and cannot do here

| This tool has | This tool does not have |
|---|---|
| What a show publishes: its feed, the dates, titles and descriptions of its episodes, its person tags, and its own site | Anything said in an episode. Nobody listens |
| The Podcast Index, which finds a show by words in its title, its author and its owner | A search of episode descriptions by subject, and a library of shows sorted by topic |
| The contact route that the show itself writes down | Host and booking emails that are looked up elsewhere |
| The show's own words on its audience, quoted as its claim | Listeners, downloads or subscribers. No source read for this tool publishes them |
| Dates, from which the tool works out its own labels | A rule on what an active podcast is. No page read gives one |
| What a site publishes on a few of its own public pages, read from where this computer is, at one moment | A list of prospects. You name the sites |
| The addresses, forms and phone links that a site publishes for contact, each with its page and line | A verified address, an address for a person that the site does not publish, or a test of whether an address works |
| The names a site puts on its own articles | A decision maker, a staff list or a person's profile |
| The HTML the server sends, and what the agent's browser or a person saw | A browser of its own, and anything behind a sign-in |
| Counts of feed items, and of the links in the articles it read | A measure of a site's authority or traffic. No page read gives one |

A paid service for podcast guesting may look up host and contact emails, write a question for the host and a first note, and search a library of its own. The podcast shortlist does none of the three. It names a route only where the show publishes one, and the user writes the pitch.

## Where the rules come from

[SOURCES.md](../SOURCES.md#what-is-documented-about-podcast-feeds-and-the-podcast-index) lists what the terms and the documentation of the Podcast Index, the podcast namespace, Apple's guide and RSS 2.0 say, and what no page says. The podcast shortlist's own [method.md](workflows/outreach-podcast-shortlist/references/method.md) lists every count, every label, every check and each choice of the tool.

[SOURCES.md](../SOURCES.md#what-is-documented-about-unsolicited-email-published-addresses-and-paid-links) lists what official pages say about unsolicited email, about personal data, about paid links and about addresses in links, feeds and markup, and what no page says. The prospect pack's own [method.md](workflows/outreach-prospect-pack/references/method.md) lists which pages are read, what is never kept, every signal and each choice of the tool.
