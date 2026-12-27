# Method

Every constant named here stands at the top of `scripts/rival_tracker.py`. Apart from the limits that protect rival sites, all of them are rules of thumb. No search engine and no specification gives such numbers.

## Taking a snapshot

For each site, in this order:

1. **The 20-hour rule**, `MIN_HOURS_BETWEEN` = 20. A site read more recently is skipped, and the snapshot says so.
2. **robots.txt**, fetched fresh.
3. **Sitemaps, then feeds**, with conditional headers. A file that is new in a sitemap index is taken in by itself while there is room, and its pages can count as new.
4. **Joining.** All entries for one address become one page. `http` and `https`, `www.`, a slash at the end and tracking tags such as `utm_source` make no difference. The home page, the start address, category, tag, author and numbered pages of a sitemap are left out, because they repeat other titles.
5. **Page requests**, within four budgets, in this order:
   - `--read-new`: pages not known before. Those without a title in a feed or news sitemap come first, then the newest. At the first snapshot, the newest by stated date.
   - `--read-changed`: pages whose stated change date moved forward. Those read before come first, because only they can show what changed.
   - `--check-gone`: pages that are gone since the last reading. One request each, once. A redirect is noted and not followed.
   - `--read-backlog`: listed pages that were never read, the one with the latest stated change date first, then the newest. Without it, a page that was old when the tracking began would never be read, and a rewrite of it would show as a date and nothing else. It also finds the publication dates of older pages for the pace table. A page that could not be read waits behind the others.

A page dated in the future is not opened before its day.

Each source gets a state:

| State | Meaning |
|---|---|
| `read` | Fetched and read in full |
| `not_changed` | The server answered 304, and the entries of the last snapshot stand |
| `closed_by_robots` | robots.txt closes the file |
| `failed` | An error, or something that is no feed or sitemap. A 429 counts here |
| `cut` | Read in part: a limit was reached, or the file breaks off |
| `refused` | It declares entities |

A site is **complete** when every source is `read` or `not_changed`.

