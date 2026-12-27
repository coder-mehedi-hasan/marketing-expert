# Method

How the script places, compares and checks. The constants stand at the top of `scripts/social_calendar.py` and are listed at the end. Nearly all of them are rules of thumb: sensible starting points, not findings. The length limits are the exception, and each names its source.

## Placing the posts

The same brief always gives the same slots. They are built in this order:

1. **The regular grid.** Each network gets its posts a week on its weekdays, in blocks of seven days from the first day of the calendar. The weekdays are the ones in the brief. When there are none, they are spread evenly: 1 a week on Tuesday; 2 on Tuesday and Thursday; 3 on Monday, Wednesday and Friday; 4 on Monday, Tuesday, Thursday and Friday; 5 on Monday to Friday; 6 with Saturday; 7 every day. Past results never choose a weekday, because a day that did well may only show what was posted on it. When the even spread differs from the days on which the user posted, a warning says so. A day counts as a habit when it holds at least 10% of the network's posts in the period, and the network has 10 posts or more. Places on a day without posts are taken out and counted.
2. **Posts with a fixed day**, earliest first. The free place on that day is used. If there is none, the nearest free place of the same week moves there. If the week has none, a place is added, and the week is reported as over the number the user can make. A page going live may slide up to 2 days when its day is full. An event, an offer or a day to mark stays on its day, and a full day is reported.
3. **Posts with a range**, in two passes. First every post looks for a free place inside its range, and the narrowest range chooses first, counted in the days that lie inside the calendar. A reminder that fits on one day only must not lose that day to a post that could go elsewhere. Then the posts still without a place take the nearest free one, up to 2 days outside their range. A teaser or reminder never lands on or after its day, and a follow-up never before it. If nothing fits, the post is listed as not placed.
4. **Posts that fall outside the calendar** are listed as left out.
5. **Posts without a day** (pages to share again, ideas, past posts said again) are spread over the weeks. Two posts about the same page stay 14 days apart on one network.
6. **The places left** become posts about the themes. The shares count for the whole calendar: what the items bring is taken off first, and the rest is handed out by the largest remainder. The same theme twice in a row on one network is avoided where that is possible.
7. **Formats** follow the weights of each network, mixed evenly.
8. **The time** is the one in the brief, or none.

| Kind | Post | Days from the date |
|---|---|---|
| `new_page` | launch | 0 |
| | second angle | 3 to 7 after |
| `updated_page` | update | 0 to 3 after |
| `launch` | teaser | 7 to 3 before |
| | reminder | 1 before |
| | day | 0 |
| | follow up | 2 to 5 after |
| `event` | announce | 14 to 8 before |
| | reminder | 2 to 1 before |
| | day | 0 |
| | recap | 1 to 3 after |
| `offer` | open | first day |
| | reminder | the middle, when it runs longer than 7 days |
| | last call | last day |
| `moment` | moment | 0 |
| `evergreen` | reshare | any free place |
| `idea` | idea | any free place |
| `repeat` | repeat | any free place |

## Comparing past posts

- **Seen** is the column impressions, else reach, else views: the first that has a figure for at least 80% of the network's posts. The facts name it.
- **Interactions** are likes, comments, shares and saves, added up from the columns the file fills for at least 80% of its posts. When it has none of them, its own total is used. A post that lacks one of the figures has no sum.
- **Rate** is interactions divided by seen, for posts seen at least 100 times.
- **The measure** follows the goal: `reach` uses seen, `engagement` uses the rate, `clicks` uses clicks. When more than a fifth of the posts have no usable figure for seen, `engagement` uses interactions. When the file cannot give the measure, the next one is used in the order reach, engagement, clicks, and the facts say why.
- **The index** of a post is its result divided by the median of its network in the period. The median is the middle value, so one post that travelled far does not move it.
- **Posts younger than 3 days** on the day of the export count for the pace, not for the results.
- **Themes** are found by the words in the brief. The theme with the most of its words in the post wins. A tie or no hit is "no pillar". Endings such as -s, -ing and -ed are ignored, so "descale" also finds "descaling".
- **A question** is a question mark in the first line.
- **Length** is split into three equal parts for each network. It is judged only when the longest third starts at 1.5 times the end of the shortest third or more. Otherwise the table says "lengths too alike to compare".
- **Every post is accounted for.** The posts in the period are those compared, those too fresh, and those left out because a figure is missing. The facts give all three numbers and name the missing column.

