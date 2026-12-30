# Method

Every limit, word list and threshold on this page is this tool's own choice, unless the text names a document. The documents are in `sources.md`.

## Which pages are read

1. robots.txt of the host, once in a command. An answer from 400 to 499 other than 429 means that there are no rules. Leaving 429 out follows Google's page on robots.txt, which treats 429 like a server error. RFC 9309 has no such exception. When it cannot be read (429, a server error, no answer, more than 5 redirects, a redirect to another host), nothing of that host is read.
2. The list page.
3. For each of the kinds `method`, `disclosure`, `submit`, `advertise` and `contact`, the first link of the list page that matches. A link matches when a part of its path or its words hold a word or phrase of that kind. When it matches several kinds, the longest phrase decides: more words first, then more characters. A tie goes to the kind that comes first in the list above. The menu and the footer are searched too.

That is at most 6 pages a list by `measure`, and 10 in all with `fetch` and `look`. When two lists stand on one host and link to the same page, it is asked for once and stored for both.

A link to another host is never followed by the tool. The kind is then `on another host`, and `02_found.md` gives the command that would read it. A page on the same host goes before one on another host. When one address fits two kinds, the page is read once, and the other kind is shown as the same page.

These links are left out: the list page itself, a jump inside the page, a file that is no page, and an address that speaks of a login, an account, a sign-up or a cart.

A list page that is stored later is searched in the same way, without any request. A kind found there is `not read`. `fetch` and `look` print the command that reads it, and `02_found.md` gives it too, under "Read this first" and in the table of kinds. When no list page was read, the kinds are `not looked for`.

No request goes to the user's own domain or to a host on the leave-out list, with their subdomains, through a redirect either. A rival's domain is asked only when a list page stands there.

## How a request is made

GET only, one at a time, no cookies, 2 seconds between two requests to one host by default, and never less than 1 (`--delay`). The tool waits 20 seconds for an answer (`--timeout`). A `Crawl-delay` in robots.txt is obeyed up to 30 seconds. A host that asks for more is not read. RFC 9309 does not define `Crawl-delay`, so obeying it is this tool's choice. Redirects are followed up to 5 times, and each address is checked against robots.txt before it is asked for. After an answer of 429 the host is left alone for the rest of the command.

An answer of 403 or 429 gives the state `refused`: this tool treats both as a no. An address that said no is not asked again in that run.

## When a page needs a look

The tool runs no scripts. A page is marked `read, needs a look` when all three are true: the whole body has fewer than 50 words, menu and footer included; the page loads a script that runs; and it has no password field. A data block such as JSON-LD does not count as a script that runs. An empty `div` with the id `root`, `app`, `__next` or `__nuxt`, or a `noscript` text that asks for JavaScript, is named as a sign when it is there.

## A sign-in is a wall

A page that shows one of these signs is not stored: the server answers 401, a redirect leads to an address with a part such as `login`, `signin`, `sso`, `auth` or `account`, or the page has a password field and fewer than 50 words in its stored text. None of its text, title or links is kept, and a look at it is refused for a browser and for a person. A page with a password field and more words is read, and `02_found.md` says that it holds a sign-in form.

## What is kept of a page

The stored text has numbered lines, in this order:

1. `[title]` and `[description]`.
2. The visible text. A table row is one line with ` | ` between its cells. The menu is left out. The header and the footer stay, because a word on commission often stands there. The alternative text of an image stands as `[image: ...]`.
3. `[time]` lines, for a `time` element with a date a program can read.
4. `[mailto]` and `[form]` lines.
5. `[link]` lines: links to other sites, links by a redirect path on the site itself, and links whose words speak of submitting. At most 200 on a list page and 30 on every other page. The tool never follows a redirect path.
6. `[markup ...]` lines, from the page's JSON-LD: an article with its dates, and an item list with its items. No author is kept from the markup.

Text that is hidden by its own markup stays and is marked. What a style sheet hides cannot be seen by the tool. The text of a page is cut at 200,000 characters, and the page is marked as cut. `02_found.md` shows at most 40 rows of a table and 160 characters of a line. The stored text has the rest.

