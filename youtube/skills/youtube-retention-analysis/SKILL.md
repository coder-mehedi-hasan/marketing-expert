---
name: youtube-retention-analysis
description: Reads a YouTube audience retention curve, finds where viewers leave, skip and rewatch, ties each moment to what was on screen, and turns it into fixes for the video and rules for the next one. Use this whenever someone shares retention data, a retention graph screenshot or Studio numbers and asks why people stop watching, why average view duration is low, where the drop-off is, whether the intro works, or what to change in the next video, and when comparing several videos to see what the strongest ones share. Works from a CSV export, points read off the graph, or a screenshot.
---

# YouTube retention analysis

Find where a video loses viewers and why, then say what to change. Deliver `retention-report.md` with the key numbers, a moment-by-moment diagnosis and a short list of actions.

The retention curve is the most direct feedback a channel gets. Every drop is a moment viewers decided the next few seconds were not worth it, and every rise is a moment they valued enough to replay or jump to. The numbers say where. The script or transcript says why. The analysis is only useful when it joins the two.

## What to collect

Read `youtube-channel-brief.md` from the working folder if it exists.

For each video:

1. **The retention curve**, in any of these forms:
   - A CSV export of the audience retention report
   - Points typed by hand from the graph, as `time,percent` lines (ten to twenty points is enough)
   - A screenshot of the graph, which you can read directly
2. **The video's length.**
3. **The transcript, script or chapter list with timestamps**, so moments can be matched to content. Without this, report where viewers leave and ask what was on screen at those times.
4. **The title and thumbnail**, to judge whether the opening matched the promise.
5. **Views**, to judge how much to trust the curve.

Useful if available: the traffic source split, and the summary figures Studio shows beside the graph (percentage still watching at 0:30, top moments, spikes and dips).

**Where to find it.** In YouTube Studio, open the video, go to Analytics, then Engagement, and open the audience retention report. Use the export option if Studio shows one. Otherwise hover over the graph and note the percentage at regular points, or take a screenshot. Studio's layout changes, so describe the goal ("the audience retention graph for this video") if the path differs.

## Step 1: get the numbers

If there is a CSV or typed points, save them to a file and run the script below. `scripts/` is inside this skill's folder. Run the script by its full path from the user's working folder, so their files stay where they expect them.

```bash
python3 scripts/analyze_retention.py retention.csv --duration 12:34
```

The script detects the columns, accepts positions as seconds, clock times or percentages of the video, and reports:

- Retention at the start, at 0:30, and at 25, 50 and 75 percent of the video
- Approximate average percentage viewed
- The steepest drops, with start time, end time and points lost
- Rises, where viewers rewatched or skipped to
- The longest stretch that held steady
- Where the final drop begins

Use its numbers instead of reading values off the graph by eye. If only a screenshot is available, read the curve carefully, state that the figures are estimates, and give them to the nearest five points.

## Step 2: read the shape

Read `references/reading-the-curve.md` for the meaning of each shape. In brief:

| What the curve does | What it usually means |
|---|---|
| Falls steeply in the first 30 seconds | The opening did not confirm what the title and thumbnail promised, or took too long to start |
| Declines gently and evenly | Normal. Viewers leave gradually in any video |
| Drops sharply at one moment | Something at that moment pushed viewers out: a tangent, a slow section, a sponsor read, a signal that the video is ending |
| Dips, then recovers | Viewers skipped that section. It was not needed, or it dragged |
| Rises above the line | Viewers replayed or jumped to this moment. It is the most valued or least clear part |
| Holds flat | The content is working. Find out what was happening and do more of it |
| Falls away before the end | The ending was signalled. Viewers leave when they hear a wrap-up |

## Step 3: match each moment to the content

For every drop, rise and flat stretch the script reported, look up that timestamp in the transcript and write down what was being said and shown. Then diagnose it. Typical causes of a drop:

