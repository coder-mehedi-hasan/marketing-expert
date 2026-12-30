# Deliverables

## The report: `positioning-evidence.md`

You write it from `04_evidence.md`. Every statement carries the id of its point or claim line, or the code and theme of its finding, such as `P4:Support`: a code alone can also be the id of a review point. Counts are written with what they are out of. There is no percentage of your own, and a quoted claim line keeps its sign. There is no name of a person. Leave out a section that has nothing in it, except "Limits" and "Open questions".

```
# Positioning evidence report for [own product]

[Date]. [n] sources in customers' own words ([n] reviews, [n] interviews, ...) and [n] reported notes. [n] claim lines with a theme, from [n] sites.

**Start with this:** [one action, and what it rests on]

## In short
[Three to five sentences: what is backed, what is not, what customers say that no page says. Each with the code and theme of its finding, such as P4:Support.]

## What this evidence can and cannot show
[The size of the set, who is in it, who is not. The cautions that matter for this run.]

## The sources behind this
| Source | Type | Own words or reported | About | Date | Points |

## What your pages claim, and what customers say
| Theme | Claimed where | Sources for | Sources against | Mark |
[Then for each theme that matters: the claim line, one to three quotes with their ids.]

## What customers say that no page of yours claims

## Where a rival claims the same thing
[The rival's line with page and address. "No rival page that was read claims it", never "no rival claims it".]

## What customers say about the rivals

## What customers ask for

## Moves
| Move | Kind | Rests on, such as P4:Support or V3 | First step |

## What changed since last time
[Later runs only. First which sources are new, then which marks changed.]

## Limits
[The marks are this tool's own choice. The script does not know how these people were chosen, and it treats them as no random sample. So no count here says how many customers think something. Claims were not checked against the product. No legal check. What was left out.]

## Open questions
[What you assumed, what `ask` holds, what nobody could answer.]
```

## `03_evidence.json`, the file you fill in

```json
{
  "run": {"fingerprint": "...", "made": "2026-12-30"},
  "market": "Owners of small cafes",
  "themes": [{"theme": "Rota in minutes", "about": "How fast next week's rota is built"}],
  "review_themes": [{"from": "Ease of use", "theme": "Rota in minutes", "skip": ""}],
  "notes": [
    {"source": "interview-1", "nothing": "", "points": [
      {"id": "V1", "sense": "for", "theme": "Rota in minutes", "quote": "we had next week's rota done before the kettle boiled", "product": "", "note": ""}
    ]}
  ],
  "claims": [
    {"id": "T1", "site": "Fennrota", "section": "claims", "page": "home", "line": 6, "quote": "Rotas your team will actually read", "from": "teardown F1",
     "themes": [], "skip": "A slogan with no theme of ours"},
    {"id": "C1", "site": "Larkshift", "section": "claims", "page": "draft-1", "line": 4, "quote": "Ready in ten minutes", "from": "page",
     "themes": ["Rota in minutes"], "skip": ""}
  ],
  "moves": [
    {"move": "Ask two more owners how long the rota takes them", "kind": "prove", "why": "1 of 4 sources says it", "rests_on": ["P2:Rota in minutes", "V1"], "first_step": "Pick two from the support list"}
  ],
  "ask": ["Was anybody interviewed who left?"],
  "notes_text": ""
}
```

Every field has to stay, also when it is empty. Leave `run`, each `from` of a review theme, each `source`, and the first seven fields of an imported claim line as they are.

The limits are this tool's own.

| Field | What goes in |
|---|---|
| `themes` | Up to 20. A label of 1 to 40 characters without ` / ` and `:`, and an `about` line of up to 200 |
| `review_themes` | A label of `themes`, or a reason in `skip` |
| `notes` | Points, or a reason in `nothing` of up to 200 characters |
| `id` of a point or an own claim row | A letter, then up to 11 letters, digits or `-`. Not `R` or `T` with a number |
| `sense` | `for`, `against` or `wants` |
| `product` | Empty, or a product of the run when the passage is not about the note's own |
| `themes` of a claim line | 1 to 3 labels, or a reason in `skip` |
| Own claim rows | For a pasted page or a draft. `from` is `page`, `page` is its label, `skip` stays empty: a line that fits no theme gets a new theme or no row. `section` as below, and `claims` when you are unsure |
| `kind` of a move | `say`, `prove`, `fix`, `answer` or `ask` |
| `rests_on` | `CODE:Theme`, `CODE:Theme:Rival`, `theme:Label`, or the id of a point or claim line |
| `ask`, `notes_text` | Plain sentences for the user |

`section` keeps the meaning it has in the teardown: `claims` is the main promise and the words a site uses for itself, `audience` is who it names as buyers, `proof` is named customers, figures and badges, `offer` is products and features, `packaging` is plans and whether prices are shown.

## For other tools