## The numbers of a list

A number is given to an entry only when the page shows one on its line:

- **Printed in the text**: `3.`, `3)`, `3:`, `#3`, `No. 3`, `3 -` or `3 |` at the start of the line. `7shifts`, `3M` and `3.5` are no such numbers.
- **From a numbered list element.** The number of an item is worked out from `start`, `reversed` and `value`, as the passages read of the HTML standard describe them. A list with letters or Roman numerals gets no numbers. The standard says that such an element is for items that were ordered on purpose.
- **From the markup**: the `position` of an item in an `ItemList`. schema.org names it as the way to state an order.

A list is `numbered` when every entry has a number, `partly numbered` when some have, and `not numbered` when none has. For a numbered list the plan says whether the numbers run from 1 up, count down, or do neither. Without a number the plan says "in the order of the page" and never calls that a rank.

## The order of the entries, and who is on a list

Entries are ordered by page (`list`, `list-2`, and so on, then any other label), then by line, then by the place in the line.

**The lines that belong to an entry**: when it stands on a heading, from there to the next heading of the same or a higher level, or to the next entry row. For any other entry, its own line. The links in those lines are the links of the entry.

**Whose an entry is**: a product's when the entry name holds the product's name or an alias as whole words, with or without a link to its domain. Only when no entry of the list has the name does a link decide: then an entry is the product's when one of its links leads to the product's domain or a subdomain. So a name wins over a link, and a comparison link in somebody else's entry takes nobody's place when the product has an entry by name.

When several entries fit one product in the way that won, the first in the order counts, and "Check before you use it" names them all. An entry by link only is named there too: when no entry has the name, a comparison link looks the same to the tool as the product's own entry.

| Status | When |
|---|---|
| `entry` | An entry row is that product's |
| `named` | No entry row is, and the name, an alias or a link to its domain stands on a list page |
| `not named` | Neither |
| `not read` | No list page was read or stored |

## Dates

Dates are read as 2026-11-18, 18 November 2026, November 18, 2026 and November 2026, with English month names. A date with the month as a figure and the year at the end is not read. One such as 03/04/2026 has two readings: the table "Dated lines" and signal S10 name it, and the tool takes neither. Neither is a day that does not exist, or a year outside 2000 to 2100. A date without a day counts from the first of its month.

The label `updated` needs a word such as "updated" or "reviewed" on the line, or the modified date of the markup. `published` needs a word such as "published" or "posted", or the published date of the markup. `shown` needs nothing. When a date is labelled `shown` and its line supports `updated` or `published`, "Check before you use it" says so. That is no refusal, and a `note` at the date silences it.

## The four word lists

They mark lines about money, about how the page chooses, lines that may invite a suggestion, and lines that may say no. They are matched on the visible text only, as whole words, with or without a final `s`. Email and web addresses are taken out of the line first, so an address such as `tips@ledgerly.test` makes no such line by itself. A title, a description and the `rel` of a link do not count.

Each list is a net. A line on it can mean the opposite: "we take no commission" is a line about money.

## Links to other sites

Counted on the list pages only. `www.` and the bare name are one site, and a link to the user or a rival counts like any other. A **sign of tracking** is a redirect path on the list's own site, such as `/go/`, or a parameter such as `ref`, `via` or one that begins with `utm_`. A sign is no proof of a commercial tie.

## What is never kept

| What | Where |
|---|---|
| An email address, replaced by `[address not kept]` | On a list page, unless it stands on a line that invites a suggestion, or its link does. On every page of the kinds `method`, `disclosure` and `other`. It is masked before anything is stored, so the address in a writer's box is in no file of the run |
| A link to a personal LinkedIn profile | On every page. The words of the link stay in the text |
| An email address inside a web address | On every page |
| A host on the leave-out list with its subdomains, or an address on it, replaced by `[an address on your leave-out list]` | On every page |

On the kinds `submit`, `advertise` and `contact` an address is kept: there a site says how to reach it. The name of a writer stays in the stored text of the page, and no row is made of it. An address written in words, such as "name at site dot com", is not read and not rebuilt.

