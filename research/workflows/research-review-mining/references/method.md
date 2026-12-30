# Method

- [How a file is read](#how-a-file-is-read)
- [Which column is what](#which-column-is-what)
- [Values](#values)
- [Text blocks and the raw copy](#text-blocks-and-the-raw-copy)
- [How the set is made](#how-the-set-is-made)
- [The coding](#the-coding)
- [What is refused](#what-is-refused)
- [The counting](#the-counting)
- [The test](#the-test)
- [The findings](#the-findings)
- [A later run](#a-later-run)
- [The limits, and this tool's choices](#the-limits-and-this-tools-choices)

The script reads files and sends no request. It imports no module that could, and a test checks that.

## How a file is read

**The bytes** are read as UTF-8 with or without a byte order mark, as UTF-16 when a mark says so or when every second byte of the first 200 (this tool's choice) is zero, and else as Windows-1252, with a line that says so. A help page of the Play Console hints that its files are UTF-16. A workbook or an archive is refused: save it as CSV.

**The format** comes from `--format`, else from the end of the name (`.csv`, `.tsv`, `.tab`, `.json`), else from the content. Text that begins with `[` or `{` and parses is JSON. Everything else is text.

**CSV and TSV.** The separator is the one of comma, semicolon and tab that the first line with content holds most often outside quotation marks. The header is the first of the first ten rows (this tool's choice) that gives a text column. A cell may hold line breaks. The row number that is stored is the row of the file, header included.

**JSON.** A list of objects, or an object with such a list under `reviews`, `data`, `items`, `results` or `entries`. The keys of a nested object are joined with a dot, so `reviewer` with `displayName` inside becomes `reviewer.displayName`. An object under `attributes` is lifted to the top. Lists inside a review are ignored and named among the headers that were not used.

## Which column is what

These are this tool's own English lists. A header is compared in lower case, with signs read as spaces and a space before each capital that follows a small letter: `createTime`, `Create_time` and `create.time` are the same.

| Kind | Headers |
|---|---|
| Reply, never read | Holds `reply`, `response` or `answer from`. The owner's answer is not the customer's voice |
| Person or address, never stored | Is `name`, `reviewer`, `user`, `customer` or `by`, or holds `reviewer name`, `author`, `nickname`, `display name`, `user name`, `username`, `customer name`, `first name`, `last name`, `full name`, `email`, `e mail`, `phone`, `profile`, `avatar` or `photo`. Or holds one of these as a whole word, also with a figure behind it: `street`, `postcode`, `post code`, `postal code`, `zip`, `zipcode`, `address`, and a word that ends in `address`. So `billing_address` and `Address 2` are left out, and "Was your problem addressed?" is not |
| Text, the first one found | `review text`, `review body`, `review`, `text`, `body`, `comment`, `comments`, `content`, `feedback`, `message` |
| Text, each one found | Begins with `pros`, `cons`, `likes`, `dislikes`, `what do you like` or `what do you dislike` |
| Title | `title`, `review title`, `headline`, `subject` |
| Rating | `rating`, `star rating`, `stars`, `star`, `score`, `overall rating`, `review rating` |
| Date | `review submit date and time`, `date`, `review date`, `created`, `created at`, `create time`, `created date`, `submitted`, `submitted at`, `published`, `published at`, `posted`, `posted at`, `timestamp` |
| Id | `id`, `review id` |
| Link | `link`, `review link`, `url`, `review url`, `permalink` |

- The lists are read from left to right, and the first header that is there wins.
- Each text column becomes one **part** of the review, with its header as the label. With `--text` it is exactly the columns named, in that order.
- A column found by the text lists whose cells hold numbers only, such as a count of likes, is not taken as text.
- That is all the list holds. A column with a town, a country, an employer or a job title is not on it. Such a column is not used unless you name it with `--keep`.
- No option brings in a person, an address or a reply column. When a header misleads, such as "Response" for the answers to a survey, rename it in a copy of the file.
- A column that was not used and whose cells have five or more words in the middle of the range (this tool's choice) is named in `02_found.md`.

## Values

**Text** is stored as the file gives it: line ends as one sign, no NUL, Unicode in the form NFC, no white space at the two ends of a cell. No tag is taken out and no entity is decoded.

**Ratings** are read as a number with a dot or a comma, alone or followed by `/5`, `out of 5`, `star` or `stars`, or as one of the words `ONE` to `FIVE`, which the Business Profile API uses. The number behind the slash has to be the scale of the file. Empty, `STAR_RATING_UNSPECIFIED`, anything else, and a number above the scale or below 0 give no rating. They are counted, and what was written is kept beside it.

**Dates** are read as `2026-11-03` with or without a time, `2026/11/03`, `3 November 2026`, `3 Nov 2026`, `November 3, 2026` and `Nov 3, 2026`. The date is kept as written, with no change of time zone. For `03/04/2026`, also with dots or dashes:

1. A first number above 12 means day first, and a second above 12 means month first.
2. When neither is above 12, `--date-order` decides.
3. Without it, the other dates of the same file decide, when all that can be told agree.
4. Otherwise the date is not read. It is kept as written and counted, and never guessed. Only a date such as 03/03/2026 is the same both ways.

**Long reviews** are cut after 20,000 characters and marked.

## Text blocks and the raw copy

Blocks are separated by a line that holds only three or more `-` or `=`. The header lines of a block are `rating`, `stars`, `date`, `title`, `id`, `link` and each name given with `--keep`. Lines with `reviewer`, `name`, `author`, `by`, `user` and `email` are dropped and counted. The first other line, also an empty one, ends the header. A key that comes a second time ends it too. The rest is the text, without the empty lines at its two ends.

When a line inside the text looks like `name: ...`, the tool names the block, and leaves the text alone. Take the line out and read the file again.

**`--raw`** looks up the title and each line of each block in the untouched copy. A line has to stand there in whole words as one unbroken passage, with white space read as one space, and the lines of a block in the same order. If one does not, nothing of the file is read, and up to ten lines are named (this tool's choice). The raw file is not copied. Its name and its hash are recorded.

The check has four limits. It does not see a line that was left out, and it does not see that two lines of one block came from two reviews. It does not look at the key lines, apart from the words of `title:`. The rating, the date, the id, the link and what `--keep` names are typed by whoever split the text, so read them back from what `read` prints. The order is checked against the whole raw file, so when a line stands twice in the raw copy, a block with its lines in another order can pass.

## How the set is made

For each product, in this order:

1. **Rows without a word** are no reviews to code. With a rating they count in the stars of all rows. Without one they are empty.
2. **The same review twice** is kept once. Two rows are the same when
   - a. they have the same site and the same id, or the same site and the same link; or
   - b. title and text together are the same, in lower case and with white space as one space, and have 8 words or more; or
   - c. that text is shorter, and rating and date are the same on both, or missing on both.

   So when two files hold the same review, the tool keeps it once. The first in the order of reading stays. When rule a joins rows with different texts, the one with the later date stays, or, when one has no date, the one that was read later. `also_in` records where the others stood.
3. **`--since`** leaves out reviews with an earlier date. A review without a readable date stays.
4. **The cap** keeps the newest 150, or `--max-reviews`. Reviews without a date come after those with one.

**The id** is `r-` and ten signs worked out from the name of the product and the text, and from nothing else. The same review has the same id in a later run. Two short reviews with the same text and other dates or stars get `-2`, `-3`, in the order of their dates.

Two things to know about the rules. A link that stands on three or more different texts of one file is the address of a page, not of a review, so it joins nothing. And rule c can join two people who wrote "Great app" with the same stars on the same day. Such reviews carry little, so this tool accepts it.

**Listed for you to decide:**

- Pairs that are possibly the same: the shorter text has 8 words or more, and it is the beginning of the longer one, or 90% of the different words of the two are common to both.
- The same text of 8 words or more under two products.
- Lines worth a look, with one of these: `switched`, `switching`, `moved from`, `moved to`, `migrated`, `replaced`, `used to use`, `came from`, `coming from`, `went back to`, `left for`, `cancelled`, `canceled`, `instead of`, `compared to`, `compared with`, `better than`, `worse than`, `alternative`, `unlike`. A hint, and no finding.
- How many reviews hold the name of each other product, and of each `--also-named`: whole words, without regard to capitals.

**An email address or a phone number inside a text.** `reviews/*.txt` and `01_reviews.json` keep the text as stored. `02_found.md` prints `[address left out]` or `[number left out]` in its place, in the lines worth a look and in the values of kept columns, and names each such review to code under "Read this first". An email address is signs without a space around an `@`, with a dot and letters behind it. A phone number is seven or more digits (this tool's choice) with only spaces, dots, dashes or brackets between them. A date such as 2026-11-03 or 03.11.2026 is none. An order number of seven digits, or two years such as 2019-2023, still looks like one, and a number written in words is not seen.

**Running it again.** `prepare` builds the set from all rows each time. It puts the present `03_coding.json` aside as `03_coding.old-1.json`, `-2` and so on, and carries its coding into the new file. The result files of the earlier set are taken away, because they no longer fit. `finalize` writes them again.

## The coding

A theme is what a point is about. "Support" can be praised in one review and faulted in the next, and both counts stand under one label. If you name themes by judgment ("Bad support"), the two sides cannot be set beside each other.

**One passage, one point.** A comparison that favours the product is not counted as praise as well, and a switch is not either. So the praise and the complaints, which are tested, hold only passages that say good or bad of the product itself. The script refuses two points of a review with the same part, the same words and the same theme, whatever their kinds. The words are compared as quotes are looked up. It allows the same words under two themes. It does not check a quote that lies inside another quote, or the same words once with a theme and once without one: watch for these yourself.

**No reason given.** `theme` may be empty in a switch and in a comparison. The sheets then show `not said`, and the findings W1 and W2 list it among the themes. It is no theme of yours: it does not count among the themes, and the labels "not said" and "not named" are refused in `themes`.

**How a quote is looked up.** In the title and in each part, without regard to capitals, with white space as one space, in NFC, and with curly and straight quotation marks and apostrophes read as the same. It has to begin and end at the border of a word. A dash of another kind is a different sign. When the quote stands in several places, a part that it fills whole comes first, then the title, then the parts in order. What goes into the files is the passage as it is stored.

**How words are counted.** Pieces between white space that hold a letter or a digit. Thai, Japanese and Chinese have no such spaces, so two of their signs count as one word. This is this tool's choice, and a rough one.

## What is refused

`finalize` lists every problem and writes nothing. `check` lists the same, except reviews that are not coded yet. Both end with exit code 2. The figures of the moves, and the findings they name, are tested once every review is coded and right.

| About | What is refused |
|---|---|
| The set | A `read` after the last `prepare`. A fingerprint of another set. A changed `run`, `id` or `product` |
| The file | A field that does not exist. A field that is missing, in the file (`run`, `market`, `themes`, `others`, `reviews`, `moves`, `ask`, `notes`) or in a review (`id`, `product`, `points`, `nothing`, `same_as`), also when it would be empty. A review that is missing, unknown or there twice |
| A review | Not coded (`finalize` only). Points and `nothing` together. `same_as` with anything else. A `nothing` outside `no detail`, `off topic`, `not readable`, `other` |
| `same_as` | An unknown review, the review itself, one of another product, or one that has `same_as` |
| Themes | More than 30. A label that is empty, above 40 characters, there twice, or with ` / `, and the labels `not said` and `not named`. An `about` that is empty or above 200 characters |
| `others` | An entry that is empty, there twice, or the name of a product of the run |
| A point | A `kind` outside its list, a theme that is not in `themes`, an empty theme in a praise, a complaint or a wish, no field `theme` at all, a field that its kind does not have |
| A quote | Not in the review as one passage of one part. Fewer than 3 words, unless it is the whole of its part. More than 40 words. There twice in one part with the same theme. An email address or a phone number, or a piece of one, as described above |
| A comparison | Without `other`, `other_as_written` or a `favours` from its list |
| A switch | Without a `direction` from its list. Only one of `other` and `other_as_written` |
| `other` | Neither a product of the run nor in `others`. The product the review is about |
| `other_as_written` | Not in the review, in whole words |
| Moves | More than ten. An empty `move`, `why` or `first_step`. A `kind` outside `say`, `fix`, `answer`, `ask`. No `rests_on`, or one that does not exist |
| Figures in `move` and `why` | A figure that nothing in `rests_on` has. Not tested: figures in `first_step`, numbers written as words, digits in the name of a product or theme, ordinals such as 2nd, and figures inside a quote that a review holds |
| Quotation marks in `move` and `why` | Three or more words between double marks that no review of the set holds |

A command also stops, with exit code 2, for: a missing file; a file above 50,000,000 bytes or one that cannot be decoded; a bad product name; a role that changed; a second own product; a seventh product; no text column; an option that names a column the file does not have; an option that names a person, an address or a reply; `--how page` without `--allowed-by`; a file name that the product already has, without `--replace`; a line that the raw copy does not hold; `--scale` outside 2 to 100; `--max-reviews` outside 1 to 1,000; a date that is no date; `prepare` with nothing read or nothing to code; a folder with no run in it; a coding file that is no JSON.

## The counting

- **Coded** is the reviews to code, less those with `same_as`.
- **A count** is the number of reviews of a product with at least one point of a kind on a theme. A review counts once there, however many points it has.
- **A share** is that count over the coded reviews, in whole percent, from 20 coded reviews on.
- **Star bands**: low up to 40% of the scale, middle up to 60%, high above. On five stars that is 1 and 2, 3, and 4 and 5. The 40% and the 60% are this tool's choice, and `H1` rests on them. `04_mining.md` prints the bands for the scale of the run.
- **Stars of all rows** count each review once, with those that `--since` or the cap left out, and with rows that hold stars and no words.
- **The mean of the stars** is that of the coded reviews with a rating. It is empty when a product has two scales.
- **A switch** gives one row for each review, origin, goal and theme. When the review names nothing, it reads "not named", and when it gives no reason, the theme reads "not said".

## The test

For the own product, each rival, each theme, and praise and complaints apart: `a` of `n1` coded reviews of the own product and `b` of `n2` of the rival carry the point.

| Mark | When |
|---|---|
| `too few` | `n1` or `n2` is below 20, or `a` and `b` together are below 5 |
| `clear` | Fisher's exact test, two-sided, is below 0.05 |
| `not clear` | The test is not below 0.05 |

The probability of one table with fixed margins is hypergeometric, as the NIST/SEMATECH e-Handbook gives it. The handbook gives the probability of one table only. Which tables are added up is this tool's own choice: every table with the same margins that is not more likely than the one observed. The tolerance of one part in a billion, for tables that are equally likely, is its own choice too. The three example tables of the handbook test the code.

**What to keep in mind:**

- The test assumes two independent random samples. Reviews are neither. The mark sorts large gaps from small ones for sets of this size, and says nothing about all customers.
- The 5% line is a convention.
- Many pairs are tested at once. The report gives the number tested, the number that are clear, and the number tested times 0.05. This is arithmetic: about that many pairs would pass the line on average if no two products differed and the assumptions of the test held. It is no ceiling, and one run can have more. If 40 pairs were tested and 2 are clear, the 2 are no more than that average.
- When the sets cover different periods, the report gives the first and the last date of each. It does so whenever they are not the same, with no threshold. A difference can come from the time as well as from the product.
- No p value is printed or written.

## The findings

| Code | Fires when | Basis |
|---|---|---|
| `D1` | The own product is praised for a theme in a clearly larger share than a rival | Your coding, counted. The test above. The thresholds are this tool's choice |
| `D2` | A rival is praised for it in a clearly larger share | The same |
| `D3` | The own product is faulted for it in a clearly larger share | The same |
| `D4` | A rival is faulted for it in a clearly larger share | The same |
| `W1` | A review tells of a switch to the own product: its own with `to-this`, or a rival's with `from-this` that names it | Your coding, counted |
| `W2` | A review tells of a switch away: its own with `from-this`, or a rival's with `to-this` that names the own product | The same |
| `H1` | At least 3 reviews of the own product with a high rating fault a theme | Your coding and the stars. The 3 is this tool's choice |

A code can stand several times, once for each rival and theme. A move that rests on `D2` rests on all of them. W1 and W2 stand once at most, and one review is enough for them. Without an own product there are no findings.

## A later run

`prepare --previous` carries the coding of every review with the same id, and checks it like any other. It does not carry moves, questions and notes: they belong to the earlier counts.

A review that its writer changed has another text and so another id. It counts as new, and the old one as no longer in the set. When both have the same site and the same id at the source, or the same site and the same link, `since-last.csv` also counts it as changed by its writer. As with duplicates, a link that is the address of a page does not count.

**The columns add up**: `to_code_now` is `carried_over` plus `new` plus `to_code_again`. The last holds reviews that were in the set last time and are in it now, and whose coding could not be carried: they were never coded, or their `same_as` named a review that is no longer in the set. `02_found.md` names each one with its reason, until it is coded. `since-last.csv` compares with the earlier run alone, so it stays the same when you code and run `prepare` again.

"New" means that the review was not in the last set. A review that the cap or `--since` left out last time can be new now.

`changes.csv` matches themes by their label. A theme that was renamed stands there twice, once with each name.

## The limits, and this tool's choices

No page that was read gives a number of reviews that is enough, a number of themes, or a length for a quote. Each of these is this tool's choice, and stands in the script:

| What | Value |
|---|---|
| Products in a run | 6 |
| Letters in the name of a product, so that it fits a table and a file name | 40 |
| Highest rating of a scale | 2 to 100 |
| Rows in which the header is looked for | 10 |
| Bytes that show UTF-16 without a mark | 200 |
| Words from which an unused column looks like text | 5 |
| Words in the only block of a file above which `read` asks whether it is one review | 300 |
| Lines named when the raw copy does not hold them | 10 |
| Signs that count as one word in Thai, Japanese and Chinese | 2 |
| Size of a file, characters kept of one review | 50,000,000 bytes, 20,000 |
| Reviews to code for one product | 150, and 1,000 at most |
| Words from which the same text is the same review | 8 |
| Common words from which two reviews are possibly the same | 90% |
| Different texts on one link from which it is the address of a page | 3 |
| Words below which a review is marked short | 5 |
| Digits from which a run of digits looks like a phone number | 7 |
| Words in a quote | 3 to 40 |
| Themes | 30, with a caution above 20 |
| Characters of a theme's label, and of its `about` line | 40, 200 |
| Moves | 10 |
| Coded reviews for a share, and for a comparison | 20 |
| Reviews on a theme before it is tested | 5 |
| Star bands: low up to, middle up to | 40% and 60% of the scale |
| Tolerance of the two-sided sum | One part in a billion |
| Reviews with a high rating for `H1` | 3 |
| Quotes shown for one theme in `04_mining.md` | 3 |

Two numbers in SKILL.md are a rule of thumb, and the script does not test them: 8 to 20 themes, named after the first 30 reviews. The 5% line of the test is a convention.