All CSV files are UTF-8 with a byte order mark. Lists in a cell are joined with `; `. An empty cell means not known or not said. A cell that begins with `=`, `+`, `-` or `@` has an apostrophe in front, which is this tool's own precaution against a cell that runs as a formula.

### `evidence.csv`, one row a theme

| Column | What it is |
|---|---|
| `theme`, `about`, `mark` | The theme and its mark |
| `own_claims`, `own_proof`, `own_draft` | Claim lines of the own product, of them in the section `proof`, of them in a draft |
| `for_own`, `for_own_reviews`, `for_own_notes` | Sources in own words that speak for the own product, of them reviews, of them notes |
| `for_own_reported` | Reported notes that do |
| `against_own`, `against_own_reported` | Sources that speak against it, in own words and reported |
| `wants_own`, `wants_own_reported` | Sources that ask for it, in own words and reported |
| `own_sources`, `own_sources_reported` | All sources about the own product, in own words and reported. A source counts here when it is about the product or holds a point about it, so one note can stand in the totals of two products |
| `rivals_claiming`, `rivals_claiming_n`, `rivals_read` | The rivals that claim it, how many, and how many rivals have a claim line at all |
| `findings` | The codes that fired on this theme, each once. `R1` in this column is a finding and no review point |

### `claims.csv`, one row a claim line

| Column | What it is |
|---|---|
| `id`, `site`, `role`, `section` | `T` and a number for an imported line, your own id for a row of yours |
| `themes`, `skip` | Its themes, or why it has none |
| `page`, `line`, `quote`, `address` | Where it stands and its words as stored |
| `from`, `how` | `teardown` with its id there, or `page`. Then how the page was got |
| `marks`, `hint` | Marks of the teardown and `speaks to a tool`. The statement of the teardown's agent |

### `voices.csv`, one row a point

| Column | What it is |
|---|---|
| `id`, `source`, `type`, `words` | `R` and a number for a review point. The review id or the label of the note. `review`, `interview`, `sales-call`, `support`, `survey` or `other`. `own` or `reported` |
| `product`, `role`, `sense`, `theme`, `quote` | What it says, and about which product |
| `passage`, `lines` | The passage of the note, and its lines in your file |
| `date`, `site`, `kind_in_reviews`, `theme_in_reviews` | The date. The rest is for review points |
| `counts`, `marks` | `yes` when it is in own words and has a sense and a theme. `speaks to a tool` |

### The other sheets

| File | Columns |
|---|---|
| `rivals.csv` | `theme`, `rival`, `claims`, `proof`, `for`, `for_reported`, `against`, `against_reported`, `wants`, `wants_reported`, `sources`, `sources_reported`, `findings` (`R1`, `R2`, `R3` that name this rival) |
| `sources.csv` | `source`, `type`, `words`, `about`, `count`, `with_points`, `points`, `date_from`, `date_to`, `passages`, `nothing`, `names_replaced`, `left_out` (addresses and numbers replaced) |
| `findings.csv` | `code`, `theme`, `rival`, `finding`, `figures` (as `name=value`), `basis` |
| `moves.csv` | `number`, `kind`, `move`, `why`, `rests_on`, `first_step` |
| `since-last.csv` | `what`, `name`, `change`, `before`, `after` |
| `changes.csv` | `theme`, `change`, then `mark`, `own_claims`, `for_own`, `against_own` and `rivals_claiming`, each with `_before` and `_now` |

`names_replaced` is `yes` when a names file was given, whether or not a name was found.

### `04_evidence.json`

One object: `tool`, `version`, `today`, `made`, `fingerprint`, `own`, `rivals`, `market`, `counts`, `cautions`, `what_it_shows`, `sources`, `themes` (the rows of `evidence.csv`), `rivals_by_theme`, `claims`, `voices`, `findings`, `moves`, `changes` (`null` on a first run), `previous_made`, `ask`, `notes_text`. A number that is not known is `null`. `figures` of a finding is an object. In `cautions`, a line that begins with "From the review mining run:" was carried over from there.

## What not to pass on

This tool's own rule: the run folder is for work inside the company, and none of these is passed on, attached or published.

| File | What it holds |
|---|---|
| `notes/`, `01_sources.json` | The whole notes. The second also holds the points of the reviews and the text of the pages |
| `pages/` | The whole text of pasted pages and drafts. No name was looked for in it |
| `02_found.md` | Quotes from reviews and pages |
| `03_evidence.json`, `03_evidence.old-1.json` and so on | Your file and its older copies, with the quotes you chose and your own notes |
| `voices.csv`, `04_evidence.json`, `04_evidence.md` | Every quote that was used, or some of them |
| `claims.csv`, `moves.csv`, `sources.csv` | Lines of pages, and your own words on moves and sources, which can hold a quote |
| `positioning-evidence.md` | Your report, with customers' quotes. When the user wants to show it outside, the quotes are theirs to decide on: see "Using a customer's words" in `sources.md` |

The names file lies where the user keeps it. It is not copied into the run, and it is not for passing on either.
