# YouTube

Skills and workflows for planning, making, publishing and improving YouTube videos as a marketing channel.

- **9 built** (2 workflows, 7 skills): the starter pack below.
- **79 mapped**: the full list of needs, with priorities, is in [NEEDS.md](NEEDS.md).

## Start here

| If you want to | Use |
|---|---|
| Decide what the channel is for | [youtube-channel-strategy-brief](skills/youtube-channel-strategy-brief/) |
| Find the videos worth making | [youtube-topic-plan](workflows/youtube-topic-plan/) |
| See what works for competitors | [youtube-competitor-channel-audit](workflows/youtube-competitor-channel-audit/) |
| Make one video | Title, thumbnail, hook, script, then listing, in that order |
| Learn from a published video | [youtube-retention-analysis](skills/youtube-retention-analysis/) |

A good first run: strategy brief, then topic plan, then one video from the top brief.

## Workflows

A workflow collects data with scripts, asks the agent to judge it, and returns finished files. Both need a free YouTube API key. Setup takes about five minutes: [api-key-setup.md](workflows/youtube-topic-plan/references/api-key-setup.md).

### [youtube-topic-plan](workflows/youtube-topic-plan/)

Finds the videos worth making next, from what YouTube suggests and ranks today.

- **You give**: up to three seed topics, what you sell and to whom, your channel (optional), country and language.
- **You get**: `topic-plan-report.md`, `topic-briefs.md` with up to ten video briefs, `search-sheet.csv`, `videos-sheet.csv`.
- **Cost**: about 2,050 of the 10,000 free daily quota units for 20 searches.
- **How it scores**: monthly views of the on-topic videos that rank, places held by off-topic or old videos, places held by small channels, and fit with the business. Details in [method.md](workflows/youtube-topic-plan/references/method.md).

### [youtube-competitor-channel-audit](workflows/youtube-competitor-channel-audit/)

Shows what already works in a niche, from competitors' public numbers.

- **You give**: two to five competitor channels, and your own channel (optional).
- **You get**: `audit-report.md` with findings and moves, `03_summary.md`, `channel-summary.csv`, `videos.csv`.
- **Cost**: about 3 quota units per channel.
- **What it measures**: upload cadence, long and short-form mix, median views, videos at three times a channel's median or more, views by length, title patterns, chapters and captions.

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

## How they connect

```
channel strategy brief ──► youtube-channel-brief.md ──► read by every other skill
        │
        ▼
   topic plan  ◄── competitor channel audit (who to study, what works)
        │
        ▼  one brief per video
   title ─► thumbnail ─► hook ─► script ─► listing
                                              │
                                              ▼  publish
                                     retention analysis ─► next video
```

## What the data can and cannot tell you

- YouTube publishes no search volumes. The topic plan measures demand by the views of the videos that rank, and says so.
- Competitor data is public numbers only: views, likes, comments, length, dates. Nobody can see another channel's click rate, retention or revenue.
- Views per month is lifetime views divided by age. It ranks topics against each other and is not a forecast.
- The hard limits table in [platform-rules.md](skills/youtube-seo-pack/references/platform-rules.md) was checked against YouTube's official pages on 2026-12-25. YouTube changes limits without notice.

## Not built yet

The next top-priority items in [NEEDS.md](NEEDS.md):

1. Shorts script writer (#27)
2. Channel audit of your own channel (#9)
3. Pre-publish checklist (#39)
4. Launch plan for the first 48 hours (#44)
5. Click diagnosis (#53)

Contributions are welcome: see the [main README](../README.md).
