# Method

How files are read, how the set is made, what is counted, what is refused, how a status comes about, and where the limits are. Every limit and every threshold here is this tool's own choice. No Reddit page that was read gives any of them.

## Contents

1. Reading a thread file
2. The raw copy
3. Reading rules and facts
4. The set
5. What is counted for each thread
6. Hints from a listening run
7. Carrying over
8. What is refused
9. The status of a thread
10. The notes
11. Cautions
12. A later run
13. Forgetting
14. Limits

## 1. Reading a thread file

**The script sends no request.** It reads the file it is given and writes into the run folder.

**Bytes.** UTF-8 with or without a mark, UTF-16, else Windows-1252, which `read` says. Over 20,000,000 bytes a file is refused. So is a workbook.

**Text files only.** JSON is refused. So is a sheet: a name that ends in `.csv`, `.tsv` or `.tab`, or a text in whose first ten lines one line has a cell for the thread or the community and a cell for the text. A sheet goes through `reddit-listening-report`.

**Blocks** stand between lines that hold only three or more `-` or `=`. At the top of a block stand key lines, `key: value`, without regard to case:

| Key | Also written | What it is |
|---|---|---|
| `title` | | The title. A block with one is a post and opens a thread. A block without one is a comment on the thread above it |
| `community` | `subreddit`, `sub` | Needed on a post, unless `--community` gives it |
| `date` | `when`, `posted`, `age` | A date or an age |
| `link` | `url` | The address of the thread or the comment |
| `who` | | A label: 1 to 4 capital letters and digits, beginning with a letter |
| `comments` | `comment count` | On a post only. The number of comments the person saw, a whole number from 0 on, digits only |
| `closed` | `locked`, `archived` | On a post only. `yes` when the person saw that the thread takes no new comments, or `no` |
| `kind` | | `post` or `comment`. It has to agree with the title rule |
| a name given with `--keep` | | Stored as written, and used nowhere |

The first line that is no key line ends them. So does a second line of the same kind, such as `locked:` after `closed:`. `read` points to a text that begins like a key line.

An empty or a wrong value of `comments` or `closed` is refused with the number of the block. The tool says nothing about why a thread is closed.

**Two labels have a meaning.** `OP` is the asker, the writer of the post. `WE` is somebody from the user's own company. Every other label is a writer who is neither. A post needs no label.

**Lines that name a person** (`author`, `user`, `username`, `by`, `posted by`, `flair`, `email` and others like them) are dropped and counted. `--keep` does not bring one in.

**Values.**

- **Text** is kept as written: line ends as `\n`, Unicode in NFC, no white space at the two ends. Over 10,000 characters it is cut and marked.
- **A mention of a user** becomes `[user]`: `u/name`, `/u/name` and the name in the address of a profile. The same goes for the rules, for a facts text and for its label. Each command prints how many it replaced.
- **Placeholders** such as `[deleted]` and `[removed]` are counted and not stored. With the post its `comments` and `closed` lines are lost too, and `read` says so.
- **A community** has 2 to 60 letters, digits or `_`, with or without `r/`. It keeps the spelling of its first reading.
- **A link** loses its query string. One that leads to a user is dropped and counted.

**Dates.** `2026-11-03`, `2026/11/03`, `3 November 2026`, `November 3, 2026`. For `03/04/2026` the order comes from `--date-order`, or from another date of the file that shows it. Or an age, counted back from `--seen`:

| Written | Stored | Precision |
|---|---|---|
| `today`, minutes, hours | the day seen | `day` |
| `yesterday`, `5 days ago`, `5d` | that many days before | `day` |
| `2 weeks ago`, `2w` | seven times that many days before | `week` |
| `3 months ago`, `3mo` | the month, as `2026-09` | `month` |
| `2 years ago`, `2y` | the year, as `2024` | `year` |

Anything else is kept as written, not read, and counted. The same goes for **a date after the day seen**.

**A line that may be a byline** is named: at most 8 words, with an age and one of the signs `•`, `·` or `|`. A name that stands alone is not seen.

## 2. The raw copy

