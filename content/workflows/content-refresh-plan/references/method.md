# How the plan is worked out

Every number on this page that is called a threshold is a rule of thumb. No search engine publishes such numbers. They are constants at the top of `scripts/refresh_plan.py`. The few points that rest on a Google page are listed under "What rests on a Google page".

## Which pages are looked at

Every row of the Pages export that belongs to the site's host, narrowed by `--include` and `--exclude`. Spellings of one address (http and https, with and without `www`, with tracking parameters) are added together. With `--audit`, an old address that redirects counts for the page it leads to.

A page missing from a file of 1,000 rows or more has blank numbers, and no diagnosis is made for it.

## What happened: the diagnosis

A page is **declining** when it lost at least 25% of its clicks (`DECLINE_SHARE`) and at least 10 clicks (`DECLINE_MIN_CLICKS`). The second condition keeps a fall from 4 clicks to 2 out of the plan. The first line that fits gives the diagnosis:

| Diagnosis | Rule | Read it as |
|---|---|---|
| `gone` | Clicks before, no impressions now | Not shown at all. Look for a technical cause first |
| `lost_position` | Average position worse by 2.0 or more (`POSITION_DROP`) | Other results moved ahead |
| `fewer_searches` | Impressions down by 25% or more, position moved by less than 2.0 | Shown less often in the same place. Fewer people search, or the page dropped out of some searches |
| `fewer_clicks_same_place` | Impressions and position about the same, CTR down by 25% or more | The results page changed around it, or the title lost its pull |
| `mixed` | None of these, or the file lacks impressions or position | No single cause stands out |

**Slow decline.** A page can lose a little in every period and never enough at once. When clicks are not down by both thresholds between the two recent periods, but are down by both against the same months last year, the page is a `slow_decline`. The same rules then give its diagnosis, with last year as the earlier period, and its reasons say so. A page that is rising again between the two recent periods (by the same two thresholds) is left out. Without last year's file, a slow decline cannot be seen.

The order matters: a page that lost both position and impressions counts as `lost_position`, because losing position also costs impressions.

## The season check

Clicks now against the same months last year, with the same two thresholds.

| Verdict | Rule |
|---|---|
| `down_on_last_year` | At least 25% and 10 clicks lower |
| `up_on_last_year` | At least 25% and 10 clicks higher |
| `level_with_last_year` | In between |
| `no_last_year` | No file, or the page was not shown then |

A `slow_decline` gets no separate line about the season, because its comparison is already with the same months.

One earlier year is one observation. It can make a season likely and cannot prove it.

## Why a page is a candidate

| Type | Rule |
|---|---|
| `declining` | As above, between the two recent periods |
| `slow_decline` | As above, against the same months last year only |
| `within_reach` | Average position from 8 to 20, and at least 100 impressions |
| `low_ctr` | At least 200 impressions, and a CTR under half the median of the site's own pages in the same position band (1 to 3, 4 to 10, 11 to 20). A band needs 5 pages before its median is used |
| `audit` | The blog audit decided refresh, expand or retitle |
| `named` | Given with `--urls` |

Not candidates:

- **The top 10% of pages by clicks**, unless they are declining, named, or chosen by the audit.
- **Rising pages** whose only reason is being within reach. They are getting there without help.
- **Pages the audit decided to merge or remove**, unless named.

The reasons for a page start with what made it a candidate. A rise in clicks and the comparison with last year follow, because they help to weigh it and did not get it picked.

## The order

Three sizes, each measured in the past:

- `clicks_lost`: the fall in clicks of a declining page. For a `slow_decline` it is the fall against last year. It is zero for `fewer_searches` when the page is level with or above last year, because an edit does not make people search.
- `clicks_short_of_usual`: for a `low_ctr` page, its impressions times the gap between the site's median CTR in its band and its own.
- `reach_impressions`: the impressions of a `within_reach` page.

`order_score = clicks_lost + clicks_short_of_usual + 0.01 x reach_impressions`

The factor 0.01 (`REACH_SHARE`) has one job: to put pages that lost something and pages that never had it into a single list. It is not a click rate and predicts nothing. The score is not a number of clicks to expect. The 20 highest scores are picked, plus every named page.

## What stands in the way of a page: blockers

A page gets a blocker when it does not answer with status 200, redirects to another page, carries noindex, names another page as its canonical, or is closed to Googlebot by robots.txt. The suggestion is then `investigate`, because no edit to the text can help until that is settled. It may also be intended.

A redirect or canonical that differs only in spelling (http, `www`, a closing slash) is not a blocker.

**An old address that redirects** to a working page of the same site gets `leave`. That redirect is nearly always meant, and an old address that fades from the export is what a working one looks like. Its diagnosis is dropped and its `clicks_lost` set to zero, since the clicks moved. The page it leads to, when it was read too, shows the old address and its clicks. A temporary redirect (302) gets a remark, because Google treats it as a weak signal. A redirect that leaves the site, goes in a loop, ends in an error, or ends at a page with a blocker of its own stays `investigate`.

When robots.txt asks this tool to stay away, or robots.txt itself cannot be read, the page is not fetched. That is reported as `not read`. It says nothing about Googlebot.

## Signs of age

Any one of these is enough to say that a page shows its age:

- a year before this one in the title or in a heading;
- a sentence that names an earlier year;
- a broken link in the text;
- more than 365 days since the last date in the page's markup (`AGED_DAYS`).

