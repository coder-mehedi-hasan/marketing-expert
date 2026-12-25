# Deliverables: the outlier topics report

| File | Written by | Purpose |
|---|---|---|
| `outlier-topics-report.md` | You | Topics to test, and the evidence for each |
| `01_channels.json` | `collect` step | Every channel and video read |
| `02_scores.json` | `score` step | Usual views, multiples, and everything left out with its reason |
| `03_topics.json` | You | Your label or exclusion for each standout |
| `04_ranked.json` | `rank` step | Ranked topics, watch list and excluded standouts |
| `topics.csv` | `rank` step | One row per topic |
| `standouts.csv` | `rank` step | One row per standout video |

Take topics and videos from `04_ranked.json`, and channel figures from `02_scores.json`. Do not retype from memory.

## outlier-topics-report.md

```markdown
# Outlier topics: [niche or brand]

Numbers collected on [date]. [N] channels scored, [N] left out. [Long videos / Shorts], [14] to [90] days old, standout at [3] times the channel's usual views.

## Summary
[Three to five sentences. The one to three topics to test first, how many channels back each, and the main doubt. If nothing was ranked, say so here.]

## Topics that stood out on several channels
| Rank | Topic | Channels | Median multiple | Standout videos | Published |
|---|---|---|---|---|---|

### 1. [Topic]
| Channel | Video | Views | Channel's usual views | Multiple | Published |
|---|---|---|---|---|---|
[One row for each standout video on this topic, with the title linked.]

- **What the videos share:** [the viewer problem, in one or two sentences, and how the videos differ]
- **A fresh question for your viewers:** [one question a video could answer]
- **Why it might not work for you:** [one reason]

[Repeat for each ranked topic.]

## Watch list
[Topics that stood out on one channel only. Not yet evidence. Look again in the next run.]

| Topic | Channel | Standout videos | Median multiple |
|---|---|---|---|

## Each channel's usual views
| Channel | Subscribers | Qualifying videos | Usual views | Usual views per subscriber | Standouts |
|---|---|---|---|---|---|

## Left out
- **Channels:** [each channel and its reason, including any not found or not read]
- **Standouts excluded by judgment:** [each video, its channel and the reason]
- **Videos left out by the rules:** [a count for each reason; the full list is in `02_scores.json`]

## Limits
- Views are lifetime totals. Within the [14] to [90] day window, older videos have had longer to collect them.
- The numbers show that people watched, not why. Titles, thumbnails and outside shares also move views.
- Usual views rest on [lowest] to [highest] videos per channel. The smaller the number, the noisier the multiple.
- Short-form is identified by length and the #shorts tag, so the split is approximate.
- Nothing here shows search demand. `youtube-topic-plan` can check that for the topics above.
- [Any default you changed, any reused data and its age, any channel whose uploads were not all read.]

## Open questions
- [What you assumed because the user did not say.]
- [Labels you were unsure of, with the video.]
```

## Writing notes

- **Show the usual views beside every multiple.** A multiple alone hides whether it means 900 views or 90,000.
- **Name the channels.** "On 3 of 9 channels" is evidence. "Trending in the niche" is not.
- **Keep the ranking in the script's order.** If you would test a lower topic first, say so in the summary and give the reason.
- **Write the fresh question for the user's viewer**, using the brief. If the same question could go to any channel in the niche, it is too general.
- **Make the reason against it specific.** "It may not perform" fits every topic. "All three videos needed a second person on camera, and you film alone" helps the user decide.
- **Keep the watch list short on words.** It exists so that a topic can be recognised if it turns up again.
- **If there are more than five ranked topics**, write the full section for the first five and leave the rest in the table.

## What a good entry looks like

Illustrative, with invented channels and numbers:

> ### 1. Balcony plants die in summer heat
>
> | Channel | Video | Views | Channel's usual views | Multiple | Published |
> |---|---|---|---|---|---|
> | Rail Garden | My tomatoes cooked, here is what I changed | 14,400 | 3,600 | 4 | 12 June |
> | Pot and Trowel | Shade cloth on a rented balcony | 5,100 | 1,700 | 3 | 30 June |
>
> - **What the videos share:** Both help renters keep pots alive on a balcony that gets hot in the afternoon. One moves the plants, the other adds shade.
> - **A fresh question for your viewers:** Which herbs survive a west-facing balcony if you can only water once a day? Your viewers work long hours, and neither video covers watering when nobody is home.
> - **Why it might not work for you:** Both videos came out in early summer. Yours would be published in September, when the problem is ending.
