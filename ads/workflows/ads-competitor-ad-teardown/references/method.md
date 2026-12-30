# Method

- [Who may open which library](#who-may-open-which-library)
- [What is stored of a look](#what-is-stored-of-a-look)
- [How the rows are checked](#how-the-rows-are-checked)
- [How a landing page is read](#how-a-landing-page-is-read)
- [The arithmetic](#the-arithmetic)
- [The findings](#the-findings)
- [A later run](#a-later-run)
- [The limits, and this tool's choices](#the-limits-and-this-tools-choices)

## Who may open which library

The script opens none. It stores text that a person or a browser saw. Who may look is decided by each library's robots.txt, and for Google also by its terms, read on 2026-12-30. The terms of Meta, LinkedIn and TikTok were not read. `sources.md` names the pages.

| Library | A person | A browser that an agent drives | Basis |
|---|---|---|---|
| Meta Ad Library | Left to a person | No, `look` refuses it | robots.txt of `www.facebook.com` has `Disallow: /` in the group for every agent it does not name, and no group opens `/ads/library`. Its notice forbids automated collection without written permission. Meta's help page says that anyone can view and search the library |
| Google Ads Transparency Center | Left to a person, or to the browser | Yes, a few pages, slowly | No robots.txt on `adstransparency.google.com`. Google's terms forbid automated access that goes against machine-readable instructions, and this host gives none. The Center's terms allow viewing and searching for one's own information or research |
| LinkedIn's ad library | Left to a person | No, `look` refuses it | robots.txt of `www.linkedin.com` closes the whole site to every agent it does not name, and to the named assistants that act for a user. No group has a rule for the ad library |
| TikTok's ad library (`library.tiktok.com`) | Left to a person | No, `look` refuses it | robots.txt of `library.tiktok.com` closes the whole host |
| Another library | Left to a person | Only with `--allowed-note` | Not read for this tool. The agent reads that host's robots.txt and terms and writes down what they say |

For LinkedIn and TikTok, whether a person needs a login was not read. For the closed libraries, what their terms say on saving a page was not read.

Three rules here are this tool's choice:

- **A browser that an agent drives is a tool.** Meta's notice speaks of automated means and does not define the term.
- **A library of the list cannot be passed off as another one.** `--library other` is refused when its name holds Meta, Facebook, Instagram, Google, LinkedIn or TikTok. A browser look is refused when its `--url` is on `facebook.com`, `linkedin.com` or `tiktok.com`.
- **"A few pages, slowly"** for Google's Center means one list page and at most ten ad pages for an advertiser. The script cannot check this.

The script cannot see who really looked. `--seen-in` is a statement, and it is printed beside the results.

## What is stored of a look

**The text**, as numbered lines. Plain text is taken line by line. Saved HTML becomes one line for each block of the page, without `script`, `style`, `template`, `svg`, `noscript` and the title. Text that the markup hides stays, because the rest of a long text can be hidden that way. At most 300,000 characters are kept, and a cut is said.

**The addresses**: those in the text, and for HTML those behind links. An address that stands inside another address as the value of a parameter is listed too, and marked. `02_found.md` shows up to 40 of a view, each once with its first line. For HTML all of them stand in `looks/<name>.links.txt`.

An RTF file is refused, because its control words would be read as words of the ads.

**Hints.** None of them knows the layout of a library:

| Hint | What is taken |
|---|---|
| Lines that repeat | The same line three times or more, and lines that are the same once every run of digits is replaced by `#`. The 15 most frequent of each |
| Dates | `12 Nov 2026`, `Nov 12, 2026`, `12 November 2026`, `2026-11-12`, and numeric forms with `/`, `.` or `-`. English month names, whole or the first three letters, and "Sept". "12th" is fine |
| Offer mentions | A percentage, an amount with a currency sign or code, and a fixed list of English offer words. "From" counts only when a price follows it |
| Button words | Lines that are one of 23 English button texts, and nothing else |
| The library's own count | Lines such as `~120 results` or `45 ads` |
| Published figures | Lines with a digit and one of: reach, impressions, amount spent, spend, recipients, times shown, people who have seen, audience size |

A date without a year, or with a two-digit year, is not read, because the tool would have to guess. `25/11/2026` has one reading. `03/04/2026` has two, 3 April and 4 March, and is marked.

"Read this first" also warns when the library's count is more than twice the most repeated line of the text. That is a rough sign that somebody stopped scrolling early.

## How the rows are checked

A copied field is looked for in the view that the row names. Case does not count, white space counts as one space, and curly quotes are read as straight ones. Dashes are not made equal, so copy them. Only whole words and whole numbers count: "Active" is not found in "Inactive", and "20" is not found in "120" or "20.5". "Active" is found in "ActiveLibrary", because two pieces of a page can run together in its text.

`finalize` lists every problem at once and writes nothing while there is one. It refuses:

1. the file of another run; a source that is missing, unknown or there twice; a change to `run`, `advertiser`, `role` or `library`; a field the tool does not know, at any level;
2. a source with a view and no row, no `nothing_found` and no `skip`; rows in a source without a view;
3. a value outside its list; a view the source does not have; the same key twice for one advertiser; the same `library_id` twice in one source;
4. a copied field that the view does not hold: `library_id`, `status_words`, `started_as_shown`, `ended_as_shown`, `versions_as_shown`, `headline`, `body`, `cta`, `offer_as_shown`, `proof_as_shown` and each `as_shown` in `published`. `landing_as_shown` and `landing_url` may stand in the text or in the links;
5. a date that is not the date its words read as; a date without its words; a start after the day of the look; an end before the start; `versions` that its words do not hold;
6. an offer kind without words, and words without an offer kind;
7. an angle that is not in `angle_labels`; a label without `means`; a row with words and no angle; a row without words that has an angle or no `note`;
8. a `landing_url` that is no http or https address;
9. `listed_as`, `stated_count_as_shown` or `nothing_found` that no view of the source holds; a `stated_count` that its words do not hold; `nothing_found` beside rows;
10. a figure in a `note` that the view does not hold;
11. more than ten moves; a move that lacks a part; a reference that does not exist; a `test` without `watch`; a `fix` that rests on nothing of the user's own; a figure in `move` or `why` that nothing the move rests on holds. Figures in `first_step` and `watch` are not checked.

A bare host counts as itself: `tarn.example` is found in `www.tarn.example/beds`, and not in `shop.tarn.example`. When a row's date has two readings, either is accepted and a caution names it. A code such as `P3` in `rests_on` stands for every finding with that code in this run.

**What this check cannot do.** It finds the words, not their meaning. A headline of one ad beside the date of another passes when both stand in the view. When the words of a row stand more than 40 lines apart, a caution says so. For typed text the check proves only that the row matches what was typed.

## How a landing page is read

`landing` is the only step that sends a request, and only to the advertisers' own sites.

1. **Which addresses.** Each distinct `landing_url`, in the order of the rows, without its fragment and its tracking parameters: names that start with `utm_`, and `gclid`, `gbraid`, `wbraid`, `dclid`, `fbclid`, `msclkid`, `ttclid`, `twclid`, `li_fat_id`, `igshid`, `yclid`, `mc_cid`, `mc_eid`, `_hsenc`, `_hsmi`. The list is this tool's own. `gclid` is Google's click identifier. They are taken off so that the visit does not carry the ad's own tracking codes. This is this tool's precaution.
2. **Which hosts.** The advertiser's site and names under it. Every other address is "not read: another host", and nothing is sent to it.
3. **robots.txt first**, fresh for each host, with up to 5 redirects. When there is none (an answer from 400 to 499, except 429), everything is allowed. When it cannot be read (429, a server error, no answer), or when it leads to another host, the page is not read. No option changes this.
4. **The pause.** 2 seconds between two requests to one host by default, never under 1. A `Crawl-delay` for this tool, else for `*`, is obeyed up to 30 seconds. A site that asks for more is not read.
5. **The page**, with GET, no cookies and no forms. Up to 5 redirects are followed, each checked against robots.txt, and only while they stay on the advertiser's hosts.
6. **The answer.** 200 with HTML is `read`. 401, 403 and 429 are `refused`. 404, 410, 5xx, no answer and too many redirects are `error`. Anything else is `not a web page`.

When the step runs again, pages that were read or that refused are not asked for again.

**The match with the ad**, for each row that points to the page:

- each figure of `offer_as_shown`, found or not as a whole number. `1,299` and `1299` are the same figure;
- whether the whole offer stands there word for word;
- how many of the headline's words of four letters or more stand there, such as "5 of 7".

Nothing else is compared. A size, a weight or a delivery time in the ad is for the agent to check, in the text of the page: `landings/page-01.txt` and so on.

This compares words. A page can keep the promise in other words, or in a picture.

## The arithmetic

| Figure | How |
|---|---|
| Days running | From `started` to `ended`. Without an end: to the day of the look when the ad is active, else not known. The same day is 0. An end after the day of the look counts up to the look |
| `new` | Started 30 days or fewer before the look, whatever its status |
| `long` | Active, and running for 90 days or more. An ad with no status shown is never `long` |
| `unknown`, `between` | No start date, and everything else |
| Median | The middle value of the days running of the active ads with a start date, with one decimal |
| Share of an angle | Ads with that angle, of the ads with words: "7 of 18" |
| Main angle | The angle with the most ads, when it has two or more. A tie names all |
| Repeats | The same headline, the same body or the same offer words in two ads or more |
| Burst | The seven days that hold the most start dates, when they hold four or more. The earliest on a tie |
| Home page | The path of the address is empty or `/` |
| Leads to | "Inner pages" or "the home page" when more than half of the ads with a full address go there |
| Marker count | How often a line has the shape of the marker. A line with digits that two views share counts once |

Nothing that a library publishes is added up, averaged or turned from a range into a number.

## The findings

A finding has a code, a kind, a basis and what it rests on. P is made for every advertiser. D needs ads of the user's own and at least two rivals with ads. "Most" is more than half of the rivals with ads.

| Code | Kind | Fires when | Basis |
|---|---|---|---|
| P1 | pattern | An active ad has run 90 days or more. The five longest are named. Ads with the status "not shown" get a second line when their first and last day are 90 days or more apart. It does not say that they still run. An inactive ad makes no P1 | arithmetic. 90 is this tool's choice. What a long run means is a rule of thumb |
| P2 | pattern | One angle stands in half or more of the ads with words, and in two at least | fact, on the agent's labels |
| P3 | pattern | The same offer words stand in two ads or more | fact |
| P4 | pattern | Half or more of the ads carry an offer, and two at least | fact, on the agent's kinds |
| P5 | pattern | The same headline or body stands in two ads or more | fact |
| P6 | pattern | A burst | arithmetic. The limits are this tool's choice |
| P7 | pattern | Two ads or more have a full address, and all of these lead to one address or to a home page. A host that an ad only shows does not count | fact |
| P8 | pattern | One format in half or more of the ads, and in two at least | fact, on what the looker saw |
| P9 | note | `nothing_found` is filled. It gives the documented reasons why an ad or an advertiser can be missing | fact, and documented for Meta and Google |
| P10 | note | There are active ads with a start date, and no ad started in the last 30 days | arithmetic. 30 is this tool's choice |
| P11 | note | The library counts three versions or more of an ad | fact |
| P12 | note | An address holds a campaign name in `utm_campaign` | fact |
| D1 | difference | Most rivals use an angle, and none of your ads does | fact, on the agent's labels |
| D2 | note | An angle that only your ads use | fact, on the agent's labels |
| D3 | difference | Most rivals run a kind of offer and you do not, or the other way round | fact |
| D4 | difference | Most rivals use a format, and none of your ads does | fact, on what the looker saw |
| D5 | difference | Most rivals have ads in a library where the look for yours found none | fact |
| D6 | difference | Most rivals lead to inner pages and you to the home page, or the other way round | fact |
| D7 | note | Your oldest active ad is younger, or older, than that of every rival with a dated active ad. It needs two such rivals | arithmetic |
| D8 | note | Button words that most rivals use and you never do | fact |
| L1 | landing | The page lacks a figure that the ad's offer names. Silent for a page under 50 words | fact, read from both texts |
| L2 | landing | The address answers with an error status | fact |
| L3 | landing | The address leads to another one, or off the advertiser's site. Silent when only http or https, `www.`, a closing slash or tracking parameters differ | fact |

"Other", "not said" and "none" name no one thing, so sharing them makes no finding. This holds for the angle label `other` too, in P2, D1 and D2.

**What no finding says.** That an ad, an angle or an offer works. That a number of ads, a mix of formats or a length of run is right. No page read for this tool says either.

## A later run

Advertisers are matched by name. The market and the angle labels are carried over. The moves, `listed_as` and `marker` are not.

After each `look`, the rows of the last run for the same advertiser and library are looked up in the new text. A row is put into `03_ads.json` with `"carried": true` when the text holds its `library_id`, or, without an id, its headline and its body. It keeps everything else, so `finalize` refuses what has changed since. A key or an ad that is there already is left alone.

`changes.csv` matches ads by `library_id` when both rows have one, else by headline, body and button words together. So an ad without an id whose headline changed looks like one that went and one that came.

## The limits, and this tool's choices

The constants stand at the top of `scripts/ad_teardown.py`, each with a comment. Mention any change in the report, because two runs can only be compared under the same rules. Leave those for reading somebody else's site as they are, or make them stricter.

| What | Value |
|---|---|
| Rivals | 5 at most |
| Views for one advertiser in one library | 6 at most |
| Characters kept of a look | 300,000 |
| Long-running, new | 90 days or more, 30 days or fewer |
| Burst | 4 ads within 7 days |
| Repeat | 2 ads |
| "Most" | more than half, of at least 2 rivals |
| Few ads, so shares say little | under 5 |
| Versions that make a note | 3 or more |
| Words of a row stand far apart | more than 40 lines |
| An old look | more than 14 days before `finalize` |
| Moves | 10 at most |
| Landing pages | 8 for an advertiser, 20 in all |
| Few words on a landing page | under 50 |

Smaller choices, each the simplest that is honest:

- **A source with a `skip`** is neither checked nor counted, and the report names the reason.
- **One other library** is possible in a run. Its name is given with `--library-name`.
- **`--force`** deletes only files that this tool wrote, and only in a folder that holds a run.
- **Moves are checked last.** While a row is wrong, the findings are not known, so the figures of the moves are checked in the next round.
