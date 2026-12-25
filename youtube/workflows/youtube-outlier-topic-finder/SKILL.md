---
name: youtube-outlier-topic-finder
description: Finds video topics worth testing by reading recent uploads from 5 to 15 smaller YouTube channels, measuring each video against its own channel's usual views, and ranking the topics that stood out on two or more channels. Delivers a report with ranked topics, the videos behind each one, a watch list, and a fresh question for the user's own viewers. Use this whenever someone asks what to film next, wants video ideas backed by evidence, asks about outlier videos, breakout videos or "what is working right now" in a niche, wants to know which topics are taking off on small channels, or has a list of channels and wants ideas from them, even if they never say the word outlier. Needs a free YouTube API key, or the data file from an earlier channel audit.
---

# YouTube outlier topic finder

Find topics that recently did far better than usual on two or more small channels the user's viewers also watch. Deliver a report of ranked topics, a watch list, and sheets of every topic and standout video.

Raw view counts mostly show how big a channel is. A video with 9,000 views is a poor day for one channel and the best month of the year for another. So every video here is measured against its own channel's normal result. One hit on one channel can come from luck, a share by someone famous or a good thumbnail. When the same viewer problem stands out on several unconnected channels, those explanations get weaker and the topic is worth a test.

The script collects, counts and ranks. You help choose the channels, decide which videos solve the same problem, and judge what the result means for this user.

## What to collect

Read `youtube-channel-brief.md` from the working folder if it exists. It names the viewer, the promise and the pillars, which you need for labelling and for the report.

Ask for anything missing, in one message:

1. **Who the viewer is** and what they are trying to get done.
2. **5 to 15 smaller channels those viewers also watch.** Handles (`@name`), channel URLs or channel IDs. If the user has none, see "Choosing the channels" below.
3. **Long videos or Shorts.** One run reads one form, because the two get views in different ways. The default is long.
4. **The user's own recent topics**, so the report does not suggest what they just made.
5. **An earlier `youtube-competitor-channel-audit` run**, if there is one. Its `01_channels.json` can be reused at no cost.

If something is still missing, ask once. If no answer comes, carry on and list what you assumed under "Open questions" in the report.

### Choosing the channels

The choice of channels decides the quality of the result. Look for channels with 1,000 to 100,000 subscribers that serve the same viewer and have at least 10 uploads of the chosen form between 14 and 90 days old. That is about one a week. Channels owned by the same company or person count as one voice, so take only one of them.

Ways to find them at no quota cost:

- In YouTube Studio, the Audience tab can show channels the user's viewers watch. It appears only when the channel has enough viewers.
- In a private browser window, open two or three of the user's videos, or videos their viewers like, and note the small channels suggested beside them.
- Search YouTube by hand for three questions the viewer would type, limit the results to recent uploads, and note the small channels.
- Ask five viewers or customers what else they watch.
- Open `videos-sheet.csv` from an earlier `youtube-topic-plan` run. It lists the channels that rank, with their subscriber counts.

If the user wants you to look for channels through the YouTube API instead, tell them first that YouTube allows 100 `search` requests a day. This script has no search step, because finding channels by hand is free and gives better matches.

Choose channels for who watches them, not because one of their videos went big. A list built from known hits will return those hits, and the result will look stronger than it is.

## Before you start

Skip this check when reusing a file from an earlier run. Otherwise check the API key:

```bash
[ -n "$YOUTUBE_API_KEY" ] && echo "key is set" || echo "key is missing"
```

If it is missing, walk the user through `references/api-key-setup.md` (five steps, free, about five minutes). Never ask them to paste the key into the chat, and never print it or write it to a file.

## The run

Pick a folder for the run, such as `outlier-topics-out`, and pass it as `--out` to every step. Use a new folder for each run, and separate folders for long videos and Shorts, so results do not mix.

Run every command from the user's working folder, so the run folder is created where they can find it. `SKILL_DIR` in the commands stands for the folder that holds this SKILL.md: put the full path in its place and keep the quotes, because folder names often contain spaces.

