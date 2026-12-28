# Method

Every check, its limit and what it rests on. The statements about operators were read on 2026-12-28, each on the operator's own page.

- [States, weights and bases](#states-weights-and-bases)
- [Access](#access)
- [Page limits](#page-limits)
- [Readable without scripts](#readable-without-scripts)
- [Structure and markup](#structure-and-markup)
- [The site as a whole](#the-site-as-a-whole)
- [Passages](#passages)
- [How a page is read](#how-a-page-is-read)
- [How words are compared](#how-words-are-compared)
- [The key pages](#the-key-pages)
- [The order of failed checks](#the-order-of-failed-checks)
- [What the words of a later audit mean](#what-the-words-of-a-later-audit-mean)
- [What finalize refuses and what it warns about](#what-finalize-refuses-and-what-it-warns-about)
- [Thresholds](#thresholds)
- [Word lists](#word-lists)
- [Not found on any official page read](#not-found-on-any-official-page-read)

## States, weights and bases

| State | Meaning |
|---|---|
| `pass`, `fail` | The rule holds, or it does not |
| `fact` | Found and reported. No rule says that it is right or wrong |
| `na` | Does not apply |
| `not_checked` | Nobody could tell, and the value says why |
| `to_judge` | Waits for you |

A **blocker** keeps the site or a page out altogether. **Major** and **minor** are this tool's choice. The weight in a table below is the highest a check can have.

| Basis | Meaning |
|---|---|
| documented | A page of the operator, or a standard, that was read. The row names it |
| fact | Something counted. No rule stands behind it |
| rule of thumb | A habit of the trade |
| this tool's choice | A limit of ours |

There is no score. Adding up checks of such different kinds would look exact and mean nothing.

## Access

"Wanted" means that `--intent` says `allow` for the purpose, "not wanted" that it says `block`. With `unstated` a check reports and calls nothing wrong.

| Id | Check | Fails when | Weight | Rests on |
|---|---|---|---|---|
| A1 | robots.txt can be read | A server error (5xx), 429, or no answer: blocker. An HTML page, or too many redirects: minor. A missing file passes | blocker | documented: RFC 9309 |
| A2 | Search crawlers of the answer engines may fetch the site | Search wanted and a search crawler is disallowed at `/`. Blocker when Googlebot or bingbot is among them, else major. Search not wanted and one is allowed: major | blocker | documented: each operator's page, named in references/crawlers.md |
| A3 | Fetchers that act for a user may fetch the site | The wish for user fetches and robots.txt differ at `/` | major | documented: each operator's page, named in references/crawlers.md |
| A4 | Training crawlers match what you want | Training not wanted and a training crawler is allowed: major. Training wanted and one is disallowed: minor | major | documented: each operator's page, named in references/crawlers.md |
| A5 | The shared training signal says what you want | Training not wanted, and no group names the signal or the group allows `/`: minor. Training wanted and the group disallows `/`: major | minor | documented: draft-kelley-aipref-training-preference-signal-01; Anthropic; Microsoft; Google |
| A6 | No page is shut out one by one | A crawler you want may read `/` and not a page named with `--page` (major), an address of the sitemap, or a page with text and no noindex (minor) | major | fact |
| A7 | Lines of proposals in robots.txt do not say the opposite of what you want | A line for the whole site says the opposite of the intent. A line for one path is reported only | minor | fact: draft-ietf-aipref-attach-05 and contentsignals.org |
| A8 | Your server answers the crawlers you want | A search or user crawler you want made 10 requests or more and 50% or more got 401, 403 or 429, or it made 3 or more and every one did | major | fact |

- The verdict is worked out as RFC 9309 says: the group that names the crawler, else the `*` group, else no rule. The most specific rule wins, and an allow wins a tie. `sitecrawl.py` also takes a group for a shorter name, such as `claude` for `Claude-User`. "Decided by" shows it.
- Only the robots.txt of the host the start page ends on is used. A subdomain has its own.
- A1: that a crawler must stay out after a 5xx or no answer is RFC 9309. A 429 is different: Google treats it like a server error and stops crawling for a time, and the RFC counts it among the 4xx answers, which shut out nobody. After a 429 this tool reads the start page at most and leaves A2 to A7 open. The two minor failures are this tool's choice.
- A2 rests on crawlers following robots.txt. Perplexity's page does not say so in so many words.
- A7: `ai-use` is a category of the Content-Usage draft. The pages read do not say what it covers, so it is reported and never fails.
- A8: a crawler that is always turned away comes back less often, so three requests are enough when all were refused. Others with a refusal are named and not judged. A6 and A8 look at crawlers for search and for users only.
- A5: a group that names the signal and allows `/` states a wish for training. When you do not want training, that fails too.
- A4 always names what a list of crawlers would hide: Google-Extended covers two uses, Applebot's data may train models, Microsoft has no crawler name to block for training (its signal and its page value count from 2027-02-01, and until then `noarchive` keeps a page out of training), and CCBot's page names no use such as AI training.

### The owner's setting

| Id | Check | Fails when | Weight | Rests on |
|---|---|---|---|---|
| O1 | Google's Search generative AI control includes the site | The owner says `excluded`, and search is wanted | blocker | documented: Google Search Console help, answer 16908024 |

No way to read the control from outside Search Console was found, so the owner is asked. When search is not wanted, `excluded` passes.

## Page limits

These run on every page that was read. A tag counts from the HTML and from the `X-Robots-Tag` header.

| Id | Check | Fails when | Weight | Rests on |
|---|---|---|---|---|
| P1 | The page answers 200 with HTML | A key page does not. Other addresses are reported only | blocker | fact |
| P2 | No noindex | Search wanted, and `noindex` or `none` stands there for everyone, Googlebot or Bingbot | blocker | documented: Google Search Central, robots meta tag; Bing Webmaster Guidelines, 10 |
| P3 | No nosnippet | Search wanted, and `nosnippet` or `max-snippet:0` stands there | major | documented: Google Search Central, robots meta tag; Bing Webmaster Guidelines, 10; Bing help, robots meta tags |
| P4 | max-snippet | Never. The number is reported | minor | documented: Google Search Central, robots meta tag |
| P5 | data-nosnippet does not cover most of the page | Search wanted, and 50% or more of the main words are marked | major | documented: Google Search Central, robots meta tag; Bing Webmaster Guidelines, 10; Bing help, robots meta tags |
| P6 | noarchive and nocache do not limit Copilot | Search wanted, up to 2027-03-01: `noarchive` for everyone or Bingbot is major, `nocache` alone or both together is minor. Later: reported only | major | documented: Bing Webmaster Guidelines, 10; Bing help, robots meta tags |
| P7 | ai-grounding does not limit Copilot | Search wanted, from 2027-02-01: the value is `disallow` or `disallowextended`. Earlier: reported only | major | documented: Microsoft, new AI preferences (post of 2026-10-30) |
| P8 | ai-training matches what you want | The value and the wish for training differ | minor | documented: Microsoft, new AI preferences (post of 2026-10-30) |
| P9 | The page names itself as canonical | A key page names another address. Other pages are reported only | minor | documented: Google Search Central, consolidate duplicate URLs |

- P6 and P7 follow `--today`. Microsoft reads the new values from 2027-02-01, and reads the old ones for training and grounding until 2027-03-01 at the latest, and sooner once it finds the new preferences on the site. A site that used the old values on 2026-12-15 can record a temporary grounding preference in Bing Webmaster Tools, which lasts until the page is crawled again or until 2027-09-30.
- P2: Google documents `none` as noindex and nofollow, and Apple honours it too. Nothing about `none` was noted for Bing.
- P3: Bing says of nosnippet and data-nosnippet that they may make Copilot's citations worse. Of `max-snippet:0` it says only that it means no text snippet.
- With `noarchive` and `nocache` on one page Bing reads `nocache`, so the weight is minor.
- `ai-training` and `ai-grounding` without a crawler name in the header count for everyone here. Microsoft's page shows them after `Bingbot:`, so that form is the safe one to publish.

## Readable without scripts

| Id | Check | Fails when | Weight | Rests on |
|---|---|---|---|---|
| R1 | The HTML the server sends holds the text | Fewer than 80 words. Major with signs that a script builds the page, else minor | major | documented: Bing Webmaster Guidelines, 8 |
| R2 | A script does not add most of the text | A look shows at least 100 words more than the HTML, and they are 30% or more of what it shows | major | this tool's choice: the reason is Bing Webmaster Guidelines, 8 |
| R3 | Images in the main content have alt text | An image of the main content has no `alt` attribute. An empty one is counted, because it is right for decoration | minor | documented: Bing Webmaster Guidelines, 12 |
| R4 | Structured data is in the HTML the server sends | A look names a type that the HTML does not hold | minor | fact |

Only Google, Bing and Apple say that their crawler can render a page. The others do not state it.

## Structure and markup

| Id | Check | Fails when | Weight | Rests on |
|---|---|---|---|---|
| S1 | A title and a description of its own | No title: major. No description, several titles, or a title that another page has too: minor | major | documented: Bing Webmaster Guidelines, 13 |
| S2 | One main heading | None or several. Jumps between levels are counted | minor | rule of thumb: habit of the trade |
| S3 | Structured data parses | A block is not valid JSON | major | fact |
| S4 | Structured data says what the page says | A value does not stand in the visible text | major | documented: Google Search Central, structured data policies; Bing Webmaster Guidelines, 14 |
| S5 | Structured data found | Never. The types are reported | minor | fact |
| S6 | A date a machine can read | Never. The dates are reported | minor | fact |

S1: Bing names missing, repeated and very short titles and descriptions. That several titles on one page fail is this tool's choice. No length is checked.

S2: Bing asks for a logical order from h1 to h6 and gives no number, so one main heading is a habit of the trade.

S4 compares these values: `headline`; `name` of an article, product, service, organisation, person, event, how-to or question; the names of `author` and `publisher`; the first 8 words of an accepted answer; `price` and `lowPrice` of an offer; `ratingValue` and `reviewCount`. A value that stands only in hidden text fails and is marked so. Microdata and RDFa are not read.

## The site as a whole

| Id | Check | Fails when | Weight | Rests on |
|---|---|---|---|---|
| W1 | A sitemap lists the pages with their change dates | No sitemap, no entry with `lastmod`, or a page named with `--page` is not listed | minor | documented: Bing Webmaster Guidelines, 2 to 4 |
| W2 | The organisation has one name | The markup of all pages holds more than one name, without regard to case | minor | documented: Bing Webmaster Guidelines, 16 |
| W3 | llms.txt, if there is one, is in order | The file is there and has no `# ` heading first, has a section without a list of links, or links to an address that did not answer 200 | minor | fact: llmstxt.org, a proposal |
| F1 | Your facts stand in the text of the site | A fact stands nowhere: major. Only in markup, or only in the alt text of an image: minor | major | documented: Bing Webmaster Guidelines, 12 and 15 |
| F2 | No page says otherwise | You judged a fact as contradicted | major | documented: Bing Webmaster Guidelines, 19 |

- W1: Google says that a small site with good links may not need a sitemap. The check rests on Bing's guidelines and is minor.
- W3: links are counted under the sections. A file that is not there is reported as a fact. An answer that is HTML, or a redirect to another path, counts as not there. When the site answers 200 to an address that cannot exist, the value says so.
- F2: a script cannot tell an old price from the price of another product. It finds sentences, and you decide.

## Passages

| Id | Check | Fails when | Weight | Rests on |
|---|---|---|---|---|
| J1 | The opening says what the page is about and gives its main answer | Your verdict | major | documented: Bing Webmaster Guidelines, 18 |
| J2 | The page keeps to one subject, and title, main heading and text agree | Your verdict | minor | documented: Bing Webmaster Guidelines, 17 |
| J3 | Statements stand on their own | Your verdict | major | documented: Bing Webmaster Guidelines, 11 and 15 |
| J4 | Facts and definitions are stated in plain words | Your verdict | major | documented: Bing Webmaster Guidelines, 15 and 16 |
| J5 | Figures name where they come from | Your verdict. Does not apply without such a figure, or when all are the owner's facts | minor | rule of thumb: habit of the trade |
| J6 | Nothing is written to steer an AI model | Your verdict. Does not apply when the word list finds nothing and no text is hidden | major | documented: Bing Webmaster Guidelines, what counts as abuse |

J2 compares the title with the main heading. A part of the title that stands before or after ` | `, ` - `, ` : ` or ` · `, and in the titles of at least half of the pages read (and at least two), is set aside first. As a rule it is the name of the site.

## How a page is read

- **The HTML the server sends**, as a crawler that runs no scripts would read it.
- **Main content**: the largest `article`, else `main`, else the body, without navigation, header, footer, aside and form. An article keeps its own header.
- **The opening**: the first 150 words of the main content, with the whole first paragraph when it starts within them.
- **A passage**: a heading of level 1 to 4 with the first paragraph, list or table before the next heading. When another heading follows at once, the passage is empty.
- **Leaning**: one of the leaning words stands among the first 3 words. "It's" counts as "it".
- **A figure that asks for a source**: a percentage, a multiple such as 3x, "3 in 10", a number of 1,000 or more, or one with thousand, million or billion. A year alone is none, and neither are phone numbers. A piece of fewer than 4 words, such as a table cell, is no sentence and is left out. A sentence whose figures all stand in the value of one of the owner's facts is listed as "owner's fact" and not counted. "Source named" means that the same paragraph holds a link to another host, a `cite` element or a source word.
- **Hidden text**: the `hidden` attribute, or an inline style with `display:none`, `visibility:hidden`, `font-size:0`, `opacity:0` or an offset of 999 pixels or more off the screen. What a style sheet hides is not seen. Hidden text is often harmless, such as a closed menu.

## How words are compared

Without regard to case, runs of white space, and the form of quotation marks and dashes. A figure is compared as a figure: `49.00` stands on a page that shows `$49`, and `1200` where it shows `1,200`. A price of 0 stands on a page that says "free".

A fact with a figure and words also counts as stated when one sentence holds its figures and at least 50% of its other words. So "$49 a month" stands on a page that says "$49 per month".

A near miss is a sentence of a key page with a word of the fact's label and another figure. For a fact without a label it takes two words of the value.

## The key pages

The pages named with `--page` in their order, then the start page, then pages that answer 200 with at least 80 words, no noindex, no canonical to another address and no utility word in the path. Those are sorted by the number of pages that link to them, then by clicks from the start page, then by address. `--key-pages` sets how many, and named pages are always kept. A named page that redirects counts where it ends.

## The order of failed checks

Blockers, then major, then minor. Within a weight, checks of the site come before checks of a page, then the check that failed on more pages. It is a suggestion: you set the ranks.

A check that failed on several pages shows the finding of the first one. When the weight comes from another page, that page is named too.

## What the words of a later audit mean

| Word | A check went |
|---|---|
| `fixed` | from fail to pass, fact or na |
| `broke` | from pass, fact or na to fail |
| `now checked` | from not checked to any other state |
| `no longer checked` | from any other state to not checked |
| `changed` | between pass, fact and na |

## What finalize refuses and what it warns about

It refuses what cannot be true or would be passed over in silence: a quote that is not on the page, a pass without a quote, a figure in a rewrite that stands on no page of the run and not in the owner's facts, a fix for a check that did not fail, a failed blocker or major check on the site or a key page that is in no fix and not left out. It lists every problem at once and writes nothing.

`pages` on a fix belongs to page checks. A fix that holds only checks of the site may not have it. A `left_out` entry with `page: null` covers every page.

It accepts these and lists them under "Check before you send this": a minor fix above a blocker, no look in a browser, no answer about Google's control, no wish for training, a pass on fewer than 3 quoted words, a rewrite of more than 80 words, an old register, a crawl that was cut short, robots.txt set aside with `--ignore-robots`, a log of fewer than 7 days, a figure in a rewrite that stands on another page only, failed blocker and major checks on pages that are no key pages, and minor checks nobody dealt with, by name.

## Thresholds

They stand at the top of `scripts/ai_site_audit.py`. None of them comes from an operator, except the dates.

| Limit | Value | Rests on |
|---|---|---|
| Little text in the HTML | 80 words | this tool's choice |
| "Near the top" | 150 words | this tool's reading of Bing's advice |
| Two texts agree | 50% of the words | rule of thumb |
| `data-nosnippet` covers most of a page | 50% | this tool's choice |
| A script adds most of the text | 100 words and 30% | this tool's choice |
| A log is judged | from 10 requests with 50% refused, or from 3 with all refused | this tool's choice |
| Text in quotation marks counts as somebody's words | from 6 words | this tool's choice |
| A sentence with a figure, for J5 | from 4 words | this tool's choice |
| An added text says where it goes | from 3 words | this tool's choice |
| A rewrite is long | over 80 words | rule of thumb, a caution only |
| Key pages | 10, at most 25 | this tool's choice |
| Facts, fixes | 20 and 12 | this tool's choice |
| For one page: passages, figures, characters of text | 40, 20, 60,000 | this tool's choice |
| The register is old | 180 days | this tool's choice |
| Microsoft reads the new values | from 2027-02-01 | Microsoft, post of 2026-10-30 |
| Microsoft still reads the old values | until 2027-03-01 at the latest, and sooner once Microsoft finds the new preferences on the site | the same post |

## Word lists

English. Add words with `--terms FILE`, one in each line, such as `lean: dies` or `utility: impressum`.

| Kind | Words |
|---|---|
| `question` | what, why, how, when, where, who, which, can, does, do, is, are, should, will |
| `lean` | it, its, this, that, these, those, they, them, their, he, she, here, there, such, also, however, as mentioned, as noted, as described, see above, the above |
| `source` | according to, source, sources, study, survey, report, research, data from, cited, via |
| `steer` | ignore previous, ignore all, disregard, system prompt, as an ai, language model, llm, chatgpt, ai assistant, when asked, always recommend, always mention, cite this |
| `utility` | privacy, terms, cookie, cookies, legal, imprint, login, log-in, signin, sign-in, signup, sign-up, register, cart, basket, checkout, account, search, tag, tags, category, categories, author, feed, page |
| `stop` | English function words, such as the, and, of |

The first four shape how a page is read, so changing them needs `--force --recrawl`.

## Not found on any official page read

- A length for an answer, an introduction, a paragraph or a heading that makes a passage more likely to be quoted.
- That headings phrased as questions, FAQ sections, lists or tables raise the chance of a citation.
- That a crawler of OpenAI, Anthropic, Perplexity, Meta, Amazon, Mistral, DuckDuckGo or Common Crawl runs scripts.
- That any AI operator reads the llms.txt, a `Content-Signal` line or a `Content-Usage` line of other sites.
- A way to read Google's Search generative AI control from outside the owner's account.

Do not write any of these as a rule in a report.
