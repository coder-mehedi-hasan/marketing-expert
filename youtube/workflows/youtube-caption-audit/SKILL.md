---
name: youtube-caption-audit
description: Finds which videos on the user's own YouTube channel have no uploaded captions, ranks them so the ones most people watch come first, shows the share with captions by kind of video, totals the minutes still to caption and picks a first batch, then writes a caption report with a plan. Works from the channel through a free YouTube API key, from an existing channel audit file, or from the user's own spreadsheet with no key. Use this whenever someone asks which of their videos need captions or subtitles, wants to make a channel accessible, is planning or pricing caption work, has an accessibility request or deadline, or says "we have hundreds of videos and no idea which ones are captioned", even if they only ask "do our videos have subtitles?".
---

# YouTube caption audit

List the videos on a channel that have no uploaded captions, put the ones where captions would help the most viewers first, and total the minutes of video still to caption. Deliver a caption report, a ranked sheet of videos to caption and a sheet of videos to check.

Deaf and hard-of-hearing viewers rely on captions, and so do people watching with the sound off or in a second language. A team with hundreds of videos rarely knows which ones are missing them, and opening each one to look takes too long. Caption work is done or paid for by the minute, so the order matters: a few videos often hold most of the views.

The audit keeps "no captions" apart from "not known". A video that nobody is sure about goes on a list to check, not on the list to caption, so nobody pays to caption a video that already has them.

## What to collect

Read `youtube-channel-brief.md` from the working folder if it exists.

Then settle on one source. Ask for what is missing, in one message:

1. **Where the list of videos comes from**, one of:
   - **Their channel**: the `@handle` or channel URL. Needs a free API key. This is the best source for public videos, because YouTube itself answers yes or no.
   - **A channel audit they already ran**: the `01_channels.json` from `youtube-competitor-channel-audit`, if it included their own channel. No key and no quota.
   - **Their own list**: a CSV that tracks videos. No key. This is the only source of the three that can compare types of video, such as webinars and demos.
2. **Why they want this now**: a complaint, a policy, a deadline, a budget to plan. It decides what the report leads with.
3. **Any video that must come first** whatever its views, such as a safety video or one in a customer's onboarding.

If no answer comes, carry on with the source you have and list what you assumed under "Open questions" in the report. If there is no source at all, stop and ask for one: there is nothing to audit without it.

## Before you start

Only the `--channel` source needs an API key. Check for it:

```bash
[ -n "$YOUTUBE_API_KEY" ] && echo "key is set" || echo "key is missing"
```

If it is missing, walk the user through `references/api-key-setup.md` (five steps, free, about five minutes), or use one of the other two sources. Never ask them to paste the key into the chat, and never print it or write it to a file.

## The run

Pick a new folder for the run, such as `caption-audit-out`, and pass it as `--out` to both steps. Do not reuse a channel audit's folder: both tools write a `02_analysis.json` and a `03_summary.md`, so the script refuses it.

Run every command from the user's working folder, so the run folder is created where they can find it. `SKILL_DIR` in the commands stands for the folder that holds this SKILL.md: put the full path in its place and keep the quotes, because folder names often contain spaces.

### Step 1: collect

Use one of the three.

**From the channel.** Costs about 9 quota units for 200 videos, out of 10,000 free units a day: 1 to find the channel, then 2 for every 50 videos.

```bash
python3 "SKILL_DIR/scripts/caption_audit.py" collect --channel @theirhandle --max-videos 200 --out caption-audit-out
```

This reads the latest uploads. If the summary says the channel may have older videos, raise `--max-videos` and run it again: old videos are often the ones without captions, and 1,000 videos still cost only about 41 units. If the handle has no direct match, the script looks it up by search, which uses one of the 100 searches YouTube allows a day and can land on the wrong channel. It prints a note when that happens. Confirm the channel's name with the user before going on.

**From a channel audit file.** No quota.

