---
name: youtube-topic-plan
description: Runs an end-to-end YouTube topic research workflow on free data. Collects what YouTube suggests around up to three seed topics, reads the top results for each search with the YouTube Data API, measures how watched and how old the ranking videos are, scores the openings and delivers a report, a search sheet and up to ten video briefs. Use this whenever someone asks what videos to make next, wants YouTube keyword or topic research, video ideas backed by data, a content plan for a channel, or to see who ranks on YouTube for their topics, even if they only say "find me video ideas for our channel". Needs a free YouTube API key.
---

# YouTube topic plan

Find the videos worth making next, from what YouTube itself suggests and ranks today. Deliver three files: a report, a search sheet and up to ten video briefs.

YouTube publishes no search volumes. Plans that borrow Google's numbers miss much of what people type into YouTube. This workflow stays on YouTube: it starts from YouTube's own search suggestions, reads the videos that rank for each one, and measures demand by the monthly views of on-topic videos. A search whose top places are held by off-topic or old videos is an opening that shows in the data.

The work alternates between scripts, which collect and count, and your judgment, which decides what fits the business and what each video is really about. Do not skip the judgment steps. They are what separates a plan from a keyword dump.

## What to collect

Read `youtube-channel-brief.md` from the working folder if it exists.

Ask for anything missing, in one message:

1. **Seed topics**: up to three, written the way a viewer would type them into YouTube.
2. **What the business sells and to whom.** Used to decide which searches fit.
3. **Their YouTube channel**, if they have one: handle, URL or channel ID. Optional.
4. **Market**: country and language. Default United States and English.

Then check the API key:

```bash
[ -n "$YOUTUBE_API_KEY" ] && echo "key is set" || echo "key is missing"
```

If it is missing, walk the user through `references/api-key-setup.md` (five steps, free, about five minutes). Never ask them to paste the key into the chat, and never print or write it to a file. Step 1 below needs no key, so start it while they set the key up.

## The run

Pick a folder for the run, such as `topic-plan-out`, and pass it as `--out` to every step. `scripts/` is inside this skill's folder. Run each script by its full path from the user's working folder, so the run folder is created where they can find it.

### Step 1: collect searches (no key, no cost)

```bash
python3 scripts/topic_plan.py suggest --seeds "seed one" "seed two" --lang en --country US --out topic-plan-out
```

This gathers YouTube's suggestions for each seed, for the seed with common question words, and for the seed followed by each letter. It writes `01_suggestions.json` and a CSV. Expect roughly 100 to 300 searches for three seeds.

### Step 2: choose the searches that fit (your judgment)

Read `01_suggestions.json`. Keep the searches a likely buyer would type, and drop the rest. For each kept search set a fit:

- **3**: the viewer has the problem the business solves
- **2**: the right audience, a neighbouring problem
- **1**: loosely related

Drop searches that are about other audiences (students doing homework, hobbyists when the business sells to companies), other meanings of the words, brand names of unrelated products, and entertainment. Drop near-duplicates that differ only in word order, keeping the most natural phrasing. If a suggestion is ambiguous, keep it at fit 1 and let the results decide.

Aim for 15 to 25 searches. Each one costs 100 of the 10,000 free daily quota units in the next step, so 20 searches use about a fifth of a day's allowance.

Save as `02_selected.json`:

```json
[
  {"query": "podcast editing for beginners", "seed": "podcast editing", "fit": 3, "reason": "new podcasters are the core buyer"}
]
```

Tell the user how many searches you kept and the quota it will use before running step 3.

### Step 3: read the results (100 units per search)

```bash
python3 scripts/topic_plan.py search --out topic-plan-out --country US --lang en --own-channel @theirhandle
```

For each search this reads YouTube's top 20 videos with views, age, length and channel size, and finds where the user's channel ranks. It writes `03_results.json` and `04_judgments.template.json`. Leave out `--own-channel` if they have no channel. If the run stops early because the quota ran out, it keeps what it has: continue with those, or rerun the rest tomorrow.