A route candidate is an address that was kept, a contact form, or a link that may be a way to submit. An address is called `role` when its first part is a word such as `info`, `sales` or `editor`, `no reply`, or `named or unclear`. Four of these words (`info`, `marketing`, `sales`, `support`) are the business mailbox names of RFC 2142. `webmaster` is also in that RFC, and so is `news`, there with another meaning. The choice of the list is this tool's own.

A route that is a link leads to a page. When that page is no page of the list that was read or stored, "Check before you use it" names the address and what the run knows of it: the answer of the server, the rule of robots.txt, that it is on another host and was not asked for, that it was read for another list only, or that it is not among the pages of this run.

## How the rows are checked

Words are compared without regard to case, white space, straight or curly quotation marks, and the kind of dash. They have to stand on the named line. The tool corrects nothing.

- **An entry** stands on its line of a list page. **A quote** too, on any page of the list.
- **An address** anywhere in the file has to be a route candidate of that list, also in a note.
- **A figure** in a text or in `why` has to stand behind it: in a quote, an entry, a count, a signal, the date of the list and its age, the priority, or the number of references. A date written as 2026-11-18 is held as a date. A number with a letter beside it, such as B2B, is not checked. Figures that rest on counts wait until every entry row is right.
- **A word of a measure**, such as "traffic" or "authority", passes in a reading, in `why` and in `first_step` only when a quote behind it holds that word.
- **The date** has to be one the tool reads on that line.

`notes`, `ask` and each `note` are checked for addresses only.

## Signals

Each has a stable code, and says what it rests on. A caution is something to read before you decide. A note is something to know.

| Code | Kind | Fires when |
|---|---|---|
| S1 | note | The user's product is an entry |
| S2 | note | The user's product is named and no entry |
| S3 | note | At least one rival is an entry or named |
| S4 | caution | A line may speak of money or of a commercial tie |
| S5 | note | The list page links to other sites: how many carry `sponsored`, `nofollow` or `ugc` |
| S6 | note | A link carries a sign of tracking |
| S7 | note | No line on how the page chooses was found, and no page of the kind `method` was read |
| S8 | note | A line may invite a suggestion |
| S9 | caution | A line may say no |
| S10 | note | The tool reads no date on the list page. It names a date with two readings when there is one |
| S11 | note | The date is more than 365 days before today |
| S12 | note | The title or first heading names a year, and the date is in another |
| S13 | note | The date in the text and the date in the markup differ |
| S14 | note | The list stands on the site of one of its own entries, or of a named rival |
| S15 | note | Several lists of the run stand on one host |
| S16 | note | No route was found on the pages read |
| S17 | caution | A route address may be one person's |
| S18 | note | How the entries are numbered, and where the numbers come from |
| S19 | caution | The markup names items that are in no entry row |

S14 compares names: a rival's domain, or a part of the host that is the same as the name of an entry of 3 or more characters. A site whose host has another name than its product is not found this way.

S14 does not say that such a list breaks a rule, S4 does not say whether a disclosure is good enough, and S13 is advice that Google gives to site owners.

## A later run

`--previous` matches lists by name and pages by label. Entries, lines, routes and the date are carried over. The verdict, the order, the reasons, the chosen route and the first step are not. A list where a page changed, is new or is gone gets `"read_again": false`, and `finalize` refuses until it is `true`. The mark goes away by itself when every page is back with the same text.

`changes.csv` holds the status of the user's product and of each rival before and after, entries that came, went or changed their number, the date, lines on money, suggestions and refusals, and the verdict. Lines are matched by the words of the page, not by yours. A list is not compared when nothing was read of it last time, when it was skipped, or when the earlier run was not finalized.

## Limits

- It finds no lists. What you search for decides what the plan is about.
- It reads the list page and a few pages it links to. A rule on suggestions that stands elsewhere is not found.
- Which lines are entries is your call. S19 helps only when the page has markup.
- English words and English month names only.
- A page that a script draws, a table made of images and a list that loads while one scrolls are not seen without a look.
- A page is read once. A list can change the next day. After 30 days the plan tells you to measure again.
