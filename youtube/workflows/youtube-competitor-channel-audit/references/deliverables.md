# Deliverables: the audit report

| File | Written by | Purpose |
|---|---|---|
| `audit-report.md` | You | Findings and moves |
| `03_summary.md` | `analyze` step | Every number, per channel |
| `channel-summary.csv` | `analyze` step | One row per channel |
| `videos.csv` | `analyze` step | One row per video read |

Take every number from `02_analysis.json` or `03_summary.md`. Do not retype from memory.

## audit-report.md

```markdown
# YouTube channel audit: [niche or brand]

Run on [date]. Channels: [list]. Videos read: the latest [N] per channel, or the number and the days they span for each channel when these differ.

## Summary
[Four or five sentences. What works in this niche, who is doing it best, where the opening is, and the first move to make.]

## Side by side
| Channel | Subscribers | Uploads/month | Median views, long | Median views, short | Long views per subscriber | Short-form share | Chapters | Manual captions | Outliers |
|---|---|---|---|---|---|---|---|---|---|
[One row per channel. Mark the user's own channel.]

## What works in this niche

### Outlier themes
[The topics, formats or title styles that produced outliers on more than one channel. For each theme: the videos, the channels, how far above normal they ran.]

| Theme | Example videos | Channels | Times channel median |
|---|---|---|---|

### Formats and lengths
[What the views-by-length tables show across channels. Whether short-form earns its place.]

### Titles
[Title patterns that hold up across several channels. Say how many videos each rests on.]

### Cadence
[The normal publishing rhythm, and whether the more consistent channels do better.]

## Channel by channel
[Three to five lines each: what the channel is, what it does well, where it is weak, whether it is rising or fading.]

## Gaps
[What no channel covers or does well, with the evidence that viewers want it. Leave out gaps with no evidence of demand.]

## Where [brand] stands
[The comparison in plain terms: cadence, views per subscriber, chapters and captions, outliers. What is closest to fixable.]

## Moves
1. **[Move]**. Evidence: [numbers]. First step: [action].
2. ...
[Three to five moves, most valuable first.]

## Limits of this audit
- Public data only: no click rates, retention, watch time or revenue.
- Short-form is identified by length, so the split is approximate.
- Views are lifetime totals. Videos under seven days old are left out of every measure and listed separately.
- Title patterns come from long videos only where a channel has enough of them.
- [Any channel that could not be found or had too few videos.]

## Files
- `03_summary.md`: every number for every channel
- `channel-summary.csv`: one row per channel
- `videos.csv`: every video read
```

## Writing notes

- **Lead with the outlier themes.** They are the part the user cannot see by browsing channels.
- **Say how many videos a claim rests on.** "Titles with a number ran 1.8 times the median, across 22 videos on three channels" is a finding. "Numbers in titles work" is not.
- **Write moves as actions.** "Publish one comparison video a month: comparisons produced four of the nine outliers" can be acted on. "Improve content strategy" cannot.
- **Tie each move to evidence** from the audit and give a first step that can be started this week.
- **Do not pad the gaps section.** One gap with evidence is worth more than five guesses.
- **When the user has no channel yet**, replace "Where [brand] stands" with "Where to start": the cadence, length and themes a new channel in this niche should begin with.

## What a good move looks like

Illustrative, with invented numbers:

> **Make the three "mistakes" videos first.** Evidence: videos framed around a common mistake are 5 of the 11 outliers, on three of the four channels, at 3.2 to 9.5 times each channel's median. None of the four channels has made one about mixing for small rooms. First step: list the ten mistakes your support team hears most and pick the three with the clearest before and after.
