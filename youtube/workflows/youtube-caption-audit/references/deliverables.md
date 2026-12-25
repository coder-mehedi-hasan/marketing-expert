# Deliverables: the caption report

| File | Written by | Purpose |
|---|---|---|
| `caption-audit-report.md` | You | Findings, first batch and plan |
| `03_summary.md` | `analyze` step | Every count and the top of each list |
| `caption-gaps.csv` | `analyze` step | Every video with no captions, ranked. The work list |
| `caption-to-check.csv` | `analyze` step | Every video where captions are not known, with the reason |

Take every number from `02_analysis.json` or `03_summary.md`. Do not retype from memory.

## caption-audit-report.md

```markdown
# Caption audit: [channel or brand]

Data from [date]. Source: [the YouTube Data API / a channel audit file / the user's own list]. Videos audited: [N]. Left out: [N].

## Summary
[Three or four sentences. How many videos have no captions, which kind of video is missed most, what the first batch is and how many minutes it runs.]

**Do this first:** open these three videos in YouTube Studio, go to Subtitles, and confirm that no captions were added by hand. Automatic captions do not count. If one of them has uploaded captions, stop and check the list before ordering any work.
1. [title and link]
2. [title and link]
3. [title and link]

## Totals
| | Videos | Minutes |
|---|---|---|
| With uploaded captions | ... | |
| None | ... | ... |
| Not known | ... | ... |

Share with captions: [x%, or x% to y% because n videos are not known].

## Which kinds of video are missed
| Kind | Videos | With captions | None | Not known | Share with captions |
|---|---|---|---|---|---|
[The rows that show a difference, from the form, length and type tables. Write "too few to compare" where the summary does.]

[Two or three sentences: what the difference suggests about how videos get published.]

## First batch
[How many videos, how many minutes, and what share of the monthly views of all videos with none they hold. Say "lifetime views" if the summary ranked by those. If no views are known, say how you picked.]

| Order | Video | Minutes | Views per month | Why it is here |
|---|---|---|---|---|

[Name any video you moved up or down from the ranking, and the reason.]

The full ranked list is in `caption-gaps.csv` ([N] videos).

## Videos to open and check
[How many, the main reasons, and the few most viewed. The full list is in `caption-to-check.csv`. Do not order captions for these until someone has looked.]

## Plan
1. **Confirm the three videos above.**
2. **Time one video.** Correct the captions of [title, length] and note the minutes spent. Minutes spent, divided by the video's length, times [total minutes to caption], gives the total for the work. This report gives no time estimate, because only a timed video from your own channel can give one.
3. **Caption the first batch.** In YouTube Studio, open the video's Subtitles page and correct the automatic captions, where YouTube made them, instead of typing from nothing. Then publish them.
4. **Check these words every time**, because automatic captions usually get them wrong:
   - Brand and product names: [the user's own]
   - People's names: [presenters, guests]
   - Numbers: [prices, sizes, model numbers]
   - Technical terms: [the user's own]
5. **Settle the videos to check.** [Who opens them, and what to write in the list.]
6. **Keep the gap closed.** [One step in the publishing routine, aimed at the kind of video missed most.]
7. **Work down `caption-gaps.csv`**, then run this audit again.

## Limits
- This audit reads a yes or no from [the API / your list]. Nobody watched the videos, and caption accuracy was not judged.
- [API or channel audit file:] The API does not report automatic captions, so "none" means no uploaded captions. This reading of the field was not confirmed against a live channel.
- [Own list:] The list is only as good as whoever filled it in. [What "yes" means in this list, if known.]
- Caption languages cannot be seen without the channel owner's sign-in. Check them on Studio's Subtitles page.
- Views per month is lifetime views divided by age, not recent views.
- [Older videos not read, lengths not known, rows left out, thresholds changed.]

## Open questions
- [Anything you assumed or could not settle.]

## Files
- `03_summary.md`: every count
- `caption-gaps.csv`: videos with no captions, ranked
- `caption-to-check.csv`: videos to open and check
```

## Writing notes

- **Lead with the number of videos and minutes.** They are what a team needs to plan or ask for a budget.
- **Keep the three states apart in every sentence.** "42 videos have none and 9 are not known" is right. "51 videos may need captions" hides the difference.
- **Give the range when there is one.** Do not pick the middle.
- **Say why each video in the batch is there.** Usually its views. Sometimes its subject.
- **Leave the time and the cost blank** until the user has timed a video or has a quote.

## Example of a first batch

Invented company and numbers:

> **Caption these 6 of Tidewell Pumps' 48 videos first.** They run 71 minutes and hold 53% of the monthly views of all videos with none. Five are maintenance tutorials. The sixth, "Lockout before you open the housing", ranks 19th by views. It is here because it is a safety video, so it matters more than its views suggest. It adds 4 minutes and 1% of the views to the script's batch of 5.
>
> Webinars are the kind missed most: 2 of 14 have captions (14.3%), against 21 of 30 tutorials (70%). New webinars need a caption step before they are published, or this list will grow again.