- A long introduction, greeting or channel plug before the content
- Repeating a point already made
- A tangent away from the title's promise
- A screen that does not change while the presenter talks
- A sponsor or product pitch placed before any value
- A transition with no reason to stay ("okay, moving on")
- Wrap-up language such as "so that's it" before the video is over

And of a rise:

- The key step, answer or result (viewers jumped straight to it or replayed it)
- Something said too fast or shown too briefly to follow

Be specific. "Viewers left at 3:10 when the setup explanation repeated what the hook had already said" is useful. "Engagement dipped in the middle" is not.

If the cause cannot be determined from the material, say so and name what would settle it.

## Step 4: weigh the evidence

Before recommending changes, check how far the curve can be trusted:

- **Few views**: a curve built on a small number of views is noisy. One viewer leaving shows as a visible step. Treat a low-view curve as a hint and say so.
- **Traffic source**: viewers from search often skip to the answer and leave once they have it. Viewers from recommendations decide in the first seconds. A video with mostly search traffic will show more skipping, and that is not a fault.
- **Length**: longer videos hold a lower percentage but can earn more total watch time. Do not compare the percentage of a 20-minute video with that of a 4-minute one.
- **Normal decline**: every video loses viewers over time. Judge a video against the channel's own typical curve, not against a flat line.

Do not quote industry benchmarks for "good" retention. They vary too much by niche, length and source to be useful. Compare the video with the channel's other videos of similar length.

## Step 5: recommend

Give two kinds of recommendation and keep each list short. Three well-evidenced actions get done. Fifteen do not.

**For this video** (it is already published):

- Add or rename chapters so viewers can jump to the part they want
- Trim a dead section using the editor in Studio, if the drop is severe and the section is removable
- Change the title or thumbnail when the early drop points to a mismatch, ideally through Test and Compare
- Pin a comment with the timestamp of the key moment

**For the next videos** (where the real gain is):

- Rules stated as what to do, each tied to evidence: "Start the first step by 0:20. This video lost 38 points before the content began at 0:55."

## Comparing several videos

When the user has data for several videos, run the script for each and build one table: length, percentage at 0:30, percentage at the midpoint, average percentage viewed, and the biggest drop. Then:

1. Rank by percentage at 0:30. Read the openings of the top two and bottom two and say what differs.
2. Look for a drop that recurs at the same kind of moment across videos, such as the first transition or the sponsor read.
3. Name what the strongest videos share that the weakest lack. This is the most valuable finding, because it becomes a rule for every future video.

## Output

```markdown
# Retention report: [video title]

Length [m:ss]. Views [n]. Data: [CSV export / typed points / screenshot estimate].
Confidence: [high / medium / low], because [views, data quality].

## Key numbers
| Point | Still watching |
|---|---|
| Start | ...% |
| 0:30 | ...% |
| 25% of video ([m:ss]) | ...% |
| 50% ([m:ss]) | ...% |
| 75% ([m:ss]) | ...% |
| End | ...% |
| Average percentage viewed (approx.) | ...% |

## What the curve shows
[Two or three sentences: the overall shape and the single biggest issue.]

## Moments
| Time | What happened | On screen | Likely cause |
|---|---|---|---|
| 0:00 to 0:30 | lost ... points | ... | ... |
| ... | ... | ... | ... |

## What worked
[The stretch that held, or the moment viewers replayed, and why.]

## Fix this video
1. ...

## Rules for the next videos
1. [Rule]. Evidence: [number and timestamp].

## To check
[Anything that could not be determined, and what data would settle it.]
```

## Ground rules

- Report only what the data shows. Do not invent percentages. If the curve was read from a screenshot, call the figures estimates.
- Separate what the data shows from what you infer about the cause, and say which is which.
- Do not blame the algorithm. The curve reflects viewer choices, and the useful question is what the video did at that moment.

## Reference

`references/reading-the-curve.md`: each curve shape in detail, with causes, how to confirm the cause, and the fix.
