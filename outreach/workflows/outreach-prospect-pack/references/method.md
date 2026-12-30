# Method

Every limit, word list and threshold on this page is this tool's own choice, unless the text names a document. The documents are in `sources.md`.

## Which pages are read

1. robots.txt of the host, once in a command. An answer from 400 to 499 other than 429 means that there are no rules. When it cannot be read (429, a server error, no answer, more than 5 redirects, a redirect to another host), nothing of that host is read.
2. The home page.
3. The page given with the prospect, when its address has a path. It is read as an article with the label `given`. When the home page links to that same address as, say, its contributor page, it is read as that kind instead, so that its addresses and lines are not lost.
4. For each of the kinds `contribute`, `contact`, `press`, `advertise`, `about` and `listing`, the first link of the home page that matches. A link matches when a part of its path or its words hold a word or phrase of that kind. When it matches several kinds, the longest phrase decides: more words first, then more characters. So "Guest posts" is `contribute` and not `listing`, and "Media kit" is `advertise` and not `press`. The menu and the footer are searched too.
5. The feed that the home page names, when it is on the same host.
6. Up to 3 articles that hold the subject, from the feed, the home page and the listing page. More different terms go first, then the newest, then the order found. A given page counts as one of the 3.

At most 12 pages a site by `measure`, and 15 in all with `fetch` and `look`.

A link to another host is never followed by the tool. The kind is then `on another host`, and `02_found.md` gives the command that would read it. When two kinds match a link with phrases of the same length, the page is read once, under the kind that comes first in the list above, and the other is shown as the same page.

A home page that is stored later with `look` is searched in the same way, without any request. A kind or a feed found there is `not read`, and `02_found.md` gives the command that reads it. Give the page as saved HTML for this: plain text holds no links.

## When a page needs a look

The tool runs no scripts. A page is marked `read, needs a look` when one of these is true:

- an empty `div` has the id `root`, `app`, `__next` or `__nuxt`;
- a `noscript` text asks for JavaScript;
- the whole body, with its menu, header and footer, has fewer than 50 words, the page loads a script that runs, and it has no password field. This tool does not count a data block such as JSON-LD as a script that runs.

A short page without a script is just a short page, and is `read`.

## How a request is made

GET only, one at a time, no cookies, 2 seconds between two requests to one host by default, and never less than 1 (`--delay`). The tool waits 20 seconds for an answer (`--timeout`). A `Crawl-delay` in robots.txt is obeyed up to 30 seconds. A host that asks for more is not read. RFC 9309 does not define `Crawl-delay`, so obeying it is this tool's choice. Redirects are followed up to 5 times, and each address is checked against robots.txt before it is asked for. After an answer of 429 the host is left alone for the rest of the command.

No request goes to the user's own domain or its subdomains, or to a host on the leave-out list or its subdomains, through a redirect either.

An answer of 403 or 429 gives the state `refused`: this tool treats both as a no. A `fetch` that ends in such a state, or behind a sign-in, stores no text and notes the state.

## A sign-in is a wall

A page that shows one of the signs of a sign-in is not stored. The signs are this tool's choice: the server answers 401, a redirect leads to an address with a part such as `login`, `signin`, `sso`, `auth` or `account`, or the page has a password field and fewer than 50 words in the text that is stored, so without its menu. None of its text, title or links is stored, and a look at it is refused for a browser and for a person.

A page with a password field and more words is read, and `02_found.md` says that it holds a sign-in form.

## What is kept of a page

The stored text has numbered lines: the title, the description and the author tag, then the visible text, then the route lines (`[mailto]`, `[tel]`, `[form]`, `[link]`), then lines from the markup. A table row is one line with ` | ` between its cells. Menus are left out. The footer is kept on the home page only. Text that is hidden by its own markup stays and is marked. What a style sheet hides cannot be seen by the tool.

The text of a page is cut at 200,000 characters, and the page is marked as cut. At most 30 `[link]` lines are kept for a page, and the tool gives no message when there were more. `02_found.md` shows at most 40 entries of a kind and 160 characters of a line. The stored text has the rest.

A feed is stored as one line an item: date, title, writer, categories. At most 100 items.

Dates are read as 2026-11-18, 18 November 2026, November 18, 2026 and November 2026, with English month names. A date such as 03/04/2026 has two readings and is not read. A date outside the years 2000 to 2100 is not read either, without a message.

## What is never kept

