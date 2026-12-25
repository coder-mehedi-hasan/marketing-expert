# Deliverables: structure and example

Two files are written by hand at the end of a run. The two sheets are written by the score step.

| File | Written by | Purpose |
|---|---|---|
| `topic-plan-report.md` | You | The full write-up |
| `topic-briefs.md` | You | Up to ten video briefs |
| `search-sheet.csv` | `score` step | One row per topic, every measure |
| `videos-sheet.csv` | `score` step | One row per top-10 video, with the judgment |

Take every number from `05_scores.json`. Do not retype from memory and do not round in ways that change the ranking.

## topic-plan-report.md

```markdown
# YouTube topic plan: [brand]

Run on [date]. Market: [country], [language]. Seeds: [seed 1], [seed 2], [seed 3].
[N] searches collected, [N] kept as a fit, [N] read, grouped into [N] topics.

## Summary
[Three to five sentences. Where the demand is, where the openings are, and the first three videos to make.]

## The top topics
| # | Topic | On-topic views/month | Open places | Small channels | Format | Move |
|---|---|---|---|---|---|---|
[Up to ten rows from the scores.]

## What people search
[One short paragraph per seed: the kinds of searches YouTube suggests, the patterns in them (tools named, levels, problems), and what was set aside and why.]

## Who ranks today
[Which channels appear most across the searches, how large they are, how old their ranking videos are, and what formats lead. Name the three or four channels that matter.]

## Where [brand] stands
[The searches the channel already ranks for, with rank. Or: the channel does not rank in the top 20 for any of the searches read.]

## How topics were chosen
[The measures in one paragraph each: demand, open places, small channels, fit. The weights. Any topic moved by judgment: the script's position, your position and why. Any topic flagged low demand.]

## Limits of this plan
- Views per month is lifetime views divided by age, not current monthly views.
- YouTube publishes no search volumes. Demand here means views of ranking videos.
- Results are for [country] on [date] and change over time.
- [Any searches not read, because quota ran out or because more were chosen than the search step reads.]
- Gaps are read from titles, descriptions, ages and comments. The videos were not watched.

## Files
- `topic-briefs.md`: briefs for the top [N] topics
- `search-sheet.csv`: every topic with all measures
- `videos-sheet.csv`: every top-10 video judged
```

## topic-briefs.md

One brief per topic, in priority order.

```markdown
# Video briefs: [brand]

## 1. [Working title]

- **Search it answers**: [query]. Also covers: [variants].
- **Move**: [new video / update / remake], because [reason from the data].
- **Why now**: [on-topic views per month], [open places] of 10 places open, [small channels] held by small channels.

**What ranks now**
[Two or three sentences: the leading video, its age and format, and what the top results have in common. "Leading video" means the on-topic video with the most views a month, which is the `leader_` columns in the sheet. Give its search position too, since it is not always first.]

**The gap**
[What the ranking videos likely miss, get wrong or leave out of date, and what that rests on: off-topic and stale places, titles and descriptions, the comments. Name one or two videos to watch to confirm it.]

**What viewers ask** (from comments)
- [Question or complaint, in their words]
- ...

**Make this**
- Format: [format]. Length: [suggested length].
- Must cover: [three to five points, including the gap].
- Open with: [the result or problem to show in the first five seconds].
- Thumbnail idea: [one line].

**First step**
[One concrete action that can be done today, such as "record the screen for the three settings" or "pull the before and after audio".]
```

## A filled example

This example is illustrative. The numbers are invented to show the shape and do not come from a real run.

```markdown
## 1. How to Remove Echo From Podcast Audio (Free)

- **Search it answers**: remove echo from podcast. Also covers: fix echo in audio, podcast sounds echoey.
- **Move**: new video, because the channel does not rank in the top 20.
- **Why now**: 11,800 on-topic views a month, 5 of 10 places open, 2 held by small channels.

**What ranks now**
The leading video is a six-minute tutorial from a large audio channel, published 33 months ago in an older version of the software. Three of the top ten are over two years old and two are about room acoustics, not editing.

**The gap**
No ranking video shows the fix in the current version of the free editors. None plays a before and after. Two top results are not about fixing a recording at all.

**What viewers ask** (from comments)
- "How do I do this in Audacity?"
- "The menu in the video is not there any more"
- "Does this work on a recording that is already finished?"

**Make this**
- Format: tutorial. Length: 5 to 8 minutes.
- Must cover: the fix in the current free editors, a before and after you can hear, what to do when the recording is already finished, how to stop echo at the source.
- Open with: ten seconds of echoey audio, then the same clip fixed.
- Thumbnail idea: a waveform split in two, messy on the left and clean on the right.

**First step**
Record one deliberately echoey clip to use as the "before" in the video and the thumbnail.
```

## Writing notes

- Lead the report with the answer: the first three videos to make.
- Keep each brief to one screen. A brief is a starting point for a script, not the script.
- Quote viewers' words from the comments exactly where they are useful, and never invent a comment.
- If the comments step was skipped, leave out the "What viewers ask" section instead of guessing.
- When a topic's move is "keep", say so in the report and leave it out of the briefs.
