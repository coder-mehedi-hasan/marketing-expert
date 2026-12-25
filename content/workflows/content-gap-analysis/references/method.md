# Method

Every constant named here stands at the top of `scripts/gap_analysis.py`. Apart from the limits that protect rival sites, all of them are rules of thumb. No search engine publishes such numbers.

## Sorting out pages

The same rules hold for every site.

| Kind | Rule |
|---|---|
| `list` | The home page, a category, tag, author or archive address, a numbered page, an address ending in a name such as `/blog/` or `/articles/`, and the start address when other pages lie below it |
| `short` | Fewer than `MIN_CONTENT_WORDS` = 150 words in the main part of the page |
| `closed_by_robots` | Known, and closed by robots.txt |
| `error` | It did not answer with a page |
| `no_words` | Known by an address that says nothing, such as `/p/10482` |
| `content` | Everything else, product and contact pages included |

Only `content` is compared. A rival page that names another content page of its site as the main version is a copy and counts once.

A page that was not read is known by the last part of its address: `/learn/lacing-wide-feet` becomes "lacing wide feet". Extensions, long numbers and codes are dropped.

## Key words

The key words of a page are the words of its title and H1 together, in lower case and cut to a stem: a plural -s or -es, and -ing, -ed or a final -e when at least `FOLD_LETTERS` = 4 letters stay. "Descaling" and "descale" meet. "Make" and "making" do not, and "grind" and "grinder" stay apart.

Left out:

- common words, question words and all numbers, years included;
- **format words**, which say how a page is written: guide, tips, best, review, explained, how, vs, versus, step, method, complete, ultimate, beginner, things, ways, reasons, mistakes, checklist, causes, worth, matter, and the numbers two to ten as words;
- the site's own name, which is a part of the title that at least half of its pages begin or end with;
- **subject words**, in topic names: a word in more than `SUBJECT_SHARE` = 30% of the titles of all sites together, once there are `SUBJECT_MIN_PAGES` = 8. On a shoe site that is "shoe".

## Topics

1. The candidates of a rival page are its key words that at least `HEAD_MIN_PAGES` = 2 rival pages have, without subject words.
2. The **head** is the candidate in the fewest pages. A rare word that two pages share says more than a common one. Between words in as many pages, the one wins that leads to the most similar page: the page that shares the most further key words with this one, subject words aside. "Grinder cleaning schedule" goes with "How to clean a grinder" and not with "Machine maintenance schedule", because "grinder" is shared too. After that come the word on more sites, the longer one, and the alphabet.
3. Pages with the same head are a topic.
4. A page can be left alone with its head because the other pages went to rarer words. It then takes its next candidate that heads a topic, in the same order but without looking for a similar page. If a candidate heads none, but every page of exactly one topic holds it and no other topic does, the page joins that topic and the shared word becomes the head.
5. What is still alone is a **single page**.
6. The name is every key word in at least `LABEL_SHARE` = 80% of the pages, in the order of the first page that has them all. The head is always in it.
7. "May be one topic with" lists up to 5 others: the head of one is in at least `SAME_TOPIC_SHARE` = half of the other's pages, or one head of 4 letters or more begins the other.

A topic of `ONE_WORD_MIN_PAGES` = 3 pages or more is marked **held together by one word** when no two of its pages share a key word besides the head, subject words aside. It may hold more than one subject, and the questions and searches counted for it match that one word too.

The same input always gives the same topics.

Known faults:

- **One word can join two subjects.** A "schedule" for cleaning and one for classes end up together.
- **Different words for one subject stay apart.** "Lawn" and "turf" never meet.
- **An address holds fewer words than a title**, so those pages are sorted less well.
- **The word lists are English.** For another language give `--stopwords` and `--format-words`.

## What the user's site has

The topic's name is compared with each content page of the user's. The first pass uses all its words, and only a title or heading counts. The second pass leaves out the subject words.

| Verdict | Rule |
|---|---|
| `covered` | One title or H1 holds all the words |
| `section` | One H2 or H3 holds them together with the title above it, and at least one telling word is in the heading itself |
| `mentioned` | One sentence holds them all |
| `open` | None of these |
| `unknown` | Fewer than `MIN_KEY_WORDS` = 2 words are left, and none is rare |

