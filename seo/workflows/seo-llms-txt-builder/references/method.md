# Method

- [How requests are sent](#how-requests-are-sent)
- [How an llms.txt is read](#how-an-llmstxt-is-read)
- [Findings: how the file is served](#findings-how-the-file-is-served)
- [Findings: the format](#findings-the-format)
- [Findings: the links](#findings-the-links)
- [What is kept of a page](#what-is-kept-of-a-page)
- [Kinds of page](#kinds-of-page)
- [Pages the tool leaves out](#pages-the-tool-leaves-out)
- [The order](#the-order)
- [The proposal](#the-proposal)
- [Markdown copies](#markdown-copies)
- [How a line is checked](#how-a-line-is-checked)
- [The files that are written](#the-files-that-are-written)
- [A later run](#a-later-run)
- [The limits](#the-limits)

Each finding says what it rests on: `documented` (and names the page), `fact` (counted or read, with no rule behind it), `rule of thumb`, or `this tool's choice`. There is no score. The pages behind `documented` were read between 2026-12-25 and 2026-12-29. `sources.md` says what each of them holds.

llms.txt is a proposal. Where a finding says `documented: llmstxt.org`, the proposal speaks of the point: it asks for it, allows it, advises it or shows it. The severity is this tool's choice. No finding means that some assistant was seen to stumble.

## How requests are sent

GET only, one at a time, with the delay of `--delay` or the longer one robots.txt asks for. No cookies, no credentials, no form. robots.txt is read once for each origin and obeyed for the tool's own name. `--ignore-robots` covers the host of `--site` and no other host. The tool refuses to go by the name of a known crawler of another operator.

`measure` asks for robots.txt, the start page, the pages named with `--must`, the current llms.txt, the sitemaps, the other pages up to `--max-pages`, the Markdown copies, the links of the current file that the crawl did not reach, and `llms-full.txt`. No address is asked for twice in a run. `read` and `finalize` send no request. `check --file` sends none unless `--links` is given.

## How an llms.txt is read

The reader is this tool's own. It reads a file the way the proposal describes it, and it notes the lines that the proposal's own Python parser drops or reads differently, as far as the pages on that parser describe it. Those lines stand in `llms-check.md` with what happens to them. They are no findings by themselves.

- A file that is not UTF-8 is not read at all: A6 says so, and no finding on the format or the links follows.
- A byte-order mark, blank lines at the start and Windows line ends are fine.
- The title is the first H1. The summary is the first quote after it.
- `Base URL:` counts in the top part. Relative addresses resolve against it, else against the address of the file. A local file with neither leaves them open: give `--site` as well.
- A section begins at an H2 and ends at the next one. Plain text before its first entry is its summary. Version 2.1 allows one, and the proposal's own Python parser still drops every line of a section that holds no link. So it also drops the section summaries that this tool writes.
- An entry is a list line that holds a link. `-`, `*`, `+` and numbers are all read as entries, and F10 names those that the other parser drops.
- Lines inside a code block are no headings and no entries. The pages on the parser name no special treatment of code blocks. It splits at every line that begins with `##`, so such a line in a code block is noted. So are the lines of a code block inside a section: those with no link are dropped, and those that look like an entry are read as one.

## Findings: how the file is served

Only for a file that was fetched.

| Id | Finding | Severity | Rests on |
|---|---|---|---|
| A1 | There is no file. Nobody has to have one, so this is not a fault | info | documented: llmstxt.org, a proposal: nobody has to have a file. For a 404 at `/llms.txt` in the root: documented, Chrome's Lighthouse, an experimental check |
| A2 | The address answers an error, or does not answer | major | fact. For a server error at `/llms.txt` in the root: documented, Chrome's Lighthouse, an experimental check |
| A3 | The address redirects | minor | fact |
| A4 | The answer is a web page (HTML), not the file | blocker | fact |
| A5 | The content type is neither text/plain nor text/markdown | minor | this tool's choice: the proposal names no content type |
| A6 | The file is not valid UTF-8 | major | fact |
| A7 | robots.txt closes the address of the file to all crawlers (*) | major | fact |
| A8 | The server refused this tool. A browser may get the file: open it there | major | fact |

## Findings: the format

| Id | Finding | Severity | Rests on |
|---|---|---|---|
| F1 | The file does not begin with an H1 (# name), the only required part | blocker | documented: llmstxt.org, a proposal |
| F2 | More than one H1 | major | documented: llmstxt.org, a proposal: H1 and H2 are reserved |
| F3 | No summary (a line that begins with >) after the H1 | minor | documented: llmstxt.org, a proposal: the format names it and does not require it |
| F4 | The summary runs over more than one > line. That parser reads the first line only | minor | documented: llmstxt.org/core.html, how the proposal's own Python parser reads a file |
| F5 | Other text stands between the H1 and the summary. That parser then reads no summary | minor | documented: llmstxt.org/core.html, how the proposal's own Python parser reads a file |
| F6 | A Base URL line that cannot be used | major with relative links in the file, else minor | documented: llmstxt.org, a proposal. Its place and its beginning: how the proposal's own Python parser reads a file (llmstxt.org/core.html). One line only: this tool's choice |
| F7 | No section and no link. The file is valid and gives an agent nothing to follow | minor | this tool's choice |
| F8 | A section with no entry. A section holds a file list | major | documented: llmstxt.org, a proposal |
| F9 | A line in a section with no link that can be read. That parser drops the line | major | documented: llmstxt.org/core.html, how the proposal's own Python parser reads a file |
| F10 | An entry marked with *, + or a number. That parser knows only - | minor | documented: llmstxt.org/core.html, how the proposal's own Python parser reads a file |
| F11 | Notes that are not joined by a colon directly after the link. That parser does not read them | minor | documented: llmstxt.org, a proposal: [name](url): notes. That others are not read: how the proposal's own Python parser reads a file (llmstxt.org/core.html) |
| F12 | An entry with no name, no address, or an address that is no web address | major | documented: llmstxt.org, a proposal |
| F13 | A heading of level 3 or deeper inside a section | minor | documented: llmstxt.org, a proposal: version 2.1 allows them in the top part, and names no headings inside a section |
| F14 | The same address twice | minor | this tool's choice |
| F15 | Entries without notes | minor when more than half have none, else info | documented: llmstxt.org, a proposal: it advises brief, informative descriptions |
| F16 | Notes that only repeat the name of the link | minor | this tool's choice |
| F17 | Relative addresses. A reader written for the first version may not resolve them | info | documented: llmstxt.org, a proposal: allowed since version 2.1 |
| F18 | A section named Optional. The name has carried no meaning since version 2 | info | documented: llmstxt.org, a proposal |
| F19 | The file has more than 100,000 characters | minor | this tool's choice |
| F20 | The file reads like a sitemap | minor | documented: llmstxt.org, a proposal: a curated overview, not a list of all pages. The threshold is this tool's choice |
| F21 | HTML tags or comments in the file | info | fact |

F15 counts every entry whose notes a reader does not get. An entry that F11 names is one of them, because its text is not read as notes.

F20 has a second test in `measure`, where the number of pages is known: more than 100 links that are also more than half of all pages found.

## Findings: the links

With `check --links`, and always in `measure`. Each address is asked for once.

| Id | Finding | Severity | Rests on |
|---|---|---|---|
| L1 | Links that answer an error, or do not answer | major | fact |
| L2 | Links that redirect | minor | fact |
| L3 | Links that refused this tool. Open them in a browser | info | fact |
| L4 | Links to pages marked noindex | minor | this tool's choice: the owner told search engines to leave the page out |
| L5 | Links that robots.txt closes to all crawlers | major | documented: llmstxt.org, a proposal: the file gives context "for allowed content". The rule drawn from it is this tool's choice |
| L6 | Links to pages whose canonical tag names another address | minor | this tool's choice |
| L7 | Addresses ending in .md or .txt that answer with a web page | major | fact |
| L8 | HTML pages that are linked although a Markdown copy is known | minor | documented: llmstxt.org, a proposal: links should point to content that suits a model |
| L9 | Links to other sites | info | documented: llmstxt.org, a proposal: its mock example shows one |
| L10 | Links that were not checked | info | this tool's choice |

L4, L6 and L8 are for pages of the same host. Another site gets one request for each link, so its redirects are named and not followed. A copy at a `.md` address may be marked `noindex`: that is no finding, because the mark is about search results.

## What is kept of a page

Status, final address, title, H1, description, language, canonical, noindex from the tag or the header, words of main text, a hash of that text, clicks from the start page, whether a sitemap names it and its `lastmod`, whether the start page links to it, how many pages link to it, search clicks when an export was given, and whether the current file lists it.

**The main content** is `<main>`, else the one `<article>` when there is exactly one, else the body without `nav`, `header`, `footer`, `aside` and `form`. Scripts, styles and images are left out. It is turned into plain Markdown: headings, paragraphs, nested lists, links with whole addresses, code blocks, quotes and tables. This text feeds `read`, the check of the lines and `llms-full.txt`.

## Kinds of page

This tool's choice, and English only. The path decides. The first part of the path that is one of these words gives the kind. `/blog/how-we-set-pricing` is an article, because `blog` comes first and long names of pages are not searched for words. A part of two or three words, such as `about-us`, counts by one of its words.

| Kind | Words in the path |
|---|---|
| `start` | The root of the site, or of the part of it that `--site` names |
| `product` | product, products, features, solutions, services, platform, integrations, use-cases |
| `pricing` | pricing, plans, prices |
| `docs` | docs, documentation, help, support, guides, api, developers, reference, tutorials, kb, faq |
| `article` | blog, news, articles, posts, insights, resources, learn |
| `customers` | customers, case-studies, stories, testimonials |
| `company` | about, company, team, contact, press, partners, security, trust |
| `policy` | privacy, terms, legal, cookies, refund, returns, shipping, delivery, warranty, imprint, accessibility |
| `careers` | careers, jobs |
| `account` | login, log-in, signin, sign-in, signup, sign-up, register, account, my-account, cart, basket, checkout, wishlist, admin |
| `search` | search |
| `listing` | tag, tags, category, categories, author, authors, archive, archives, a page number, a year, a year with a month or a day |
| `other` | Everything else |

- `/login`, `/cart`, `/checkout` and `/search` at the end of a path win over an earlier word, except below docs and articles.
- A query named `s`, `q`, `query` or `search` makes a page a `search` page.
- The index of a section, such as `/blog/`, keeps the kind of its section.
- Where the path says nothing, schema.org types decide: Product, Service and SoftwareApplication make a `product`, and Article, BlogPosting and NewsArticle an `article`.

## Pages the tool leaves out

| Code | Reason | Can the plan list it? |
|---|---|---|
| `not-read` | robots.txt closes it to this tool | No. The owner decides. `--ignore-robots` exists for an owner who asks for it |
| `not-read` | A limit of the crawl came first | No. Raise the limit that the report names, such as `--max-pages`, or name the page with `--must` |
| `error` | It answers an error, or does not answer | No |
| `error` | It refused this tool (401, 403 or 429). Its text was not read, and it may be fine in a browser | No |
| `redirect` | It redirects. The page it leads to is the candidate | No |
| `not-html` | A PDF or another file. It was not read | With an override. Its line is not checked |
| `noindex` | Marked noindex | With an override |
| `canonical` | Its canonical tag names another address | With an override |
| `language` | Another language than the start page, or than `--lang` | With an override |
| `account`, `search`, `listing`, `careers` | By its kind | With an override |
| `thin` | Fewer than 50 words of main text. With hints of a script that builds it, the reason says to open it in a browser | With an override |
| `duplicate` | The same text as a page that ranks higher | With an override |
| `excluded` | Under `--leave-out`, matched by `--exclude`, or outside `--include` | No. Change the option |
| `out-of-scope` | Outside the path of `--site` | No |

An override is a reason in the plan: `"override": "two jobs are open"`. A page named with `--must` gets one by itself, "the owner named it with --must", when its code allows it. When its code allows none, the page stands under `left_out` in the plan with an empty `why`. "Read this first" and "Check before you publish" name it with the reason, so that nobody forgets to tell the owner.

**Crawlers that robots.txt names.** For every page of the site's own host the tool notes which named crawlers robots.txt closes it to. `04_build.md` counts the listed pages for each group of the file, and `page-choices.csv` has the names in `closed_to`. Groups that close the same pages share one line, with the first five names, so a file that shuts out twenty crawlers one by one gives one caution. Whether such a rule is meant is for the owner to say.

A page of another site can be listed with `"external": true`. The proposal's mock example shows such an entry. It was not read, so its line is not checked.

## The order

This tool's choice. Pages named with `--must` come first. Then points:

| What | Points |
|---|---|
| It is the start page | 5 |
| The start page links to it | 3 |
| Search clicks: in the top tenth of the pages with clicks, in the top quarter, any | 3, 2, 1 |
| One click from the start page, two clicks | 2, 1 |
| 10 or more pages link to it, 3 to 9 pages | 2, 1 |
| The current llms.txt lists it | 2 |
| A sitemap lists it | 1 |

Ties go to more search clicks, then more linking pages, then the shorter path, then the address. The `why` column names the points of each page in words. The order is no measure of what a page is worth.

## The proposal

Sections in a fixed order: Overview, Products and services, Pricing, Docs and help, Guides and articles, Customers, Company, Policies, Other pages. The tool goes down the order. A page takes a place in the section of its kind until that section has 15 pages or the file has `--list` pages. The next `--more` pages form a last section named `More`. The rest are `not listed`. A page named with `--must` always gets its place, whatever the limits say.

The last section is not named `Optional`. That name had a meaning in the first version of the proposal, and version 2 took it away.

## Markdown copies

A copy counts when it answers 200, is no web page and holds text.

1. **Named by the page**, with `<link rel="alternate" type="text/markdown">` or the same in a `Link` header. The tool asks for the copy once, to see that it is there.
2. **At the addresses that follow from the proposal.** For `/docs/page.html`: `/docs/page.html.md`, then `/docs/page.md`. For `/docs/`: `/docs/index.html.md`, then `/docs/index.md`. For an address such as `/pricing` the proposal gives no example that was read, and the tool appends `.md` as for a page with an extension: `/pricing.md`.

When a copy that a page names answers, the site serves copies, and the tool tries every proposed page that has none yet. When no page names one that works, it tries a sample of 5: pages of the kinds `docs` and `article` first, then the first page of each other section, then the rest in order. If one of the 5 has a copy, it tries all the others. If none has, it stops and says how many pages were not tried. That sample is this tool's choice.

Only pages with a place in the proposal are tried. A page that you list although it was `not listed`, or with an override, was not. When the site serves copies, `finalize` names such pages in a caution, and those whose own copy was named and never asked for.

With `--no-md-probe` neither is asked for, and a named copy is taken at its word. The tool also counts the pages that name an llms.txt with `rel="describedby"`.

`finalize` links the copy where one is known. `--html-links` links the pages. When two pages name the same copy, only the first gets it.

## How a line is checked

`finalize` refuses a line when it is empty, breaks over two lines, has more than 200 characters, holds an HTML tag, or only repeats the name or the title of the page.

**Figures.** Each figure in the line has to stand in the page's title, description, H1 or main text.

- `1,200`, `1 200` and `1200` are the same. So are `4.50`, `4,50` and `4.5`.
- `1.200` can be 1200 or 1.2, so either matches.
- A date or a version such as `2019-05-07` also holds its parts. So does a figure written with spaces.
- `%` and signs for money do not count. `40%` matches `40 percent`.
- Figures written as words ("fourteen") are not seen, neither in the line nor on the page.

**Words.** When fewer than a third of the line's words of four letters or more stand on the page, `finalize` cautions. A good line in other words can cause this, and so can a line about another page.

Neither check can tell whether a claim is true.

## The files that are written

**llms.txt**: `# name`, `> summary`, the paragraphs of `details`, then each section with its summary and its entries as `- [name](address): line`. UTF-8, no byte-order mark, one newline at the end. Whole addresses only and no `Base URL:` line: this tool's choice, because relative addresses are new in version 2.1. Spaces and round brackets in an address are written as `%20`, `%28` and `%29`.

The tool then reads the file with its own reader. The title, the summary, the sections and each entry have to come back as the plan has them, with no finding above `info`. F19 and F20 are the exception: the size follows from the plan, so they become cautions.

**llms-full.txt**, with `--full`: the name, the summary, one line on what the file is and when it was made, then for each listed page outside the last section its name, `Source:` with its address, and its main content. The headings of a page move down together until none is above level 3. The proposal does not hold this file. It is a convention of documentation platforms, none of the pages read holds a specification, and the layout is this tool's choice.

A link inside a page's text is written as plain text, without its address, when it leads to a page of this run that answers an error, lies under `--leave-out` or `--exclude`, or is closed by robots.txt to all crawlers. `04_build.md` counts them by reason. Links to pages that only refused this tool stay, because they may work for others. So do links to pages the run does not know and to other sites, and everything inside code.

## A later run

`--previous` reads the finished earlier run.

| Change | What happens |
|---|---|
| `unchanged` | The page keeps its section, name and line |
| `title changed` | The same. Look at the name |
| `text changed` | The same, with `"changed": true`. `finalize` refuses the plan until `"reviewed": true` stands there |
| `gone: reason` | The page is left out now, or nothing names it any more. It is not carried over |
| `new page` | The earlier run did not know the page. It goes through the order like any other |
| `another site, not checked` | An external page. It is carried over |

Carried pages are placed first and count towards `--list`. A page the owner left out last time stays left out, with the same reason. A page of a known kind goes to the section where most pages of its kind stood.

The hash is made from the main text. A date or a counter in that text changes it, so a page can come back as changed when nothing of weight did.

## The limits

They stand at the top of `scripts/llms_txt_builder.py`.

| Name | Value | Rests on |
|---|---|---|
| `LIST_PAGES` | 60 pages in the sections | this tool's choice. The proposal says the file stays small enough to fit in context, and gives no number |
| `MORE_PAGES` | 20 pages in the last section | this tool's choice |
| `SECTION_CAP` | 15 pages in one section | this tool's choice |
| `NOTE_MAX` | 200 characters in a line | this tool's choice |
| `SUMMARY_MAX` | 300 characters in the summary | this tool's choice |
| `THIN_WORDS` | 50 words of main text | rule of thumb |
| `BIG_FILE_CHARS` | 100,000 characters | this tool's choice. The only number found for the size of a file: Mintlify splits its file there |
| `MANY_LINKS` | 150 links | this tool's choice |
| `MD_PROBE_FIRST` | 5 pages | this tool's choice |
| `LINK_CHECK_MAX` | 200 links of one file | this tool's choice |
| `OTHER_SITE_MAX` | 30 links to other hosts | this tool's choice |
| `MAX_LLMS_BYTES` | 512,000 bytes read of a text file | this tool's choice |
| `WORD_OVERLAP_MIN` | one third of the longer words | this tool's choice |

Tokens are characters divided by four. That is a rule of thumb, and each model counts in its own way.