| What | Where |
|---|---|
| An email address, replaced by `[address not kept]` | On every page of the kinds `listing`, `article` and `other`, and in every feed. It is masked before anything is stored, so it is in no file of the run |
| A link to a personal LinkedIn profile. Other social links are listed as the page has them, and one may be a person's | On every page |
| A host on the leave-out list with its subdomains, or an address on it, replaced by `[an address on your leave-out list]` | On every page |
| An email address inside a web address | On every page |

Addresses are kept only on the contact kinds: `home`, `contact`, `contribute`, `press`, `advertise` and `about`. These are the pages where a site says who it is and how to reach it. An address written in words ("name at site dot com") is not read as a route and not rebuilt. An address written in words is not masked and stays in the text.

The leave-out list is read again for each command, because the run folder keeps only the number of its entries, except a prospect that you named yourself. When the prospect itself is on the list, its name and host stay in the run, and nothing is read. `finalize` does not read the list, so after a change to it, measure again.

## Address kinds

- `no reply`: the part before the `@` holds `noreply`, `no-reply` or `donotreply`.
- `role`: a part of it is a word such as `info`, `press` or `editor`. `info`, `marketing`, `sales` and `support` are the business names of RFC 2142. `webmaster` is in RFC 2142 too, for internet services. The rest of the list is this tool's choice.
- `named or unclear`: everything else. It may be one person's address.

## How rows are checked

A quote is compared without regard to case, with any white space as one space, and with straight and curly quotation marks and the different dashes taken as the same. It has to stand on the named line as whole words. When words stand elsewhere on the site, the message says where. Nothing is corrected by the tool.

A figure in a text has to stand behind it: in its quotes, in the titles and dates of the rows it rests on, in a count, in a signal, or as the number of its quotes or references. Numbers are compared by value, so 1,200 and 1200 are the same. A number with a letter beside it, such as B2B, is not checked. The first step, the notes and the questions are checked for addresses only.

An address anywhere in the file has to be a route candidate of that prospect.

What the check cannot do: tell whether a text says what its quote says. "Takes guest articles" with a quote about cookies passes when the quote is on the line. That part is yours.

## Signals

| Code | Kind | Fires when |
|---|---|---|
| S1 | note | No address, no contact form and no phone link was listed. A link to another host does not count as a route here |
| S2 | note | At least one contact form was listed, and no address and no phone link |
| S3 | note | The goal is a guest article, and no page for contributors was found |
| S4 | caution | At least one line on a contact kind of page holds words that may say no |
| S5 | caution | At least one such line holds words on payment, or a price on a page of the kind `contribute` or `advertise` |
| S6 | note | The newest dated item of the feed is more than 365 days old. Silent without a feed or a date |
| S7 | note | A line names the user, or a link leads to the user's domain |
| S8 | note | The articles read hold at least one link to another site. It counts how many carry `nofollow`, `sponsored` or `ugc` |
| S9 | caution | An address of the kind `named or unclear` was listed |
| S10 | note | A page of the kind `contribute`, `contact`, `press`, `advertise` or `about` is behind a sign-in, closed by robots.txt or refused |
| S11 | note | No feed item and no link on the pages read holds the subject, and no page was given with the prospect |
| S12 | note | At least 3 items of the feed name a writer, and all name the same one |
| S13 | note | An address of the kind `no reply` was listed |

The words of S4 and S5 are matched like the subject: whole words in order, any case, with or without a final `s`. "We do not accept sponsored posts" fires both. The script cannot tell a refusal of payment from an offer, so read the line.

A prospect of which nothing was read has no signals.

## A later run

Prospects are matched by name and pages by label. The rows are carried over, and the verdict, its reasons, the route and the first step are not. When a page changed, is new or is gone, the prospect is marked `"read_again": false`. The mark goes away by itself when `fetch` or `look` brings every page back with the same text. Every carried row is checked against the new text like any other. A row whose route is on the new leave-out list is not carried over.

When nothing was read of a prospect this time, the tool skips it and carries none of its rows over. They are still in the folder of the earlier run, and `02_found.md` says so. If you then read a page of it with `fetch` or `look`, it is a prospect with no rows yet.

## Limits

- The tool runs no scripts. A page that a script draws is marked for a look only when it shows one of the signs above.
- When the oldest page of a run was read more than 30 days ago, `finalize` says so under "Check before you use it".
- It reads pages linked from the home page and no others. It does not read sitemaps.
- Word lists and month names are English.
- A run has 1 to 25 prospects and 1 to 8 subject terms of 2 to 60 characters.
- A site may show another text to another country or reader.
- Route lines leave out what stands in a menu or a footer, except on the home page.
- It says nothing about whether an address works or who reads it.