### Step 1: collect (about 3 units per channel)

Ten channels cost about 30 units of the 10,000 a day.

```bash
python3 "SKILL_DIR/scripts/outlier_topics.py" collect --channels @one @two @three @four @five --max-videos 50 --out outlier-topics-out
```

To reuse an earlier channel audit instead, at no cost:

```bash
python3 "SKILL_DIR/scripts/outlier_topics.py" collect --from channel-audit-out/01_channels.json --out outlier-topics-out
```

This writes `01_channels.json`: each channel with its latest uploads and their public numbers.

- **Handles that are not found** are reported and skipped. Check the spelling with the user.
- **A plain name with spaces, or an old `/c/` URL,** has no direct lookup. The script searches for it, which uses one of the day's 100 searches and can match the wrong channel. It prints the match so you can check it. Prefer the `@handle`.
- **If the quota runs out,** the finished channels are kept and the rest are listed. Carry on with those if there are at least five, or collect again tomorrow.
- **Channels that upload more than about four times a week** need `--max-videos 100` or more to cover 90 days. This adds 2 units per channel for each extra 50 videos. The score step names the channels this affects.
- **A reused file** holds the views from the day it was collected. Ages are counted from that day. If the file is more than two weeks old, collecting again is worth 3 units a channel.

### Step 2: score (no cost)

```bash
python3 "SKILL_DIR/scripts/outlier_topics.py" score --out outlier-topics-out
```

A video qualifies when it has the chosen form, is not live or upcoming, shows a view count, and was 14 to 90 days old when collected. The channel's **usual views** are the median of its qualifying videos. Each video's **multiple** is its views divided by that median. A **standout** has a multiple of 3 or more, the same line the channel audit draws.

| Option | Default | When to change it |
|---|---|---|
| `--form` | `long` | `short` for a Shorts run |
| `--min-subs`, `--max-subs` | 1000, 100000 | Raise the maximum in a niche where even small channels are large |
| `--include-hidden` | off | Keep a channel that hides its count, when the user knows it is small |
| `--min-age`, `--max-age` | 14, 90 | Raise the maximum to 180 for channels that publish twice a month |
| `--min-videos` | 10 | Lowering it makes the medians noisier. Say so in the report |
| `--multiple` | 3 | Raise it when there are too many standouts to label with care. Lower it to 2.5 when fewer than ten videos stand out across all channels, and say so in the report |

The defaults are constants at the top of the script. They are working choices, not YouTube rules. Put any change in the report.

This writes `02_scores.json`, with every qualifying video and every channel and video left out with its reason, and `03_topics.template.json`, with one row per standout. Read the printed table before going on:

- **Fewer than five channels scored**: agreement between channels means little. Add channels, or widen a limit and say so.
- **A channel where a large share of videos stand out**: its results swing widely, so a high multiple there is less surprising. The share is printed for each channel.

### Step 3: label each standout (your judgment)

Copy `03_topics.template.json` to `03_topics.json`. In every row, fill either `topic` or `exclude`, never both. Read `references/worked-cases.md` before the first labels.

**`topic`: the problem the video solves for a viewer**, in three to eight plain words, such as "sourdough comes out dense".

- Label by the problem, not by words in the title. "I was wrong about hydration" and "Why your loaf is a brick" may be the same topic. Two videos with "sourdough" in the title may not be.
- Write exactly the same label for the same problem. The script ignores case, spacing and punctuation, but it does not know that "dense loaf" and "heavy bread" are the same.
- Do not force a match. If you need a wider label to make two videos fit, they are two topics. A label is narrow enough when one video could answer it. "Baking" would match everything and tell the user nothing.
- Label every row before looking at which channels agree. Deciding afterwards makes it easy to find the pattern you hoped for.
- If the title and description do not show what the video is about, open its URL. If you cannot open pages, label from what you have and name the doubtful rows in the report.

**`exclude`: a short reason**, when the views say nothing about the topic:

