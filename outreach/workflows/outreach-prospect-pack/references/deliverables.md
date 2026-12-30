# Deliverables

Every limit on this page is this tool's own choice.

## The report: `prospect-packs.md`

Write it from `04_packs.md` and the files in `packs/`. Keep what the site says apart from what you conclude. Do not name a prospect's writer without the article.

```
# Prospect packs for [goal]: [subject]

[Date]. [n] sites named, [n] read from [where], [n] with a published route.

**Start with this:** [one action]

## In short
[Three to five sentences: how many to pitch, to hold and to drop, and the one thing that decided most of them]

## What these packs can and cannot show
[They hold what the sites publish on a few of their own pages. They find no prospects, name no decision maker and give no verified address]

## The prospects, by verdict
| Site | Verdict | Route | What it is for | First step |

## Pitch
[For each: what to mention, where the site says to send it, what it asks]

## Hold
[For each: what has to be found out first, and by whom]

## Drop
[For each: the site's own words, or the reason]

## Sites that were not read
[Each with its state and what the user can do]

## What changed since last time
[Later runs only, from changes.csv]

## Before you write to anybody
[The three fixed sentences, and the pointer to references/sources.md]

## Limits
[Pages not read, looks and who made them, pages that were cut, English word lists, the date of reading]

## Open questions
[What you assumed, and what only the user or the site can answer]
```

The three fixed sentences:

1. The quotes, names and routes in this pack come from the site's own public pages, as the tool, a browser or a person read them. No address was guessed, built or looked up elsewhere. The angle and the verdict are the agent's.
2. This is no legal check. Rules on unsolicited messages depend on the country and on who the recipient is, and rules on personal data may apply too: see references/sources.md in the folder of the tool outreach-prospect-pack.
3. Not found by the tool is not the same as does not exist.

## The agent's file: `03_packs.json`

`measure` writes it with empty lists. Leave `run`, `site` and `state` as they are. A field that is not named here is refused.

| Field of a prospect | What |
|---|---|
| `skip` | A reason to leave this prospect out. It is then in no sheet, and the result names it |
| `lines`, `routes`, `writers`, `articles` | The rows below |
| `verdict` | `pitch`, `hold`, `drop`, or empty |
| `why` | One statement of at most 300 characters |
| `rests_on` | What the verdict rests on: ids of quote lines, routes, writers and articles, `count:KEY`, `absent:KIND`, `signal:CODE` |
| `route` | The id of the route row to use |
| `first_step` | What to do first |
| `read_again` | On a later run only. Set it to `true` when you have read the changed pages |

`pitch` needs `why`, `rests_on`, `route` and `first_step`. `hold` and `drop` need `why` and `rests_on`. At the top of the file, `ask` is a list of questions for the user and `notes` is free text. Write into `notes` where the user is and where most recipients are.

An `id` is a letter, then up to 11 letters, digits or `-`. It is used once in a prospect.

### A line

```json
{"id": "L1", "section": "accepts", "kind": "quote",
 "text": "Takes guest articles from people who work in the trade",
 "evidence": [{"page": "contribute", "line": 3, "quote": "We publish guest articles from working guides"}],
 "rests_on": [], "note": ""}
```

| Section | What | Kind |
|---|---|---|
| `site` | What the site is and who is behind it | quote |
| `audience` | Whom it is for | quote |
| `covers` | What it publishes | quote or reading |
| `accepts` | What it says it takes | quote |
| `asks` | What it asks of a sender: topics, length, format, a fee | quote |
| `refuses` | What it says it does not take or want | quote |
| `angle` | Why this site, and what to mention | reading |
| `caution` | What to be careful about | reading |

The words in `quote` are 8 to 300 characters long, and shorter only when they are the whole line. `text` has at most 300 characters.

A quote has 1 to 5 evidence items and an empty `rests_on`. A reading has no evidence and rests on at least one reference. Nothing rests on a reading.

### A route

```json
{"id": "R1", "kind": "email", "value": "editors@fernway.test", "page": "contribute", "line": 9,
 "for": "guest-article", "for_words": "", "for_line": 0,
 "person": "", "person_line": 0, "note": ""}
```

