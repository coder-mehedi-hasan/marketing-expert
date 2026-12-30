# Method

How shows are found and read, what is counted, what each label means and what `finalize` checks. "Documented" means that `sources.md` names the page. Everything else is this tool's own choice, and is called that.

## 1. Finding shows

### The searches

One call each, with one second between two calls:

1. Each `--term`: up to 20 feeds. The search matches the title, the author and the owner of a feed.
2. Each `--title`: up to 5 feeds, and only one with exactly this title is taken. Case does not count, and white space is read as one space. With no such feed, "Read this first" lists the titles that came back.
3. Each `--peer`: up to 40 episodes, grouped by show. For each episode the tool notes whether the name stands in the title, in the description, or not in the text that came back. The search also matches person tags and the author and owner of a feed.
4. Each `--me`: the same search. These shows are no candidates. They are evidence that the guest was there already. A show that is not in the run is named in "Read this first".

### The order and the number

- Candidates are taken by rank: the first result of every source in the order given (terms, then titles, then peers), then the second result of every source, and so on. A show that comes up again is skipped, and keeps every source that found it.
- `--max-shows` counts the shows that are read. The user's feeds are read first and count. API candidates fill what is left.
- Shows that could not be read, that are dead in the index or that are left out by language do not count.
- Every feed that was given and every candidate gets an id and a row, also when it was not read. Its `skip` then says why. The user's feeds come first.
- A dead show gets the decision `drop` with the reason `ended`.

### The budget and failures

A run makes 120 calls at most. When they are used up, the rest is "found, not read" and the run goes on with what it has. A repeat after a server error counts as a call. When the API refuses the key, sets a limit or fails before any answer came, the run stops and writes nothing. When that happens later, the run stops asking and keeps what it has. A single request that is not accepted is noted, and the next one is sent.

### Languages

`--lang en` keeps `en`, `en-us` and `en-GB`. A show that states no language is kept and named.

### One show from two sources

A show that was given as a feed and also found by the API is read from the feed, once. It is matched by the address (`url` and `originalUrl`, where `http` and `https` count as one) or by its `podcast:guid`. If that feed could not be read, and the index has the show, its episodes come from the index and a note says so. The same feed given twice is read once.

## 2. Reading a feed

- robots.txt first, once for each host in a command. A 4xx answer other than 429 means that all is allowed. A 429, a server error or no answer means that the feed is not read. Up to five redirects are followed.
- `Crawl-delay` is obeyed up to 30 seconds. Above that the host is not read.
- Up to five redirects, each checked against the robots.txt of its host. A redirect to another host is followed, because feeds move, and noted.
- 401, 403 and 429 mean refused. Another status than 200, or no answer, is an error. A file whose first element is not `rss` is not an RSS feed, whatever type the server gives it.
- At most 8 MB are read. A feed that is longer, or that breaks in the middle, keeps the items that were complete, and says so.
- A file that declares entities is not parsed. This is a safety choice.
- A new address that a feed names for itself is noted and not followed.

**Never read:** `itunes:owner` and what stands in it, `managingEditor`, `webMaster`, the `author` of an item, and the `owner` of `podcast:locked`. The owner's name that the API gives is not stored either.

### Episodes

- Every item with an `enclosure` is an episode. An item without one is only counted.
- The latest are kept, 20 unless `--episodes` says otherwise. The numbers `e01`, `e02` go by date, newest first, over everything stored: items dated after today first, items with no date last, in the order of the feed. Trailers and bonus episodes are numbered too.
- A **full episode** has the type `full` or no type, and is not dated after today. Only these are counted. Trailers, bonus episodes and items dated after today are listed and counted apart.
- A full episode with no date counts for guest signs and for the subject, and not for activity.

### Text

A description becomes lines, one for each block element. In a text with no block element the line breaks are kept. A link is written as its words and its address in angle brackets. At most 8,000 characters of an episode are kept, cut between two words, and the text file says where.

## 3. What is counted

### Dates

Every date is a UTC date. Days are counted between two dates, from `--today`.

| Figure | How |
|---|---|
| Days since | From the latest full episode to today |
| Last 90 days | Full episodes 0 to 90 days before today, both ends included. "or more" is added when every episode read lies in that time and the number of episodes read was the limit |
| Median, shortest and longest gap | Days between the latest 12 full episodes. Two on one day have a gap of 0 |
| Late for its own rhythm | More than 3 times the median gap, and more than 14 days, since the latest episode |

The labels are this tool's choice:

| Status | Latest full episode |
|---|---|
| active | 0 to 60 days ago |
| slow | 61 to 180 days ago |
| silent | 181 days ago or more |
| no dates | No full episode has a date |
| ended | A documented tag says that no more episodes will come (`itunes:complete` with `Yes`, or `complete="true"` on `podcast:updateFrequency`), or the index marks the feed dead. That flag is documented as many failed pulls. Counting a dead feed as ended is this tool's choice |

| Rhythm | Median gap up to |
|---|---|
| daily | 1.5 days |
| several a week | 4.5 days |
| weekly | 10.5 days |
| every two weeks | 21 days |
| monthly | 45 days |
| less than monthly | above that |