Words such as "now", "latest" or "currently" are listed for checking but are not a sign by themselves, because nearly every page has them. Lines that only give the publication date are left out, and so are numbers that look like years but are prices, measures or decades. A year in a sentence can be right ("founded in 1998"). The list says where to look.

A link counts as broken when a GET request confirms an error or a status of 400 or more. An answer that may only mean a robot was refused is not called broken: 429 anywhere, and 403 from another site. At most 200 links within the site are checked in a run, and links to other sites only with `--check-external`.

`dated_sentences` and `figures` hold up to 12 sentences each, cut at 300 characters. The words are English.

## Searches

For each page the 25 largest searches are kept, ranked by the higher of their two periods, so that a search that vanished stays visible. The main search is the one with the most impressions now.

**Coverage.** The search is reduced to its words: lower case, English stop words dropped, word endings folded, numbers kept. It is covered in a place (title, a heading, first paragraph, text) when all its words are there. For headings, one single heading has to hold them all. Text in a script without spaces between words is not checked.

**Folded endings**, on both the search and the page: a possessive 's, a plural -s (or -es after ss, x, ch and sh), -ing, -ed, and a final -e. So "steam" meets "steaming", and "descale" meets "descaling". For -ing, -ed and -e, at least 4 letters must be left (`FOLD_LETTERS`), which keeps "care" apart from "car". The folding is crude on purpose. Other word forms are not seen ("make" and "making", "cut" and "cutting", "grind" and "grinder"), and neither are synonyms. Now and then two different words meet, such as "plane" and "plan".

| Mark | Rule |
|---|---|
| `missing_from_page` | 50 impressions or more, and not all words are in the text |
| `no_section` | 50 impressions or more, all words in the text, and neither the title nor any one heading holds them all |
| `question` | Opens with who, what, when, where, why, how, which, is, are, can, does, do or should |
| `losing` | Clicks down by 25% or more and by 5 or more, or position worse by 2.0 or more |
| `dropped` | Shown before, not now |
| `other_year` | Names a year that the title does not |
| `shared` | Another page of the site was shown for it at least 10 times. An old address that redirects does not count as another page |

**Searches the page does well on** stand at position 5.0 or better (`DOING_WELL_POSITION`) with at least 5 clicks (`DOING_WELL_MIN_CLICKS`). Both numbers are rules of thumb. The brief lists them under "What must stay", and under the work only when they are losing. For each it names the heading that holds all the words. If there is none, it names the section whose heading and text together hold the most of them. That is where the words are, which need not be where the answer is. When no section holds more than one of several words, it says that they are spread through the text.

## The suggested action

The first line that fits:

1. An old address that redirects to a working page of the site: **leave**. Any other blocker, a page that could not be read, or `gone`: **investigate**.
2. `fewer_searches`: **leave** when level with or above last year, **investigate** when last year is not known, **update** when also below last year.
3. `fewer_clicks_same_place`, or `low_ctr` as the only finding: **retitle**.
4. `lost_position` or `mixed`: **update** when the page shows its age. Otherwise **expand** when searches are marked `missing_from_page` or `no_section`. Otherwise **update**.
5. `within_reach`: **expand** when searches are so marked. Otherwise **update** when it shows its age. Otherwise **expand**, with a reason that says what is not known.
6. Named or chosen by the audit, and nothing else found: **update** when it shows its age, otherwise **leave**.

When another page of the site gets more clicks for the page's main search, a reason is added with both numbers. The action stays the same. This needs the file with pages and queries.

`rewrite` is never suggested. Whether a page answers the wrong question is something only a reader can tell.

## The schedule

Pages are taken by priority. Within one priority, jobs of 1 hour or less (`QUICK_JOB_HOURS`, a rule of thumb) go first, because they cost little and their result can be read sooner. After that `order_score` decides. The pages are packed into weeks at the hours given. The weeks are filled as one line of hours: each job starts where the one before it ended. A job that does not fit in what is left of a week starts there and runs into the next. Jobs of 1 hour or less are the exception. They are not split, and start the next week instead.

`recheck_on` is the last day of the page's last week plus 42 days (`RECHECK_DAYS`). That is a rule of thumb: results take time to settle, and a comparison needs a full stretch of days after the change. If the change goes live later, count from that day.

## What rests on a Google page

Read on 2026-12-25.

| Point | Page |
|---|---|
| Changing a page's date when its content has not substantially changed is named as a sign of content made for search engines. Adding or removing a lot of content so that a site seems fresh does not help rankings | "Creating helpful, reliable, people-first content" (developers.google.com/search/docs/fundamentals/creating-helpful-content) |
| There is no preferred word count | The same page |
| The visible date and the date in structured data must match. No future dates. `dateModified` and `datePublished` belong in the markup of a type such as BlogPosting | "Influence your byline dates in Google Search" (developers.google.com/search/docs/appearance/publication-dates) |
| Titles and descriptions have no length limit. They are cut to fit the screen | The title link and snippet pages in Google's Search documentation |
| Pages that answer with a 4xx status (other than 429) count as missing pages for Google, which removes them from its index | "HTTP status codes" (developers.google.com/crawling/docs/troubleshooting/http-status-codes) |
| A permanent redirect (301) is a strong signal that the new address should be processed, a temporary one (302) a weak signal | The same page |
| A canonical is a strong signal, not a command. noindex only works when the page can be fetched | "Consolidate duplicate URLs" and "Block indexing" in Google's Search documentation |
| The screen exports 1,000 rows at most. Rare searches are left out | See `search-console-export.md` |

None of these pages says how much of a page must change before its date may change, how long a refresh takes to show, or what share of lost clicks comes back.
