# Deliverables: the repetition report

| File | Written by | Purpose |
|---|---|---|
| `repetition-report.md` | You | Findings, what to keep, ideas for the next shoot |
| `04_summary.md` | `summary` step | Every count, and the pairs with the most overlap |
| `passages.csv` | `transcripts` step | One row for each place a passage was said |
| `03_transcript_overlap.json` | `transcripts` step | Passages and pair shares in full |
| `02_judgments.json` | You | Which groups promise the same answer, and why |
| `01_title_groups.json` | `titles` step | Groups, scores, near misses, rows set aside |

Take every number from `04_summary.md`.

## repetition-report.md

```markdown
# Repetition report: [channel]

Run on [date]. Uploads reviewed: [n]. Transcripts read: [n], [automatic / uploaded captions / mixed].

## Summary
[Three to five sentences. The clearest repeat, how widespread repetition is, what is worth keeping, and the idea to film first.]

## Videos that repeat the promise and the answer
[Only pairs with evidence from both titles and transcripts. If there are none, say so in one line. If no transcripts were read, write "Not checked: no transcripts were supplied."]

| Videos | Viewer's question | Share of each video's words in common, without house lines | What to do |
|---|---|---|---|
| [A] and [B] | ... | ...% of A, ...% of B | ... |

## Videos that promise the same answer
[The other confirmed groups, one row each. Say whether the answers differ, or that it could not be checked.]

| Viewer's question | Videos, with dates | How the answers differ | What to do |
|---|---|---|---|

## Passages repeated, and where
[Teaching said in more than one video. Quote the first words, up to about 25.]

| Passage | What it teaches | Where it is said | Best version | Next time |
|---|---|---|---|---|
| "..." | ... | [Video, start/middle/end, time] | [Video] | ... |

## Keep these, so the series stays familiar
| Element | Where it appears | Why it helps | Change, if any |
|---|---|---|---|
| ... | [n] of [n] transcripts, start | ... | none / shorten to ... |

## Ideas for the next shoot

### 1. [Working title]
- **Grows out of:** [the user's own video]
- **Opens with:** "[first line]". The earlier video opened with [what].
- **New for the viewer:** [one sentence]
- **Fits what you have:** [people, place, equipment, time]

[Three to five ideas, the one to film first at the top.]

## Uploads reviewed
[n] uploads compared by title. [n] duplicate rows dropped. [n] unclear entries set aside.

| Set aside | Why |
|---|---|

[For a channel of up to about 50 uploads, list every title reviewed with its group. For a larger one, point to `01_title_groups.json`.]

## Limits
- Titles show what was promised, not what was delivered.
- Matching finds the same words. The same lesson in new words is missed.
- Reused footage was [not checked: no edit notes / checked against the edit notes supplied].
- Automatic captions contain errors that hide some matches, so the overlap shares are a minimum.
- [Transcripts read for only n of n videos: name which.]
- [Any threshold changed from its default.]

## Open questions
- [Assumptions made, groups that could not be judged, possible deliberate remakes to confirm.]
```

## Writing notes

- **Name videos by title.** Add the id only when two titles are the same.
- **Give the place of a repeat.** "Said at 4:10 in one and 6:32 in the other" lets the user listen to both in a minute.
- **Describe, do not scold.** "Three videos answer this question" is a finding. "The channel is lazy" is not.
- **Keep the "keep" section real.** It stops the team from throwing away the parts regular viewers know. If there were too few transcripts to find any house lines, say so.
- **Leave out sections with nothing to report**, apart from "Limits", "Open questions" and the first findings section, where "none found" is itself a result.
- **Working titles are drafts.** Offer `youtube-title-writer` for the one the user picks, and `youtube-hook-writer` for its opening.

## What a good idea looks like

Invented example, for a one-person bicycle repair channel called Slow Spoke:

> **When cleaning the chain is a waste of time**
> - **Grows out of:** "How to clean a bike chain", whose steps are repeated almost word for word in two later videos.
> - **Opens with:** "This chain is spotless, and it is finished." The earlier video opened with a dirty chain and a list of supplies.
> - **New for the viewer:** how to measure chain wear, and the reading at which cleaning no longer helps.
> - **Fits what you have:** the same bench and camera, a chain checker you already own, and two old chains from the scrap box.

It works because the earlier video leaves the question open, the first line could not belong to that video, and nothing has to be bought.