**Findings.** A group is "clearly above" when its median index is 1.25 or more and at least 60% of its posts beat the network's middle post. It is "clearly below" at 0.8 or less and 40% or less. Both need 5 posts in the group and 5 outside it, and 10 posts of the network in the period. Many groups are compared at once, so now and then one will look clear by chance.

**Overlap notes.** For each network, every two clear findings from different kinds of group are compared post by post. When they share 70% of the smaller group or more, both get a note, because the figures cannot tell which one made the difference. A finding on a weekday or part of the day that overlaps with one on content also gets "This may be what was posted, not when". When two such groups point in opposite directions, the note says that neither can be read alone.

**Side by side.** Every table shows the middle index for times seen, interactions, rate and clicks. The finding is made on one of them, marked "compared".

**Worth saying again** are posts from the whole file with an index of 1.5 or more against the whole file, and at least 60 days old on the first day of the calendar.

## Checking the written posts

**Length.** The text is counted with its hashtags. A `max_chars` in the brief goes before the limit in this table.

| Network | Limit | Counted | Where it was read on 2026-12-26 |
|---|---|---|---|
| X | 280, a standard post | Weighted, see below | X's developer page on counting characters, and the configuration file it links to |
| LinkedIn | 3,000 | Characters | LinkedIn's help page on posts |
| Instagram | 2,200, and 30 hashtags | Characters | Meta's developer reference for Instagram media |
| Threads | 500 | Characters, an emoji by its bytes in UTF-8 | Meta's developer page on Threads posts |
| TikTok | 2,200 for a video; for photos 4,000 and a title of 90 | UTF-16 code units | TikTok's reference for its posting API. What the app itself allows was not found |
| YouTube | 5,000 for the description, 100 for the title | Characters | Google's YouTube Data API reference |
| Pinterest | 800 for the description, 100 for the title | Characters | Pinterest's help page on Pin specs |
| Bluesky | 300 | Characters as a reader sees them | Bluesky's published post format |
| Mastodon | 500 | Characters | Mastodon's documentation, as the default |
| Facebook, Google Business Profile | Not checked | | No figure was found on their own pages |

*X.* The text is put into Unicode form NFC. Every link counts 23, every emoji 2. A character in the ranges 0 to 4351, 8192 to 8205, 8208 to 8223 and 8242 to 8247 counts 1, any other 2. This is why Japanese text counts double. Longer posts exist for paying accounts. Their limit was not confirmed, so set `max_chars` if the user has one.

*Emoji and Bluesky.* What an emoji is, is this tool's own test. It is close to what the networks use, and it is not their code. The count for Bluesky is an approximation. A post within 10 of the limit is listed for a check in the app.

**Figures to confirm.** A number in a post is listed when it stands in none of these: the facts of the brief, the title and notes of its item, the item's own date, or the old post it repeats. Numbers up to 12 are not asked about unless they carry a percent or currency sign. The check finds missing figures. It cannot find a figure that is confirmed and used wrongly, or an invented story.

**Text left to fill in.** `finalize` refuses a ready post with a placeholder: `TODO`, `XX%`, "link here", "insert the date here" (insert, then a word such as link, date, name or price, then here), or square or angle brackets around a word such as insert, your, name or date. A real sentence such as "Insert the basket here" passes. Other text in square brackets is listed under "Check before you schedule", because it looks like a note.

**The same words.** Two texts are compared word by word, without links and hashtags. A likeness of 0.9 or more counts as the same.

## The calendar file

`calendar.ics` follows the iCalendar standard (RFC 5545). A post without a time is an all-day entry. A post with a time gets an entry of 15 minutes without a time zone, so it shows the same clock time wherever it is opened. Every entry has a fixed identifier, made from its slot and the day first planned. An app that goes by identifiers can then update an entry when the file is imported again. Not every app does, so a calendar of its own is the safe place for the import.

## Comparing the plan with the month