`--raw` takes the untouched copy of a `pasted` or `permitted` text. The title and each line of each block have to stand in it, in the same order, in whole words. When a line is missing, nothing is read, and up to ten lines are named. It does not check the key lines, or whether something was left out. Only the name and the hash of the raw copy are stored.

## 3. Reading rules and facts

**`rules`** takes the whole file as the rules of one community. Mentions of users become `[user]`. The rest is kept as written. A second text for the same community needs `--replace`, whatever the file is called. Then the earlier text goes. `--seen` is the day the person opened the rules.

**A file name stands for one text in a run.** When the name already belongs to the rules of another community, `rules` refuses the file, with or without `--replace`. Give it another name, for example `rules-<community>.txt`.

**No rules were listed?** A `notes` file that says so, with the day, counts as rules that were read.

**`facts`** takes the whole file as one text of the company's own facts. Its label is `--label`, 60 characters at most, or the name of the file without its ending. Two files cannot have the same label. Mentions of users become `[user]`, in the text and in the label, and count in the caution on replaced mentions. The rest is kept as written. A name that stands alone is not seen, so keep names of people out of it.

Both refuse a sheet, JSON, a text without a word and a text over 60,000 characters.

## 4. The set

`prepare` builds the set from everything that was read, each time it runs:

1. **A thread** is known by its community and its title, without regard to case and spacing. The same thread from two files is one.
2. **An item** is a post or a comment. The same comment twice in a thread is kept once. When a post was read twice, the first reading stays, unless a later one has another text. The `comments` and `closed` lines follow a rule of their own, each by itself: the reading with the latest `--seen` that has the line counts. On the same day the larger number counts, and `yes` before `no`. A reading without the line changes nothing. When the readings differ, `02_found.md` names every value with the day of its look.
3. An item without a letter or a digit is dropped. So are threads that were forgotten.
4. **The day of the look** of a thread is the latest `--seen` among the files that hold one of its items.
5. More than 300 threads are refused, and more than 500 posts and comments in one thread.

**Ids** are made as in `reddit-listening-report`: `t-` or `i-` and 10 hex digits of a SHA-256 of the community, the title and, for a comment, its text. So the two tools name the same thread alike. A comment that was edited gets a new id.

**Names.** One own name, five rivals, five spellings for each. They are matched in whole words without regard to case: "Fernbooks" is not "Fernbook".

**Contact details.** An email address, or 7 digits and more that are no date, stay in `01_store.json` as stored. They read `[address left out]` or `[number left out]` wherever a thread is printed, and no quote may hold one.

## 5. What is counted for each thread

**The days a date can mean.** A `day` is that day. A `week` is the stored day and the six days before it. A `month` runs from its first to its last day, and a `year` from January 1 to December 31. So each dated item has an earliest and a latest day.

| Field | How it is worked out |
|---|---|
| `comments` | Stored comments |
| `asker_comments`, `our_comments` | Those with `OP`, and those with `WE` |
| `answers` | `comments` less `asker_comments`. Comments by `WE` are in it |
| `labelled` | `yes` when at least one comment has a label, `no` when none has, empty without comments |
| `comments_said` | The number from the line `comments`, from the latest look that has one |
| `brought` | `not said` without that number. `all` when it is not above `comments`, else `part` |
| `not_brought` | With `part`, the difference. A placeholder and an item without a word are not stored, so they count here |
| `closed` | `yes`, `no` or `not said`, from the latest look that has the line |
| `age_min`, `age_max` | The day seen less the latest day, and less the earliest day, that the date of the post can mean |
| `last_activity` | The stored date of the item whose latest day is the greatest. Among equals the first in the thread |
| `quiet_min`, `quiet_max` | The day seen less the greatest latest day, and less the greatest earliest day, among all dated items |
| `recent` | `yes` when `quiet_max` is at most the recent days. `no` when `quiet_min` is above them. `not sure` between the two. `not known` when no date was read |
| `own_named`, `own_named_in` | The number of items that hold the own name, and where: `post`, `asker`, `answers`. Empty without `--own` |
| `rivals_named` | Each rival that is named, with its number of items |
| `needs_review` | `no` when `closed` is `yes` or `recent` is `no`, else `yes` |

The recent days are 30, or what `--recent-days` says, from 1 to 365. The paid product's page names 30 days too. Taking the same figure was this tool's choice.

