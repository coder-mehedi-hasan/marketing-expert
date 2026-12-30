# Method

How files are read, how the set is made, what is checked, what is counted, and where the limits are. Every number here is this tool's own choice.

## Contents

1. Reading a file
2. The raw copy
3. The set
4. Carrying over
5. What is refused
6. What is counted
7. Findings
8. Cautions
9. Forgetting
10. Limits

## 1. Reading a file

**The script sends no request.** It reads the file it is given and writes into the run folder.

**Bytes.** UTF-8 with or without a mark, UTF-16 by its mark or by its zero bytes, else Windows-1252, which `read` says. A file over 20,000,000 bytes, a workbook and JSON are refused.

**Format.** `--format`, else the end of the name (`.csv`, `.tsv`, `.tab`), else text.

**Text.** Blocks stand between lines that hold only three or more `-` or `=`. Empty lines at the top of a block are passed over. Then come key lines, `key: value`, without regard to case:

| Key | Also written | What it is |
|---|---|---|
| `title` | | The title of the thread. A block with one is a post and opens a thread. A block without one is a comment on the thread above it |
| `community` | `subreddit`, `sub` | Needed on a post, unless `--community` gives it. On a comment it may stand only when it agrees with the post |
| `date` | `when`, `posted`, `age` | A date or an age |
| `link` | `url` | The address of the thread or the comment |
| `who` | | A label: 1 to 4 capital letters and digits, beginning with a letter |
| `kind` | | `post` or `comment`. It has to agree with the title rule |
| a name given with `--keep` | | Stored as written, apart from mentions of users |

The first other line ends the key lines, also an empty one. So does a key that comes a second time. The rest is the text.

**Lines that name a person** are dropped and counted when they stand among the key lines: `author`, `user`, `username`, `u`, `by`, `name`, `posted by`, `redditor`, `flair`, `user flair`, `profile`, `avatar`, `email`. This holds for a second one too. In the middle of a text such a line is left alone, and `read` prints its place.

**Sheets.** One row is one post or comment. The header is looked for in the first ten rows. Headers are compared without case, `_` and dots.

| Field | Headers that are known |
|---|---|
| Thread title, needed on every row | `thread`, `thread title`, `post title`, `title` |
| Community, needed unless `--community` gives it | `community`, `subreddit`, `sub` |
| Kind | `kind`, `type`, with the values `post`, `submission`, `comment`, `reply` |
| Text | `text`, `body`, `comment`, `comment text`, `content`, `selftext`, `message` |
| Date | `date`, `created`, `created at`, `created utc`, `posted`, `posted at`, `published`, `timestamp`, `age` |
| Link | `link`, `url`, `permalink`, `thread link` |
| Who | `who`, `speaker` |

- The first name in a list that the sheet has is taken. An option such as `--text` names another column.
- A column is never stored when its header is `name`, `user` or `by`, has the word `author` or `redditor` in it, or holds `username`, `user name`, `author name`, `display name`, `nickname`, `email`, `e mail`, `phone`, `profile`, `avatar`, `photo` or `flair`. No option brings one in.
- A thread without a post row gets a post that holds its title only. Without a kind column every row is a comment. A row with an empty kind is a comment too.
- A column that was picked by its name as the kind, and holds other values, is not used. One that was named with `--kind` is refused.

**Values.**

- **Text** is kept as written: line ends as `\n`, no NUL, Unicode in NFC, no white space at the two ends. No tag is taken out and no entity is decoded. A post or comment over 10,000 characters is cut and marked.
- **A mention of a user** is the one thing that is changed: `u/name` and `/u/name` become `[user]` where no letter or digit stands before them, and so does the name in the address of a profile. The same is done in titles, kept values, notes and dates as written.
- **Placeholders.** A block whose whole text reads like `[deleted]`, `[removed]`, `[deleted by user]`, `[removed by moderator]`, `[removed by reddit]`, `Comment deleted by user` or `Comment removed by moderator` is not stored, and is counted. This is the tool's own list. It says nothing about what Reddit shows. The comments below such a post keep their thread.
- **A community** has 2 to 60 letters, digits or `_`, with or without `r/` in front. It keeps the spelling of its first reading, and is compared without regard to case.
- **A link** loses its query string and its fragment. One that is no web address, or leads to a user, is dropped and counted.

**Dates.** `2026-11-03`, with or without a time, `2026/11/03`, `3 November 2026`, `3 Nov 2026`, `November 3, 2026`, `Nov 3, 2026`. In `03/04/2026` the order comes from `--date-order`, else from other dates of the same file that show it, such as `25/04/2026`. Else the date is not read. Or an age, counted back from `--seen`:

| Written | Stored | Precision |
|---|---|---|
| `just now`, `now`, `today`, minutes, hours | the day seen | `day` |
| `yesterday`, `5 days ago`, `5d` | that many days before | `day` |
| `2 weeks ago`, `2w` | seven times that many days before | `week` |
| `3 months ago`, `3mo` | the month, as `2026-09` | `month` |
| `2 years ago`, `2y` | the year, as `2024` | `year` |

