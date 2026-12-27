# Getting a file of past posts

`learn` and `review` read files the user already has or can download. The tool never signs in anywhere, and you should not ask for a login. The user downloads the file and gives you its path.

## Where to look

The paths below are what each network's own help pages said on 2026-12-26. Menus change. If a path does not fit, look for the word "Export" in the insights or analytics screen.

| Network | What its help page says | What to know |
|---|---|---|
| Facebook and Instagram | In Meta Business Suite, Insights has an Export drop-down. The Content tab is a table of results for each piece of content | You need permission to see the insights of the Page or profile |
| LinkedIn Page | Admin view, Analytics, the Content tab, Export, then choose a timeframe | You must be an admin of the Page. The file is XLS, the old Excel format: see "When the file cannot be read" |
| LinkedIn personal profile | Analytics on the profile, Content analytics, Export | An XLSX file. The table of post performance can be exported as CSV on a computer, and LinkedIn says this is being rolled out gradually |
| TikTok | TikTok Studio on the web, the Analytics tab, download | Up to 365 days in one download |
| YouTube | YouTube Studio, a report in Advanced Mode, "Export current view" | A download holds at most 500 rows |
| Pinterest | Analytics Overview, set the filters, Export at the top right | A CSV. A business account is needed |
| Threads | Insights are shown at threads.com on a computer | The help pages that were read describe no export |
| Google Business Profile | A performance report can be downloaded | It covers the profile as a whole, not single posts, so it is no use here |
| Mastodon, Bluesky | The account's own posts can be downloaded | These files hold no results |
| X | No help page of X that describes an export was found on 2026-12-26 | If the analytics screen shows an export, use it. If not, keep a sheet by hand |

The help pages do not list the column names of their files, and some do not say what kind of file it is. Open the file and look: it should have **one row for each post**. A file with one row for each day is a different report.

Two tips:

- Take at least 90 days, and more if the network allows. Posts from the whole file can be offered for saying again.
- Write down the day on which you downloaded it, and pass it as `--exported`.

## A sheet kept by hand

For a network without an export, a small sheet does the job: one row for each post, with the figures that the network shows on the screen. Save it as CSV or XLSX.

```
Date,Network,Text,Views,Likes,Comments
2026-12-01,threads,"Which grinder did you start with?",640,31,12
2026-12-04,threads,"Two parcels left the shop today.",410,9,1
```

Write dates as 2026-12-01, and no question about day and month can arise. Leave a cell empty when a figure is not known. Do not write 0.

One sheet can hold several networks when it has a column that names them. Pass it without a name in front: `--posts my-sheet.csv`. A file with one network and no such column needs the name: `--posts threads=my-sheet.csv`.

## What the reader needs

| It takes | It refuses |
|---|---|
| CSV and TSV, with comma, semicolon or tab, in the usual encodings | The old Excel format (XLS) |
| XLSX, the first sheet or the one named with `--sheet` | A web page saved under an Excel name |
| A header in one of the first 15 rows, with a date and at least one more known column | A file without such a header |
| Up to 50 MB and 50,000 rows | More than that |

The kind of file is read from its content, not from its name.

**Fields.** `date`, `text`, `permalink`, `format`, `platform`, `id`, `impressions`, `reach`, `views`, `likes`, `comments`, `shares`, `saves`, `clicks`, `engagements` and `follows`. Columns are matched by the words in their headers: "Reactions" is read as likes, "Reposts" as shares. A rate or a percentage is never read as a count.

**Counts.** `1,234`, `1.2K` and `3.4M` are understood. An empty cell, a dash or `n/a` means unknown, and stays unknown.

**Rows without a date** are left out and counted. A line of totals at the end is the usual case.

## Checking the columns, and `--map`

The matching is a guess. The step prints which header was used for each field, which ones also fitted, and which columns were ignored. Compare that with the file. To choose a column yourself:

```bash
python3 "SKILL_DIR/scripts/social_calendar.py" learn --out social-january --posts linkedin=linkedin.xlsx --map linkedin.date="Created date" --map linkedin.likes="Reactions"
```

Without the name in front, as in `--map date="Posted on"`, the choice holds for every file.

## Day first or month first

`03/04/2026` is 3 April for some people and 4 March for others. When one date in the file has a number above 12, that settles it for the whole file. When none does, the script stops and asks for `--date-order dmy` (day first) or `mdy` (month first). Ask the user when the first post in the file went out. A wrong guess here would move every post to another day, and every finding about weekdays would be false.

## When the file cannot be read

- **"The old Excel format"**: open the file in any spreadsheet program, save it as XLSX or CSV, and pass the new file. This is needed for the export of a LinkedIn Page.
- **"No header row was found"**: open the file and look for the row with the column names. Name the columns with `--map`, or delete what stands above them in a copy.
- **"Does not say which network"**: put the name in front of the file, such as `linkedin=posts.csv`.
- **No figures at all**: the file is a list of posts without results. Pace and mix are still counted.