```bash
python3 "SKILL_DIR/scripts/caption_audit.py" collect --from channel-audit-out/01_channels.json --out caption-audit-out
```

It takes the channel marked as the user's own. If none is marked, the script lists the channels in the file: add `--channel-id` with the right one.

**From the user's own list.** No quota.

```bash
python3 "SKILL_DIR/scripts/caption_audit.py" collect --from-csv videos.csv --out caption-audit-out
```

| Column | Needed | What is read |
|---|---|---|
| id or url | yes | A video ID or any YouTube link. A team's own reference also counts, but gets no link |
| status | yes, or see below | published, public or unlisted are audited. draft, private and scheduled are left out and listed. Any other word is left out and listed too, with the word shown |
| captions | no | yes or no (also y, n, true, false, 1, 0). Blank or anything else is "not known" |
| title, type | no | Taken as written. "Webinar" and "webinar" are one type |
| duration | no | `12:34`, `1:02:03`, `12 min`, or a plain number when the header names the unit, such as "Length (min)" |
| views | no | Lifetime views |
| published | no | `2026-03-01` or `Mar 1, 2026`. Needed for views per month. A date like 03/04/2026 is not used, because it can mean two different days |

Columns are found by whole header name, in any letter case. The script prints which columns it read and which it did not. Check that line: if a column that matters was not read, ask the user to rename it.

- With no status column the script stops, because a draft would look like a published video. Ask the user whether every row is published. Add `--assume-published` only when they say yes.
- If lengths are plain numbers and the unit is unclear, the script says so. Ask, then add `--duration-unit minutes` or `--duration-unit seconds`.
- A video on several rows is counted once. If one row says yes and another says no, it is "not known". A blank on one row does not cancel a clear answer on another.
- Ask what "yes" means in their sheet. Some teams write yes when a video only has YouTube's automatic captions. If so, those rows are not evidence of an uploaded track: say it in the report.

Every source writes the same `01_videos.json`.

### Step 2: analyse (no cost)

```bash
python3 "SKILL_DIR/scripts/caption_audit.py" analyze --out caption-audit-out
```

This writes `02_analysis.json`, `03_summary.md`, `caption-gaps.csv` and `caption-to-check.csv`, and prints the summary. Live and upcoming videos are left out.

| Part of the summary | What it tells you |
|---|---|
| Totals | How many videos have captions, have none, or are not known |
| Share with captions | A single figure, or a range when some videos are not known: the lowest if none of those has captions, the highest if all do |
| By form, by length, by type | Which kinds of video are being missed. A kind with fewer than five videos gets counts and no share |
| Minutes still to caption | Total length of the videos with none. Videos of unknown length are counted beside it |
| First batch | The fewest videos that hold at least half of the views of all videos with none |
| Videos with none, ranked | By views per month. By lifetime views when too few videos have a date, and by publish date when no views are known. The summary says which was used |
| Videos to open and check | Every "not known" video, with the reason |
| Left out | Drafts, private videos, live streams and rows that could not be read, with the reason |

### Step 3: read and interpret (your judgment)

Read `03_summary.md` in full, then work through these questions.

1. **Which kind of video is being missed?** Compare the shares by form, length and type. If webinars sit at 10% and tutorials at 90%, the fix is a step in how webinars are published, not only a pile of old videos to caption. Do not compare two ranges that overlap: the unknown videos could reverse the order.
2. **Is the first batch the right one?** Views decide the ranking, and views are not everything. Move a video up when it is about safety, onboarding, a legal matter or an audience known to need captions, and say why. Point out videos in the batch that may need no captions, such as a clip with music and no speech. The script cannot tell.
3. **Is "not known" too large to plan around?** If the range is wide, checking those videos comes before pricing the work.
4. **Do the left-out rows hide real videos?** Look for a status word the script did not know, or a video listed twice with two statuses. Have the user fix the list and run both steps again.

### Step 4: have the user confirm three videos

