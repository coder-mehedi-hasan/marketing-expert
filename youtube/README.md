# YouTube

Skills and workflows for planning, making, publishing and improving YouTube videos as a marketing channel.

- **13 built** (5 workflows, 8 skills): listed below.
- **81 mapped**: the full list of needs, with priorities, is in [NEEDS.md](NEEDS.md).

## Start here

| If you want to | Use |
|---|---|
| Decide what the channel is for | [youtube-channel-strategy-brief](skills/youtube-channel-strategy-brief/) |
| Find the videos worth making | [youtube-topic-plan](workflows/youtube-topic-plan/) |
| See what works for competitors | [youtube-competitor-channel-audit](workflows/youtube-competitor-channel-audit/) |
| Find topics taking off on small channels | [youtube-outlier-topic-finder](workflows/youtube-outlier-topic-finder/) |
| See who sponsors channels in your niche | [youtube-sponsorship-tracker](workflows/youtube-sponsorship-tracker/) |
| Make one video | Title, thumbnail, hook, script, then listing, in that order |
| Learn from a published video | [youtube-retention-analysis](skills/youtube-retention-analysis/) |
| Check whether you keep making the same video | [youtube-repetition-audit](skills/youtube-repetition-audit/) |
| Find your videos with no captions | [youtube-caption-audit](workflows/youtube-caption-audit/) |

A good first run: strategy brief, then topic plan, then one video from the top brief.

## Workflows

A workflow collects data with scripts, asks the agent to judge it, and returns finished files. All five read YouTube with a free API key. Setup takes about five minutes: [api-key-setup.md](workflows/youtube-topic-plan/references/api-key-setup.md). The caption audit and the sponsorship tracker also run from your own spreadsheet, with no key.

YouTube counts searches apart from everything else: 100 searches a day, and 10,000 quota units a day for all other calls. Only the topic plan uses searches.

### [youtube-topic-plan](workflows/youtube-topic-plan/)

Finds the videos worth making next, from what YouTube suggests and ranks today.

- **You give**: up to three seed topics, what you sell and to whom, your channel (optional), country and language.
- **You get**: `topic-plan-report.md`, `topic-briefs.md` with up to ten video briefs, `search-sheet.csv`, `videos-sheet.csv`.
- **Cost**: 20 searches use 20 of the 100 searches YouTube allows a day, plus about 40 of the 10,000 daily quota units.
- **How it scores**: monthly views of the on-topic videos that rank, places held by off-topic or old videos, places held by small channels, and fit with the business. Details in [method.md](workflows/youtube-topic-plan/references/method.md).

### [youtube-competitor-channel-audit](workflows/youtube-competitor-channel-audit/)

Shows what already works in a niche, from competitors' public numbers.

- **You give**: two to five competitor channels, and your own channel (optional).
- **You get**: `audit-report.md` with findings and moves, `03_summary.md`, `channel-summary.csv`, `videos.csv`.
- **Cost**: about 3 quota units per channel.
- **What it measures**: upload cadence, long and short-form mix, median views, videos at three times a channel's median or more, views by length, title patterns, chapters and captions.

### [youtube-outlier-topic-finder](workflows/youtube-outlier-topic-finder/)

Finds topics worth testing: ones that did far better than usual on two or more small channels your viewers also watch.

- **You give**: 5 to 15 smaller channels, or the data file from a competitor audit.
- **You get**: `outlier-topics-report.md` with ranked topics, a watch list and a fresh question for each topic, plus `topics.csv` and `standouts.csv`.
- **Cost**: about 3 quota units per channel. Nothing when it reuses an audit file.
- **How it works**: each video is measured against its own channel's median, never against raw views. A topic is ranked only when it stood out on two or more channels, and a channel counts once per topic.

### [youtube-sponsorship-tracker](workflows/youtube-sponsorship-tracker/)

Shows which kinds of brands already sponsor channels in a niche, and at what channel size.

- **You give**: 12 to 30 channels, or your own CSV of video descriptions.
- **You get**: `sponsorship-report.md`, `sponsors.csv` with the exact words behind every sponsor counted, and `videos.csv`.
- **Cost**: about 3 quota units per channel. Nothing from a CSV.
- **How it works**: a sponsor is counted only when a description names one. Discount codes, affiliate links and bare ad tags are listed apart. Videos and channels are both counted, so one daily uploader cannot make a sponsor type look common.