A date that comes from an age in months can lie a day after the day seen, when the month is that of the look. Then `quiet_min` and `age_min` are below 0. They are left as they come out.

## 6. Hints from a listening run

`--listening DIR` reads `04_listening.json` of a finished run of `reddit-listening-report`, and nothing else. A thread of this set that is in that run gets `in_listening` = `yes` and its points by kind. Threads of that run that are not here and hold a question are listed in `02_found.md`. No title and no quote of that run is stored, and no status depends on it.

## 7. Carrying over

Each `prepare` keeps the review that is there as `03_review.old-1.json`, and so on, and carries its content into the new file. `--previous` carries from an earlier folder in the same way. What stands in the same folder comes first.

| What | Carried when |
|---|---|
| The whole entry of a thread | It has the same items and the same text of the post, apart from case and white space |
| `skip`, `question`, `add`, `cover` of a thread | Always. When something changed, `answer` is emptied, and `02_found.md` names the thread under "Review the answer again" until it is filled |
| The entry of a community | Its rules text is the same, letter by letter |
| `audience` | Always |
| `ask`, `notes` | In the same folder only |

## 8. What is refused

`read` and `rules` refuse a `--seen` that is after today, which is the day of `--today` when that is given. The day itself passes. `read` and `facts` refuse a file name they have read before, unless `--replace` is given. `rules` refuses a file name that belongs to another community. Each ends with exit code 2 and writes nothing.

`check` and `finalize` list every problem at once. `check` never writes. `finalize` writes nothing while there is a problem. Both end with exit code 2 then.

| About | Refused |
|---|---|
| The set | Something read or forgotten after the last `prepare`. A review of another set |
| The file | A changed `run`, `community`, `rules_read` or `thread`. A community or a thread that is missing, unknown or there twice. A field that is missing, or that does not exist |
| A community without rules | Anything in `lines`, `not_said`, `stance` or `why` |
| A line | An `about` or a `says` outside its list. A quote that the rules text does not hold. The same passage twice with the same `about` |
| `not_said` | Something that is none of the four topics. A topic twice. A topic that also stands in a line. One of the four in neither place (`finalize` only) |
| `stance` | A value outside its list. None (`finalize` only). One that the lines do not carry: `closed` without a line on self-promotion that `bars`, `conditions` without a line on one of the four topics that `bars`, `limits` or `asks`, `open` with such a line. A stance without a `why` |
| `skip` | A value outside its list. A skipped thread with anything else filled in |
| A thread | Not reviewed (`finalize` only, and only when it needs a review). A value of `asked`, `state` or `can` outside its list. A field that has to stay empty and is filled. A field that is needed and is empty, once the one before it is filled |
| `state` | `none` when there are answers. `missing` or `partial` when there are none |
| `can` | `yes` when the run has no facts text |
| A quote | See below |
| `cover` | No point with `can` = `yes`. More than six. A point under 3 or over 30 words. A web address, `[user]` or a contact detail in a point. A point that is no text |
| `need`, `gap`, `what`, `why` | More than 200 characters |
| Words in quotation marks | Three or more words between double quotation marks, in one of these lines or in a point, that no stored text of the place holds. For a thread these are its items, the rules of its community and the facts texts. For a community, its rules |

**Where a quote is looked up.** That of `question` in the post and in the comments of `OP`. That of `answer` in the comments of the thread. That of `add` in the facts texts. That of a line in the rules of that community.

**How it is looked up.** Without regard to capitals, white space as one space, curly and straight marks as the same, in whole words. It has to be one passage of one title or one text, of 3 to 40 words. A shorter title or text may be quoted whole. It may not touch `[user]`, an email address or a phone number. The sheets show the passage as it is stored.

When a quote is not found, the message names the word at which the nearest passage parts from it, or the place where the words do stand.

`ask` and `notes` are not checked.

## 9. The status of a thread

The first row that applies gives the status.

