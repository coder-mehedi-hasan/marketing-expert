# Deliverables

The report you write, the file you fill in, and the sheets the script writes.

## The report: `reddit-listening.md`

Write it into the run folder. Take every number from `04_listening.md`. Leave out a section that has nothing in it, apart from "Limits" and "Open questions".

```markdown
# Reddit listening report: [topic]

[Date]. [n] threads from [n] communities, brought as [notes / pasted / permitted], [n] posts and comments coded.

**Start with this:** [one action]

## In short

[Three to five sentences. The themes that came up most, each with its count of threads.]

## What these threads can and cannot show

[Picked by hand, so no sample. Who picked them, and how. What the quotes are: writers' words or notes.]

## The threads behind this

| Community | Threads | Posts and comments | Dates | How they were got |
|---|---|---|---|---|

## What people struggle with

[For each theme: threads, items, communities, and one to three quotes.]

## What people ask

## What people wish for

## What they say about us and about the rivals

[By name: praise, complaints, advice. Counts of threads, with quotes.]

### Other things people name

[Names that are not watched: the entries of `others`.]

## Community by community

[Only what differs between them.]

## Moves

| # | Move | Kind | Rests on | First step |
|---|---|---|---|---|

## What changed since last time

[Later runs only. Give the counts among the new threads beside the totals.]

## Limits

[How the texts were got, with the words of `--allowed-by`. What Reddit's pages say, from `04_listening.md`. The cautions that still stand, and every point you could not settle. Whether the user checked the settings of their AI service, or that it is still to do.]

## Open questions

[What you assumed, and what the user has to find out.]
```

- Write "in 8 of the 24 coded threads", and never "8% of users" or "Reddit thinks".
- A quote from a `notes` file is marked as a note. That holds for a title too: in a notes file it is whatever the note taker wrote.
- "Posts and comments" in the table of threads is the number that is stored: the sum of `items` in `threads.csv`.
- "Rests on" may be written in plain words, with the code in brackets: "asked in 6 threads (`Q1`)".
- Give the community and the date with a quote, and never a user name. When the item has no date, give the community alone, and never a guessed date. A link may stand beside it, because the report stays inside the company.

## `03_coding.json`, the file you fill in

`prepare` writes it with every thread and item. Keep every field, also when it is empty.

| Field | What goes in |
|---|---|
| `run` | Written by the tool. Leave it |
| `audience` | Who this is about, in one line |
| `themes` | A list of `{"theme": "...", "about": "..."}`. The label has 1 to 40 characters, the line 1 to 200. 30 at most |
| `others` | Names that points speak of and that are not watched, such as `"Spreadsheets"` |
| `threads` | One entry for each thread: `thread` (leave it), `skip`, `items` |
| `moves` | Ten at most. See below |
| `ask` | Open questions, a list of texts |
| `notes` | Anything the reader of the report should know, one text |

| In a thread | |
|---|---|
| `skip` | `""`, or `off topic`, `not readable`, `other` for a thread that is not worth coding |
| `items` | One entry for each post and comment: `id` (leave it), `points`, `nothing`, `same_as` |

| In an item | |
|---|---|
| `points` | A list of points, or `[]` |
| `nothing` | For an item without a point: `no detail`, `off topic`, `not readable`, `other` |
| `same_as` | The id of the item that this one repeats |

| In a point | |
|---|---|
| `kind` | `problem`, `question`, `wish`, `praise`, `complaint`, `advice` |
| `theme` | A label from `themes`. May be `""` for a praise, a complaint or an advice |
| `about` | A watched name, or an entry of `others`. May be `""` for a problem, a question or a wish |
| `quote` | 3 to 30 words, one passage of the title or of the text |
| `pick` | Optional. `true` prints this quote first |

| In a move | |
|---|---|
| `move`, `why`, `first_step` | One sentence each |
| `kind` | `answer`, `fix`, `say`, `ask`, `watch` |
| `rests_on` | A list: a finding (`"Q1"`), a count (`"question / Calendar sync"`, `"complaint / Calendar sync / Fernbook"`), a name, or a community as `r/name` |

## The files of a run

| File | Written by | Holds |
|---|---|---|
| `01_items.json` | `read`, `prepare`, `forget` | Every stored text, and the set |
| `02_found.md` | `prepare` | What to know before coding |
| `threads/` | `prepare` | The threads to read, one file for each community |
| `03_coding.json` | `prepare`, then you | The coding |
| `03_coding.old-1.json` and so on | `prepare` | Earlier states of the coding |
| `since-last.csv` | `prepare --previous` | What became of the earlier set |
| the sheets below, `04_listening.json`, `04_listening.md` | `finalize` | The counts |
| `reddit-listening.md` | you | The report |

All sheets are UTF-8 with a byte order mark. A cell that begins with `=`, `+`, `-` or `@` has an apostrophe in front, so that no text runs as a formula. A cell with several values has `; ` between them. Yes and no are written `yes` and `no`.

