# Research

Tools that read what anyone can open: the public pages of rivals, set beside your own.

- **1 built**: the pricing page benchmark, below.
- **Open**: the competitor teardown and the review mining report. They are in [ROADMAP.md](../ROADMAP.md#3-public-web-research).
- The reference catalog has 47 research skills. A `NEEDS.md` for this area, written from marketers' real needs, is still to come.

## Start here

| If you want to | Use |
|---|---|
| See your plans and prices beside those of your rivals | [research-pricing-page-benchmark](workflows/research-pricing-page-benchmark/) |
| Know how big each rival's yearly discount really is | [research-pricing-page-benchmark](workflows/research-pricing-page-benchmark/): it works the saving out from the two listed prices |
| Know what your own pricing page leaves out | [research-pricing-page-benchmark](workflows/research-pricing-page-benchmark/), its findings with a G |
| Decide whether you need a free plan or a trial because the others have one | [research-pricing-page-benchmark](workflows/research-pricing-page-benchmark/), its findings with a D. They give counts, not a verdict |
| See whether a rival changed its prices | [research-pricing-page-benchmark](workflows/research-pricing-page-benchmark/), with `--previous` |
| Know what stands between a visitor and the sign-up on one page | [conversion-landing-page-audit](../conversion/workflows/conversion-landing-page-audit/), in the conversion pack |
| Keep track of what rivals publish | [content-rival-tracker](../content/workflows/content-rival-tracker/), in the content pack |

The benchmark compares the pricing pages of several sites. The [landing page audit](../conversion/workflows/conversion-landing-page-audit/) reads one page of your own closely, for the visitor.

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

## What free data can and cannot do here

| This tool has | This tool does not have |
|---|---|
| The list prices on public pages, read from where this computer is, at one moment | What customers pay after a discount or a deal, and the price of a plan that is sold through sales |
| The HTML the server sends, and what the agent's browser or a person saw | A browser of its own that opens each page as a visitor from a country you choose. A page can show other prices elsewhere |
| Both billing views, when the second has its own address or somebody flips the switch | A switch that it flips itself |
| Each price in the currency of its page | One currency for all. It converts nothing |
| Counts over the rivals you chose | A market. A handful of rivals is no sample |

A paid benchmark adds one thing this tool cannot bring: it opens each page in a real browser as a visitor from a country you pick, and flips the billing switch itself. The rows, the arithmetic, the checks and the moves work the same without it.

## Where the rules come from

[SOURCES.md](../SOURCES.md#what-is-documented-about-prices-on-a-page) lists what official pages say about price markup and about showing prices, and what no page says. The tool's own [method.md](workflows/research-pricing-page-benchmark/references/method.md) lists every finding, the arithmetic and each choice of the tool.