- **Paid ad**: the video ran as an advert, so its views were bought. The API does not show this. Signs are very high views with almost no likes or comments, or a video that is itself a product advert. `01_channels.json` holds likes and comments. Write "looks like a paid ad", since you cannot confirm it.
- **Re-upload**: a repeat of an older video, or another creator's video.
- **Off-niche**: the video serves a different viewer, such as a personal announcement or a giveaway.

Do not exclude a video because its topic is dull or does not suit the user. That belongs in the report, where they can see it.

### Step 4: rank (no cost)

```bash
python3 "SKILL_DIR/scripts/outlier_topics.py" rank --out outlier-topics-out
```

If a row is unfilled, missing or names a video that is not a standout, the script lists every problem and ranks nothing. Fix `03_topics.json` and run it again.

A topic that stood out on two or more channels is ranked: most channels first, then the higher median multiple, then more standout videos. Each channel counts once per topic. A channel with several standouts on a topic gives one figure, the median of their multiples, and the topic's median multiple is taken across channels. A topic on one channel stays on the watch list, however many videos it has there.

This writes `04_ranked.json`, `topics.csv` and `standouts.csv`.

Then check two things:

1. **Labels that mean the same.** Read the watch list next to the ranking. If two labels name the same problem, correct `03_topics.json` and rank again. Do this only for a real match, not to lift a topic into the ranking.
2. **One shared cause.** The table shows the first and last publish dates. When a topic's videos all came out within days of each other, look for a news event, a product launch or a season. The views may belong to that moment and not to the topic.

### Step 5: write the report (your judgment)

Write `outlier-topics-report.md` in the run folder, following `references/deliverables.md`. For each ranked topic add:

- **One fresh question** a video could answer for this user's viewers. It should come from the viewer in the brief and go beyond what the standout videos covered. It is not a reworded title.
- **One reason it might not work for them**: a different viewer, a format they cannot make, a moment that has passed, or a topic they covered last month.

If no topic is ranked, say so plainly. That is a real result: these channels had hits, but no shared topic. Offer more channels or a wider age window. Do not lower the multiple until something appears.

End by telling the user the top one to three topics to test, how many channels back each one, and where the files are.

## Reading the numbers honestly

Put these limits in the report wherever they affect a conclusion.

- **Views are lifetime totals inside a 14 to 90 day window.** An 80-day-old video has had longer to collect views than a 15-day-old one, so older videos have an advantage. A recent standout is the stronger sign.
- **The numbers show that people watched, not why.** A title, a thumbnail, a guest or a share elsewhere can lift a video as much as its topic.
- **A small channel's median is noisy.** With 10 or 12 videos, one or two different results can move the usual views, and every multiple with them.
- **Short-form is a rule of thumb.** The API does not label Shorts. Videos of 60 seconds or less count as short-form, and videos up to three minutes only when tagged #shorts. Some longer Shorts will be counted as long videos.
- **Agreement can be chance.** The more channels and standouts there are, the more likely it is that two match by luck. Two channels is a reason to test, not proof.
- **This does not show search demand.** People may have been recommended these videos without ever looking for them. Run the `youtube-topic-plan` workflow to check whether a topic is searched for.
- **Public data only.** Nobody outside a channel can see its click rate, retention, watch time or revenue. Do not estimate them.

## Ground rules

- Keep the user's key private. Never print it, log it or save it.
- Always give a multiple with the channel's usual views beside it. "5 times usual" on a channel that usually gets 200 views is 1,000 views.
- Take every number from the run files. Do not retype from memory.
- Learn what viewers wanted, then make the user's own video about it. Do not copy titles, thumbnails or structure.
- Call a ranked topic worth testing. Do not promise views.
- State the collection date, the channels read and every limit you changed.

## References

- `references/api-key-setup.md`: getting a free YouTube Data API key, and what the quota allows.
- `references/worked-cases.md`: three invented cases that show how to label and when to doubt a result.
- `references/deliverables.md`: the files, the report template and an example entry.

## Tests

`scripts/test_outlier_topics.py` runs all three steps against a fake API with no key and no network:

```bash
cd "SKILL_DIR/scripts" && python3 -m unittest test_outlier_topics
```
