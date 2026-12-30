# Research

Tools that read what anyone can open: the public pages of rivals, set beside your own. And one that reads the reviews you bring as files.

- **3 built**: the pricing page benchmark, the competitor teardown and the review mining report, below.
- The reference catalog has 47 research skills. A `NEEDS.md` for this area, written from marketers' real needs, is still to come.

## Start here

| If you want to | Use |
|---|---|
| See your plans and prices beside those of your rivals | [research-pricing-page-benchmark](workflows/research-pricing-page-benchmark/) |
| Know how big each rival's yearly discount really is | [research-pricing-page-benchmark](workflows/research-pricing-page-benchmark/): it works the saving out from the two listed prices |
| Know what your own pricing page leaves out | [research-pricing-page-benchmark](workflows/research-pricing-page-benchmark/), its findings with a G |
| Decide whether you need a free plan or a trial because the others have one | [research-pricing-page-benchmark](workflows/research-pricing-page-benchmark/), its findings with a D. They give counts, not a verdict |
| See whether a rival changed its prices | [research-pricing-page-benchmark](workflows/research-pricing-page-benchmark/), with `--previous` |
| Know what a rival claims, to whom, and what it shows for it | [research-competitor-teardown](workflows/research-competitor-teardown/) |
| See what a rival announced lately and which roles it advertises | [research-competitor-teardown](workflows/research-competitor-teardown/): releases by month and open roles by team, from its changelog and its careers page |
| Know where a rival names you on its own pages | [research-competitor-teardown](workflows/research-competitor-teardown/), with your own site in the run: its signal S6 |
| See what changed on a rival's pages since last time | [research-competitor-teardown](workflows/research-competitor-teardown/), with `--previous` |
| Know what customers praise and fault in your reviews, in their own words | [research-review-mining](workflows/research-review-mining/) |
| See what reviewers say about a rival, and where the two of you differ | [research-review-mining](workflows/research-review-mining/), its findings D1 to D4. A difference is marked clear only when a test passes, and the report says what the test assumes |
| Know why customers switched to you, or away from you | [research-review-mining](workflows/research-review-mining/), its findings W1 and W2 and `switches.csv` |
| Find a fault that happy customers name too | [research-review-mining](workflows/research-review-mining/), its finding H1 |
| Hand the product team quotes that are word for word what customers wrote | [research-review-mining](workflows/research-review-mining/), `points.csv` |
| See what changed in the reviews since last time | [research-review-mining](workflows/research-review-mining/), with `--previous` |
| Know which of your claims have customers' words behind them | [brand-positioning-evidence](../brand/workflows/brand-positioning-evidence/), in the brand pack. It takes the files of the review mining report and of the competitor teardown |
| Know what stands between a visitor and the sign-up on one page | [conversion-landing-page-audit](../conversion/workflows/conversion-landing-page-audit/), in the conversion pack |
| Keep track of what rivals publish | [content-rival-tracker](../content/workflows/content-rival-tracker/), in the content pack |
| Know what people say on Reddit about your topic, from the threads you bring | [reddit-listening-report](../reddit/workflows/reddit-listening-report/), in the Reddit pack |

The benchmark compares the pricing pages of several sites. The [landing page audit](../conversion/workflows/conversion-landing-page-audit/) reads one page of your own closely, for the visitor.

The teardown reads what a rival says about itself on a handful of pages. For prices plan by plan use the benchmark, and for what a rival publishes on its blog use the [rival tracker](../content/workflows/content-rival-tracker/).

## Workflows

### [research-pricing-page-benchmark](workflows/research-pricing-page-benchmark/)

Sets your pricing page beside those of two to five rivals, plan by plan, and says what yours leaves out and where it differs from most.

