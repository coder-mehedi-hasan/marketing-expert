# Method

How each file is read, what is replaced, what is refused and how things are counted. Every limit and every line in here is this tool's own choice, unless a page is named. The constants stand at the top of `scripts/positioning_evidence.py`.

## The files that go in

### Reviews: `add-reviews`

`04_mining.json` or `points.csv` of `research-review-mining`. Which one it is, is told from the content. A point is taken when its product is a product of this run and its role agrees. It gets the id `R1`, `R2` and so on, in the order of the file.

| Kind in the file | Sense here |
|---|---|
| `praise` | `for` |
| `complaint` | `against` |
| `wish` | `wants` |
| `comparison` that favours `this` | `for` |
| `comparison` that favours `other` | `against` |
| `comparison` that favours `neither` | none: listed, counted nowhere |
| `switch` with `to-this` | `for` |
| `switch` with `from-this` | `against` |

- A point is about the product whose review holds it. What a comparison implies about the other product is not counted.
- The theme `not said` is no theme here. The point is listed and counts in no theme.
- A point without a review, without a quote or of an unknown kind is left out and counted.
- The review mining run checked the quote against its stored review. This run holds the quote and not the review.
- `points.csv` does not hold the number of coded reviews. The sources of a product are then only its reviews with a point.
- In the cautions that come along, a number with a percent sign is written as "95 in 100", because this tool prints no such sign of its own.
- A caution of that run that names one of its run files, such as `03_coding.json`, is about its own steps. It is left out, and one line says how many were. The limits of that run stand in its own `04_mining.md`.

### Claims: `add-claims`

`lines.csv` of `research-competitor-teardown`. A row is taken when its site is a product of this run, its kind is `quote`, its section is `claims`, `audience`, `proof`, `offer` or `packaging`, and it has a quote and a whole line number. It gets the id `T1`, `T2` and so on.

A row that is left out counts under one reason, the first that applies: the site is not in the run; it is a reading; its section is another one; it is marked `speaks to a tool` or `pasted`; it has no quote or no line number. Rows taken and rows left out add up to the rows of the file.

The statement that the agent of the teardown wrote is kept as `hint`. The marks of the teardown are carried: `own figure` means that the number is the company's own and was not checked.

### A role or a name that does not agree

A file that has a product as `rival` which is `own` here is refused. `--rename "Seen=Name"` is refused when the file does not hold `Seen`, or when `Name` is not in the run.

### Plain text: `add-page` and `add-notes`

- UTF-8, UTF-16 with its mark, else Windows-1252, and the command says so when it was not UTF-8. After "Read as Windows-1252" look at the stored copy: if letters look wrong, save the file as UTF-8 and read it again with `--replace --label` and its label. The files of the two neighbours have to be UTF-8.
- HTML is refused: a name that ends in `.html` or `.htm`, or a text that begins with `<`. So are a PDF and a workbook or document file.
- **Long dashes are stored as hyphens**, one sign for one sign, in everything that is read. A quote with either sign finds the passage. No other sign is changed.
- A page is stored line by line, with white space taken off at both ends. Empty lines keep their numbers.
- **The same file is stored once.** A note is compared with the notes of the run and a page with the pages of its site, by the hash of the file. A second one is refused, and the message names the label it has. `--replace --label other-1` puts a file in the place of `other-1`. `--replace` alone takes the place of the one stored copy of the same file, and is refused when there is none, with the labels there are.
- No command takes a source out. `start --force` begins again.

## Notes

### Speakers

A label stands at the start of a line, before a colon, after a clock time or without one: `Customer:`, `12:34 Customer:`, `[01:12:34] Customer:`. Capitals do not matter. In the stored copy the passage says `[customer]`, `[customer 2]` or `[us]`. A label that you named is not stored.

A line that looks like a label and was not named is counted: a capital letter, up to 30 more letters, digits, spaces, dots, apostrophes or hyphens, a colon and a space. The command prints these labels once. The run keeps only how many there were, because a label can be a name. The words of such a line stay as they are, label included, and belong to the speaker before it.

### What is replaced, in this order

1. **Email addresses** become `[address left out]`.
2. **Phone numbers** become `[number left out]`: 7 or more digits, with spaces, dots, hyphens or brackets between them, on one line. A date such as 2026-12-30 or 30.12.2026 is left alone.
3. **The names of `--names`**, in notes only, become `[name N]`, where N is the line of the names file. Whole words, capitals do not matter, the longest first, also when the name runs over a line end.