A page keeps its id for good: the letter of the site (`a`, `b`, ... in the order added, `o` for the user's own) and a number.

**Title**: from a feed, else a news sitemap, else the page, else the words of the address, marked `address`. **Publication date**: from a feed, else a news sitemap, else the page. **Change date**: from a feed, else the page, else a sitemap. Each stands beside its source. What a feed or news sitemap once said about a page is remembered after the page drops out of it.

A title loses the name of the site when that name begins or ends at least half of its page titles.

## Which sitemap dates are used

A file's `lastmod` values are ignored, in both snapshots, when at least `SAME_DAY_SHARE` = 80% fall on one day and there are `SAME_DAY_MIN_ENTRIES` = 5 or more. When that day is the day of the snapshot itself, `TODAY_MIN_ENTRIES` = 2 are enough, because such dates are made on request. The same test runs over all files of a site together.

## Events

The **window** runs from the day after the earlier snapshot to the day of the later one.

| Event | Rule |
|---|---|
| `new` | First seen after the earlier snapshot, and its stated publication date is in the window or missing. If it states no publication date but a change date from before the window, a note says that it may be older |
| `listed_earlier` | The same, but its publication date is before the window. Also a page that was gone and is listed again |
| `future` | Listed, with a publication date after the later snapshot. It becomes `new` in the comparison after its day has come |
| `changed` | A stated change date moved forward. With two readings: title before and after, headings added and removed, words before and after. The main heading (H1) has a line of its own, and only when it did not simply change along with the title. Without two readings: "not read again", or "read for the first time now" |
| `changed_nothing_seen` | The same, read both times, and nothing differs in title, headings or length |
| `gone` | See below |
| `came_and_went` | Only when snapshots lie between the two: a sitemap listed the page for the first time after the earlier snapshot, and no longer at the later one. Neither new nor gone |
| `cannot_tell` | A source that matters was not seen in full in one of the two snapshots, the rival is new, or its address rule was changed. In a first look: the page states no publication date. The reason is given |
| `baseline` | Only with a single snapshot: the stated publication date lies in the last `--window-days`, 90 unless you say otherwise |

### Comparing over more than two snapshots

`compare --from` with an older day covers all snapshots in between. A page first seen in any of them counts as new, even when a feed has dropped it since. A note says so. "Changed" and "gone" compare the two ends. The warning that a feed may miss pages is worked out for each step between two snapshots.

### Gone, and why a feed cannot show it

A feed and a news sitemap are windows. They hold the latest items, so every page drops out of them in time. The script reports a page as `gone` only when all of this holds:

- a plain sitemap listed it in the earlier snapshot;
- no plain sitemap, feed or news sitemap lists it now;
- every plain sitemap was seen in full both times.

A page known only from a feed or news sitemap stays known after it drops out, with the day it was last listed. It gets no event, and its address is not asked for. The facts count such pages in one line.

## Flags for each site

| Flag | Rule |
|---|---|
| Sources read in full on DATE | Every sitemap and feed was `read` or `not_changed` on that day. It says nothing about single pages: whether the script opened one stands beside the page, as "read: status 200" or "not read". There is one column for the later snapshot and one for the earlier. A line below the tables names each source that was not seen in full at the earlier one |
| Sitemap dates usable | See above. "None given" when there are none |
| Feed may miss pages | No plain sitemap with pages was read, and the oldest dated item of every feed is later than the earlier snapshot. When a feed states no dates: none of its items was in it last time |
| Seems to have moved | Of the addresses a plain sitemap listed earlier, `MOVED_MIN_PAGES` = 10 or more, at least `MOVED_SHARE` = half are gone, and at least as many pages are listed for the first time |

A site that seems to have moved is named first. Its pages make no themes and no items for pages gone, and its pace is not judged. When a gone page redirects to a page that is new, both are marked, and the new one makes no theme.

## Key words

The key words of a page are the words of its title, in lower case and cut to a stem: a plural -s or -es, and -ing, -ed or a final -e when at least `FOLD_LETTERS` = 4 letters stay. "Descaling" and "descale" meet. "Grind" and "grinder" stay apart.

Left out:

- common words, question words and all numbers, years included. "New" and "news" count as common here, because everything in the report is new;
- **format words**, which say how a page is written: guide, tips, best, review, explained, how, vs, versus, step, method, complete, ultimate, beginner, things, ways, reasons, mistakes, checklist, causes, worth, matter, and the numbers two to ten as words;
- **subject words**, in the names of themes: a word in more than `SUBJECT_SHARE` = 30% of the titles, once there are `SUBJECT_MIN_PAGES` = 8. Pages that are new in the window are not counted for this. Otherwise a theme on which everybody published this month would be taken for the common subject and disappear. In a baseline all titles count, so there it can happen.

## Themes

1. The candidates of a new page are its key words that at least `THEME_MIN_PAGES` = 2 new pages have, over all rivals, without subject words. The user's own pages make no theme.
2. The **head** is the candidate in the fewest new pages. Between words in as many pages, the one wins that leads to the most similar page. After that come the word on more sites, the longer one, and the alphabet.
3. Pages with the same head are a theme.
4. A page left alone with its head takes its next candidate that heads a theme. If it heads none, but every page of exactly one theme holds it and no other theme does, the page joins that theme and the shared word becomes the head.
5. What is still alone is counted for its rival under "other new pages".
6. The name is every key word in at least `LABEL_SHARE` = 80% of the pages. The head is always in it.

**New for that rival** means that the head was in no title and no address the rival had in the earlier snapshot. One line names the rivals for which it is new and those for which it is not. The number of pages known before stands beside it: "5 pages known" says less than "300 pages known".

**Held together by one word**: a theme of `ONE_WORD_MIN_PAGES` = 3 or more pages of which no two share a telling word besides the head. The facts, the template and the summary carry a caution. The label stays as it is.

Known faults: one word can join two subjects, and different words for one subject stay apart.

## The user's side

**Closest page.** The page of the user's with the most key words in common: at least `MIN_KEY_WORDS` = 2, one of them no subject word, or one word that stands in at most `RARE_WORD_TITLES` = 3 of the user's titles. The shared words are shown.

**Already planned or decided.** A row of the topic research plan with the decision `new` or `expand`, or a row of the gap plan. It is named beside a page when every word of its `label`, subject words aside, is among the key words of the page. It is named beside a theme when all those words are in the theme's name, or when it is named beside every page of the theme. Its title is printed and never used for matching, because a title such as "what changes in the cup" shares words with anything. A label of subject words alone matches nothing. Up to `PLANS_SHOWN` = 4 are named. The reason for a skipped row of the gap plan is taken from its `note`, cut at about `NOTE_SHOWN` = 160 characters. `compare` prints how many rows of each plan were read, how many lead to work, and how many were named beside an item. Only a row that leads to work (`new`, `expand` or `write`) can make an item `high`.

**Watch list.** An entry has a label, words, and for a watch on single pages their ids. An event on a page with all of the words in its title, or on one of the pages, is marked with the day the watch began and what was to be watched for. The words are those in `watch_words`. A theme takes its head when that is empty. Every other item needs words and a `watch_label` from you, because the script cannot tell which word of a title matters. A watch on the pace of a rival needs neither. It meets the next pace item of that rival.

**Past decisions.** A theme whose head was decided on before says so. One that was ignored is sorted to the end and never hidden.

## Items and their labels

| Item | Made for |
|---|---|
| `theme` | Every theme |
| `changed` | A page read both times whose title changed, or with `NOTABLE_HEADINGS` = 2 or more H2 and H3 headings added or removed, or whose length changed by at least 20% and 200 words (`NOTABLE_WORDS_SHARE`, `NOTABLE_WORDS`) |
| `gone` | A page whose address now redirects or answers 404 or 410 |
| `pace` | A shift, see below |
| `other_new` | One for each rival: its new pages in no theme |

The first line of every item names the rule that applied, and the page that met the watch list or a plan. At most `IDS_NAMED` = 5 pages are named.

| Label | Rule |
|---|---|
| `high` | Two or more rivals on one theme, or something on the watch list, or something the user planned to write or extend |
| `medium` | One rival with `MEDIUM_PAGES` = 3 or more pages on a theme, or a notable change to a page that has a close page of the user's |
| `low` | The rest |

## Pace

The table counts pages by the month of their stated publication date, for `PACE_MONTHS` = 12 months. It undercounts: pages without a date are missing.

A **shift** is pointed out when the last 30 days hold at least twice (`PACE_TIMES` = 2) or at most half the middle value of the earlier months, and the larger of the two is at least `PACE_MIN_PAGES` = 4 pages. Only full months count that lie before the 30 days and for which dates are known: back to the oldest item a feed ever showed, or all months when `DATED_SHARE` = 80% of the known pages state a day. With fewer than `PACE_MIN_MONTHS` = 3 of them nothing is said. Fewer pages than before are not pointed out when the feed may miss pages.

"New pages seen in 31 days" is the other figure. It counts what this tracker saw appear, and is scaled to 30 days so that windows of different length can be compared.

## Memory

`finalize` stores each decision with its day.

An item **answers** an entry of the watch list in these cases: a theme whose name holds all words of the entry, or that has the same head as the watched theme; a changed or missing page that the entry names by its id; the pace of the same rival. A group such as "3 other new pages" answers none. The labels of the answered entries stand in `closes_watch`. `act` and `ignore` close those named there. `watch` renews the first of them and keeps the day it began, or adds an entry. A `watch` with the label of an entry renews that entry. When one item renews an entry and another would close it, it stays. An extra item closes only what you name in its `closes_watch`. `finalize` prints each closed entry, and the summary lists it.

**Acted on before** lists the `act` decisions of the last `REPORTS_RECALLED` = 3 regular reports that were finalized.

**Only regular reports change the memory.** A report on any other pair of snapshots gets its summary and `actions.csv`, and leaves the watch list and the stored decisions as they are.

Comparing or finalizing the same report again starts from the watch list as it was before that report, so repeating a step changes nothing. An older regular report cannot be finalized after a later one.

The same snapshots and options always give the same files.