- **You give**: the address of your pricing page and of two to five rivals' pages, eight at most. A home page works too: the tool follows its link to the pricing page. Better with one line on who buys, the country the buyers are in, and the folder of an earlier run.
- **You get**: `pricing-benchmark.md` with the one thing to do first, `plans.csv` with every plan and add-on in each billing view, `limits.csv` with the limits lined up, `sites.csv` with the packaging of each site, `findings.csv`, `moves.csv` and, on a later run, `changes.csv`.
- **Copied, then checked**: the agent writes one row for each plan in each billing view and copies the price as the page shows it. The script then looks for every plan name, price, limit and term in the stored text of that page, and refuses the file until each one is found. A price typed from memory, or worked out, does not pass.
- **The yearly saving**: worked out from the monthly and the yearly price of the same plan, as a percentage and in months. When the page states a saving, such as "Save 20%", the two stand side by side, and a gap of more than one point is a finding.
- **What is compared, and what is not**: entry prices are compared only in the same currency, unit and billing view. A price in euros is not set against one in dollars, and a price for each user is not set against one for the whole team. The report names each price that was left out, with the reason. Nothing is converted.
- **Limits lined up**: "Up to 5 users" and "5 seats" get one label, which the agent chooses, and each page's own words stay beside it. The report says that the lining up is a judgment.
- **24 findings**: 11 on what your own page does not say, such as what a price is for, the unit, the currency behind a "$", tax, a stated saving that the prices do not give, and markup that names another price than the page shows. 13 on where your page differs from most rivals: a free plan, a trial, the billing views, the unit, the number of plans, and limits and terms that most of them publish. Each gives its counts and says what it rests on: a fact read from the pages, arithmetic, this tool's own choice of what "most" means, or, for the markup finding alone, a documented rule of Google's.
- **Moves**: up to ten, each of the kind `say`, `test` or `ask`, tied to the findings and rows behind it. A figure in a move has to come from there. A difference alone is no reason to act, and the tool says so.
- **Pages that a script draws, and pages closed to tools**: when the HTML holds no price, the agent may open the page once in a browser and store what it saw. A page that robots.txt closes, or that refuses the tool, is opened by no tool. The owner may open it and paste the text, and the report says which rows rest on that.
- **A later run**: run it again with the first folder. The rows are carried over, a price that the page no longer holds is refused until the row is corrected, and `changes.csv` lists each price, limit and plan that changed.
- **Cost**: nothing. No key and no account. One page a site, two when you give a home page, and at most three more views. One request at a time, two seconds apart, GET only.
- **What it will not do**: name the right price, estimate a price that is not published, convert a currency, forecast what a change brings, give a score, or say whether a page follows the law on showing prices.
- **How far it was tested**: on invented pricing pages served from a local address, against a key made by hand with 215 points. 72 filled-in files that were each changed in one place tested the checks of the last step, and a second state of the pages tested the later run. A fresh agent then ran it from the instructions alone, and an independent reader held its outside claims against the pages that were read. What they found was changed, and the changed instructions were not tried by a second fresh agent. The tool has not read a real pricing page, and no look from a real browser was stored with it. Its word lists for periods, units and terms are English.

### [research-competitor-teardown](workflows/research-competitor-teardown/)

Reads a few public pages of one rival, or of up to five, and hands over what they say, what they announced, which roles they advertise, and what you can do about it.

- **You give**: the home page of one to five rivals. Better with your own home page, one line on who buys, what the teardown is for, the country this computer is in, pages you know already such as a changelog or a careers page on a job board, text you are allowed to paste, and the folder of an earlier run.
- **You get**: `competitor-teardown.md` with the one thing to start with, `lines.csv` with every statement beside its page, its line and the words that stand there, `side-by-side.csv`, `releases.csv`, `roles.csv`, `sites.csv`, `signals.csv`, `moves.csv` and, on a later run, `changes.csv`.
- **Quoted, then checked**: the agent writes one line for each statement and copies the words from the stored text of the page. The script looks for the words on the line that is named, and refuses the file until every quote, release title, date, role title and place is found there. When the words stand on another line it says which. It corrects nothing.
- **Quotes and conclusions apart**: a quote line carries the words of a page. A reading is the agent's conclusion. It has no evidence of its own and rests on quote lines, counts and signals, so it stays one step from the pages. A figure in a statement has to stand in a quote or a count behind it. A conclusion with no figure is not checked: the script cannot tell whether the rows support it.
- **No private numbers**: revenue, traffic, headcount, ad spend, funding and market share are never estimated, and every report says so. A word for one of them is refused in a reading or a move unless a quote behind it uses the word. A figure that the rival states may be quoted, and is marked as its own figure, not checked.
- **What it reads**: the home page and up to nine pages it links to: pricing, product, customers, comparison, integrations, changelog, careers and about. Pages you name come on top, twenty a site at most. A feed can be read as well.
- **Releases and roles**: the agent enters one row for each release and each open role, and the script counts them: releases in the last 30, 90 and 365 days, the days since the newest, releases by theme, roles by team and by place. A count is empty, not zero, when no such page was read.
- **Nine signals**: a kind of page that was not found, a page that needs a look, a pricing page with no price that points to sales, a newest release older than 90 days, more than half of the open roles in one team, a rival that names you, markup that states a number of employees or a founding date, a job posting whose end date has passed, and words on trust that a rival's pages hold and yours do not. Each says what it rests on: a fact read from the pages, arithmetic, or this tool's own choice of a threshold.
- **Moves**: up to ten, each of the kind `say`, `test`, `ask` or `watch`, tied to the lines, counts and signals behind it. A figure in a move has to come from there.
- **Pages a script draws, pages that said no, pages on another host**: when a script draws a page, the agent may open it once in a browser and store what it saw. A page that robots.txt closes, or that answered 401, 403 or 429, is opened by no tool. A person may open it and paste the text, and the report says which lines rest on that. A link to another host, such as a job board, is never followed by the tool itself: the agent decides whether the host is the rival's, and `forget` takes a page out again that turns out not to be.
- **Pasted text**: reviews that the user exported, or another text that is no page of the site, come in only as pasted text. Their lines stand in a section of their own, apart from what the rival says itself.
- **Hidden lines, and lines that speak to a tool**: text that the markup hides at load is kept and marked. A line that tells an AI assistant what to say is listed with its page and line, is not followed, and its words are shown in no result file.
- **A later run**: run it again with the first folder. The rows are carried over, a quote that the page no longer holds is refused until the row is corrected, and `changes.csv` lists the lines, releases, roles, price mentions and counts that changed.
- **Cost**: nothing. No key and no account. Ten pages a site found by the tool, twenty at most, one request at a time, two seconds apart, GET only, within robots.txt.
- **What it will not do**: estimate a private number, compare prices plan by plan, follow a blog, read a review site or Google's results, give a score or a forecast, or say whether a comparison is allowed by law.
- **How far it was tested**: on invented company sites served from this computer, against an answer key written by hand. 993 points were compared with the key and none differs. Of 96 changed agent files, 81 are refused and 14 accepted as the key says, and 1 was judged by eye. A fresh agent on a smaller model then did the whole run from the instructions alone: `finalize` accepted its file at the first try, and its result agreed with the key on all 157 points that the key fixes. Its 19 stumbles, and the 20 wordings that an independent reader found to say more than the record, went into a second round of fixes, after which every check was run again. No real website, no real browser and no page in another language than English has been read yet, and the instructions as changed in that second round were tried by no second fresh agent.