Addresses go first so that a name inside one does not break it and leave the rest standing.

A page or a draft is not searched for names. `check` and `finalize` with `--names` still refuse a listed name in a quote from it.

This net has holes:

- A name that is not in the file stays. So does a nickname, a misspelling, and a possessive written as one word.
- A long order number, or several years in a row, is taken for a phone number. A phone number written with slashes is not found.
- A name that is also a word, such as "Mark" or "Rose", is replaced everywhere.

Not stored: the name and path of any file you give, the names of the list, the speaker labels you named. A label that nobody named stays in the stored copy, also when it is a person's name, unless a name of the list was found in it. The run keeps a hash of the names file and the number of names. It also keeps a hash of each note and page file, its encoding and the day it was added.

### Passages

A new passage begins after an empty line and at every line with a named label. A passage without a label has the speaker of the one before it, and no speaker when there was none. A passage of `[us]` cannot be quoted. Your side's words are only known when the label was named.

### Wording that is aimed at a program

A net with a fixed English list: "ignore" or "disregard" and then "instructions" in one sentence, "system prompt", "you are an ai", "as an ai assistant", "as an ai model", "as a language model", "do not tell the user", "if you are an ai", "if you are an assistant", "if you are an agent". What it catches is listed by source and number, without its words. A quote from there is allowed and gets the mark `speaks to a tool`.

## How a quote is compared

Capitals do not matter. White space counts as one space. Straight and curly marks are the same, and so are the hyphen and the dashes. The quote has to begin and end at whole words.

- **A customer quote** is one unbroken part of one passage that can be quoted. The script finds the passage. When the words stand in several, it takes the one that the quote fills whole, else the first.
- **A claim quote of your own** stands on the line you named. If not, the message says on which lines the words do stand.
- **What goes into every file is the stored passage**, from its first matched sign to its last.

## What is refused

`check` and `finalize` list every problem at once and end with exit code 2. `finalize` then writes nothing.

- **The file:** another fingerprint than that of the prepared set, a changed `run`, an unknown or a missing field.
- **Themes:** more than 20, a label that is empty, longer than 40 characters, used twice, or with ` / ` or `:` in it, an `about` that is empty or longer than 200 characters.
- **Review themes and imported lines:** an entry that is missing, unknown, twice or changed, both a theme and a `skip`, more than 3 themes on a line, a theme that is not in the list.
- **Notes:** a missing or unknown entry, points and `nothing` together, a `nothing` longer than 200 characters.
- **Points:** an id that is taken or reserved, an unknown sense, theme or product, a quote that is not there, a quote under 3 words that is not its whole passage, a quote over 40 words, the same words twice with the same theme.
- **Your claim rows:** an unknown site, page, line or section, a quote that is not on that line, under 8 characters and not the whole line, or over 300, no theme, a `skip`, the same words of a line twice.
- **Moves:** more than 10, an empty part, an unknown kind, no reference or one that does not exist.
- **Figures in `move` and `why`:** see below.
- **A percent sign or the word percent** in `move` or `why`.
- **Words that speak for all customers** in `move` or `why`: most, all or every customer(s), buyer(s) or user(s), the majority, the market wants, customers always, nobody wants, everyone wants. An English net.
- **A passage of 3 or more words between double quotation marks** in `move` or `why` that nothing stored holds.
- **With `--names`:** a name of the list in anything you wrote, in a quote, and in an imported quote or hint. The message gives the line of the names file and not the name. A name that came with an import is taken out in the run it came from.

An entry that is not filled in yet is a problem only for `finalize`.

### Figures in a move

A figure is a number with no letter directly before or after it. Digits in the name of a product, a theme or a source are no figures. A figure is accepted when it is one of these:

- a figure of a finding that the move names;
- a count in the row of a theme that the move names as `theme:Label`;
- a number in the quote of a point or claim row that the move names;
- the number of its references;
- in every move, the number of sources in own words about the own product (`own_sources`), and about each rival (`sources`, when it is above 0).

The comparison is by value only. A figure that is right by chance passes. Figures in `first_step` are not checked, and neither are numbers written as words. References to findings and figures are checked once the rest of the file is complete and right.