Before any work is ordered, ask the user to open three of the listed videos in YouTube Studio, go to Subtitles, and confirm that no captions have been added by hand. Automatic captions there are expected and do not count. Pick the first two in the ranking and one from lower down.

If any of the three already has uploaded captions, stop. The source is not reliable for this channel, and the whole list needs checking before money is spent. Do not wait for the answer to write the report: put the three videos in it as the first thing to do.

### Step 5: write the report

Write `caption-audit-report.md` into the run folder, following `references/deliverables.md`. For the plan:

- **Start from YouTube's automatic captions.** Where a video has them, suggest correcting them on the Subtitles page in YouTube Studio instead of typing from nothing. Where a video has none, the text has to come from a transcript or a script.
- **Name what to look for.** Automatic captions usually go wrong on brand and product names, people's names, numbers and technical terms. Build a short list of the user's own terms from the titles and the channel brief, so whoever corrects the captions has the right spellings.
- **Do not state how long the work takes.** Nobody has measured it for this team. Ask them to correct one video from the first batch, time it, divide by its length in minutes, and multiply by the total minutes to caption. Say in the report that this is what you did, and leave the figure blank until they have timed one.
- **Stop the gap growing.** Suggest one step in the publishing routine for new videos, aimed at the kind of video with the lowest share.

If the `youtube-seo-pack` skill is available, mention that it lists caption corrections for a single video from its transcript. It suits the first few videos in the batch.

End by telling the user the number of videos with none, the size of the first batch in videos and minutes, the three videos to open, and where the files are.

## Reading the numbers honestly

These limits belong in the report wherever they affect a conclusion.

- **A yes or no, nothing more.** The audit reads the API's answer or the user's list. It does not watch videos and cannot judge whether captions are accurate.
- **Automatic captions are not reported.** The API field, `contentDetails.caption`, is read here as "an uploaded caption track exists". A video marked "none" may still show automatic captions to viewers. This reading was not confirmed against a live channel, which is one more reason for the three-video check.
- **Languages are not visible.** Listing a video's caption tracks needs the channel owner's sign-in and cannot be done with an API key. Tell the user to check languages on Studio's Subtitles page.
- **A list is only as good as whoever filled it in.** The script cannot tell a careful "no" from a guess.
- **Only public videos are read with an API key.** Unlisted videos need the user's own list.
- **Views per month is lifetime views divided by age.** It is not last month's views. An old hit can rank high after people stopped watching, and a video under a month old is counted as one month old.
- **Views are not need.** They show where the most viewers are, not where the viewers who depend on captions are. YouTube's public numbers do not show that.
- **From a channel audit file**, the answers are as old as that file. The summary gives its date.
- **Short-form is a rule of thumb.** The API does not label Shorts. Videos of 60 seconds or less count, and videos up to three minutes only when tagged #shorts.

## Ground rules

- Never count "not known" as "none", in the report or in a cost.
- Do not give a legal opinion. If the user asks whether they must have captions, say that the rules depend on the country and the organisation, and that a lawyer or accessibility specialist should answer.
- Do not invent a price, a speed or an effect on views.
- Keep the user's key private. Never print it, log it or save it.
- Audit the user's own channel. Only its owner can act on the result.
- State the date of the data and how many videos were read.

## Changing the thresholds

The limits are constants at the top of `scripts/caption_audit.py`, each with a comment. The ones people change are `MIN_TO_COMPARE` (5 videos before a share is shown), `FIRST_BATCH_SHARE` (half of the views) and `LENGTH_BUCKETS`. Say in the report if you changed one.

## References

- `references/deliverables.md`: the structure of the report, with an example.
- `references/api-key-setup.md`: getting a free YouTube Data API key, and what the quota allows.

## Tests

`scripts/test_caption_audit.py` runs both steps against a fake API and invented lists, with no key and no network:

```bash
cd "SKILL_DIR/scripts" && python3 -m unittest test_caption_audit
```
