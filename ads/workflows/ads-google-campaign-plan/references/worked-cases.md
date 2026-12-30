# Worked cases

Four short cases. The shop "Tallwick", its account and all figures are invented. The results are what the script gave for these figures.

## 1. Two searches without a sale, and only one is waste

The search terms file of an electric bike shop that sells and does not hire out:

| Search term | Clicks | Cost | Conversions |
|---|---|---|---|
| electric bike leeds | 210 | 231.00 | 9 |
| electric bike hire | 130 | 143.00 | 0 |
| electric bike for tall riders | 6 | 7.20 | 0 |
| folding electric bike | 54 | 59.40 | 3 |

**What the script says.** 12 conversions from 400 clicks is a rate of 3.00%. At that rate it takes 99 clicks without a conversion before chance is an unlikely reason. "Electric bike hire" is `strong`. "Electric bike for tall riders" is `weak`: a term with 6 clicks would show no conversion about 83 times in 100.

**What the agent decides.**

- `hire` becomes a negative, broad match, for the campaign. The reason is that the shop does not hire out. The 130 clicks only show what it costs.
- "For tall riders" stays. It is a fitting search with too few clicks to say anything.
- "Folding electric bike" gets its own keyword, because the shop has folding bikes to show.
- "Electric bike leeds" is left to the keyword that caught it.

**What the plan says.** Of the 150.20 on searches without a conversion, the negatives would have blocked 143.00. That is the past of one file and no saving to promise.

## 2. One negative blocks too much, the other nothing

A bike workshop has the keywords `bike repair`, `bike repair course` and `bike workshops`, and two campaign negatives, broad match: `course` and `workshop`.

**What the script says.** One finding, A4-1: `course` blocks the keyword `bike repair course`. Nothing on `workshop`, because negatives match no close variant and the keyword says "workshops".

**What the agent decides.** The courses are sold, so `course` goes into `remove_negatives` with that reason. For `workshop` the agent asks the owner what it was meant to stop. If somebody later "repairs" it by adding `workshops`, it will block a keyword that is wanted.

**The lesson.** For negatives, singular and plural are two entries. That is a gap when you want to block, and a trap when you complete a list without looking at the keywords.

## 3. No account, only a list

The shop starts from nothing: three phrases (electric cargo bike, family cargo bike, cargo bike for two kids), a saved landing page that says "From £2,499", a claims file that says "Frame guaranteed for 5 years", and a Keyword Planner download with one row.

**The first try is refused**, with both problems at once:

- "From 2,299 Pounds": the figure 2,299 stands neither on the page nor in the claims file. It was the price of last year.
- "Family Electric Cargo Bikes Here" counts 32, and a headline may have 30.

**The second try passes** with "From 2,499 Pounds" and "Family Cargo Bikes in Stock" (27 of 30). For each figure `ad-lines.csv` names the source: the page for 2,499, the claims file for 5. Nothing checks "in Stock", because it holds no figure. The agent asks the owner.

**The cautions that stay:**

- The negative `hire` rests on a reason only, because there is no search terms file.
- The ad group has one ad, and Google advises two.
- No headline holds a whole keyword by its letters: "Electric Cargo Bikes" is a plural, the keyword is not. That can stay.
- The plan holds no figure of an account. The Planner range of 1,000 to 10,000 searches belongs to one keyword and is no forecast.

## 4. Six weeks later

The plan of case 1 went in. New exports are read with `--previous`.

| Item of the last plan | What the new files say |
|---|---|
| `"electric bike"` | in the account as planned: 215 clicks, 8 conversions |
| `[folding electric bike]` | in the account with another match type: it was added as phrase match. 61 clicks, 5 conversions |
| campaign negative `hire` | in the account |
| search "electric bike hire", blocked by the plan | still 12 clicks, cost 13.20 |

**What the agent makes of it.**

- The folding bike keyword works as phrase match. The agent asks whether that was on purpose, and changes the plan to phrase if it was.
- The 12 clicks on "hire" look like a negative that fails. The agent looks at the dates first: the export begins three days before the negative went in, as the owner remembers. The script cannot know that.
- The rows with the totals show 400 clicks then and 263 now. The two files cover different numbers of days, so the agent compares nothing with them.

`finalize` refuses the carried plan until `reviewed` is `true`. That is on purpose: a plan nobody has read again is an old plan.