### [research-review-mining](workflows/research-review-mining/)

Reads the reviews you bring as files and hands over what customers praise, fault, wish for, compare you with and switched for, each with its count and with quotes that are checked against the reviews.

- **You give**: review files for your own product, for one to five rivals, or for both, six products at most. A file is an export of your own account, a sheet, a JSON file, or text that a person copied by hand. Better with one line on who buys, and the folder of an earlier run.
- **You get**: `review-mining.md` with the one thing to do first, `points.csv` with every point and its quote, `themes.csv` with the counts, `compare.csv` with your product beside each rival, `others.csv` and `switches.csv` with who else is named and who switched, `reviews.csv`, `findings.csv`, `moves.csv`, and on a later run `since-last.csv` and `changes.csv`.
- **Files only**: the tool sends no request to any site, and has no option that does. Nine review sites and app stores were checked for it. None says that a tool may read its review pages. G2, Trustpilot and Yelp forbid it in their terms, Google's and Apple's terms bar automated access in narrower words, and for three sites the terms could not be read. So the user brings the reviews. A file that another tool saved from a page is taken only with the words that say why that is allowed, and every report prints them.
- **Quoted, then checked**: the agent reads each review and writes its points: praise, complaint, wish, comparison or switch, each with a theme and a quote. The script looks for every quote in the stored text of that review, as one unbroken passage of 3 to 40 words in the title or in one part, and refuses the file until each one is found. It corrects nothing. A quote with an email address or a phone number is refused.
- **Pasted text and its untouched copy**: text that a person copied is split into reviews by cutting only. With the untouched copy beside it, the tool looks up every line of every review in that copy, and a changed word or two joined lines are refused. Without the copy the report says that the split was not checked.
- **Names stay out**: columns with a reviewer's name, email address, phone number or profile are never stored, and lines such as `by:` are dropped. A name inside the text the script cannot see, and the instructions tell the agent to watch for it. A review whose text holds an address or a number is named before the reading starts.
- **Each review once**: a review that stands in two files is kept once. Pairs that may be the same review are listed for the agent, who decides. A review counts once for a product, a kind and a theme, however many points it has there.
- **Shares and differences**: a share is shown from 20 coded reviews on, and below that only the count. A difference between your product and a rival is tested with Fisher's exact test and marked clear, not clear or too few. The 5% line is a convention, the test assumes two random samples, and review sets are not that: every report says so, and prints how many pairs were tested and how many would pass on average if nothing differed. No p value is printed.
- **Seven findings**: four on clear differences in praise and in faults (D1 to D4), two on switches to and away from your product with the reasons that the reviews give (W1, W2), and one on a theme that reviews with a high rating fault (H1). Each gives its counts and says what it rests on.
- **Moves**: up to ten, each of the kind `say`, `fix`, `answer` or `ask`, tied to the findings and counts behind it. A figure in a move has to come from there, and a passage in quotation marks has to be a quote of a review.
- **A later run**: run it again with the first folder. The coding of every review that is still in the set is carried over, `since-last.csv` counts what is new, gone, changed by its writer or to be coded again, and `changes.csv` gives each count last time, now, and among the new reviews alone.
- **For other tools**: `04_mining.json` holds every table as data, and `references/deliverables.md` documents each file and column. The [positioning evidence report](../brand/workflows/brand-positioning-evidence/) reads it.
- **Cost**: nothing. No key, no account and no request to any site.
- **What it will not do**: collect reviews, read a review site, give a sentiment score or a rating, write or rewrite a review, say what a change will bring, or say whether a quote may be used in an advert.
- **How far it was tested**: on invented reviews of four invented products, given as files, against a key made by hand with 422 points: 354 on a first run, 54 on a run two months later and 14 on a run cut by date and by number. 87 filled-in files that were each changed in one place tested the checks of the last step, and 24 changed files and commands tested the reading. A fresh agent then ran it from the instructions alone on 58 rows, and an independent reader held 64 outside claims against the pages that were read. What they found was changed, and the changed instructions were not tried by a second fresh agent. Not tested: a real export from Play Console or from a Business Profile, text copied from a real review site, reviews in another language than English, a set of several hundred reviews read by an agent, and Python 3.8 itself.