A word is rare when it stands in the titles of at most `RARE_WORD_TITLES` = 3 of the user's pages. Then one word is enough: "gaiters" in no title is a fair sign of a gap, while "walk" in one old notice is no sign of cover.

A line on one page that repeats the title of another page is taken for a link and not counted.

A page that is noindex or names another address as the main version is compared too. It comes after pages that count for search, and it is flagged when it is the best match.

**Your closest page** is the user's page with the most key words in common with a rival page: at least two, one of them telling, or one rare word. **Yours alone** lists the user's content pages that no rival page is close to by that rule.

## Signals

They are kept side by side and never added.

- **Rivals with a page**, out of the rivals that gave any content page.
- **Newest date**: the latest one a page states. A sitemap date is used only when the page states none and the sitemap is usable. It is not usable when `SAME_DAY_SHARE` = 80% of the dates in one of its files, with at least 5, fall on one day. Dates in the future are ignored.
- **Median words** of the pages that were read.
- **Own audience**: questions under the labels customers, support, sales, chat and email from a topic research folder. Other sources are named under "also seen in".
- **Search Console**: searches from the export, with impressions, clicks, the best average position and the pages shown.

A question or search belongs to a topic when it holds the head word, or two of the name's words that are not subject words. If the name has only one such word, that one is needed. One question can count for several topics. The topics to write or add in a finished topic research plan are matched by the same rule, on their title and name, and give the hint `already planned`.

In a brief for a topic held together by one word, the head alone is not enough. A question is listed only when it shares at least `MIN_KEY_WORDS` = 2 words with the title and name of the topic, subject words aside.

| Signal | Rule |
|---|---|
| `strong` | At least 2 rivals have a page, and the own audience asked or impressions reach `SHOWN_IMPRESSIONS` = 100 |
| `fair` | At least 2 rivals, or 1 rival and one of the user's own signals |
| `thin` | 1 rival and nothing of the user's own |

Order: signal, rivals with a page, times asked, impressions, newest date.

## Suggestions

| On the user's site | Suggested |
|---|---|
| `open`, `mentioned` | `write`, or `weak` when the signal is thin |
| `section` | `expand`, with that page |
| `covered` | `covered` |
| `unknown` | `look` |

`covered` gets the hint `compare` when a rival page states a date more than `NEWER_DAYS` = 365 days after the user's page, or the user's page has less than `SHORT_SHARE` = half of the median words. The hint asks for a look. It does not say that the older or shorter page is worse.

A topic that is `open`, `mentioned` or `unknown` gets the hint `look first` when at least `CLOSEST_SHARE` = half of its rival pages have the same page of the user's as their closest. The reason names that page and the words shared, and says so when the page does not count for search. One shared word can be enough for this, so it is a page to read and no verdict.

## Schedule

Work is ordered by priority, then jobs of `QUICK_JOB_HOURS` = 1 hour or less, then signal. Each job starts where the last one ended, at `--hours-per-week`. A longer job may run into the next week, and a quick one is not split. "Look again" is `RECHECK_DAYS` = 90 days after the last week of the job.

## Limits that protect a rival's site

| Constant | Value |
|---|---|
| `MAX_RIVALS` | 5 |
| `DEFAULT_RIVAL_DELAY` | 2 seconds between requests |
| `MIN_RIVAL_DELAY` | 1 second. A shorter `--rival-delay` is raised to it, except on a local host |
| `MAX_OBEYED_DELAY` | 30 seconds. Above it no page is fetched |
| `MAX_SITEMAP_WAIT` | 600 seconds of waiting for one rival's sitemap files |
| `DEFAULT_RIVAL_PAGES`, `MAX_RIVAL_PAGES` | 150 and 500 page requests |
| `MAX_SITEMAP_FILES_PER_RIVAL` | 10 |
| `MAX_RIVAL_HOPS` | 5 redirects |
| `MAX_FAILURES_IN_A_ROW` | 3 |
| `MAX_ADDRESSES_PER_RIVAL` | 2,000 addresses kept. The rest are counted |