| # | Status | Applies when | Group |
|---|---|---|---|
| 1 | `left out` | The thread has a `skip` | not now |
| 2 | `closed to comments` | `closed` is `yes` | not now |
| 3 | `not recent` | `recent` is `no` | not now |
| 4 | `no open question` | `asked` is `no` | not now |
| 5 | `already answered` | `state` is `settled` | not now |
| 6 | `nothing to add` | `can` is `no` | not now |
| 7 | `rules bar it` | The stance of the community is `closed` | not now |
| 8 | `date to check` | `recent` is `not sure` or `not known` | one step away |
| 9 | `rules not read` | The community has no rules text | one step away |
| 10 | `ask the team` | `can` is `ask` | one step away |
| 11 | `ask the moderators` | The stance is `ask` | one step away |
| 12 | `ready, with conditions` | The stance is `conditions` | put forward |
| 13 | `ready` | Everything else | put forward |

`open_steps` names every row from 8 to 11 that applies to a thread that is one step away, so that nobody takes one step and finds the next one after it.

**The order of every list of threads**: the group; then the status, as in the table of `threads.csv` in `deliverables.md`; then fewer answers first; then the shorter quiet time, with unknown last; then the id. There is no score.

## 10. The notes

Only for threads that are put forward or one step away. They hold the quotes and lines of the review, the lines of the community's rules, what the rules are silent on, and three fixed lines on disclosure. No text to post is among them.

The three lines stand under every such thread, whatever the country. That is this tool's choice. `sources.md` has the pages behind them.

## 11. Cautions

They refuse nothing. `04_opportunities.json` gives each with a number:

| n | Said when |
|---|---|
| 1 | The rules of a community were not read |
| 2 | Rules were brought as notes |
| 3 | Rules were seen more than 90 days before today |
| 4 | Threads were seen more than 7 days before today |
| 5 | `recent` is `not sure` or `not known` |
| 6 | Threads were brought in part, or do not say how many comments they had |
| 7 | Threads have comments and no label |
| 8 | Threads have a comment marked `WE` |
| 9 | Threads that are put forward hold the own name already |
| 10 | More than 3 threads of one community are put forward |
| 11 | No facts file was read |
| 12 | No own name was given |
| 13 | A file has no raw copy, was `pasted` or `permitted`, or holds notes |
| 14 | Dates are ages, or were not read |
| 15 | Threads were skipped, or needed no review and were left empty |
| 16 | There are more than 60 threads |
| 17 | Items hold contact details, mentions of users were replaced, or threads were forgotten |
| 18 | The earlier folder has no review or no `threads.csv` |
| 19 | Always: the word lists are English |

## 12. A later run

`changes.csv` has a row for each thread of either set. New and gone comments are told by their ids, so an edited comment is one of each. `rules` compares the rules text of the community in the two runs: `same`, `changed`, `read now, not last time`, `read last time, not now` or `not read`.

A thread that is gone from the set was not brought again. The tool cannot know why.

## 13. Forgetting

**`forget --thread ID`** takes the thread out of `01_store.json`, out of `03_review.json` and out of every older review. It deletes `threads/`, `rules/`, `company/`, `02_found.md` and every file that `finalize` wrote. The id stays in a list, and a later `read` leaves the thread out. `ask` and `notes` of the review are the agent's own words, and are left alone.

**`forget --all-text`** empties every title, text, kept value and unread date, and the texts of the rules and facts. It deletes the three text folders, `02_found.md`, every review, `notes.csv`, `rules.csv`, `04_opportunities.md` and `04_opportunities.json`. In `threads.csv` and `changes.csv` the titles go, and in `communities.csv` the `why`. The ids, the hashes, the dates, the links, the counts and the notes on how a file was got stay. No other command works on the folder after it. It can still be the `--previous` of a later run.

Neither reaches the user's own files, the raw copies or the report that the agent wrote.

## 14. Limits

- The tool finds nothing. What nobody brought, it does not know.
- It cannot see Reddit. It does not know whether a thread was answered, closed or deleted after the look, or whether a rule changed.
- The key lines are typed by a person. No test covers them.
- The script looks up that a passage is there. Whether it carries the judgment is for the agent, and for whoever reads the report.
- A name that stands alone in a text is not seen. Neither is an unusual form of an email address.
- Whether the company's facts are true is not checked.
- Two threads of one community with the same title are taken for one.
- The key lines, the month names, the ages and the placeholders are English.
