# Method: how the topic plan measures and scores

Every measure, where it comes from, what it cannot tell you, and how to change it.

## Where the data comes from

| Data | Source | Cost |
|---|---|---|
| Searches people type | YouTube's search-box suggestions | Free, no key |
| Videos that rank | YouTube Data API, `search.list` | 1 search each, of the 100 YouTube allows a day |
| Views, age, length | YouTube Data API, `videos.list` | 1 unit per 50 videos |
| Channel size | YouTube Data API, `channels.list` | 1 unit per 50 channels |
| Comments | YouTube Data API, `commentThreads.list` | 1 unit per video |

**On the suggestions endpoint.** The suggestions come from the same public endpoint the YouTube search box calls. It is not a documented API, so it may change or stop responding. The script sends one request every quarter of a second and at most about 110 requests for three seeds. If it fails, the workflow can continue from a hand-written list of searches in `02_selected.json`.

**On API results.** Results from the API are close to what a signed-out viewer in that country sees, but not identical to any one person's results, which YouTube personalises.

## The measures

### On-topic views per month (demand)

For each on-topic video in the top 10: lifetime views divided by age in months, with a minimum age of one month. Summed across the on-topic videos.

- **What it shows**: how much watching the ranking videos for this search attract.
- **Limits**: it is a lifetime average. A video that got most of its views in its first month looks stronger than it is today, and a new video still climbing looks weaker. Views also come from recommendations, not only from this search. Use it to rank topics against each other, not as a forecast.

### Open places

The number of top-10 places held by:

- videos judged off topic, plus
- on-topic videos more than 24 months old, plus
- places left empty when YouTube returned fewer than 10 videos.

- **What it shows**: how well served the search is. Many open places mean YouTube is filling the page with weak or old answers.
- **Limits**: an old video can still be the best answer. Evergreen topics age well. Check what the old videos get wrong before assuming they can be beaten.

### Small channel places

On-topic top-10 places held by channels with fewer than 10,000 subscribers. Channels that hide their subscriber count are not counted.

- **What it shows**: that a channel without a large audience can rank for this search.
- **Limits**: none of this guarantees a new channel will rank.

### Fit

The 1 to 3 rating given when choosing searches. It is the only measure of whether the topic can lead to business.

### Lead format and suggested length

The most common format among on-topic videos, and a band around the median length of on-topic videos longer than 60 seconds (75 to 125 percent of the median).

- **Limits**: matching the leading format is the safe choice. A different format can win when the leading videos are all weak in the same way.

### Your rank and the move

| Your rank in the top 20 | Move |
|---|---|
| Not ranking | New video |
| 1 to 3 | Keep |
| 4 to 20, video under 24 months old | Update the title, thumbnail and chapters |
| 4 to 20, video over 24 months old | Remake |

## Merging searches into topics

Two searches whose top-10 lists share five or more videos are treated as one topic, since one video can serve both. The search with the most demand becomes the topic's name and the others are listed as variants to cover in the title, description and script.

## The score

```
score = 100 x (0.45 x demand rank
             + 0.30 x open places / 10
             + 0.10 x small channel places / 10
             + 0.15 x (fit - 1) / 2)
```

Demand rank is the topic's position among the topics in this run, from 0 for the least demand to 1 for the most. It is a rank, not a share, so one very large topic does not flatten the rest.

A rank has a weakness: a topic that almost nobody watches still gets some demand rank, and it often has many open places, so it can score well. The `low demand` flag covers this. A topic is flagged when its on-topic views a month are under a tenth of the median for the run (with at least four topics). The flag does not change the score. It tells the reader to move the topic down by hand.

The score orders topics within one run. It is not comparable between runs, and a score of 70 does not mean a 70 percent chance of anything.

## Changing the method

The constants are at the top of `scripts/topic_plan.py`:

| Constant | Default | Change it when |
|---|---|---|
| `W_DEMAND`, `W_OPEN`, `W_SMALL`, `W_FIT` | 0.45, 0.30, 0.10, 0.15 | A new channel may prefer openings over demand: try 0.30, 0.40, 0.15, 0.15. Keep the total at 1. |
| `STALE_MONTHS` | 24 | Fast-moving topics such as software: try 12. Evergreen topics: try 36. |
| `SMALL_CHANNEL_SUBS` | 10,000 | Set it near the user's own channel size. |
| `MERGE_OVERLAP` | 5 | Raise to 7 to keep closer searches apart. |
| `LOW_DEMAND_SHARE` | 0.10 | The share of the run's median demand below which a topic is flagged. Raise to 0.25 to flag more. |
| `PREFIXES`, `SUFFIXES` | English question words | Replace for other languages. |

After changing constants, rerun the `score` step. It costs no quota.
