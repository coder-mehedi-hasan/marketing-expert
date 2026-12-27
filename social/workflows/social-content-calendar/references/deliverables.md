# Deliverables

## The run folder

| File | Made by | Who it is for |
|---|---|---|
| `social-calendar.md` | You | The person who decides |
| `calendar.csv` | `finalize` | Whoever posts, or their scheduler |
| `assets.csv` | `finalize` | Whoever makes the pictures and videos |
| `calendar.ics` | `finalize` | Anyone who wants the posts in a calendar app |
| `04_summary.md`, `04_calendar.json` | `finalize` | You, as the source for the report |
| `01_brief.template.json` | `brief` | You. Copy it to `01_brief.json` and fill it in with the user |
| `02_facts.md`, `02_learn.json`, `posts.csv` | `learn` | You, and anyone who wants to check a finding |
| `03_slots.md`, `03_slots.json` | `slots` | You, before you write |
| `03_calendar.template.json` | `slots` | You. Copy it to `03_calendar.json` and write the posts |
| `05_review.md`, `05_review.json`, `review.csv` | `review` | You and the user, after the month |

The sheets open in any spreadsheet program. A script should read them as `utf-8-sig`. Text that begins with `=`, `+`, `-` or `@` gets an apostrophe in front, so that it cannot run as a formula. When a post begins that way, the summary says so: take the apostrophe out when you copy the text.

A scheduler has its own import format, and this tool does not know it. The columns of `calendar.csv` can be renamed or copied by hand.

## social-calendar.md

Take every number from `04_summary.md` and `02_facts.md`. Leave out a section that has nothing in it, apart from the last three.

```markdown
# Social calendar: [first day] to [last day]

[n] posts on [networks]: [n] ready, [n] waiting for you. Nothing was posted or scheduled.

## Do first
[Three at most.]
1. **[Action]** by [day]. [Why, in one sentence.]

## The month at a glance

| Network | Week 1 | Week 2 | Week 3 | Week 4 | All |
|---|---|---|---|---|---|

| Theme | Posts | Share | Wanted |
|---|---|---|---|

[One or two sentences on what the month is built around, and on any theme that is off its share and why.]

## What your past posts show
[Only with past posts. The clear findings with their counts. A finding with an overlap note is one finding with two possible causes.]
- [Network]: [finding], from [n] posts against [n] others.

My reading: [what the top posts have in common, marked as your own view.]
What was changed in the plan because of it: [one line, or "nothing".]

## Week by week

### Week 1, [first day] to [last day]

| Day | Network | Format | Theme | What it is about |
|---|---|---|---|---|

[For a post without an item, give its idea in a few words, such as "how to store beans". Not its role, such as "original".]

**[Weekday, date]: [network], [format]** ([slot], [theme], [role])

> [The post text, in full, with its hashtags.]

Link: [address, or "to come"]. First comment: [text]. Picture or video: [one line]. Alt text: [one line].
[For a post that waits: "Waiting for: ..."]

## Pictures and videos to make

| Ready by | What | For |
|---|---|---|

## Needs your input
- [Slot, day, network]: [what is missing, and from whom.]

## Check before you schedule
- [Each line of that section in 04_summary.md that is still open, in plain words.]

## Limits
- This plan rests on [the past posts of ... / no past posts]. It has no figures from other accounts and does not know the best hour.
- [Networks whose length was not checked.]
- [Warnings of learn that limit what can be said.]

## Open questions
- [What you assumed, and what the user has not answered.]

## Next look
On or after [review day], export the posts of the month again and compare them with this plan.
```

For a long month the full posts can make the report hard to read. Keep the tables in it, and point to `calendar.csv` for the texts, if the user prefers that.

## After the month

There is no template for the review, because `05_review.md` can be read as it is. Tell the user in a few sentences: how many planned posts went out, what did better than usual and what did worse, which unplanned post did well, and the one thing to change next month. Then start the next calendar.

## Columns

**calendar.csv**, one row for each post, dropped ones last:

| Column | Meaning |
|---|---|
| `date`, `weekday`, `time`, `week` | When. `time` is empty unless the user chose one |
| `platform`, `format`, `pillar`, `role` | Where, what kind, which theme, which job: `launch`, `reminder`, `reshare`, `idea`, `original` and so on |
| `status` | `ready`, `needs_input` or `drop` |
| `item`, `item_title` | What it is about |
| `title` | For YouTube, Pinterest and photo posts on TikTok |
| `post_text` | The text as it goes out, with the hashtags |
| `link`, `link_pending`, `first_comment` | The address, whether it is still to come, and the first comment |
| `hashtags` | The hashtags alone. They are in `post_text` already |
| `asset_id`, `asset`, `alt_text` | The picture or video, and what it shows |
| `chars`, `max_chars` | The count of the text and the limit it was checked against. Empty when none is known |
| `promo`, `needs`, `note` | Whether it sells, what is missing, and your remarks |
| `slot` | Its number. `x001` is a post that was added |

**assets.csv**, one row for each thing to make: `asset_id`, `format`, `asset`, `alt_text`, `first_used`, `due` (the first use minus the days ahead), `posts` (how many use it), `platforms`, `slots`.

**posts.csv**, one row for each past post: its number, network, date and time, format and theme, the figures as they stand in the file, then what was worked out from them. `seen_from` and `interactions_from` name the columns that were used. `index` compares with the middle post of the period, and `index_all` with the whole file. `in_period` and `settled` say whether the post was compared.

**review.csv**, one row for each planned post and then the unplanned ones: `slot`, `platform`, `planned_date`, `status`, `what_changed`, `posted_date`, `format`, `pillar`, `role`, `item_title`, `first_line` (as planned), `similarity` (0 to 1), `seen`, `interactions`, `rate`, `clicks`, `index`, `post_first_line` (as posted), `permalink`.