### [youtube-caption-audit](workflows/youtube-caption-audit/)

Lists the videos on your own channel that have no uploaded captions, most-watched first.

- **You give**: your channel, a competitor audit file that includes it, or your own spreadsheet of videos.
- **You get**: `caption-audit-report.md`, `caption-gaps.csv` as the work list, and `caption-to-check.csv` for videos where the answer is not known.
- **Cost**: about 9 quota units for 200 videos. Nothing from a file or spreadsheet.
- **How it works**: "no captions" is kept apart from "not known", so nobody pays to caption a video that already has them. It picks a first batch: the fewest videos that hold half of the views.

## Skills

A skill is expert method the agent follows. None of these needs an API key.

| Skill | What it does | What you get | Script |
|---|---|---|---|
| [youtube-channel-strategy-brief](skills/youtube-channel-strategy-brief/) | Works through ten decisions: goal, viewer, promise, pillars, formats, cadence, measures, first 12 videos | `youtube-channel-brief.md`, which the other skills read | None |
| [youtube-title-writer](skills/youtube-title-writer/) | Writes ten titles across patterns, scores them, picks three to test | A scored table and a test set | `score_titles.py` checks length, search phrase position, hype words and overlap with the thumbnail |
| [youtube-thumbnail-brief](skills/youtube-thumbnail-brief/) | Designs three concepts that differ in idea, with a layout sketch for each | A brief a designer can build from, and a test plan | None |
| [youtube-hook-writer](skills/youtube-hook-writer/) | Writes the first 30 seconds in four beats, in three versions | Three hooks as time, says and shows | None |
| [youtube-script-writer](skills/youtube-script-writer/) | Writes a full script with spoken lines and visuals side by side | `script.md` with a beat outline, assets list and draft chapters | `script_stats.py` times each segment and flags slow visuals and long sentences |
| [youtube-seo-pack](skills/youtube-seo-pack/) | Writes the whole listing: title, description, chapters, tags, hashtags, pinned comment, end screen | `listing.md`, ready to paste into YouTube Studio | `check_listing.py` checks it against YouTube's limits and chapter rules |
| [youtube-retention-analysis](skills/youtube-retention-analysis/) | Reads a retention curve and says what to change | `retention-report.md` with the drops, their likely causes and fixes | `analyze_retention.py` finds the cliffs, rises and steady stretches in a CSV or typed points |
| [youtube-repetition-audit](skills/youtube-repetition-audit/) | Finds videos that promise the same answer and passages said again from video to video | `repetition-report.md` with the repeats, what to keep, and ideas for the next shoot | `repetition.py` groups titles by shared words and finds passages repeated across transcripts |

## How they connect

```
channel strategy brief ──► youtube-channel-brief.md ──► read by every other skill
        │
        ▼
   topic plan  ◄── competitor channel audit (who to study, what works)
        │      ◄── outlier topic finder (what is taking off on small channels)
        ▼  one brief per video
   title ─► thumbnail ─► hook ─► script ─► listing
                                              │
                                              ▼  publish
                                     retention analysis ─► next video

Across the whole channel, at any time:
   repetition audit      what you have already covered
   caption audit         which videos still need captions
   sponsorship tracker   who sponsors channels in the niche
```

## What the data can and cannot tell you

- YouTube publishes no search volumes. The topic plan measures demand by the views of the videos that rank, and says so.
- Competitor data is public numbers only: views, likes, comments, length, dates. Nobody can see another channel's click rate, retention or revenue.
- Views per month is lifetime views divided by age. It ranks topics against each other and is not a forecast.
- A video that beats its channel's usual views shows that people watched, not why. The outlier finder asks for two channels before it ranks a topic.
- Sponsors are read from written descriptions. A sponsor named only on camera is missed, and nothing shows what a sponsor paid.
- The caption audit reads a yes or no from YouTube or from your list. It cannot see automatic captions, caption languages or caption quality.
- The hard limits table in [platform-rules.md](skills/youtube-seo-pack/references/platform-rules.md) was checked against YouTube's official pages on 2026-12-25. YouTube changes limits without notice.

## Not built yet

The next top-priority items in [NEEDS.md](NEEDS.md):

1. Shorts script writer (#27)
2. Channel audit of your own channel (#9)
3. Pre-publish checklist (#39)
4. Launch plan for the first 48 hours (#44)
5. Click diagnosis (#53)

Contributions are welcome: see the [main README](../README.md).
