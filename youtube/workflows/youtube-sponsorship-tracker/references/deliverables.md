# Deliverables: the sponsorship report

| File | Written by | Purpose |
|---|---|---|
| `sponsorship-report.md` | You | Findings, warnings and channels to look at |
| `00_sample.md` | You, before collecting | How and when the channels were chosen |
| `03_judgments.json` | You | Your decision on every candidate line |
| `04_summary.md`, `04_summary.json` | `report` step | Every count |
| `sponsors.csv` | `report` step | One row per sponsor per video, with the exact words |
| `videos.csv` | `report` step | One row per video read |

Take every number from `04_summary.json` or `04_summary.md`, and every quote from `sponsors.csv`. Do not retype from memory.

## sponsorship-report.md

```markdown
# YouTube sponsorship report: [niche or brand]

Run on [date]. [N] channels, [N] videos, published [first date] to [last date].

## Summary
[Four or five sentences. How many channels and videos name a sponsor, which kinds of sponsor appear, at what channel size, whether the user's kind of product is among them, and the main caution.]

- Channels naming a sponsor at least once: [n] of [N] ([x]%)
- Videos naming a sponsor: [n] of [N] ([x]%)

## Sample
[From 00_sample.md: who chose the channels, how, on what date, and what was left out on purpose. Channels per size group.]

## Sponsors by channel size
| Subscribers | Channels naming a sponsor | Videos naming a sponsor | Warning |
|---|---|---|---|
| Under 10,000 | | | |
| 10,000 to 99,999 | | | |
| 100,000 to 999,999 | | | |
| 1 million or more | | | |
| Unknown | | | |

[Leave out size groups with no channels and say that they are missing.]

## Sponsor types by channel size
| Subscribers | Sponsor type | Channels | Videos |
|---|---|---|---|

[Two or three sentences on what the table shows. Channels first, then videos.]

## Sponsors seen on several channels
| Sponsor | What it sells | Channels | Videos | Exact words |
|---|---|---|---|---|
| [name] | [type] | [n]: [channel names] | [n] | "[quoted line]" ([video](url)) |

[If no sponsor appears on more than one channel, say so and list those seen most often on one channel.]

## Where [the user's product] fits
[The sponsors closest to it, the channels they appear on and the sizes. If there are none, say that none was named in this sample and what that can and cannot mean.]

## Channels to look at more closely
1. **[Channel]** ([subscribers]). Why: [audience match, sponsors named, quote]. Check: [what a person should look at next].
2. ...
[Three to six channels.]

## Warnings
[Every warning from 04_summary.md that touches a finding above, in plain words.]

## Left out
- Weak signals, not counted as sponsors: [codes n, affiliate n, ad tags n, own shop n, gifts n videos]
- Flagged as paid promotion with no sponsor named: [n] videos, or "the flag was not available"
- Candidate lines rejected: [n], mostly because [reason]
- Channels not found, empty or not read: [list]

## Limits
- Only written descriptions and YouTube's paid-promotion flag were read. Sponsors mentioned only on camera are missing, so the shares are low counts.
- Descriptions can be edited after publishing. This is the text on [date].
- The flag is set by the creator and may be unset or not returned.
- Nothing here shows what a sponsor paid or whether the deal worked.
- The figures describe these channels, not every channel in the niche.
- This is not legal advice on disclosure rules.

## Open questions
[What you assumed, sponsors whose product or owner was unclear, channels matched by a name search, anything the user should confirm.]

## Files
- `04_summary.md`: every count
- `sponsors.csv`: every counted sponsor with its quote
- `videos.csv`: every video read
```

## Writing notes

- **Lead with channels, not videos.** "5 of 14 channels name a software sponsor" describes a niche. "62 videos" may describe one creator's contract.
- **Say "name a sponsor", not "are sponsored".** The data shows the first and only hints at the second.
- **Quote exactly.** The quotes let a reader check you. Do not tidy the spelling.
- **Keep warnings beside the finding they weaken**, as well as in their own section. A reader who stops after the summary should still have seen the main one.
- **Do not turn absence into advice.** "No bank was named on channels under 10,000" is a finding. "Small channels are open for banks" needs evidence this tool does not have.

## What a good finding looks like

Illustrative, with invented names and numbers:

> **Software for freelancers is already here, on mid-size channels.** Between 10,000 and 99,999 subscribers, 4 of 9 channels name an invoicing or budgeting app, across 11 videos, and no channel has more than 4 of them. Tallybird appears on three: "Thanks to Tallybird for sponsoring this video." Under 10,000 subscribers, no channel names any sponsor, but only 2 channels were read, so that says little.