### Step 4: judge each top-10 video (your judgment)

Copy `04_judgments.template.json` to `04_judgments.json`. For every row decide two things from the title, channel and description:

- **`on_topic`**: `true` if the video really answers this search, `false` if it ranks for another reason (a different meaning, a loosely related video from a big channel, a music video, a news clip).
- **`format`**: one of `tutorial`, `list`, `comparison`, `review`, `explainer`, `case study`, `vlog`, `podcast`, `short`, `other`.

Be strict on `on_topic`. A video that only mentions the topic is off topic. Off-topic videos in the top 10 mean YouTube lacks a good answer, which is the opening this workflow looks for. If a title is unclear, open the video URL from `03_results.json` and check.

### Step 5: score (no cost)

```bash
python3 scripts/topic_plan.py score --out topic-plan-out
```

For each search this measures:

| Measure | Meaning |
|---|---|
| On-topic views per month | Demand: the monthly views of the on-topic videos in the top 10 |
| Open places | Top-10 places held by off-topic videos or by videos over two years old |
| Small channel places | On-topic places held by channels under 10,000 subscribers, which shows the search can be won without a big audience |
| Lead format and suggested length | What the ranking videos have in common |
| Your rank and the move | New video, update, remake or keep |

It merges searches that return mostly the same videos into one topic, scores each topic from 0 to 100 and ranks them. The weights are 45 percent demand, 30 percent open places, 10 percent small channels and 15 percent fit. They are set at the top of the script and can be changed. It writes `05_scores.json`, `search-sheet.csv` and `videos-sheet.csv`.

Read the ranking critically before using it. A score is an ordering aid, not a verdict. Move a topic up or down when you have a reason the numbers cannot see, such as a product launch or a topic the business cannot credibly cover, and say that you did.

### Step 6: read the comments (optional, about 20 units)

```bash
python3 scripts/topic_plan.py comments --out topic-plan-out --top 10
```

This pulls the top comments under the leading videos of the best ten topics into `06_comments.json`. Read them for the questions viewers still have after watching, the complaints about the existing videos, and the words viewers use. These go into the briefs.

### Step 7: write the deliverables

Write three files into the run folder, following `references/deliverables.md` for the exact structure:

1. **`topic-plan-report.md`**: what people search around these topics, who ranks, where the user's channel stands, the top topics and how they were chosen.
2. **`topic-briefs.md`**: one brief for each of the top topics, up to ten. Each has what ranks now, the gap, the format and length to make, a working title, what the video must cover, and a first step.
3. **`search-sheet.csv`** and **`videos-sheet.csv`**: already written by the score step. Mention them in the report.

Finish by telling the user the top three topics, the reason for each in one line, and where the files are.

## Ground rules

- **Report views per month for what it is.** It is each video's lifetime views divided by its age, so it understates new videos that are rising and overstates old videos that have faded. Say this in the report. It measures demand for the videos that rank, not the number of searches.
- **Do not invent search volumes.** YouTube does not publish them. Never write a monthly search count.
- **Keep the user's key private.** Never print it, log it or save it. The scripts read it from the environment.
- **Respect the quota.** Say the cost before spending it. The default budget stops a run at 9,000 units.
- **State the date and market** of the run in the report. Results change week to week and differ by country.
- **Do not promise rankings.** The plan shows where openings are. Whether a video wins depends on the video.

## References

- `references/api-key-setup.md`: getting a free YouTube Data API key, and what the quota allows.
- `references/deliverables.md`: the structure of the report and the briefs, with a filled example.
- `references/method.md`: how each measure is calculated, its limits, and how to change the scoring.

## Tests

`scripts/test_topic_plan.py` runs the whole workflow against a fake API with no key and no network:

```bash
cd scripts && python3 -m unittest test_topic_plan
```