`m` is minutes, and `mo` is months. An age in hours can be a day off. What was written is kept beside the date. Anything else is kept as written, not read, and counted. A date is never guessed.

`read` refuses a `--seen` that is after today, which is the day of `--today` when that is given. The day itself passes. A refusal ends with exit code 2 and writes nothing.

**The latest day a date can mean** is the day itself, for a month its last day, for a year the 31st of December. `--since` and the order of the threads use it.

**Hints that `read` prints.** A line of at most 8 words with an age and one of the signs `•`, `·` or `|` may be a byline with a user name. Up to ten are listed. **A name that stands alone is not seen.** Cut it out before the file is read.

## 2. The raw copy

`--raw` takes the untouched copy of a text file that was split by hand. The title and each line of each block must stand in it as one unbroken passage in whole words. White space counts as one space. The lines of a block must stand in the same order. Mentions of users read `[user]` on both sides. When a line is missing, nothing is read, and up to ten lines are named.

It does not check the key lines, whether a line belongs to that block, or whether something was left out. Only the name and the hash of the raw copy are stored.

## 3. The set

`prepare` builds the set from every file, each time it runs:

1. **A thread** is known by its community and its title, without regard to case and spacing. The same thread from two files is one. Two threads of one community with the same title are one too: give one of them a word more in its title. A title in a `notes` file is whatever the note taker wrote.
2. **An item** is a post or a comment. The same comment twice in one thread is kept once. When a post was read twice, the later text stays, but a post with a title only never replaces one with a text.
3. An item without a letter or a digit is dropped. So are threads that were forgotten.
4. `--since` leaves out a thread when the latest day of its post lies before it. A thread without a readable date stays.
5. The newest 100 threads stay (`--max-threads`, 500 at most). Threads without a date come last, in the order read. Of each thread the post and the first comments stay, 100 items in all (`--max-per-thread`, 500 at most).

The paid report's page names the same two figures, up to 100 threads with up to 100 comments each. Taking them as defaults was this tool's own choice.

Everything that is left out is counted.

**Ids.** `t-` and `i-` with 10 hex digits of a SHA-256. They depend on the community, the title and, for a comment, its text. So they stay the same in a later run. A comment that was edited gets a new id.

**Names.** For each watched name the script counts the items, threads and communities that hold it or one of its spellings in whole words. "Fernbooks" is not "Fernbook": give it with `--spelling`.

**The same text in two threads** is listed from 8 words on. You decide with `same_as`.

**Lines worth a look** end in `?` or hold one of these: how do i, how do you, does anyone, anyone know, any recommendations, recommend, looking for, alternative, switched, moved from, moved to, instead of, better than, worse than, worth it, i wish, if only, frustrating, annoying.

**Contact details.** An email address, or 7 digits and more that are no date, stay in `01_items.json` as stored. They read `[address left out]` or `[number left out]` in `threads/` and in everything that is printed, and no quote may hold one.

## 4. Carrying over

**In the same folder.** The coding file is kept as `03_coding.old-1.json`, and its content goes into the new one: the coding of each item that is still in the set, the themes, the others, the audience line, the moves, the questions and the notes.

**From an earlier folder**, with `--previous`: the coding of each item with the same id, a thread's `skip`, the themes, the others and the audience line. No moves, questions or notes.

`since-last.csv` has a row for each community and one for all. `items_now` is `items_carried_over` plus `items_new` plus `items_to_code_again`. `items_last` is `items_carried_over` plus `items_to_code_again` plus `items_gone`. An item has to be coded again when it was never coded last time, when the coding file of the earlier folder is gone, or when its `same_as` names an item that is no longer in the set.

## 5. What is refused

`check` and `finalize` list every problem at once. `check` never writes. `finalize` writes nothing while there is a problem.

| About | Refused |
|---|---|
| The set | Something read or forgotten after the last `prepare`. A coding file of another set |
| The file | A changed `run`, `thread` or `id`. A thread or an item that is missing, unknown or there twice. A field that is missing or does not exist |
| A thread | A `skip` that is not `off topic`, `not readable` or `other`. A skipped thread with something coded in it |
| An item | Not coded (`finalize` only). Points and `nothing` together. `same_as` with anything else. A `nothing` outside its list. A `same_as` that names the item itself, an unknown item, one that has `same_as`, or one of a skipped thread |
| Themes and others | More than 30 themes. A label that is empty, over 40 characters, there twice, or with ` / ` in it. The labels `not said` and `not named`. An `about` line that is empty or over 200 characters. An entry of `others` that is empty, there twice, or a watched name |
| A point | A `kind` outside its list. A theme that is not in `themes`. An empty theme for a problem, a question or a wish. An empty `about` for a praise, a complaint or an advice. An `about` that is neither watched nor in `others` |
| A quote | Not in the item as one passage of its title or its text, in whole words. Under 3 words, unless it is the whole title or text. Over 30 words. The same passage twice with the same theme. An email address, a phone number or a piece of one. `[user]` |
| A move | More than ten. An empty `move`, `why` or `first_step`. A `kind` outside its list. Nothing in `rests_on`, or something that does not exist. A figure in `move` or `why` that nothing it rests on has. Three or more words in double quotation marks that no item of the set holds |

