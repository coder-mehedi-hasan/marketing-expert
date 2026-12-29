# Method

- [How a page is asked for](#how-a-page-is-asked-for)
- [What is read from a page](#what-is-read-from-a-page)
- [Reading a price](#reading-a-price)
- [How the rows are checked](#how-the-rows-are-checked)
- [The arithmetic](#the-arithmetic)
- [The findings](#the-findings)
- [What research says](#what-research-says)
- [A later run](#a-later-run)
- [The limits, and this tool's choices](#the-limits-and-this-tools-choices)

## How a page is asked for

For each site, in the order given:

1. **robots.txt**, fresh, with up to 5 redirects. When there is none (404, 410 and other answers from 400 to 499, except 429), everything is allowed. The file is asked for once a host in one command, also when one form of the host leads to the other. When it cannot be read (429, a server error, no answer, too many redirects, or it leads to another host), the site is not read.
2. **The pause.** A `Crawl-delay` for this tool, else for `*`, is obeyed up to 30 seconds. A site that asks for more is not read.
3. **A closed address** is not asked for, and nothing else is either.
4. **The page**, with GET. Up to 5 redirects are followed, each checked against robots.txt first. A redirect to another host ends the reading. The bare name and `www.` count as one host. Other subdomains are other hosts.
5. **The answer.** 200 with HTML is read. 401, 403 and 429 are a refusal. Every other status is an error. An answer that is no HTML is not a web page.
6. **A home page** (the path is `/`, and no price is on it) leads one step further, to the first link of the same host whose path or words hold "pricing", then "plans", then "prices", then "price". If that page is closed or cannot be read, the site has that state.

Between two requests to one host there is a pause: 2 seconds by default, never under 1. It is one request at a time, with no cookies. `fetch` follows the same rules and waits before its first request too, because `measure` may have ended a moment ago. `look` and `finalize` send nothing.

## What is read from a page

**The text**, one line for each block of the page. A table row is one line, with ` | ` between its cells. A table that holds another table lays out a page and is not read as rows. Left out: scripts, styles, templates, drawings, `noscript`, menus (`nav`), `footer` and embedded frames. Text in `header`, `aside` and `form` stays. Text that the markup hides (`hidden`, `aria-hidden="true"`, an inline `display:none`) stays too, and is marked "hidden at load".

**Then, each with its line:** price mentions with the period and unit words beside them; attributes whose name begins with `data-` and speaks of a price and whose value is a number; switches for the billing view, with the address of a side that is a link, and for the currency; buttons; tables; headings with what follows them; words on terms; prices in JSON-LD and in the meta tags `product:price:amount` and `product:price:currency`.

**A side of the billing switch with its own address** is offered as a ready `fetch` command when the link stays on the host and its words name a billing view and nothing else. "Annual report" is no side of a switch.

**Which words belong to a price.** Those between the price and the next price on its line. If there are none, those anywhere on its line. If there are none, those on the next line, when that line holds no digit and has at most four words. In a table row only the cell of the price counts.

**Unit words** come from a fixed list ("per user", "per seat", "per 1,000 emails"). When nothing on the list is there, "per" or "/" with one to three words behind it is taken, such as "per staff member". These words are hints for the agent and decide nothing.

**When a page needs a look.** It has the state "read, prices need a script" when no price is in its text or attributes, and one of these is true:

- there is an empty `div` with the id `root`, `app`, `__next` or `__nuxt`, a `noscript` text that asks for JavaScript, or no word at all;
- there are fewer than 50 words, and none of them points to sales ("contact sales", "talk to sales", a quote, a demo, "custom").

Every other page without a price is "read". `02_found.md` then names the line that points to sales. When there is no such line, it says so and suggests one look in a browser, because a long page can also draw its prices with a script. Signs of a script are not listed for a view that shows a price.

## Reading a price

A price mention is a currency sign or code next to a number, in either order, with or without a space.

| Written | Read as | Rule |
|---|---|---|
| `1,299.00` and `1.299,00` | 1299 | With both signs the last is the decimal sign |
| `1,299` and `1.299` | 1299 | One sign with exactly three digits behind it separates thousands |
| `0.299` | 0.299 | Unless the part before it is 0 |
| `12,5` and `12.50` | 12.5 | Any other number of digits: it is the decimal sign |
| `1 299` and `1'299` | 1299 | A space or an apostrophe between groups of three separates thousands |
| `10k`, `2M` | 10000, 2000000 | `k`, `K`, `M`, `B` and `bn` directly behind the number multiply it |
| `29,-` | 29 | |
| `$29` with a raised or small `99` | 29.99 | Two raised digits are cents. One raised digit is a footnote and is not joined to the price |

**Signs that this tool reads one way:** the signs for euro, pound, rupee, won, lira, shekel and zloty, and `R$`, `US$`, `A$`, `AU$`, `C$`, `CA$`, `NZ$`, `S$`, `HK$`. **Signs that it treats as having several readings:** `$`, `kr` and the yen sign. For these the tool looks for a code that fits the sign, first in the markup and then in the text. If there is exactly one, that code is the guess, and the mention says where it came from. Otherwise there is no guess. Words that name a currency count last: "US dollars", "Canadian dollars", "Australian dollars", "euros" and "pounds sterling", anywhere in the text. In running text a code counts beside a number, in brackets, or behind words such as "in" and "prices", so that "PHP 8.2" or "CAD software" is not taken for a currency.

A number on each side of a sign is ambiguous. A sign set close to one of them belongs to that one. Otherwise `$` and the other single signs written in front take the number behind them, and the euro sign, `kr`, zloty and codes take the number before them.

## How the rows are checked

Words are looked for in the view that the row names, without regard to case. White space counts as one space, so words over two lines are found. Curly and straight quotes are the same, and so are the different dashes. Only whole words and whole numbers count: "Pro" is not found in "Products", and "$29" is not found in "$290" or "$29.50". "Pro" is found in "ProMost popular", because two pieces set side by side on a page can run together in its text.

`finalize` lists every problem at once and writes nothing while there is one. It refuses:

1. the file of another run, a site that is missing, unknown or named twice, and a site with a view but no row, no `no_prices` and no `skip`;
2. a value outside its list, and a view that the site does not have;
3. a plan name that the view does not hold;
4. a `price_as_shown` that is neither in the text nor an attribute value listed for the view, and a `price` that is not the number it reads as;
5. a price with no currency, and a currency that is not three capital letters;
6. no price and no `price_words`, a price on a plan that is not published, and a free plan with a price above 0;
7. `trial_days` that the view does not hold or that has no `trial_words`, and trial words, highlight, button, unit words, terms or limits that the view does not hold;
8. a limit whose label is not in `limit_labels`, a value that is not in its words, and "unlimited" where the words do not say so;
9. a price per year billed monthly, a price billed once that is not per once, and two rows for the same plan and billing;
10. `no_prices` that the page does not hold or that stands beside a price, and a `stated_saving` that the page does not hold;
11. a figure in `puts_first` or `note` that no view of the site holds;
12. a site with `"read_again": false`, with the view that is missing or whose text differs;
13. more than ten moves, a move that lacks a part, a reference that does not exist, and a figure in `move` or `why` that nothing the move rests on holds. Figures in `first_step` and `watch` are not checked;
14. a field that the tool does not know, at any level, and a change to `run`, `site`, `role` or `state`.

What this check cannot do: it finds the words, not their meaning. A price of one plan written into the row of another passes when both stand in the view. A short text such as "5" is easy to find. Read the rows against the page yourself.

## The arithmetic

| Figure | How |
|---|---|
| A month | The price per month as listed, or a price per year divided by 12, to two decimals |
| A year | The price per year as listed, or 12 times the price per month |
| Saving | 1 minus the yearly price a month divided by the monthly price a month, in percent with one decimal. It needs both prices of one plan, in the same unit and currency. A yearly price of 290 and a monthly price of 29 give 1 - 24.17 / 29 = 16.7% |
| Saving in months | The same share of 12, with one decimal |
| Entry price | The cheapest published plan above 0, billed monthly where the site has that, else yearly. An add-on with `unit` usage is shown beside it and is not added |
| Place of a plan | The order of the names in the text of the view. For each name the first of these counts: a line or table cell that is the name alone, or the name with the plan's own `highlight` words; a heading that begins with the name; a heading that holds it; any line that holds it. So a name in the headline does not move a plan forward |
| Order | The prices in the order of the plans: cheapest first, dearest first or mixed |
| Prices that end in 9 | The last written digit, once zero cents are dropped. 29, 29.00, 4.99 and 0.49 end in 9. 29.90, 29.50 and 290 do not |

**Entry prices are compared** when currency, unit and billing view are the same. Usage prices also need the same unit words, because "per 1,000 emails" and "per GB" are both usage. A price with no unit is compared with nothing. Each site that is left out is named with the reason. **Savings** are percentages, so they are compared across currencies, by the largest saving of each site.

## The findings

A finding has a code, a kind (`gap`, `difference` or `note`) and a basis: a fact, arithmetic, something documented, or this tool's choice. G needs an own page. D needs an own page and two rivals that have the fact. "Most" is more than half of those rivals.

| Code | Kind | Fires when | Basis |
|---|---|---|---|
| G1 | gap | The own page publishes no price above 0 | fact |
| G2 | gap | A price above 0 has `per` "not said" | fact |
| G3 | gap | A price above 0 has `unit` "not said" | fact |
| G4 | gap | The currency is only a sign with several readings, and no view names a code that fits | fact, and this tool's choice of signs |
| G5 | note | `tax` is "not said" | fact |
| G6 | gap | The stated saving is more than one point away from the saving of every plan | arithmetic |
| G7 | gap | A plan costs the same or more a month when billed yearly, to two decimals | arithmetic |
| G8 | gap | A price above 0 in the markup is not in the text of any view. Silent when no view shows a price. Structured data and the `product:price` tag give a finding each | for structured data, documented: Google's structured data policies. For the tag, fact |
| G9 | note | No price is in the HTML, and rows come from a look | fact |
| G10 | note | Crossed-out prices are on the page | fact |
| G11 | note | The entry price is a "from" price | fact |
| D1 | difference | Most rivals have a free plan and the own page has none, or the other way round | fact |
| D2 | difference | The same for a free trial, with the days | fact |
| D3 | difference | The own entry price is the highest or the lowest of those compared, with at least two rivals | fact |
| D4 | difference | Most rivals give a saving for yearly billing and the own page gives none, or its saving is the lowest or highest | arithmetic |
| D5 | difference | The number of plans is outside the range of the rivals | fact |
| D6 | difference | Most rivals share a unit that the own page does not use | fact |
| D7 | difference | Most rivals publish a limit that the own page does not. A limit that only the own page publishes is a note | fact, and the agent's lining up |
| D8 | difference | Most rivals highlight a plan and the own page does not, or the other way round | fact |
| D9 | difference | The same for a plan with no published price | fact |
| D10 | difference | Most rivals offer monthly billing and the own page yearly only, or the other way round | fact |
| D11 | difference | Most rivals state a money-back promise, "cancel any time" or "no credit card", and the own page does not | fact, by English word lists |
| D12 | note | The own page lists the dearest plan first and most rivals the cheapest, or the other way round | fact |
| D13 | note | The own currency is that of no rival, so no price was compared | fact |

Two counts are used. D11 reads the words of the pages, so it counts every rival page that was read and not skipped. The other D findings rest on the rows, so they count the rivals with plan rows, and a rival that publishes no price is not among them. D4 and D10 also leave out a site that has a billing switch and rows for one side only, because its other side is not known. When that site is the own page, both are silent.

A difference is not a fault. No page read for this tool names a right price, a right number of plans, a place for the highlighted plan or a usual discount.

## What research says

These abstracts are reasons to test something, and no more. All four are about choices or prices. None is about a software pricing page, and none gives a figure for what a change brings.

- **Huber, Payne and Puto (1982).** Adding an alternative that one item dominates and another does not can raise the share of the item that dominates it.
- **Simonson (1989).** A brand gains share when it becomes the middle option of a set. This effect and the one above are stronger among people who expect to justify their choice to others.
- **Thomas and Morwitz (2005).** In five experiments, a price that ends in 9 was perceived as smaller than a price one cent higher only when the leftmost digit changes. The effect is stronger when the prices compared are close. Our own example of the rule: it would hold for 2.99 and 3.00, and not for 2.49 and 2.50.
- **Scheibehenne, Greifeneder and Todd (2010).** A meta-analysis of 63 conditions from 50 experiments with 5,036 participants. The mean effect of offering more options was virtually zero, with considerable variance between the studies. No condition was found that is sufficient for "choice overload". This abstract does not settle how many plans are too many.

## A later run

Sites are matched by name. Each view is compared by a hash of its text. When every view of last time is there with the same text, the rows are carried over as they are. In every other case they are carried over with `"read_again": false`. After each `look` and `fetch` the views are compared again, and the mark goes away once all of them are back with the same text. A view that is new does not matter. A site that gives nothing to read keeps its rows too, unused and unchecked while the tool's `skip` stands. The text of a page can change without a price changing, for example when it shows a date or a count.

`since-last.csv` compares the price mentions of the views that both runs have, view by view. It compares which amounts are there, not which plan they belong to. `changes.csv` compares the rows. A site that starts or stops publishing prices gets one line, not one for each plan. A limit that got another label looks like one that went and one that came.

## The limits, and this tool's choices

The constants stand at the top of `scripts/pricing_benchmark.py`, each with a comment. Mention any change in the report, because two runs can only be compared under the same rules. Leave those for reading somebody else's site as they are, or make them stricter.

| What | Value |
|---|---|
| Rivals | 8 at most |
| Views of a site | 4 at most |
| Pause between two requests to one host | 2 seconds by default, never under 1 |
| Longest pause a site may ask for | 30 seconds |
| Characters kept of a look | 60,000 |
| Price mentions kept of a view | 200 |
| Moves | 10 at most |
| "Most" | more than half, of at least 2 rivals |
| Few words | under 50 |
| Stated and worked-out saving | 1 percentage point apart |

This tool's own rules, each chosen as the simplest that is honest:

- **Who may look.** A browser may open only a site that was read, and only an address the tool has read, because robots.txt was checked for that one. Other query strings of the same address are fine.
- **A refusal is final.** `fetch` asks nothing more of a site that answered 401, 403 or 429.
- **A price of 0** needs no currency, no `billed` and no `per`. "Free" reads as 0.
- **A row with the price 0 or without a price** needs no `unit`. The tables leave "other" and "not said" out for a price of 0.
- **A price needs a `billed` and a `per`.** "other" and "not said" are there for a page that does not say.
- **Where and when.** The tool cannot tell in which country it runs or on which day a person saw a page. `--country` and `--seen-on` say it, and without them the files say that it is not known or give the time of storing.
- **G6** compares the stated saving with every plan and is silent when one of them fits.
- **"No refunds"** is not counted as a money-back promise.
- **A site with a script and no look** gets a caution, also when its rows say that it publishes no price.
- **Moves are checked last.** While a row is wrong, the findings are not known, so the figures of the moves are checked in the next round.
