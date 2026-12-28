# Method

- [How requests are sent](#how-requests-are-sent)
- [Which addresses are followed](#which-addresses-are-followed)
- [How a chain is followed](#how-a-chain-is-followed)
- [How a chain ends](#how-a-chain-ends)
- [The findings](#the-findings)
- [The front door](#the-front-door)
- [Groups](#groups)
- [Addresses that need a target](#addresses-that-need-a-target)
- [Tracking parameters](#tracking-parameters)
- [The map check](#the-map-check)
- [What a look changes](#what-a-look-changes)
- [The redirect map](#the-redirect-map)
- [Compared with an earlier audit](#compared-with-an-earlier-audit)
- [The limits and where they come from](#the-limits-and-where-they-come-from)

What Google, Bing and the standards say here was read on their own pages from 2026-12-25 to 2026-12-28. Each finding has a basis: `documented` (an official page says it), `fact` (counted, with no rule behind it), `rule of thumb`, or `this tool's choice`. There is no score.

## How requests are sent

GET only, one at a time, with the delay of `--delay` or the longer one robots.txt asks for. No cookies, no credentials, no form. robots.txt is read once for each origin and obeyed for the tool's own name. `--ignore-robots` covers the hosts named with `--site` and `--also-host`, and no other host.

No address is asked for twice in a run. The crawl and the tracing share what was answered. The one exception is the parameter test, which asks for some addresses again with parameters added, because their loss shows in no other way.

The hosts of the user are the host of `--site`, with and without `www.`, every `--also-host`, and the host on which `--site` ends. Every other host is an outside host. After 200 requests to outside hosts, robots.txt files included, the tool sends no more of them. The count goes on when a run is measured again with `--force`.

## Which addresses are followed

In this order, which is also the order in which `--max-urls` cuts. An address met in several sources is one address with several sources.

| Source | What |
|---|---|
| `front` | The four forms of the host |
| `map`, `map-new` | The old and the new addresses of `--map` |
| `landing` | `--landing` |
| `list` | `--urls` |
| `linked` | `--linked`, by linking sites, then by links |
| `gsc` | `--gsc`, by clicks |
| `sitemap` | Every entry of the sitemaps the crawl read |
| `link`, `canonical`, `hreflang` | What a crawled page points at |

An address in `--urls`, `--landing` or `--map` that lies on an outside host, such as a short link, is followed like any other, inside the limit for outside hosts and with the robots.txt of that host obeyed. Links, tags and sitemap entries that point at outside hosts are left out. So are rows of the two exports about other hosts, and they are counted.

`--include` and `--exclude` sort what was found on the site. They never touch the user's files.

## How a chain is followed

1. An address is written in one form first: the host in lower case, no default port, no fragment. A server never sees a fragment.
2. A 301, 302, 303, 307 or 308 with a usable `Location` is a hop. `Location` may be relative (RFC 9110, 10.2.2).
3. A 2xx page is read for a `Refresh` header, then for a refresh tag in its head. One that names another address is a hop of the kind `refresh header` or `meta refresh`. Google reads 0 seconds as permanent and more as temporary. A refresh to the same address is no hop.
4. A script is never run. A 2xx page with fewer than 30 words and a script in the page that sets `location` or calls `location.replace` or `location.assign` is a suspect.
5. The tool follows 20 hops, so that it can tell a chain that is longer than Google's crawlers follow by default (more than 10) from one that is longer than the Fetch standard allows a browser (more than 20).

`permanence` is `permanent` for 301, 308, a refresh of 0 seconds and a script, and `temporary` for 302, 303, 307 and a refresh with a wait. For single redirects this is Google's table. That a chain is permanent only when every hop is permanent is this tool's choice.

What a hop changed is said in these words, joined with `+`:

| Word | What differs |
|---|---|
| `scheme`, `scheme-down` | http to https, https to http |
| `www`, `host` | Only `www.`, another host |
| `slash`, `case` | Only the last slash of the path, only upper and lower case |
| `query`, `path`, `port` | The query string, anything else in the path, the port |

The `pattern` of a chain is its hops and its end: `301 scheme > 301 www+slash => page`. The same hop 3 times or more in a row is written once with its count: `301 path x11 => page`. `total_ms` is the time to the first byte of every answer on the way, the last one included.

## How a chain ends

| End | When | Finding |
|---|---|---|
| `page` | A 2xx answer | None by itself |
| `error` | 4xx or 5xx | C2 after a hop, C6 without one |
| `loop` | An address that is already in the chain. A `Location` with only a fragment is the same address | C1 |
| `no target` | No `Location`, an empty one, one that cannot be read, or one that is not http or https. Also 300, 304, 305 and 306, which a browser does not follow | C4 |
| `more than 20 hops` | The 21st redirect | C3 |
| `network` | No answer: timeout, name not found, certificate, connection refused or reset, no connection | C2 after a hop, C6 without one |
| `robots` | robots.txt shuts an address on the way, or could not be read because the server answered with an error | None |
| `not followed` | The limit for outside hosts was reached | None |
| `too long` | An address of more than 2,000 characters. This is the tool's limit. Google names a maximum length and gives no number | C4 |

`robots` and `not followed` mean that the end is not known. Such a chain has no finding. It is counted and listed under "Read this first".

A certificate problem on an https address is an end of the kind `network` with the word `certificate`. The value of C2 or C6 says that the certificate did not pass the check, so no answer was read, and that a browser is likely to warn the visitor there. The tool did not check what a browser does.

When robots.txt of a host cannot be reached because the host does not answer, its other addresses are not asked for. They get the same end.

## The findings

| Id | Class | Finding | Basis | Rule | Where it stands |
|---|---|---|---|---|---|
| C1 | problem | The chain is a loop | documented | Search Console lists a redirect loop as a redirect error, and a client should detect one and step in | Search Console help, Page indexing report (support.google.com/webmasters/answer/7440203); RFC 9110, 15.4 |
| C2 | problem | The chain ends in an error | documented | Google does not use the content of a 4xx or 5xx answer, and Search Console reports failed redirections. The page does not treat a redirect that ends in an error as a case of its own. For a network error this is a fact, because the page does not cover one | Google, status codes page (developers.google.com/crawling/docs/troubleshooting/http-status-codes) |
| C3 | problem | More than 10 hops | documented | Google's crawlers follow up to 10 hops by default, and crawlers of specific products may have other limits. The Fetch standard allows a browser 20 redirects. Not every browser or other client follows that many | Google, status codes page (developers.google.com/crawling/docs/troubleshooting/http-status-codes); Fetch standard (fetch.spec.whatwg.org); Google, site moves page (developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes); RFC 9110, 15.4 |
| C4 | problem | A hop has no usable target | documented | Search Console names a bad or empty URL in the chain, and a URL that grows too long, as causes of a redirect error. A browser does not follow a redirect without a usable target | Search Console help, Page indexing report (support.google.com/webmasters/answer/7440203); Fetch standard (fetch.spec.whatwg.org) |
| C5 | problem | The chain goes from https back to http | fact | The address travels unencrypted for that hop. That this is a problem is this tool's choice | counted |
| C6 | problem | A listed address answers an error and has no redirect | fact | Counted. Google treats the content of a 4xx answer, 429 apart, as not existing | counted; Google, status codes page (developers.google.com/crawling/docs/troubleshooting/http-status-codes) |
| L1 | improve | Two hops or more | documented | Google advises going to the final address directly, and if that is not possible "ideally no more than 3 and fewer than 5". Lighthouse fails a page from 2 redirects on | Google, site moves page (developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes); Lighthouse, multiple page redirects (developer.chrome.com/docs/lighthouse/performance/redirects) |
| K1 | improve | A temporary redirect on the way | documented | For a single temporary redirect Google shows the source in its results and does not use the redirect as a canonical signal. The target may still be indexed when other signals point to it. What Google does with a chain that mixes temporary and permanent redirects is on no page that was read. Bing wants a 302 only for changes of less than 2 days. Whether it is meant is for the owner to say | Google, redirects page (developers.google.com/search/docs/crawling-indexing/301-redirects); Bing Webmaster Guidelines (bing.com/webmasters/help/webmaster-guidelines-30fba23a) |
| K2 | improve | A refresh in place of a server redirect | documented | Google advises a refresh for a permanent move only when a redirect on the server is not possible | Google, redirects page (developers.google.com/search/docs/crawling-indexing/301-redirects) |
| K3 | improve | A script redirect | documented | Google advises one only when neither a server redirect nor a refresh is possible, and may never see it when rendering fails. Until a browser has shown it, it is a suspect | Google, redirects page (developers.google.com/search/docs/crawling-indexing/301-redirects) |
| T1 | improve | Many addresses end on one page | documented | Google: many old addresses sent to one irrelevant page, such as the home page, might be treated as a soft 404. Merged pages are the exception. The number 10, and counting even one address that ends on the start page, are this tool's choice | Google, site moves page (developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes) |
| T2 | improve | The final page names another canonical | fact | The redirect and the tag point two ways. That they should agree is a rule of thumb | counted |
| T3 | improve | The final page has noindex | documented | noindex keeps a page out of the index. That the old address then leads to nothing in search is this tool's reading | Google, robots meta tag page (developers.google.com/search/docs/crawling-indexing/robots-meta-tag) |
| T4 | improve | The final page reads like an error page | documented | A 2xx page whose content reads like an error is a soft 404. The word list is this tool's choice, so it is a suspect until somebody has read the title | Google, status codes page (developers.google.com/crawling/docs/troubleshooting/http-status-codes) |
| T5 | note | The chain ends on a host that is not yours | fact | Counted. It may be meant | counted |
| P1 | improve | A redirect drops or changes a tracking parameter | documented | Campaign information is lost when a redirect does not pass it on. This is documented for a parameter that is dropped. That a changed value counts as a fault is this tool's choice | Google Ads Help (support.google.com/google-ads/answer/14452452, /answer/14681508) |
| P2 | problem | The address ends on an error when it carries tracking parameters | fact | Counted: it ends on a page without them. Google Ads disapproves a destination that returns an HTTP error code to its AdsBot crawlers. This tool is not that crawler, and shows only that the address fails for this tool with these parameters | counted; Google Ads policy, destination requirements (support.google.com/adspolicy/answer/6368661) |
| S1 | improve | Internal links point at redirecting addresses | documented | Lighthouse: point links at the current address. Google: change internal links to the new addresses after a move | Lighthouse, multiple page redirects (developer.chrome.com/docs/lighthouse/performance/redirects); Google, site moves page (developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes) |
| S2 | improve | Sitemap entries redirect or fail | documented | Bing: list canonical addresses only, and take redirected and deleted ones out promptly | Bing Webmaster Guidelines (bing.com/webmasters/help/webmaster-guidelines-30fba23a) |
| S3 | improve | A canonical or hreflang tag points at a redirecting address | documented | Google: after a move these tags use the new addresses | Google, site moves page (developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes) |
| S4 | improve | A form of the host does not reach the main form in one permanent hop | rule of thumb | Documented for http to https: Google counts it as a move with changed addresses, and advises a permanent redirect on the server for a move, straight to the final address. That every form, www included, leads to one main form in one permanent hop is a rule of thumb | Google, redirects page (developers.google.com/search/docs/crawling-indexing/301-redirects); Google, site moves page (developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes) |
| S5 | note | HSTS on the https start page | fact | Counted. With HSTS a browser that knows the host uses https at once | counted; web.dev/articles/optimize-ttfb |
| M1 | problem | An address of the map does not do what the map says | fact | The owner's own plan | the file given with --map |

How they are counted:

- **C2 and C6** never meet. C6 is for an address with no redirect at all, from the sources `map`, `landing`, `list`, `linked`, `gsc`, `sitemap` and `link`. With 401, 403 or 429 both add: "this tool was refused; a browser may get the page".
- **L1** holds for 2 to 10 hops and says the band: 2 to 3, or 4 to 10. Longer chains have C3, loops have C1.
- **T1** counts start addresses that redirect. It holds when one of them ends on the start page of a host, or when 10 with different paths end on one page. An address whose own path is `/` is never counted: a form of the host that ends on the start page is the front door (S4) and no lost page. The address of the final page itself, in any spelling, is not counted, and two spellings of one path count once.
- **T2, T3 and T5** need at least one hop. T4 also holds without one when the user's own files name the address.
- **T4** looks in the title and the main heading for "not found", "404", "no longer available", "page doesn't exist", "page does not exist" and "error". Read the title before you believe it.
- **S1** holds a link whose address redirects. A link to an address that fails with no redirect is C6.

A chain with exactly one permanent redirect of the server that ends on a page, and with no finding, is in order. It is counted and not listed.

## The front door

The four forms are http and https, each with and without `www.`, with the path `/`. The main form is the start page of the host on which `--site` ends.

| State | Fault |
|---|---|
| `the main form` | no |
| `one permanent hop` | no |
| `a temporary redirect` | S4 |
| `2 hops` and more | S4 |
| `answers by itself`: two addresses for one site | S4 |
| `ends elsewhere` | S4 |
| `error` | S4 |
| `does not exist`: the name is not found | no |
| `not known`: robots.txt stopped the tool | no |

The tool has no list of domain endings, so it adds `www.` to `shop.example.com` too. That name rarely exists, and this is no fault. Which of the two forms is better is stated on no page that was read. The check is skipped for an IP address, a name without a dot, and an address with a port of its own.

S5 says whether the https start page sends HSTS. It is a note. A browser that knows the host then goes to https at once.

## Groups

You decide about groups, not about single addresses.

- A **pattern group** holds every chain with the same pattern and at least one of C1 to C6, L1, K1, K2 and K3.
- A **target group** holds every chain that ends on one final page with T1, T2, T3, T4 or T5.
- **Site groups**: one each for S1 to S5, one for each pattern on which parameters were lost or changed (P1), one for each pattern on which the address ended on an error with them (P2), and one for each faulty state of the map (M1).

An address can stand in several groups: one for its pattern, one for its final page, and those of the site. [Two decisions on one address](#two-decisions-on-one-address) says which one wins when they differ. The order is: problems, improvements, notes, and inside each by clicks, linking sites, internal links and number of addresses. Clicks, linking sites and incoming links are joined by the exact address: same scheme, host and path, and the last slash as it is. The performance report counts each address by itself, so `http://example.com/` gets none of the clicks of `https://example.com/`. The Links report groups pages by their canonical address. Its figures for an address can include links to other forms of it, and an old address may be missing there.

| Fix kind | When | What it means |
|---|---|---|
| `rule` | Every hop changes only scheme, `www`, slash or case, and there are at least 5 addresses | One rule on the server repairs all |
| `rows` | The chain ends on a page | Each address gets a row in the map |
| `look` | Script suspects with no hop | Open one in a browser first. `finalize` refuses `fix` until a look is stored for one of the addresses. After a look that lands somewhere else the kind is `rows` |
| `target` | The chain ends on no page | Each address needs a target |
| `decide` | Nothing but a temporary redirect | The owner says whether it is meant. Once it is decided `fix`, its rows in the map say `rows` |
| `page` | A target group | Look at the final page, or choose another |
| `links`, `sitemap`, `tags`, `tracking`, `front`, `plan` | S1, S2, S3, P1 and P2, S4 and S5, M1 | The sheet or the table of that name |

A redirect is **shared** when at least 3 chains pass through it after their first hop. Changing that one shortens all of them.

A link, sitemap entry or tag whose chain ends with 401, 403 or 429 has the end `not known: this tool was refused (403)` in its sheet, and no address to use instead. A browser may get that page.

A link stands "on most pages" when at least half of the crawled pages hold it. It is then in a menu or a footer, and one edit changes all.

## Addresses that need a target

Every start address with C1, C2, C4 or C6, and every one with C3 whose chain ends with `more than 20 hops`. That one ends on no page, like a loop. A chain of 11 to 20 hops that ends on a page needs none: it gets a row in the map like any other.

They are ordered by clicks, linking sites and internal links, then those in a sitemap, then those in a list. The first 50 are offered up to 3 candidates: crawled pages that answered 200 and whose title, main heading or path holds at least half of the words of the old path. Words have three letters or more. Numbers and endings such as `.html` are left out. A page is not offered when it would make a finding of its own as a target: it redirects by a refresh, is a script suspect, has noindex, reads like an error page, or names another address as its canonical. A candidate is a word match and nothing more.

## Tracking parameters

Google's help for Ads describes the test: add a parameter to the address and see whether it is still there at the end. The tool adds `utm_source=rca-test` and `gclid=RcaTest-123`.

Tested are up to 15 addresses that redirect and end on a page: the landing addresses first, then the forms of the host, then one example of each pattern.

| Result | Meaning |
|---|---|
| `kept` | Both came through |
| `dropped` | At least one is gone. `at_hop` says at which hop |
| `changed` | It is there with another value, for example in lower case. Google's pages do not say whether that matters. Counting it as a fault is this tool's choice |
| `error with parameters` | The chain ends on no page, but only with the parameters. This is P2, and the first two faults are P1 |
| `not known` | robots.txt or the outside limit stopped the test |

## The map check

One state for each row, the first that holds. The new address is looked at first, because a plan that is out of date comes before everything else.

| Order | State | When |
|---|---|---|
| 1 | `new address fails` | The new address ends on no page |
| 2 | `new address moved on` | The new address redirects itself |
| 3 | `loop` | The old address runs in a circle |
| 4 | `error` | The old address ends on no page |
| 5 | `not redirected` | The old address answers by itself |
| 6 | `elsewhere` | It ends on another page |
| 7 | `temporary` | It ends there, and a hop is temporary |
| 8 | `by a chain` | It ends there after two hops or more |
| 9 | `as mapped` | It ends there after one permanent hop |

`not known` stands where robots.txt or the outside limit hid one of the two ends. It is no fault. Every state but `as mapped` and `not known` is M1.

`fix` for a group of M1 means: do what the map says.

| The old address | What `finalize` writes |
|---|---|
| Has a target chosen by hand | A row to that target. It wins over the map |
| Ends on no page | Nothing new. It stands with the addresses that need a target |
| The new address of the map ends on no page | A line in `needs-a-target.csv`, `open`, that says so |
| Reaches the last page of the map in one permanent redirect | No row. The summary says that only the map has to be corrected |
| Reaches it over several permanent redirects | The row of its pattern group, when that one is decided `fix` |
| Anything else: not redirected, elsewhere, by a temporary redirect | A row to the new address of the map, or to the page where that one ends |

## What a look changes

The `look` command sends nothing. It stores where a browser landed, for a start address or the end of a chain, and `finalize` applies it to every chain that starts at that address or ends on it.

| The tool found | The browser | What follows |
|---|---|---|
| A page | Lands somewhere else | A hop of the kind `script` is added, with K3 |
| A page | Stays and shows a page | A suspect is cleared |
| A page | Shows an error | T4 on the same address, C2 on another |
| 401, 403 or 429 | Shows a page | C2 or C6 no longer holds. The server treats this tool differently |
| Any other end | Shows a page | Nothing changes. Look into the difference |

A finding that no group holds yet makes a new group, `L1`, `L2` and so on, which needs a decision. The front door, the map check and `chains.csv` keep what the tool itself saw.

A group that no longer holds for any address stays in the table of the summary with `no longer holds` in place of the decision. What was decided for it is ignored. The three sheets of links, sitemap entries and tags get the address on which the browser landed, with the end `page (seen in a browser)`. When the browser gets a page at the very address of the link, the row leaves the sheet, because nothing redirects. A look adds no row for a link that was not in the sheet.

## The redirect map

Google's page on site moves says to keep redirects as long as possible, generally at least 1 year.

`redirect-map.csv` has one row for each address whose redirect should change:

- each start address in a pattern group decided `fix` whose chain ends on a page: `to` is that page;
- each address in the middle of such a chain that is two hops or more from the end and lies on the user's hosts, unless its own group is decided `keep` or `ask`;
- each address with a chosen target;
- each address of an M1 group decided `fix`, as [the map check](#the-map-check) says;
- each address of a P1 or P2 group decided `fix`, even when it goes to its page in one permanent redirect. The redirect stays and has to pass the query string on. The fix kind is then `tracking`.

An address stands there once. An address that already goes to `to` in one permanent redirect gets no row, the rows for the query string apart. When a target gets a new target itself, the rows go straight to the last one.

A target must have answered 2xx in this run, or have shown a page in a look, and must not redirect. Addresses in a group with T1, T2, T3, T4 or M1 that is decided `fix` may get another target than the page they end on today, or `gone`. With `gone` they stand in `needs-a-target.csv`, with a note that the redirect has to be taken away.

The `note` of a row says what `from`, `to` and `code` cannot: that the query string has to be passed on and what happens to it today, or that the address does not answer today and the row works only once it does.

### Two decisions on one address

| Decided `keep` | Decided `fix` | What wins |
|---|---|---|
| A pattern group | M1, P1, P2 or S4 | The kept redirect. The address gets no row |
| A pattern group | A target chosen for the address | The target |
| M1 or S4 | A pattern group | The row of the pattern group |
| A target group (T1 to T5) | A pattern group | Both. The page stays, and the way to it gets shorter. This is no conflict |
| A target group | M1 with another page | The map |

`finalize` cautions for each of them but the fourth, with the names of both groups. It also cautions when a temporary redirect is a question for the owner and a row would already make it permanent, and when a group is decided `fix` and nothing in the sheets carries it out.

RFC 9110 says of 302 and 307 that a client ought to keep using the original address, and Google shows the source of a single temporary redirect in its results. So the links, sitemap entries and tags that point at a kept temporary redirect stay as they are. Their `use_instead` reads `leave as it is: the redirect is kept`.

`code` is always 301. For Google a 308 means the same. Use 308 where the way of sending has to stay, as for a form that is sent to the old address: after a 301 a client may turn the sending into a plain request (RFC 9110).

RFC 9110 lets clients keep a 301 or a 308 without being told to. So a wrong one is hard to take back. Put a few rows live, run the audit again, then do the rest. The tool writes no lines for a server, because it cannot test them.

## Compared with an earlier audit

`--previous` takes the folder of an audit that went through `finalize`. Every `from` of its map is followed again, also when no source names it now.

| Row of the last map | When |
|---|---|
| `done` | One permanent redirect to `to` |
| `not done` | The chain is as it was |
| `broke` | It ends on no page |
| `partly` | It reaches `to` in another way, or the chain is shorter and ends where it did |
| `different` | It ends somewhere else |
| `not known` | The end could not be seen, or the parameters of a row about the query string were not tested this time |

A row that asked for the query string to be passed on is `done` only when the parameter test says `kept`. What an earlier version of this tool did not count is `not counted`, and not zero.

A chain in both audits is `fixed`, `broke`, `ends elsewhere`, `shorter` or `longer`. Chains whose end is not known in one of the two are left out. What broke stands first, in `changes.csv` and in the three tables of the summaries: the front door, the chains that changed, the rows of the last map. Looks are not compared. Nothing here shows what a change did to traffic or rankings.

## The limits and where they come from

| Name | Value | Rests on |
|---|---|---|
| `GOOGLE_HOPS` | 10 | Google, status codes page |
| `BROWSER_HOPS` | 20 | Fetch standard |
| `LIGHTHOUSE_HOPS` | 2 | Lighthouse |
| `GOOGLE_IDEAL_HOPS` | 3 | Google, site moves page |
| `MANY_TO_ONE` | 10 | this tool's choice |
| `SHARED_MIN` | 3 | this tool's choice |
| `RULE_MIN` | 5 | this tool's choice |
| `SCRIPT_WORDS` | 30 | this tool's choice |
| `PARAM_TESTS` | 15 | this tool's choice |
| `OUTSIDE_REQUESTS` | 200 | this tool's choice |
| `TARGET_ROWS` | 50 | this tool's choice |
| `CANDIDATE_SHARE` | 0.5 | this tool's choice |
| `REPEAT_MIN` | 3 | this tool's choice, for the wording only |
| `CHANGES_SHOWN` | 20 | this tool's choice, for the summaries only |
| `DECIDE_TOP` | 20 | this tool's choice |
| `MAX_START` | 1,000 | default of `--max-urls` |

What no page that was read says, and what this tool therefore does not say: a number below 10 at which Google calls a chain an error, what Google does with a chain of permanent and temporary redirects, how much a redirect costs in ranking, and a rule of Bing about chains.
