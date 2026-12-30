# Method

What the script does with the files, and which rule stands behind each result. "Documented" means that a page of Google says it (`sources.md` names the page). "This tool's choice" means that no page that was read for this tool gives such a rule, and another choice would be as fair.

## How a table is read

- **Text.** UTF-16 when the file carries its mark, else UTF-8, else cp1252. An Excel file is refused: save it as CSV.
- **Separator.** The one of tab, comma and semicolon that gives the header row the most cells.
- **Header row.** The first of the first 15 rows that has two filled cells and the column this kind of file needs. A list may have one column. No page that was read describes the layout of a downloaded report, so the script looks for words and says what it took as what.
- **Title lines.** Lines above the header are kept and shown, because a date may stand there. No page that was read says what stands above a header. They are not interpreted.
- **Total rows.** A row whose first filled cell begins with "Total" is shown and never counted. There is one exception: when the row also names a campaign, an ad group, a keyword, a match type, a competition or a currency, it is a search such as "total gym". In a list, only the word "Total" alone, or with a colon, is a total row.
- **Unknown.** An empty cell or a cell with only dashes is unknown, never zero. A cell that is no number is unknown too, and is counted under "cells that could not be read". Up to 10 such cells, and up to 10 rows that could not be used, are named for each file, with the row number as in the file (empty lines count), the column and the text. That includes negative figures and short forms such as `1.2K`.
- **Numbers.** With a dot and a comma, the last one is the decimal sign. One mark before exactly three last digits separates thousands (`1,299` is 1299), unless only a zero or more than three digits stand before it (`0.125`, `1234.567`). Currency signs, codes, spaces and percent signs are taken off.
- **Columns.** `Cost` is only the column called cost. `Cost / conv.`, `Avg. cost`, `Conv. rate` and `All conv.` are never taken for cost or conversions. Rates are worked out from the row's own figures.
- **The same row in two files**, such as a keyword in a table and in an Editor export, counts once. A figure one file lacks is filled from the other.

**Match type of a keyword:** from its column, else from the syntax (`[x]` exact, `"x"` phrase), else broad.

**Level of a negative:** from a level column. Else an ad group cell means ad group, a campaign cell means campaign, a list cell means list, and none of them means account. When the table names the place in one column, `Added to`, the level decides what it means. That column is not on the pages read, which do not name the columns of this table, so the reading is this tool's:

- level campaign: `Added to` is the campaign.
- level ad group: `Added to` is the ad group. Its campaign is looked up among the ad groups that the other files name. If several campaigns have an ad group of that name, the negative is held against each of them. If none has, it is held against nothing. `02_found.md` says both.
- any other level, or none: `Added to` is the name of a list.
- A filled `Campaign` or `Ad group` cell goes before `Added to`.

The script finds no campaigns for a list in the table, so it takes the list as applied to all and says so. Whether a download can name them is not on the pages read. A negative with a level but no place is held against nothing, and that is said too.

