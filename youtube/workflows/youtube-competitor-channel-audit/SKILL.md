---
name: youtube-competitor-channel-audit
description: Runs an end-to-end audit of competitor YouTube channels on free data. Reads each channel's latest uploads with the YouTube Data API and reports upload cadence, long and short-form mix, median views, outlier videos, title patterns, video lengths that work, and use of chapters and captions, side by side with the user's own channel, then writes an audit report with moves to make. Use this whenever someone wants to analyse competitors on YouTube, benchmark their channel, see what works in their niche, find rivals' best videos, or asks "what are other channels in our space doing", even if they only name a few channels. Needs a free YouTube API key.
---

# YouTube competitor channel audit

Show what already works in a niche before the user spends on production. Deliver an audit report, a channel summary sheet and a sheet of every video read.

A competitor's public numbers answer practical questions: how often they publish, which of their videos beat their own average and by how much, what lengths and title styles their audience rewards, and what they neglect. The most useful finding is usually the outliers. A video with five times a channel's normal views shows a topic or package that the audience wanted more than usual, which is evidence nobody has to guess at.

Scripts collect and count. You read the results, look at what the outliers have in common, and decide what the user should do about it.

## What to collect

Read `youtube-channel-brief.md` from the working folder if it exists.

Ask for anything missing, in one message:

1. **Competitor channels**: two to five work best, up to eight. Handles (`@name`), channel URLs or channel IDs.
2. **Their own channel**, if they have one, for the comparison.
3. **What they want to learn**, if anything specific: cadence, topics, formats, whether Shorts are worth it.

If the user does not know their competitors, ask what their buyers search for and suggest running `youtube-topic-plan` first: the channels that rank for those searches are the competitors that matter. Competitors on YouTube are whoever the viewer watches instead, which is often not the business rival.

Then check the API key:

```bash
[ -n "$YOUTUBE_API_KEY" ] && echo "key is set" || echo "key is missing"
```

If it is missing, walk the user through `references/api-key-setup.md` (five steps, free, about five minutes). Never ask them to paste the key into the chat, and never print or write it to a file.

## The run

Pick a folder for the run, such as `channel-audit-out`, and pass it as `--out` to both steps. Run every command from the user's working folder, so the run folder is created where they can find it. `SKILL_DIR` in the commands stands for the folder that holds this SKILL.md: put the full path in its place and keep the quotes, because folder names often contain spaces.

### Step 1: collect (about 3 units per channel)

```bash
python3 "SKILL_DIR/scripts/channel_audit.py" collect --channels @rival1 @rival2 @rival3 --own @theirhandle --max-videos 50 --out channel-audit-out
```

For each channel this reads the channel's size and its latest uploads with views, likes, comments, length, publish date, chapters and captions. It writes `01_channels.json`. Leave out `--own` if they have no channel.

Fifty videos per channel suits most audits. Use `--max-videos 150` for channels that publish many Shorts, so enough long videos are included. The cost stays small: about 7 units per channel at 150 videos.

If a channel is reported as not found, check the handle with the user. A plain channel name is looked up by search, which uses one of the 100 searches YouTube allows a day and can match the wrong channel, so prefer the `@handle` or the channel URL.

### Step 2: analyse (no cost)

```bash
python3 "SKILL_DIR/scripts/channel_audit.py" analyze --out channel-audit-out
```

This writes `02_analysis.json`, `03_summary.md`, `channel-summary.csv` and `videos.csv`, and prints the summary. For each channel it reports:

| Measure | What it tells you |
|---|---|
| Uploads per month, days since last upload, longest gap | How consistent the channel is |
| Short-form share | How much of the output is Shorts |
| Median views, long and short | The channel's normal result. Medians are used because a few hits distort averages |
| Long views per subscriber | How much of the audience a normal video reaches. Useful for comparing channels of different sizes |
| Outliers | Every video at three times the channel's median or more, for its own form |
| Views by length | Which video lengths the audience rewards |
| Title patterns | How often each title style is used, and median views with and without it. Read from long videos only when a channel has five or more, since Shorts get views in a different way. Hashtags and episode numbers such as "#23", "Ep 12" or a bare number ending the title are ignored |
| Chapters and manual captions | How much care goes into the listing |
| Latest 10 against the 10 before | Whether the channel is rising or fading. Videos under 30 days old are left out |
| Words in the best-viewed titles | A first hint at winning themes |
| Too new to compare | Videos under seven days old, with their views so far. They are in none of the measures above |
| Videos analysed, and the days they span | How comparable the samples are |