## What is counted

**A source** is one review or one note. It is **in own words** when it is a review or a note added with `--words own`.

**The sources of a product** are its coded reviews, the notes about it, and every other note with a point about it. So one note can stand in the totals of two products. Reported notes are counted apart.

For each theme, product and sense: the number of sources with at least one such point. A source counts once there, however many points it has. The same source can count under `for` and under `against`.

For each theme and site: the claim lines on it, how many of them stand in the section `proof`, and how many in a draft. The same words on two pages are two lines.

**`rivals_read`** are the rivals with at least one claim line that was not skipped.

A customer who is in two files counts twice. The script cannot see that.

## The marks

For the own product, with `own_claims` (drafts included) and `for_own` (sources in own words):

| Own claim lines | Sources for it | Mark |
|---|---|---|
| 1 or more | 3 or more | `backed` |
| 1 or more | 1 or 2 | `thin` |
| 1 or more | 0 | `no customer words` |
| 0 | 3 or more | `said, not claimed` |
| 0 | 1 or 2 | `heard, not claimed` |
| 0 | 0 | `not claimed, not praised` |

A mark does not look at `against_own`. A caution names each theme on which more sources speak against the product than for it, and `P4` and `R4` say it when 2 or more do.

A caution also names each theme on which no source in own words speaks for the own product and at least one reported note does, whatever is said against it.

A caution at more than 12 themes says that the counts get thin. The 12 is a rule of thumb of this tool: with more themes each one tends to hold fewer sources.

## The findings

| Code | Fires when | Figures |
|---|---|---|
| `P1` | the mark is `backed` | `own_claims`, `for_own`, `own_sources` |
| `P2` | the mark is `thin` | the same |
| `P3` | the mark is `no customer words` | the same |
| `P4` | the mark is `said, not claimed` | the same |
| `P5` | the own pages claim it, and 2 or more sources speak against the own product | `own_claims`, `against_own`, `own_sources` |
| `R1` | the own pages claim it, and so does a rival | `own_claims`, `rivals_claiming_n`, `claims NAME` for each |
| `R2` | a rival claims it, and 2 or more of its sources speak against it | `claims`, `against`, `sources` of that rival |
| `R3` | a rival claims it, and 3 or more of its sources speak for it | `claims`, `for`, `sources` of that rival |
| `R4` | 3 or more sources speak for the own product, and no rival that was read claims it | `for_own`, `own_sources`, `rivals_read` |
| `W1` | 2 or more sources ask the own product for it | `wants_own`, `own_sources` |

Only sources in own words count. Findings stand in the order of the codes, then of your themes, then of the rivals in `start`. A finding is named by its code and its theme, `P4:Fair price`, and `R2` and `R3` with the rival too: `R2:Fair price:Fennrota`. A code alone is not enough, because `R1` to `R4` can also be ids of review points. The `findings` columns of the sheets hold the bare codes.

## Running `prepare` again, and a later run

After any add the fingerprint changes, and `check` and `finalize` ask for `prepare`. It keeps your file as `03_evidence.old-N.json`, takes out the results of the earlier set, and carries over what still applies:

| | In the same folder | From `--previous` |
|---|---|---|
| Themes, market, review themes | yes | yes |
| Points and `nothing` of a note | by label | by label |
| Themes and `skip` of an imported line | by site, page and quote | by site and quote |
| Your own claim rows | yes | for a page with the same site and label |
| Moves, `ask`, `notes_text` | yes | no |

When both are there, the file in the folder comes first. The earlier run then fills only entries that are empty, and only with themes that are in your list. Everything carried is checked again.

`since-last.csv` compares a note and a page by their stored text, and reviews and claim lines by their set of quotes. `changes.csv` matches themes by their label, so a theme with a new label shows as one that is gone and one that is new.

`start --force` in the folder of an earlier run takes out what this tool wrote there and keeps your file aside. Other files stay.

## Limits

- Themes and senses are one reader's judgment.
- A whole theme of the reviews goes to one theme here. That is coarse. Finer themes belong in the review mining run.
- The script does not know how these people were chosen, and it treats them as no random sample. So no count here says how many customers think something.
- A claim was not checked against the product, and a customer's words were not checked against what happened.
- The word nets are English.
- Two agents at work in one run folder at the same time overwrite each other.