**Paused and removed keywords** (this tool's choice, by the words in the status cell):

- `removed`: listed in `account-keywords.csv` with its status and used nowhere else. No finding, no sum, no state and no row of `changes.csv` rests on it, and a plan cannot take it as a keyword of the account.
- `paused`: a keyword of the account. It counts when a search term or a plan keyword is looked up, in the added up figures of its ad group, in A10 and in A14, and it is a row of `changes.csv`. A4 to A9, A13, A16 and A17, the rate behind A16, and the theme words, intent and brand counts of an ad group look only at keywords that run.
- A plan keyword that continues a paused one gets a caution, because somebody must enable it by hand.
- A status such as "Campaign paused" holds the word too, so it counts as paused.

**Ads:** only responsive search ads when the file names the ad type. Ads of another type are counted, named and left alone. A status with "paused" or "removed" is not enabled. Any other status, or none, is.

**Masking:** in a search term, an email address becomes `[email]` and a run of 7 or more digits `[number]`. A masked term can be no keyword and no negative. Names cannot be found this way.

**Saved pages:** of an HTML file, only the text is read, without scripts, styles and drawings. The address of a page and a final URL are the same when they differ only in http or https, a slash at the end, a fragment or `utm_` tags.

## Comparing phrases

- Two phrases are identical when they are equal without match syntax, case, extra spaces and periods. An accent and an `&` make a different phrase, as Google documents.
- For words, a hyphen between two letters splits (`e-bike` is `e` and `bike`), and punctuation at the edge of a word is dropped.
- A misspelling is not recognised.

## What a negative keyword blocks

Documented, and applied to the letters of a search:

- **broad**: all its words stand in the search, in any order.
- **phrase**: its words stand in the search side by side and in the same order.
- **exact**: the search is these words in this order and nothing more.
- Google says that an ad "might still show" when the negative follows the 16th word of a search. The script looks at the first 16 words only. That cut is this tool's reading.
- No close variant is blocked. `workshop` does not block `workshops`.

Two things cannot be seen. Google says that misspellings are accounted for, and the page gives no example. And a partner site can write a search differently. No page that was read says what `*` does in a negative, so it is read as a plain character.

The script never says that a **keyword** would match a search. All match types take meaning into account, and letters cannot show that.

## Strong and weak

For search terms with a cost and no conversion, and in the same way for keywords:

1. The rate `r` is all conversions divided by all clicks of the file, over rows where both are known.
2. The chance that a term with `n` clicks shows no conversion, if it converted like the rest, is `(1 - r)` to the power `n`.
3. Below 5% the term is `strong`, else `weak`. `02_found.md` prints how many clicks that takes.

The 5% line is this tool's choice. The arithmetic takes every click as equally likely to convert, which is not true: a search for another product converts less, and that is the point. With many terms, a few strong ones are strong by luck. When no conversion was counted at all, or conversions are not below clicks, nothing is judged (`not judged`). Without a conversions column no term is called waste.

A search with 2 or more conversions that is no keyword is a candidate for its own keyword. The number 2 is this tool's choice.

## Words

Each word and each pair of neighbouring words is counted over all search terms. Words such as "for" and "the" are left out, and so are pairs of two such words. A word is a candidate when it stands in at least 2 different terms, their cost is above 0, and none of them converted. All these terms need known conversions. It is `strong` when their clicks together reach the number above. The same money stands under several words, so the rows must not be added.

## Intent

Word lists in English put a phrase into `buy` (words such as buy, price, best, near me), `learn` (how, guide, and a question word at the start) or `other` (jobs, free). When several fit, jobs come first, then buying, then learning, then free. A phrase with none of the words gets no bucket, which says nothing against it. "Hire" counts as a buying word. For a shop that only sells it is the wrong kind of buyer, and only you can know that.

## Findings with an account

| Code | What | Rests on |
|---|---|---|
| A1 | Search terms with cost and no conversion | Fact and arithmetic. The 5% line is this tool's choice |
| A2 | Converting search terms that are no keyword | Fact. The threshold is this tool's choice |
| A3 | Words that stand only in terms without a conversion | Fact and arithmetic. Thresholds are this tool's choice |
| A4 | A negative that blocks a keyword in its level | Documented rules, applied to letters |
| A5 | An ad group with 3 or more keywords and no word that half of them share | This tool's measure |
| A6 | An ad group with keywords in two or more intent buckets | This tool's word lists |
| A7 | An ad group with brand keywords and others | Fact. Keeping them apart is a habit of the trade |
| A8 | The same keyword in several ad groups | Fact. Google documents that keywords "targeting the same domain" do not compete and only one triggers an ad. The tool does not compare the domains |
| A9 | Keywords of one ad group that are close variants by their letters | Documented kinds of variant. The test on letters is this tool's choice |
| A10 | Fewer than 2 enabled responsive search ads in an ad group | Google's advice, which also asks for "'Good' or 'Excellent' Ad Strength" and "a unique final URL for each". The tool cannot see the first and does not act on the second |
| A11 | More than 3 enabled ones | Documented limit |
| A12 | A line over its limit, or too few lines | Documented limits, this tool's counting |
| A13 | An ad without a keyword in a headline | Google's advice |
| A14 | The share of the keyword file's clicks and cost that the search terms file holds | Arithmetic. Only for equal dates |
| A15 | Figures by the match type of the search term | Arithmetic |
| A16 | Keywords with cost and no conversion | As A1, with the keyword file's own rate |
| A17 | A keyword with an invalid symbol, or over 80 characters or 10 words | Documented symbols. The asterisk is not in that list: the page says it "can only be added to negative keywords". The two numbers are Keyword Planner's, and only a caution |
| A18 | Search terms that a negative blocks and that have clicks | Fact. When the negative was added is not known |

A9 looks for the same words in another order, with other function words, or with a final `s` or `es`. Google knows more kinds, so an empty A9 does not mean that no keywords overlap.

## Findings with a list only

L1 close variants (as A9), L2 symbols and length (as A17), L3 phrases by intent, L4 the groups that the list itself names.

A finding whose file is missing is left out, and `02_found.md` says so at its end.

## Counting an ad line

- Each character counts 1. Google says that a character of a double-width language counts 2, and the page gives no list. The script takes the characters that Unicode calls wide or full width. That also makes most emoji count 2.
- Spaces at both ends are taken off. Spaces inside count.
- With keyword insertion, such as `{KeyWord:Electric Bikes}`, the default text is counted in place of the code. Google says that the default must fit. The pages that were read do not say how the code counts.
- Other codes in curly brackets are refused, because their length cannot be known here.

## What `finalize` refuses

- A plan made for other files, an unknown field, a wrong type.
- A campaign or ad group without a name, or twice the same name. Two or more campaigns without a reason each. A `from` that the account does not hold, or that fits two places.
- An ad group without a theme, a keyword, a final URL or an ad. More than 3 ads.
- A keyword that stands in no file and has no `new` and `why`. Match syntax, a sign in front, an invalid symbol, a masked part. The same keyword with the same match type twice in the plan.
- A negative that blocks a keyword of the plan in its level. One that blocks nothing in the search terms file, or was held against none, and has no `why`. The same one twice at one level. More than 10,000 at campaign level in one campaign, or 1,000 at account level. The page says "10,000 negative keywords per campaign". Counting only the campaign level ones is this tool's reading.
- A negative of the account that would stay and block a keyword of the plan. An ad group negative stays where the plan's ad group continues that ad group, a campaign negative where the campaign does, and an account or list negative everywhere.
- An ad outside the limits, with an empty line, or with the same headline or description twice (the last is this tool's choice). A pin that does not exist.
- **A figure in an ad line without a source.** Every number must stand in the saved page of the ad's final URL or in a claims file. Numbers are compared by value: `1,299` is `1299.00`, and `24/7` is 24 and 7. A number written as a word is not found, so check those yourself.
- A carried plan that nobody has gone through.

Every problem is listed at once, and nothing is written while one is left.

## What `finalize` works out

**State of a keyword against the account.** `kept`: same ad group, same match type. `match changed`: same ad group, another type. `moved`: from another ad group, whatever its match type. `new`: none of these. Each keyword of the account is used once, so when one becomes two, the second is `new` and carries no figures.

**What a negative would have blocked.** An ad group negative is held against the search terms of the ad group named in `from`, a campaign negative against those of the campaign in `from`, and an account negative against all. A new campaign or ad group has no terms of its own, so its negatives are held against all terms, and the line says so. The sum over the plan counts each term once.

**Kept ads.** `keep_account_ads` copies the enabled ads and checks them like new ones. They count towards the 3. They are not written to `editor-import.csv`: they are in the account already, and no page that was read says how an import recognises such an ad. If the plan gives the ad group or its campaign another name, rename it in the account before the import. `04_plan.md` names each one.

**Ads and ad groups that the plan does not keep.** An enabled responsive search ad that is not kept, and an ad group that no `from` continues, go on running until somebody pauses them. `changes.csv` and `04_plan.md` list them. When the new ads of an ad group and the enabled ones of the ad group in `from` are more than 3 together, a caution gives the sum and says to pause the old ones first.

**Cautions.** A caution names up to 10 items and then the file that holds all of them. A negative that blocks a converting search is named with its level and place. When the plan holds that search, letter by letter, as a keyword out of reach of the negative, the line says that the search still has a place. A converting search that is no keyword of the plan is named with the keyword that caught it, as the file writes it, and with what the plan does with that keyword.

**A keyword in a headline.** The test needs every word of one keyword in one headline, letter by letter. "Electric Bikes" does not hold the keyword `electric bike` by this test. That is a caution to look at, not a fault.

## A later run

The last plan is looked up in the new files: keywords by text, match type and ad group; negatives by text, match type and place; ad lines in the ad group of the same name, without regard to case. A negative also counts as present when the account has the same one in a list or at account level. A comparison whose file is missing is left out and named.

The script cannot know on which day a change went in. A blocked search with clicks may be from the days before.

The carried plan keeps its texts. `from` is looked up again by name, because the last plan may by now be the account. An `id` in `remove_negatives` is changed to the new file's id, or dropped when the negative is gone. A keyword or negative that no new file supports gets a `why` that names the last plan. Read those first.

## Reading again with `--force`

A filled `03_plan.json` stays when the tables are the same. Pages and claims may change. When a table differs, the filled plan is renamed `03_plan.earlier-1.json` and a new template is written. The files that `finalize` wrote are removed, because they no longer fit.