With fewer than 3 gaps no rhythm is given.

### Guest signs

For each full episode, up to three signs:

1. **Person tag**: a person whose role is guest. This one is documented. A person with no role is a host. A guest tag of the whole show is no sign for an episode. This is the tool's choice.
2. **Title**: a name candidate stands in one of three places.
3. **Words**: a line of the description holds a phrase such as "my guest", "joined by" or "sat down with". Such a line gives a sign and no name. A line on guests or contact (below) is not searched.

**A name candidate** is two to four words that each begin with a capital letter. Particles such as `de`, `van` and `bin` may stand between them and are not counted. `Dr.`, `Prof.`, `Sir` and `Dame` in front are dropped. Initials, hyphens and apostrophes are allowed, and a possessive `'s` ends the name. A run of five or more such words is no name. A word such as "The", "How", "Episode", "Podcast", a weekday or a month ends a run, and so does a small word such as "on" or "and", also when it has a capital.

**The three places:**

- after a cue: `with`, `w/`, `feat`, `ft`, `featuring`, `guest`, `guests`, `interviewing`, `meets`, `joined by`, `welcomes`. The name runs as far as such words go. "Guest host" is no cue.
- at the start: the whole part before the first `:`, `|`, dash with spaces around it, or the word "on" is the name.
- at the end: the whole part after the last `:`, `|` or dash with spaces, or the whole content of brackets at the end, is the name.

Names joined by "and", "&" or a comma are each a candidate.

**Not counted:** the show's author, each name inside the author field, a tagged host, and the title of the show. A name in the titles of more than half of the full episodes, and of at least 3, is a **repeated name**: likely a host or part of the show's name. It is listed apart.

A line with guest words that stands in more than half of the episodes, and in at least 3, is counted and pointed out, because it may be standing text.

**What the pattern misses:** a title that is only a name, "Ep 12: Ana Berg on pricing", "Pricing | Ana Berg | Lumo Talks", names of one word, names written without capitals. **What it takes wrongly:** two words with capitals that are no person, such as a company after "with". Read the text.

### Subject words

Each term and each `--word`, as a whole word or phrase, without regard to case and with no other forms: `price` does not find `pricing`. Words inside an address do not count. "Subject episodes" are full episodes with any of the words in the title or the text.

### Lines on guests and contact

Searched in the show's description, in every stored episode and in stored pages. Whole phrases, without regard to case. The first list that fits names the line:

| Kind | Examples |
|---|---|
| closed | "not accepting guests", "no unsolicited", "by invitation only", "do not pitch" |
| guest | "be a guest", "guest form", "pitch us", "suggest a guest", "come on the show", "apply to be" |
| contact | "contact us", "get in touch", "write to us", "reach out" |

Each line is kept with the addresses on it and on the next two lines. The same line in many episodes is kept once, with the number of episodes and the newest one. The phrases are looked for in the singular and in the plural.

A closed line can be about something else ("no unsolicited music"), and "as a guest" can be about a hotel. The agent reads the line.

### Audience lines

A line with a digit and one of the words downloads, listeners, subscribers, listens, plays or audience. They are shown as the show's own words. Nothing is worked out from them.

### Already a guest

Episodes that hold a name given with `--me` or `--guest`, in a person tag, the title, the text or a stored page, and episodes that the person search brought.

### The order for reading

Status (active, slow, silent, no dates, ended), then the share of episodes with a guest sign, then the subject episodes, then the title. It is not a score.

## 4. The shows' own sites

- The address is the `link` of the channel. Same rules for robots.txt and redirects as for a feed, with one difference: a redirect to another host ends it, and the address is reported. The bare name and `www.` are one host.
- Pages: the home page, then up to two pages that it links to on the same host: one whose link words or path hold `guest`, `pitch`, `be-on` or `apply`, then one with `contact`, then one with `about` or `faq`. Among links on guests, one that invites comes before one that only holds the word.
- `--page` reads exactly that page. It counts toward the three pages of a site. With `--again` and `--page`, the given page is read first, then the home page and what still fits. Pages given before are read again.
- A page is kept as lines with its navigation and footer. Forms are written as one line with the names of their fields. Search forms and forms with a password are left out. Text in `script`, `style`, `template`, `svg` and `noscript` is left out.
- "Text needs a script": fewer than 50 words, an empty root element of a script application, or a `noscript` text that asks for JavaScript.
- A site that refused the tool is not asked again unless `--again` is given.
- If `--again` can read nothing, the earlier pages stay.

`look` stores what a browser or a person saw, and sends no request. `--seen-in browser` is refused for a site that is closed or refused, and for a single page that is. At most 60,000 characters of a page or a look are kept. `look` does not count pages. That reads and looks together stay at three pages of a site is a rule for the agent.

## 5. What `finalize` checks

It lists every problem at once and writes nothing while there is one. Text is compared without regard to case, with white space as one space, curly quotes as straight ones and all dashes as one. Words may run over the end of a line. The addresses that the tool wrote behind links may be left out of a quote.

It refuses:

1. a file of another run, a missing, unknown or double show, a changed `show`, `title`, `skip`, `run` or `guest`, an unknown or missing field, a field of the wrong type;
2. a show with no decision, a value outside its list, `drop` without a reason, `other` without a note, a drop reason on a show that is not dropped;
3. more than 15 shows to pitch, a missing or double order, an order on a show that is not to be pitched;
4. `pitch` for a show that has ended, with `takes_guests` `no` or `cannot tell`, or with a route that says no;
5. `pitch` without a fit, a fit episode, a guest, a kind of route, an angle or an angle episode. `later` without a fit or `takes_guests`;
6. an episode that does not exist or belongs to another show;
7. a guest whose name the episode does not hold, a guest the feed tags as host, the same guest and episode twice;
8. a host whose name the show's stored text, author field, tags and pages do not hold. Several names may be joined by a comma, "and" or "&", and each is looked for;
9. route words that the named place does not hold, words or an address with no kind or with `none found`, an address that does not stand on the line of the words or on the next two;
10. audience words that the named place does not hold;
11. a number in `fit`, `angle` or `note` that is neither in the show's text nor among its figures, and a figure on the audience, which is a number next to an audience word (below);
12. an angle of more than 300 characters;
13. a carried row that must be read again. Taking the field `read_again` out does not help: it has to be `true`.

**An address** may be written bare, with `mailto:`, or as a full link. It counts when the line holds it in angle brackets, after `mailto:` or in plain text. The scheme, a closing slash and case do not count. For words on a stored page, the address of that page counts too. An empty address is accepted, and brings a caution.

**A number** may be written as `1,200`, `1200`, `20k` or `10.5`. References, ordinals such as 3rd and digits inside a word such as B2B are no numbers. A date must be the date of a stored episode or page. Numbers written as words are not checked, except next to an audience word. The figures of a show include the length of its episodes in minutes, their numbers, and the number of episodes and guests in your row.

**A figure on the audience** is refused in `fit`, `angle` and `note`, even when the show's text holds it. It may stand only in `audience_words`. The tool looks for a number, or a word such as thousands or dozens, next to one of the words downloads, listeners, subscribers, listens, plays or audience. Between the two there may be nothing but a few words from two short lists, which are this tool's choice:

- number first: up to two words such as `of`, `monthly`, `active` or `email`. "1.2 million monthly downloads" is refused.
- audience word first: up to three words such as `of`, `over`, `more than` or `reached`. "An audience of 40,000" is refused.

"The show is about keeping subscribers: 10 of the 20 episodes read hold one of the subject words" is accepted. A colon, a full stop, a semicolon, a bracket or a line break between the two ends the shape. So a figure after a colon, as in "listeners: 40,000", is not caught here. Like every other number it is still held to the show's text and figures. Percent and plus signs belong to the number: "40% of listeners" is refused.

**Not checked by any script:** whether a guest was a guest and not only talked about, whether the show fits, whether the angle is good, whether a quote is fair to its context. That is the agent's work.

A row of a show that was not read is not checked and not used. If one is filled, a caution says so.

### Cautions

They are listed under "Check before you use it" and stop nothing: no route, a general contact, a route without an address, route words without a known cue, a stored line of the show that says no to pitches while the row's route is of another kind, a route older than 365 days, a route from a look or from an earlier run, a page seen in a browser before robots.txt was checked, a show that is slow, silent, undated or late, no guest sign, a guest on an episode with no sign, a show the guest was on, shows not read, empty searches, no language, how many shows carry person tags, a copy in the index that is more than 14 days old, a feed that was cut, and that only the latest episodes were read.

## 6. A later run

- A show is matched by `podcast:guid`, else by its number in the index, else by its address.
- The agent's row is carried over when it had a decision. Its references move to the same episode, found by `guid`, else by title and date. A reference whose episode is no longer among those read is taken out and named.
- Stored pages, open questions and notes are carried over. Pages keep the day they were read.
- `"read_again": false` is set when the status changed, the lines on guests and contact in the feed changed, a reference was taken out, or `routes --again` found a changed page.
- A show that has ended since is set to `drop` with the reason `ended`, and must be read again.
- A show that the index marks dead since the last time is not read, and its row of last time is not carried over. It gets `drop` with the reason `ended`. `since-last.csv` says `not read this time`, and `changes.csv` says that it left the list if it was to be pitched or kept for later.
- A show that could not be read this time gets an empty row. Its old row stays in the earlier folder.
- `since-last.csv` has one row a show. Several changes stand in one cell. "New episodes" are those that the earlier run did not have and that are not older than its latest one.
- `changes.csv` compares the finished rows and has one row for each change.

## 7. Limits

- One index and the feeds the user gives. A show that is in neither is not found.
- The index can be behind. Its documentation does not say that the term search reads descriptions.
- The latest episodes only.
- English cues. For a show in another language the signs and the lines on guests come out too low. The dates, the person tags and the subject words still work.
- Text only: nobody listened, and no transcript is read.
- Three pages of a site. A pitch page that no read page links to is not found.
- No audience figure. No source read for this tool gives the size of a show's audience.