**How a quote is looked up.** Without regard to capitals, white space as one space, curly and straight marks as the same. The outputs get the passage as stored.

**Figures in a move.** The number of coded threads is always allowed. Not tested: figures in `first_step`, numbers written as words, digits inside a name, a theme, a community, an id or a word such as B2B, and ordinals such as 2nd. The figures and the findings a move names are tested once every item is coded and right.

## 6. What is counted

- **Coded threads**: the threads of the set without the skipped ones.
- **Coded items**: the posts and comments of the coded threads, without those that have `same_as`.
- **For a kind and a theme**: the items with at least one such point, each counted once, their threads and their communities.
- **`voices`**: the different pairs of thread and `who` among those items, plus the items without a `who`. A writer who comes back five times in one thread is one voice there. The same person in two threads is two, because nothing links them. Without labels every item is a voice. A line of a note can stand for several comments, so for notes both items and voices are counts of note lines.
- **`share`**: the threads in whole percent of the coded threads, rounded half up. Only from 20 coded threads on.
- **`not said`** stands for an empty theme.
- **For a name**: the count of the word, and beside it the items, threads and communities whose points speak of it, by kind and by theme. The two need not agree: a reply can speak of a name it does not write.
- **For a community**: threads in the set, coded threads, coded items, and each kind and theme.

## 7. Findings

| Code | Fires when |
|---|---|
| `P1` | A theme is a problem in at least 3 threads and 2 communities |
| `Q1` | A theme is a question in at least 3 threads |
| `W1` | A theme is a wish in at least 3 threads |
| `B1`, `B2` | The own name is faulted (B1) or praised (B2) on a theme in at least 2 threads |
| `B3`, `B4` | A rival is faulted (B3) or praised (B4) on a theme in at least 2 threads |
| `R1` | A rival is named in advice in at least 3 threads, all themes together |
| `R2` | The own name is named in advice in at least 1 thread |

A code can stand several times, once for each theme or rival. A move that rests on it rests on all of them. `not said` gives no `P1`, `Q1` or `W1`. The B findings can stand on points without a theme, and the sentence says so. Every finding has the basis "your coding, counted. The threshold is this tool's choice."

## 8. Cautions

They stand under "Check before you use it" and refuse nothing: how the threads were picked, few coded threads, files without a raw copy, the words of `--allowed-by`, notes, ages and unread dates, what `--since` and the caps left out, skipped threads, a community with more than half of the coded threads, themes that rest on one thread, more than 20 themes, more than 600 items, contact details, replaced mentions, the same text counted twice, forgotten threads, a move that names no finding, no moves yet, an earlier folder without counts or coding, and the English word lists.

For each move without a finding code in `rests_on` there is one line:

- "Move N rests on no finding: its counts are below the thresholds of this tool. Read it as a thing to check."
- Where the counts did reach a threshold, the line names the finding and asks you to put its code into `rests_on`.
- Where the tool has no threshold, as for a community, or for praise of a topic word or of an entry of `others`, the line says that.

## 9. Forgetting

**`forget --thread`** takes the thread out of `01_items.json`, `03_coding.json` and every older coding file, and deletes `threads/`, `02_found.md` and every file that `finalize` wrote. The id of the thread stays in a list, so that a later `read` leaves the thread out. An id is a hash and holds no text. An item elsewhere that had `same_as` on an item of the thread has to be coded. Your own words in `moves`, `ask` and `notes` stay, so look there for a passage from the thread.

**`forget --all-text`** deletes `threads/`, `02_found.md`, every coding file, `points.csv`, `moves.csv`, `04_listening.md` and `04_listening.json`. It empties titles, texts, kept values and unread dates in `01_items.json`, and the titles in `threads.csv`. The counts stay, with the dates, the links and the labels of themes and names. The folder then takes no other command, and can still be the `--previous` of a later run.

Neither reaches the user's own files, the raw copy, or the report you wrote. A deleted file may still be in a backup.

## 10. Limits

- The threads were picked by hand. They are no sample of Reddit, of a community, or of customers.
- The script cannot tell whether a file holds what Reddit showed, whether a permission is real, or whether something was deleted on Reddit since.
- Themes and kinds are your reading. Another reader would draw some lines elsewhere.
- A user name that stands alone in a text is not seen.
- Votes are not read. A comment many people agreed with counts like any other.
- The word lists, month names and ages are English.
