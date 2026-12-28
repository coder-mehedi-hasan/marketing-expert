# Deliverables

- [The report](#the-report)
- [Which file is for whom](#which-file-is-for-whom)
- [The audit file](#the-audit-file)
- [The columns](#the-columns)

## The report

Write `redirect-audit.md` into the run folder. Copy the front door table and the fix table from `04_summary.md` as they are. Leave out a section that has nothing in it, except the last two.

```markdown
# Redirects of [site]

[Date]. [n] addresses followed, [n] of them redirect, [n] in order.

**Start with this:** [fix 1 in one sentence, and why it comes first]

## In short

[Three to five sentences. What is broken. What is longer than it has to be. Which sources there were, and which were missing. No forecast.]

## The front door

[The table from 04_summary.md, and one sentence on each form that is not in order]

## Fixes, in order

[The fix table from 04_summary.md]

### 1. [Fix]

- **What is wrong:** [the pattern in words, how many addresses, one example]
- **What to do:** [the change, exact enough to carry out]
- **What it rests on:** [documented by whom, or a fact, or this tool's choice]

[The same for each fix]

## The redirect map

[How many rows. Which of them one rule on the server can do. That the map is a plan nobody has tested, that browsers may keep a permanent redirect, and that a few rows go first. The sheet is redirect-map.csv]

## Addresses that need a target

[How many got a target, how many are gone for good, how many the owner has to decide. The sheet is needs-a-target.csv]

## Links, sitemap entries and tags to update

[The counts, the links that stand on most pages, and the names of the three sheets. Do this after the redirects]

## Tracking parameters

[First the addresses that end on an error with parameters, then which lose which parameter, and at which hop. Name the ads or emails that use them]

## Left as it is

[Each group decided `keep`, with the reason]

## Since the last audit

[Only with an earlier audit: rows of the map done, not done, broken, and what else changed]

## Limits

- Only known addresses were followed. [Which sources were missing]
- One client asked, from one place, with no cookies and no scripts. [Which refused ends and script suspects nobody looked at]
- [What the limits of the run cut, and which chains could not be followed to the end]
- No figure is given for what a redirect costs in search, because no official page that was read gives one.

## Open questions

- [Each group decided `ask`, and each target the owner has to choose. Write them without the group ids: "Is the redirect from /spring meant to stay temporary?" and not "G10 (K1, 302 path => page): ..."]
- [Every assumption made because an answer was missing]
```

The owner does not know the group ids. `04_summary.md` holds them for you, and also under "What to ask the owner". Take them out of every sentence of the report. In the fix table they may stay, because `fixes.csv` has them too.

## Which file is for whom

| File | For | What it is |
|---|---|---|
| `redirect-audit.md` | The owner | The report |
| `fixes.csv` | Whoever plans the work | The fixes in order, with an empty `done` |
| `redirect-map.csv` | The developer | From, to and code for each address |
| `needs-a-target.csv` | The owner | Addresses that end nowhere, with the target or the question |
| `links-to-update.csv`, `tags-to-update.csv` | Whoever edits the pages | Where the site points at redirects, with the address to use |
| `sitemap-to-update.csv` | The developer | Entries to replace or take out |
| `chains.csv`, `hops.csv` | Whoever asks "how do you know" | Every address and every hop |
| `shared-hops.csv` | The developer | Redirects that many chains pass through |
| `params.csv` | Whoever runs the ads | What became of the test parameters |
| `map-check.csv` | Whoever planned the move | With `--map`: each row and its state |
| `changes.csv` | Everybody, on a later audit | What changed |
| `04_summary.md`, `04_summary.json` | You | What the report is made from. A later audit needs the JSON file |

The other files (`01_crawl.json`, `01_chains.json`, `02_findings.json`, `02_findings.md`, `03_audit.json`) are for the work in between.

## The audit file

`measure` writes `03_audit.json` with an entry for each group and for the first 50 addresses that need a target. Leave `tool` and `fingerprint` as they are. They tie the file to this measurement.

```json
{
  "groups": [{"id": "G1", "decision": "fix", "why": ""}],
  "targets": [{"address": "https://www.example.com/old", "target": "https://www.example.com/new", "why": ""}],
  "looks": [],
  "fixes": [{"rank": 1, "what": "Send the old product addresses straight to the new pages", "groups": ["G1"], "effort": "small", "who": "developer"}],
  "ask": ["Is the redirect from /spring to /offers meant to stay?"]
}
```

| Field | What goes in |
|---|---|
| `groups`: `decision` | `fix`, `keep` or `ask`. A group with the fix kind `look` cannot be `fix` until a look is stored for one of its addresses |
| `groups`: `why` | Three words or more for `keep` and `ask`, and for every decision on a group with T1 or T4 |
| `targets`: `target` | An address that answered 2xx in this run and does not redirect, or `gone`, or `null`. An address takes a target when it ends nowhere, or when it stands in a group with T1, T2, T3, T4 or M1 that is decided `fix`. An entry for any other address is refused and has to go |
| `targets`: `why` | Needed with `null` when the group is decided `fix`: what the owner has to choose |
| `looks` | Written by the `look` command only. An entry whose `address` is neither a start address nor the end of a chain is refused |
| `fixes` | `rank` runs 1, 2, 3. `groups` names at least one group decided `fix`. A group that a look has cleared is passed over. `effort` is `small`, `medium` or `large`. `who` is free text |
| `ask` | Questions for the owner, as plain sentences |

Every group decided `fix` has to stand in a fix. Improvements past the first 20 may stay without a decision, and `finalize` then lists them.

When `measure` runs again in the folder and the file was edited, the file stays, and the new template is saved beside it as `03_audit.new.json`.

## The columns

Every CSV is UTF-8 with the mark that lets Excel read accents. An empty number means not known. A text that starts with `=`, `+`, `-` or `@` gets an apostrophe in front, so that it cannot run as a formula.

### chains.csv

| Column | What it holds |
|---|---|
| `address`, `sources` | The start address, and where it came from |
| `end`, `final`, `final_status`, `error` | How the chain ends, the last address, its status, and the reason when there was no answer |
| `hops`, `permanence`, `kinds`, `pattern` | How many redirects, permanent or temporary, their kinds, and the pattern. `301 path x11` is the same hop 11 times in a row |
| `findings`, `groups` | Ids. `method.md` explains the findings |
| `clicks`, `linking_sites`, `incoming_links` | From the exports of Search Console, for exactly this address |
| `links_in`, `pages_linking`, `linked_from` | Links on the site itself, on how many pages, and up to 5 of them |
| `total_ms` | Time to the first byte of every answer, added up |
| `leaves_site`, `down` | The end is not on the user's hosts. A hop goes from https to http |
| `title`, `h1`, `canonical`, `noindex`, `words`, `error_words` | The final page. `error_words` is yes when the title or heading reads like an error |
| `script_suspect` | The final page may lead on by a script |

### hops.csv

| Column | What it holds |
|---|---|
| `address`, `hop` | The start address, and the number of the hop |
| `from`, `status`, `kind`, `seconds`, `permanence`, `change` | Where the hop starts, its status, its kind, the wait of a refresh, and what changed |
| `location`, `to` | The target as sent, and as a full address |
| `ms`, `cache` | Time to the first byte, and the `Cache-Control` value |

### shared-hops.csv

`address`, `status`, `leads_to`, `ends_on`, `end`, `chains` (how many pass through it), `examples`.

### links-to-update.csv, sitemap-to-update.csv, tags-to-update.csv

`measure` writes them, and `finalize` writes them again after the looks and the decisions.

| Column | What it holds |
|---|---|
| `page`, `link`, `anchor_text` | The page, the link as written, and its text |
| `sitemap`, `tag`, `address` | The sitemap file, the tag (`canonical` or `hreflang` with its language), and the address in it |
| `leads_to`, `hops`, `end` | Where it goes now. With 401, 403 or 429 the end is `not known: this tool was refused (403)`, because a browser may get the page. After a look it is `page (seen in a browser)` |
| `use_instead` | The address to write in its place. Empty when the chain ends on no page, or when the end is not known. `leave as it is: the redirect is kept` for a temporary redirect whose group is decided `keep`. After `finalize` it is the target when the address got one or has a row in the map, and `take it out: the address is gone` when it was decided `gone` |
| `on_pages`, `spread` | On how many crawled pages the same link stands, and `on most pages` when it is half of them or more |

### params.csv

| Column | What it holds |
|---|---|
| `address`, `sources`, `pattern` | The address that was tested, and its chain without parameters |
| `tested` | The address with the parameters |
| `result`, `parameters`, `at_hop`, `new_value`, `final` | What became of them, which ones, at which hop, the new value, and the end |

### map-check.csv

`old`, `new`, `state`, `old_chain`, `new_chain`.

### redirect-map.csv

| Column | What it holds |
|---|---|
| `from`, `to`, `code` | The redirect to set. The code is always 301. `method.md` says when 308 is better |
| `now`, `hops_now` | What the address does today |
| `why`, `group`, `fix_kind` | The findings, the group, and how it is repaired: `rule`, `rows`, `target`, `page`, `plan` (the map says so) or `tracking` (only the query string changes) |
| `clicks`, `linking_sites`, `links_in` | What speaks for doing it early |
| `note` | What else the redirect needs: that it passes the query string on, or that the address does not answer today. Empty for most rows |

### needs-a-target.csv

| Column | What it holds |
|---|---|
| `address`, `now`, `why` | The address, its pattern, and the findings. An address that ends on a page today stands here too when it was decided `gone`, or when the map's new address is no page |
| `decision` | `target`, `gone`, `open`, or `keep` when its group is kept |
| `target`, `note` | The chosen address, and the reason or the question |
| `candidates` | What the script offered |
| `clicks`, `linking_sites`, `links_in`, `sources` | As in `chains.csv` |

### fixes.csv

`rank`, `what`, `groups`, `addresses` (how many), `effort`, `who`, `done` (empty).

### changes.csv

The front door comes first. Then chains: broke, ends elsewhere, longer, fixed, shorter. Then rows of the last map: broke, different, partly, not known, not done, done. The counts come last. The two summaries show a table for each of the four, with up to 20 rows in the first three.

| Column | What it holds |
|---|---|
| `kind` | `map row`, `chain`, `front door` or `count` |
| `address`, `change` | The address, and the word for what happened to it |
| `then`, `now`, `note` | Before and today, for a chain and a map row as the pattern, and what else to know |
