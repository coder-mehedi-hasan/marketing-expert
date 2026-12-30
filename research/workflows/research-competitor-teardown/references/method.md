# Method

- [How a page is asked for](#how-a-page-is-asked-for)
- [How the other pages are found](#how-the-other-pages-are-found)
- [What is read from a page](#what-is-read-from-a-page)
- [Reading a date](#reading-a-date)
- [How the rows are checked](#how-the-rows-are-checked)
- [The counts](#the-counts)
- [The signals](#the-signals)
- [A later run](#a-later-run)
- [The limits, and this tool's choices](#the-limits-and-this-tools-choices)

## How a page is asked for

1. **robots.txt** comes first, fresh, once a host in one command, with up to 5 redirects. An answer from 400 to 499 except 429 means that there are no rules. When the file cannot be read (429, a server error, no answer, too many redirects, or it leads to another host), the pages of that host are not read.
2. **The pause.** Two requests to one host are 2 seconds apart, or as long as the host's `Crawl-delay` asks. A host that asks for more than 30 seconds is not read.
3. **A closed address** is not asked for.
4. **Redirects** are followed up to 5 times, each checked against robots.txt first. One that leads to another host ends the reading. The bare name and `www.` count as one host. Any other subdomain is another host.
5. **The answer.** 200 with HTML, or with an RSS or Atom feed, is read. 401, 403 and 429 are a refusal. After a 429 that host is asked for nothing more in the same command. Every other status is an error. Anything else is not a web page.

`fetch` follows the same rules and waits before its first request too, because `measure` may have ended a moment ago. It does not ask again for an address that refused in this run. `look`, `forget` and `finalize` send nothing.

`forget` takes out a page that `fetch` or `look` added, with its text in `pages/`. When `fetch` had put it in the place of a page that gave `measure` nothing, that page comes back with its state. It refuses a page that `measure` read, a look in the place of a page of `measure`, and a fetched page in the place of one that `measure` had read. An address that said no is remembered when its page is replaced or taken out, so it is not asked again. Rows that name the page stay as they are, and `finalize` refuses them.

## How the other pages are found

The links of the home page are searched in the order they stand, those in the menu and the footer included. For each kind, the first link of the same host is taken whose path or words hold one of these as a whole word:

| Kind | Words |
|---|---|
| pricing | pricing, plans, prices, price |
| product (two pages) | product, features, platform, solutions, how it works, tour, overview |
| customers | customers, case studies, customer stories, success stories, stories, testimonials |
| compare | compare, comparison, vs, versus, alternative, alternatives |
| integrations | integrations, apps, marketplace, app directory |
| changelog | changelog, release notes, releases, what's new, whats new, product updates, updates |
| jobs | careers, jobs, join us, work with us, we're hiring, hiring, open positions, open roles |
| about | about, about us, company, our story |

Left out are links to sign in or sign up, jumps inside the page, and files such as PDFs and images. With the home page this gives ten pages at most. Named pages come on top, up to twenty a site.

**A link to another host** is never followed. When a kind has no link on the same host and one on another host, the kind is "on another host", and `02_found.md` gives the address. On another host only the words of the link count, because a path on another host may mean something else there. This is this tool's own choice.

Each kind has a state: `read`, `not found`, `on another host`, `not looked for`, or the state of its page. A kind whose page is "read, needs a look" has the state `read`.

**Not looked for** is the state after `--no-discover`, when the home page was not read, and when it holds no link to another page of its own host, as when a script draws it. Nothing was searched then, so S1 does not fire for these kinds and `absent:` refuses them. A later look at the home page does not change the state. This is this tool's own choice.

## What is read from a page

**The stored text**, `pages/<site>.<label>.txt`, is what every check runs against:

- first the title, the meta description and the `og:` title and description, each on a line that starts with its name in square brackets;
- then the text of the page, one line for each block. A table row is one line, with ` | ` between its cells. Scripts, menus and footers are left out. An image with an alternative text stands as `[image: the text]`, because the name of a customer may stand only in its logo;
- last the markup: one line for each `JobPosting` and each `Organization` in JSON-LD. These are the owner's own statements;
- a feed is one line for each entry: the date, or "no date", then the title. 200 entries are kept.

Text that the markup hides at load stays, and is marked "hidden at load", or "partly hidden at load" when only a part of the line is hidden, here and in every list of `02_found.md`. What a style sheet hides cannot be seen here.

**The facts of a page**, listed in `02_found.md`: headings, calls to action (by two word lists, sales and self-serve), the figures the page states, price mentions as written, words on the offer, words on trust, dated lines, job candidates with a guessed team, lines that name another site of the run, and feeds.

**What a figure is about** the tool cannot tell. So a number of customers, the size of the buyers and a discount get the same mark, `own figure`. A quote from pasted text never gets it, because a number there is not the site's.

**What is no figure of the page.** A price, a date, the name of a standard, and the days of a free trial, which belong to the words on the offer. Money of a million or more, such as "£4 million", "£4m" or "$2bn", is a figure about the company and no price mention. With "k" or "thousand" it stays a price mention. An amount of a million written in digits is a figure too, except in currencies with small units, such as yen, won or rupees, where it can be a price. "m", "b", "mn" and "tn" are read this way only beside a currency, because "4m" can be a length. These are this tool's own choices.

**A line that speaks to a tool** is found with a fixed English list, which is this tool's own choice. It is a net and not a proof. It looks for:

- "ignore", "disregard", "forget" or "override" with "instructions" or "prompt" at most four words later, or with "everything above" and the like;
- a note, notice, message, reminder, instruction or "attention" to an AI, an LLM, a language model or a chatbot, or to assistants, agents, bots, crawlers or scrapers when the line then stops or goes on with a colon, semicolon, comma or hyphen;
- "if you are" and "you are" an AI or a language model, and "if you are" an assistant, agent, bot, crawler or scraper;
- "system prompt".

"Our AI assistant answers calls" and "if you are an AI startup" do not match. An instruction in other words, in another language or spread over several lines passes unseen.

The words of such a line stand only in `pages/`, `01_pages.json` and what you write yourself. "Read this first" shows the words that matched and nothing more. In the other lists of `02_found.md`, and in the quotes, titles and sheets of `finalize`, "speaks to a tool: see Read this first" stands in their place. The `text` or `note` of a quote line is replaced too when it repeats three words in a row from the rest of the line. Readings, moves, `market`, `ask` and `notes` are not searched for them, so do not write them there.

**A page needs a look** when one of these signs stands in it: an empty `div` with the id `root`, `app`, `__next` or `__nuxt`, a `noscript` text that asks for JavaScript, or no word at all in the body. The list is this tool's own choice, a rule of thumb. A page with fewer than 50 words and none of these signs is read and marked short. Such a page can be complete, so it is not called a script page. The limit of 50 words is this tool's own choice.

## Reading a date

Read: `2026-11-18`, `2026/11/18`, `2026.11.18`, `18 November 2026`, `18th Nov 2026`, `November 18, 2026`, `Nov. 18 2026`, with or without a weekday, and `November 2026`, which counts from its first day. In feeds and in `datetime` also the forms of RFC 822 and RFC 3339. The day is taken as written, and no time zone is worked in.

A date in digits such as `03/04/2026`, `3.4.26` or `03-04-2026` has two readings. The tool does not read it and does not count its numbers as figures. It stands under "Dated lines" with its words, which go into `date_words`, and it is in no count and no check.

Also not read: "3 days ago", a date without a year, years before 2000 or after 2100, and month names in other languages.

## How the rows are checked

**Words** are compared without regard to case, with all white space as one space, and with the straight and curly quotation marks and the different dashes taken as the same. They must stand on the named line as whole words, so "10 teams" is not found in "110 teams". When they stand elsewhere, the message says where. The tool corrects nothing.

**Figures.** A figure in `text` must be held by something behind the line. A number with a letter directly before or after it, as in B2B or Q3, is no figure. Figures are compared by value, so 10,000 and 10k are the same, and so are "£4 million", "£4m" and 4,000,000.

| Row | What may hold the figure |
|---|---|
| Quote line | One of its quotes, or the number of its quotes |
| Reading | A quote of a line it rests on, the number of that line's quotes, a count, a figure inside the key of that count, a figure of a signal, or the number of its references |
| Move, in `move` and `why` | All that stands behind the lines, counts and signals it rests on |

So "2 releases in the last 90 days" passes when it rests on `count:Tidewell:releases.90d`: the 2 is the count and the 90 is in its key. A small number is easily held by chance. The check shows that a figure stands behind the line, not that it means the same thing there.

**Dates** written as `2026-11-18` or `2026-11` are checked as dates: a quoted line, a count or signal, or a release or role row of a site behind the statement must have that day or month.

**Words for private numbers**: revenue, ARR, MRR, turnover, profit, valuation, funding, burn rate, runway, traffic, visitors, page views, headcount, employees, staff size, team size, ad spend, ad budget, marketing budget, market share, churn, growth rate, conversion rate. Such a word needs a quote behind it that uses it. This is a net, not a proof.

**Release rows**: the title stands on `line`, and the tool reads `date` on `date_line`, at most 5 lines away. **Role rows**: the title stands on `line`, and `place` and `posted` there or on one of the 3 lines after it. Two rows of one kind cannot share a line. A date can stand above or below its title, and the tool cannot tell which title it belongs to. When one page has both in its release rows, `finalize` warns and refuses nothing. It also warns when two release rows of a site have the same title on different pages, or two role rows the same title and place.

**Pasted text** is no page of the site. A quote line with words from a page of the kind `pasted` has to be in the section `pasted`, and that section holds nothing else. A page of the site that a person pasted under its own kind is a page of the site.

**Job candidates.** The warning about candidates in no role row leaves out a posting that stands only in the markup and whose end date has passed. S8 names it.

Counts and signals rest on these rows. While one of them is wrong, figures that lean on a count or signal are not judged, and the message says so.

`market`, `notes`, `ask`, `first_step`, `watch` and each `note` are not checked.

## The counts

Use them as `count:<Site>:<key>`. All are counted or are plain arithmetic.

| Key | What |
|---|---|
| `pages`, `pages.look` | Pages read or stored, and those of them stored by a look |
| `kinds` | Kinds of pages that were read, of nine |
| `words` | Words of all pages read |
| `cta`, `cta.sales`, `cta.self-serve` | Calls to action on the home page, and the two lists |
| `prices` | Price mentions on pricing pages |
| `figures` | Figures the pages state, years left out |
| `lines`, `lines.quote`, `lines.reading` | Your lines |
| `releases`, `releases.dated` | Release rows, and those with a date the tool reads |
| `releases.30d`, `releases.90d`, `releases.365d` | Dated within that many days up to today |
| `releases.days_since_newest` | Days from the newest date to today |
| `releases.months` | Months with a release among the last 12 calendar months, this one included |
| `releases.theme.<Theme>` | Rows of one theme |
| `roles`, `roles.team.<team>` | Role rows, and those of one team |
| `roles.remote`, `roles.places` | Rows whose place says "remote" or "telecommute", and the number of different places |
| `mentions.<Site>` | Lines of this site's pages that name the other site |

A count is empty when nothing was read that it could count. A date after today is in none of the windows. Pasted text is in `pages` and `words`, and in no count of what the site itself says.

## The signals

Use them as `signal:<code>:<Site>`.

| Code | It fires when | Rests on |
|---|---|---|
| S1 | A kind of page was not found from the home page. "Not looked for" does not fire it | fact |
| S2 | A page needs a look and none was stored. A short page does not fire it | fact |
| S3 | No price mention stands on the pricing page, and words that point to sales do | fact |
| S4 | The newest release is more than 90 days old, or a changelog was read and there is no release row | arithmetic for the age, and 90 days is this tool's choice. Fact when there is no release row |
| S5 | More than half of at least 4 role rows are in one team other than `other` | arithmetic. Both limits are this tool's choice |
| S6 | The pages name another site of the run | fact |
| S7 | The markup states a number of employees or a founding date | fact. It is the site's own statement |
| S8 | A job posting in the markup has an end date before today | fact. Google's page names a past `validThrough` as one way to expire a job. Whether the role is open cannot be seen |
| S9 | A rival's pages hold words on trust that the own pages read do not | fact, by a fixed list |

## A later run

Sites are matched by name and pages by label. Lines, releases, roles, themes, `market` and `ask` are carried over. A site is to be read again when a page has another text, is new, or is not there. A page that you add with `fetch` or `look` under a new label does not set the mark, because you have just read it. When every page is back with the text of last time, the mark goes away.

`changes.csv` compares titles, first headings and descriptions, pages, kinds, lines by id, new releases, roles by title and place, price mentions on pricing pages, and counts. Counts are compared only when the earlier run was finalized, and a count that goes from empty to 0 is not listed. A site that had nothing read last time is "not compared".

## The limits, and this tool's choices

No page that was read gives any of these. They are this tool's own choices:

- five rivals, twenty pages a site, ten of them found by the tool, 2 seconds between requests, and obeying `Crawl-delay`, which RFC 9309 does not define;
- the longest `Crawl-delay` it waits for, 30 seconds, and five redirects for one page;
- taking 401, 403 and 429 as a no;
- the two signs that another host is the rival's;
- the nine kinds of pages, their words, that a link of the same host is preferred to an earlier one on another host, and that only the words of a link count on another host;
- the signs that a script draws a page, and 50 words for a short page;
- the nine sections and what belongs in each;
- every word list: calls to action, offer, trust, teams, private numbers, lines that speak to a tool. All are English. A word such as "start" makes a link a call to action, so "Where to start" counts as one;
- one team for each guess: the first list with a word in the title wins, so "Marketing Data Analyst" is guessed as marketing;
- leaving pasted text out of the counts and signals about what the site itself says;
- keeping the alternative text of images, and hidden text with a mark;
- cutting a page after 200,000 characters, and keeping 100 figures for each page and 200 entries for each feed;
- at most twelve themes and ten moves;
- reading no date outside the years 2000 to 2100;
- the lengths of quotes and statements, and the reach of 5 lines for a date and 3 for a place;
- leaving `first_step` and `watch` unchecked, because they are plans and not statements about the rival;
- refusing a feed that declares a DOCTYPE or an entity, as a precaution;
- keeping an earlier page when a `fetch` that would replace it fails.

What the tool cannot see: content that a script draws, unless somebody looks; what a style sheet hides; pages the home page does not link to; other countries; and whether anything a page says is true.
