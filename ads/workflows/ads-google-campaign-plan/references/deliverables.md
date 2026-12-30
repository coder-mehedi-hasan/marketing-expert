# Deliverables

## google-ads-plan.md

Write it for the person who runs the account or pays for it. Take every number from `04_plan.md`, `02_found.md` or the sheets (`account-findings.csv` holds the findings), and name the file it comes from. Leave out a section that has nothing to say, except "What this plan can and cannot show", "Limits" and "Open questions".

```markdown
# Google Ads search plan for [name]

[Date]. From [the files, with their dates as the files state them. For a file without a date: "no date in the file", or "[dates], as the user says"]. [n] campaigns, [n] ad groups, [n] keywords, [n] negatives, [n] ads.

**Start with this:** [one action]

## In short

[Three to five sentences: what is planned, what the account's numbers say, what needs a decision.]

## What this plan can and cannot show

[Which files there were. What follows from the missing ones. No bid, no budget, no forecast.]

## What the account's own numbers say

[Account mode only. The findings that matter, each with its figure and its number, such as A4-2. Strong and weak in words: how many clicks it takes, and why that is a choice.]

## The structure

| Campaign | Ad group | Theme | Landing page | Keywords | Ads |
|---|---|---|---|---|---|

[With two or more campaigns: why each one stands apart.]

## Keywords and match types

[By ad group, as typed: [exact], "phrase", broad. Where each comes from. Why these match types. Figures only where a file gives them.]

## Negative keywords

| Negative as typed | Level | What it blocks in the file | Why |
|---|---|---|---|

## The ads

[For each ad: final URL, then each line with its count, such as 24 of 30. Which figures come from which page.]

## What changes against the account

[Account mode only. Kept, moved, new, left out. Converting keywords that are left out, each with a reason. Negatives taken out. Old ads that are not kept, and ad groups that the plan drops. What reorganizing costs, in Google's words.]

## What happened since the last plan

[Later runs only. What is in the account now, what is not, which blocked searches still cost money, and the dates of both files.]

## How to put it in

1. [By hand, or with Google Ads Editor. The import file is untried.]
2. [Settings the user makes: budget, bidding, location, language.]
3. [Ads to pause, by ad group, and first of all where old and new ones would be more than 3.]
4. [Ad groups to pause: the ones the plan does not continue.]
5. [Keywords to pause or remove by hand: the ones left out, and the old place or match type of keywords that move or change. What to enable: planned keywords that are paused.]

## Limits

- No bid, no budget, no forecast, no Ad Strength.
- No check against Google's advertising policies. They were not read.
- The search terms report leaves out searches that few people made.
- What a negative blocks was worked out from letters. Misspellings were not recognised.
- The line between strong and weak is a choice of this tool.
- Only the numbers in the ad lines were compared with the page and the claims file. [Who read the other promises, and what stands on no page.]
- The import file was never imported by anyone. The words for match types in it, but for `Broad`, are this tool's choice.
- [What was missing: files, columns, pages.]

## Open questions

- [What you assumed because no answer came.]
- [What only the user can decide.]
- [Searches the user wants and no saved page serves.]
```

## Files of `read`

An empty cell means that no file gave a value. It never means zero. All CSV files are UTF-8 with a mark that makes Excel read accents correctly. A cell that begins with `=`, `+`, `-` or `@` gets an apostrophe in front, so a spreadsheet does not run it as a formula. Every CSV is written in every run. When there was no file for it, it holds the header row only.

| File | What it holds |
|---|---|
| `01_read.json` | Everything that was read, with the rows used, title lines, total rows and columns of each file. `lost_rows` and `lost_cells` name up to 10 rows and cells that could not be used |
| `02_found.md` | What the agent reads |
| `search-terms.csv` | One row for each row of the search terms file, with its marks |
| `words.csv` | Words and pairs of words in the search terms |
| `account-keywords.csv` | The keywords of the account with their status, the paused and removed ones too. `waste` is empty for those two |
| `account-ads.csv` | One row for each line of each ad, with its counted length and limit |
| `account-findings.csv` | `code`, `number`, `basis`, `sentence`, `items`. Also written without an account, with the findings L1 to L4 |
| `03_plan.json` | The template, or the carried plan |
| `since-last.csv` | With `--previous` only |

### search-terms.csv