## What free data can and cannot do here

| This tool has | This tool does not have |
|---|---|
| The list prices on public pages, read from where this computer is, at one moment | What customers pay after a discount or a deal, and the price of a plan that is sold through sales |
| The HTML the server sends, and what the agent's browser or a person saw | A browser of its own that opens each page as a visitor from a country you choose. A page can show other prices elsewhere |
| Both billing views, when the second has its own address or somebody flips the switch | A switch that it flips itself |
| Each price in the currency of its page | One currency for all. It converts nothing |
| Counts over the rivals you chose | A market. A handful of rivals is no sample |
| What a rival's own public pages say, read from where this computer is, at one moment | What a rival earns, how many visitors it has, how many people work there or what it spends. The teardown estimates none of them |
| The releases a rival chose to announce, and the roles it advertises today | Everything it shipped, and how many people it will hire |
| The HTML the server sends, and what the agent's browser or a person saw | A browser of its own that opens each page as a visitor from a country you choose |
| Review text that you paste | Review sites, their ratings, and what Google shows for a name |
| The reviews you bring as files: an export of your own account, or text a person copied by hand | Reviews collected from a review site. No site that was checked says that a tool may read its review pages |
| The stars and the dates that stand in your files | The rating a site shows, and a site's labels such as "invited" or "incentivised", unless your file has them as a column |
| Counts over the reviews you chose to bring | A sample of customers. Nobody who writes a review is drawn at random |
| Themes that the agent names after reading, with every quote checked | A fixed list of themes that is the same for every company, or a sentiment score |

A paid benchmark adds one thing this tool cannot bring: it opens each page in a real browser as a visitor from a country you pick, and flips the billing switch itself. The rows, the arithmetic, the checks and the moves work the same without it.

One paid teardown whose product page was read says that it reads the pages as a visitor from a country picked from a list, and that it reads Google's results and reviews with their ratings. This one does none of the three. It reads a changelog and job posts, which that product page does not name.

A paid review mining report adds one thing this one does not bring: it collects up to 110 public reviews for each product from three review sites by itself, and its page does not say how. This one collects nothing. The coding, the quote check, the counts, the test and the moves work the same on the files you bring, and it also reads an app store's export of your own reviews.

## Where the rules come from

[SOURCES.md](../SOURCES.md#what-is-documented-about-prices-on-a-page) lists what official pages say about price markup and about showing prices, and what no page says. The benchmark's own [method.md](workflows/research-pricing-page-benchmark/references/method.md) lists every finding, the arithmetic and each choice of the tool.

[SOURCES.md](../SOURCES.md#what-is-documented-about-job-posts-company-markup-and-naming-a-rival) lists what official pages say about job posts in a page's markup, about what markup may state about a company, and about naming a rival in your own marketing. The teardown's own [method.md](workflows/research-competitor-teardown/references/method.md) lists every count, every signal and each choice of the tool.

[SOURCES.md](../SOURCES.md#what-is-documented-about-customer-reviews) lists what each site's robots.txt and terms say about reading reviews, what an export of your own reviews holds, and what official pages say about fake reviews and personal data. The review mining report's own [method.md](workflows/research-review-mining/references/method.md) lists every refusal, the arithmetic and each choice of the tool.