### Step 3: read and interpret (your judgment)

Read `03_summary.md` in full, then work through these questions. The numbers do not answer them alone.

1. **What do the outliers share?** List every outlier across all channels. Group them by topic, by format and by title style. A theme that produces outliers on more than one channel is the strongest signal in the audit. Open a few of the outlier URLs if the titles are not enough to tell what the video is. If you cannot open pages, group from the titles and say that you did. The script does not group by topic: that grouping is your reading of the titles.
2. **What is normal in this niche?** Typical cadence, typical length, the usual split between long and short-form.
3. **What does the audience reward?** Compare views by length and by title pattern. Trust a pattern only when it appears on several channels and each side has enough videos. A ratio built on three videos is an anecdote.
4. **Who is rising and who is fading?** Use the recent-against-earlier ratio and the days since the last upload. The ratio compares lifetime views, so older videos have a head start and a figure a little under 1 is normal. Read it as a sign only when it is far from the other channels' figures. Check the "Too new to compare" list as well: a video already past the channel's median in its first week is the clearest sign of a rise, and no other measure shows it.
5. **What is nobody doing?** Topics missing from every channel, formats nobody uses, chapters or captions everybody skips. Gaps are openings only if viewers want them, so tie each gap to evidence where possible.
6. **Where does the user's channel stand?** Compare cadence, views per subscriber and listing care. Be direct about the distance and specific about what closes it.

Before comparing, look at how many videos each channel has and how many days they span. The latest 50 videos are four months for a daily channel and several years for a monthly one. Compare rates and medians, not totals, and say so in the report when the spans differ widely.

### Step 4: write the report

Write `audit-report.md` into the run folder, following `references/deliverables.md`. Its summary comes first and carries the main findings and the first move. The full list of moves comes after the evidence that supports them. End by telling the user the three most important findings and where the files are.

## Reading the numbers honestly

These limits belong in the report wherever they affect a conclusion.

- **Public data only.** Views, likes, comments, length and dates. Nobody can see a competitor's click-through rate, retention, watch time, revenue or traffic sources. Do not estimate them.
- **Short-form is a rule of thumb.** The API does not label Shorts. Videos of 60 seconds or less are counted as short-form, and videos up to three minutes only when tagged #shorts. Some longer Shorts will be counted as long videos.
- **Views are lifetime totals.** An older video has had longer to collect them. Outliers are judged against the channel's own median, which helps, but check an outlier's age before calling it a recent hit.
- **Videos under seven days old are left out of every measure**, since they are still collecting views: medians, outliers, top videos and title patterns. They are listed on their own under "Too new to compare", so a fast start is not missed.
- **Manual captions only.** The captions figure counts videos with an uploaded caption track. Nearly every video also has automatic captions, which the API does not report here.
- **Correlation, not cause.** Titles with numbers may get more views because list videos suit the audience, not because of the number.
- **Copying is not the lesson.** The aim is to learn what the audience wants, then make the user's own version of it.

## Ground rules

- Keep the user's key private. Never print it, log it or save it.
- Report medians and ranges, not single best cases.
- Do not guess at a competitor's revenue, budget or internal strategy.
- State the date of the run and how many videos were read per channel.

## References

- `references/api-key-setup.md`: getting a free YouTube Data API key, and what the quota allows.
- `references/deliverables.md`: the structure of the audit report.

## Tests

`scripts/test_channel_audit.py` runs both steps against a fake API with no key and no network:

```bash
cd scripts && python3 -m unittest test_channel_audit
```