- `kind`: `email`, `form`, `link` or `phone`. Take `value`, `page` and `line` from the table "Route candidates" in `02_found.md`. For a form, `value` is empty.
- `for`: `guest-article`, `press`, `partnership`, `advertising`, `link` or `general`. A page of the kind `contribute` is a basis for `guest-article`, `press` for `press`, and `advertise` for `partnership` or `advertising`. Any other use needs the site's words in `for_words`, with their line in `for_line`. `general` needs none. When the site says what the route is for or not for, quote it there all the same: the pack then shows `general, "the words"`.
- `person`: a name the page puts beside the route, at most 3 lines away. A `[mailto]` line stands at the end of the stored text, so the distance also counts from the column "In the text at".

### An article and a writer

```json
{"id": "A1", "title": "How to pace a first trail marathon", "page": "feed", "line": 4,
 "date": "2026-11-18", "date_line": 4, "writer": "Dana Hale", "writer_line": 4, "address": "", "note": ""}
```

```json
{"id": "W1", "name": "Dana Hale", "page": "article", "line": 3, "pieces": ["A1"], "note": ""}
```

The date and the writer stand within 5 lines of the title. `address` is empty or one that the tool holds. When a line names two writers, put both into `writer` with a semicolon between them, as the feed line shows them, and give each a writer row. At most 5 writer rows a prospect.

## The keys of `count:`

| Key | What |
|---|---|
| `pages`, `pages.look` | Pages read or stored, and of them stored by a look |
| `candidates`, `candidates.email`, `candidates.form`, `candidates.link`, `candidates.phone` | Route candidates the tool listed |
| `items`, `items.subject` | Items of the feed, and of them holding the subject |
| `items.days_since_newest` | Days from the newest dated item to today. Items dated after today are left out |
| `items.365d` | Items dated in the 365 days up to today |
| `names` | Different names the feed gives as writers |
| `articles.read` | Pages of the kind `article` read or stored |
| `links.out`, `links.out.qualified` | Links to other sites in those articles, and of them with `nofollow`, `sponsored` or `ugc` |
| `routes`, `writers`, `articles`, `lines` | Your rows |

A key has no value when there is nothing to count, for example `items` without a feed. Nothing can rest on it then.

## The files

| File | Written by | What |
|---|---|---|
| `01_pages.json` | `measure`, `fetch`, `look` | Everything read, and the robots.txt rules that count for the tool |
| `pages/SITE.LABEL.txt` | the same | The text of a page with line numbers |
| `02_found.md` | the same | What you read first |
| `03_packs.json` | `measure`, then you | Your rows |
| `since-last.csv` | `measure` with `--previous` | site, label, kind, change, lines_came, lines_went, came, went |
| `packs/SITE.md` | `finalize` | One pack a prospect |
| `prospects.csv` | `finalize` | site, host, state, verdict, why, route_kind, route_value, route_for, route_address, first_step, pages, candidates, routes, writers, articles, newest_item, days_since, signals, to_check |
| `routes.csv` | `finalize` | site, id, kind, value, address_kind, domain, for, basis, for_words, person, page, line, page_address, read_on, seen_by, chosen |
| `writers.csv` | `finalize` | site, id, name, pieces, titles, page, line, found_in |
| `articles.csv` | `finalize` | site, id, title, date, writer, address, page, line, terms |
| `lines.csv` | `finalize` | site, id, section, kind, text, evidence, rests_on |
| `signals.csv` | `finalize` | site, code, kind, sentence, figures, basis |
| `changes.csv` | `finalize` after `--previous` | site, what, name, change, before, after |
| `04_packs.json`, `04_packs.md` | `finalize` | The checked result, with what to check before use |

In `prospects.csv`, `route_address` is the address of the page that the chosen route stands on, and `route_value` is empty for a form. `to_check` is the number of points under "Check before you use it".

The sheets are UTF-8 with a byte order mark. A cell that begins with `=`, `+`, `-` or `@` gets a leading apostrophe, as a precaution against text from a page being read as a formula. This is this tool's choice.