A planned post and a post in the file are the same when they are on one network, at most 2 days apart, and their words are at least 0.6 alike, or the posted text holds the planned link. The best pairs are joined first, and no post is used twice.

| Outcome | Meaning |
|---|---|
| posted | On its day, with a likeness of 0.9 or more |
| posted, changed | On another day, or in other words |
| not found | Nothing in the file matches. It proves nothing by itself |
| outside the export | The file has no post as early or as late as this one, or there is no file for the network |
| not planned to post | Dropped, or waiting for input |

The index compares with the middle post of the same network over the 90 days up to the last day of the calendar.

## Every constant

| Constant | Value | What it does |
|---|---|---|
| `DEFAULT_WEEKS`, `MAX_WEEKS` | 4, 13 | Length of a calendar |
| `MAX_PLATFORMS`, `MAX_SLOTS` | 8, 400 | Most networks and posts in one calendar |
| `MANY_POSTS` | 120 | Above this a warning suggests fewer weeks at a time |
| `FLEX_DAYS` | 2 | Days a post may stand outside its range |
| `LEAD_DAYS` | 3 | Days a picture must be ready before its post, when the brief is silent |
| `MIN_DAYS_SAME_ITEM` | 14 | Days between two posts about one page |
| `MAX_PER_DAY` | 1 | Posts a day on one network |
| `EVERGREEN` | 8 | Pages taken from a blog audit |
| `EVERGREEN_REST_DAYS` | 60 | Rest of a page that the last calendar shared |
| `MORE_THAN_BEFORE` | 1.5 | Times the past pace that brings a warning |
| `DEFAULT_DAYS` | 90 | Period of past posts |
| `SETTLE_DAYS` | 3 | Days a post collects results before it is compared |
| `MIN_SEEN_FOR_RATE` | 100 | Times seen that a rate needs |
| `KNOWN_SHARE` | 0.8 | Share of posts that must have a figure before its column is used |
| `HABIT_SHARE` | 0.1 | Share of a network's posts that makes a weekday a habit (rule of thumb) |
| `MIN_GROUP`, `MIN_POSTS_PLATFORM` | 5, 10 | Posts that a finding needs |
| `ABOVE_INDEX`, `ABOVE_SHARE` | 1.25, 0.6 | Clearly above |
| `BELOW_INDEX`, `BELOW_SHARE` | 0.8, 0.4 | Clearly below |
| `MIN_LENGTH_SPREAD` | 1.5 | How much longer the longest third must be before length is judged (rule of thumb) |
| `OVERLAP_SHARE` | 0.7 | Shared posts that bring an overlap note |
| `NO_PILLAR_SHARE` | 0.4 | Share of posts without a theme that brings a warning |
| `TOP_SHARE`, `TOP_LEAST`, `TOP_MOST` | 0.1, 3, 10 | Length of the lists of top and low posts |
| `REPEAT_MIN_INDEX`, `REPEAT_MIN_AGE_DAYS`, `REPEAT_MOST` | 1.5, 60, 10 | Posts worth saying again |
| `MIN_NEEDS_WORDS` | 4 | Words that say what is missing |
| `SAME_TEXT` | 0.9 | Likeness of two texts that count as the same |
| `PILLAR_TOLERANCE` | 10 | Points a theme may be off its share |
| `FIGURE_ABOVE` | 12 | Smaller plain numbers are not asked about |
| `NEAR_LIMIT` | 10 | Distance from Bluesky's limit that brings a check |
| `EVENT_MINUTES`, `SUMMARY_LETTERS` | 15, 60 | Entries in the calendar file |
| `MATCH_DAYS`, `MATCH_TEXT` | 2, 0.6 | When a planned and a posted text are the same post |
| `UNPLANNED_INDEX`, `BEST_SHOWN` | 1.5, 5 | Lists of the review |
| `INSTAGRAM_HASHTAGS_WARN` | 5 | Instagram's Help Center was reported to give this number. It was not confirmed, so it only brings a check |

The limits for reading a file (50 MB, 50,000 rows, 500 columns, a header in the first 15 rows) stand in `scripts/postsexport.py`. They keep a wrong file from filling the memory.