| Column | Meaning |
|---|---|
| `match_type`, `added_excluded`, `keyword` | As the file writes them. The match type is that of the search, not of the keyword |
| `cpc`, `conv_rate`, `cost_per_conv` | Arithmetic on two figures of the row |
| `is_keyword`, `keyword_in` | Whether the term is identical to a keyword of the account, and where. Empty without a keyword file |
| `intent`, `bucket` | Classes by word lists, and `buy`, `learn` or `other` |
| `blocked_by` | Ids of the account's negatives that block it by the rules |
| `waste` | `strong`, `weak` or `not judged`, for a term with cost and no conversion |
| `chance_of_zero` | How often a term with this many clicks would show no conversion at the file's rate |
| `own_keyword` | `2 or more` or `one conversion`, for a converting term that is no keyword |
| `masked` | An email address or a long number was taken out |

### words.csv

`terms` counts different search terms. `in_keywords` counts the account's keywords that hold the word. `candidate` is `strong`, `weak` or `not judged`. `note` warns when a negative of the word would block a keyword.

### since-last.csv

`kind` is `keyword`, `negative`, `removed negative`, `ad line`, `blocked term` or `total`. `then` and `now` compare the last plan with the new files, and `figures` holds what the new files give.

## Files of `finalize`

### keywords.csv

| Column | Meaning |
|---|---|
| `as_typed` | `[x]`, `"x"` or `x` |
| `state` | `kept`, `match changed`, `moved` or `new`. Empty when no keyword file was given |
| `seen_in` | `account`, `search term`, `planner`, `list`, or `new` when it is in no file |
| `clicks`, `cost`, `conversions`, `quality_score` | The account's own figures for this keyword |
| `searches_low` to `bid_high` | From the identical row of the Planner file. Low and high are equal when the file held one figure |

### negatives.csv

`level` is `ad group`, `campaign` or `account`. `blocks_terms` and the three `blocked_` columns add up the search terms of the file that it blocks within its reach. `examples` names the first three in the order of the file. `in_account` says whether the account has it already.

### ad-lines.csv

One row for each headline, description and path. `counted` is the length against `limit`. `holds_keyword` says whether the line holds every word of a keyword of its ad group. `figures` are the numbers in the line, and `figure_source` is the file that holds them. `from_account` marks the lines of a kept ad.

### ad-groups.csv

One row for each ad group. `clicks`, `cost` and `conversions` add up its kept and moved keywords. Keywords whose match type changes are not in these sums. `highest_searches_high` is the largest monthly figure of one keyword, named beside it. Searches of several keywords are never added.

### changes.csv

With account files only: every keyword of the account that is not removed, with `kept`, `match changed`, `moved` or `not in the plan`, and every negative that is taken out, with the reason. `status` says `paused` for a paused keyword.

Two more kinds of row say what goes on running until somebody pauses it. Their figures are empty, so that a column of figures adds up keywords only.

- `ad`: every enabled responsive search ad of the account, `kept` or `not in the plan`. `item` is its first headline, and `why` holds its id in `account-ads.csv`.
- `ad group`: every ad group of the account that no ad group of the plan continues, always `not in the plan`. `why` gives its running keywords and enabled ads.

 A keyword that moves or changes its match type also stays as it was, until somebody pauses or removes it by hand.

### editor-import.csv

One row for each keyword, each ad group and campaign negative, and each new ad, under English headers from Google's list. Ads kept from the account are not in it, because they are in the account already. Columns for positions are there only when a line is pinned. The final URL stands on the ad rows only, so no keyword gets an address of its own. Account level negatives are not in it.

**This file is untried.** Google's page gives the headers. It gives `Broad` as its one example of a match type, and it names only `Negative` and `Campaign negative` for negatives. `Phrase` and `Exact` for keywords, `Negative Phrase`, `Campaign Negative Exact` and the like are this tool's choice. No page that was read says which columns make a row a responsive search ad. Whether Editor reads UTF-8 with a mark, and what it does with an apostrophe in front of a cell, is not documented on the pages read. Editor shows an import as proposed changes, so look at every row there before you keep it, not only at the negatives. The preview before that shows up to 100 rows. The file holds no row that pauses or removes anything.

### 04_plan.json and 04_plan.md

The whole plan with its counts and cautions. `04_plan.json` is what a later run reads with `--previous`, so keep the folder.