### `threads.csv`, one row for each thread of the set

| Column | What it holds |
|---|---|
| `thread` | Its id |
| `community` | As `r/name` |
| `title` | Without contact details |
| `date`, `date_precision` | Of the post. The precision is `day`, `week`, `month` or `year` |
| `date_as_written` | As the file had it |
| `link` | Of the post, when one was given |
| `how` | `notes`, `pasted`, `permitted` |
| `file` | The files it was read from |
| `items`, `coded_items`, `points` | Counts. A skipped thread has no coded items |
| `kinds`, `themes`, `names` | Those of its points |
| `skip` | Why it was skipped, or empty |
| `new` | Later runs only: whether it was not in the earlier set |

### `items.csv`, one row for each post and comment, without its text

| Column | What it holds |
|---|---|
| `item`, `thread`, `community` | Where it stands |
| `kind` | `post` or `comment` |
| `who` | The label, which means something only inside this thread |
| `voice` | `writer`, or `note` when the text comes from a `notes` file |
| `date`, `words` | The date, and the number of words |
| `points`, `kinds`, `themes` | What was coded |
| `nothing`, `same_as` | Why it has no point |
| `new` | Later runs only |

### `points.csv`, one row for each point

| Column | What it holds |
|---|---|
| `point` | A running number. It can change with every `finalize` |
| `item`, `thread`, `community` | Where it stands |
| `kind`, `theme`, `about` | The coding. An empty theme reads `not said` |
| `quote` | As stored |
| `where` | `title` or `text` |
| `voice` | `writer` or `note`: whose words the quote holds |
| `pick` | `yes` or `no` |
| `date` | Of the item |
| `link` | Of the item, else of its post |

### `themes.csv`, one row for each kind and theme

| Column | What it holds |
|---|---|
| `kind`, `theme`, `about_line` | The theme and what belongs to it |
| `items`, `threads`, `communities` | In how many it comes up |
| `voices` | Labels and unlabelled items. Not a number of people. For notes, a count of note lines |
| `of_threads` | The coded threads |
| `share` | Threads in percent of the coded threads. Empty below 20 coded threads |

### `names.csv`

| Column | What it holds |
|---|---|
| `name`, `role` | The role is `own`, `rival`, `topic` or `other` |
| `kind` | `named` for the count of the word, else a kind of point |
| `theme` | Empty for all themes of the kind together, else the theme |
| `items`, `threads`, `communities` | Counts |

An entry of `others` has no `named` row, because the word is counted for watched names only.

### `communities.csv`

| Column | What it holds |
|---|---|
| `community` | As `r/name` |
| `kind`, `theme` | `all` and empty on the row of totals, else a kind and a theme |
| `items`, `threads` | Those with such a point. On the row `all`, those with any point |
| `threads_in_set`, `coded_threads`, `coded_items` | On the row `all` only |

### `findings.csv`

`code`, `kind`, `theme`, `name`, `finding` (the sentence), `figures`, `basis`.

### `moves.csv`

`number`, `move`, `kind`, `why`, `rests_on`, `first_step`.

### `since-last.csv`, later runs

`community` (one row reads `all`), `threads_last`, `threads_now`, `threads_in_both`, `threads_new`, `threads_gone`, `items_last`, `items_now`, `items_carried_over`, `items_new`, `items_to_code_again`, `items_gone`.

### `changes.csv`, later runs

| Column | What it holds |
|---|---|
| `kind`, `theme` | Matched with the earlier run by the label, without regard to case and spacing |
| `threads_last`, `items_last` | From the `themes.csv` of the earlier folder. Empty when it has none |
| `threads_now`, `items_now` | This run |
| `threads_new_only`, `items_new_only` | Among the threads, and the items, that were not in the earlier set |

## For other tools

`threads.csv`, `points.csv` and `themes.csv` are kept plain so that another tool can read them. Join them on `thread`, and on `kind` with `theme`. Take the column names from the header row, and take a leading apostrophe off a cell that has `=`, `+`, `-` or `@` behind it.

`04_listening.json` holds the same tables as data:

| Key | What it holds |
|---|---|
| `tool`, `version`, `today`, `made`, `fingerprint` | The run |
| `audience`, `ask`, `notes` | From the coding file |
| `options` | `since`, `max_threads`, `max_per_thread` |
| `counts` | The totals, such as `threads`, `coded_threads`, `coded_items`, `points` |
| `cautions`, `what_it_shows`, `reddit_says` | Lists of sentences |
| `hows`, `files`, `periods` | How the texts were got, each file with its counts, and the dates by community |
| `watched`, `theme_list` | The names with their word counts, and the themes with their lines |
| `threads`, `items`, `points`, `themes`, `names`, `communities`, `findings`, `moves` | Lists of rows with the columns above. Several values are a list here |
| `changes`, `previous_made` | Later runs, else `null` and empty |

A reader of `points.csv` has to respect two things: `voice`, because a note is not a person's own words, and the fact that the quotes were brought for work inside the company.
