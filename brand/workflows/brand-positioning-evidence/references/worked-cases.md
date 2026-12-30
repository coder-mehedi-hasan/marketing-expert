# Worked cases

Every company, person and number here is invented.

## 1. The claim that nobody said

Larkshift, a rota tool for cafes, leads with "Staff rotas without the spreadsheet". There are 9 interviews in customers' own words.

| Theme | Own claim lines | For | Mark |
|---|---|---|---|
| No more spreadsheet | 3 | 0 | `no customer words` |
| Read on a phone | 0 | 4 | `said, not claimed` |

It is tempting to write that customers do not care about spreadsheets. The notes do not say that. The interviewer never asked what people used before.

The report says: "Your pages claim it on 3 lines, and none of 9 sources in own words says it (`P3:No more spreadsheet`)." The first move is of the kind `ask`: put one open question on the time before Larkshift into the next interviews. The second is of the kind `say`, rests on `P4:Read on a phone` and `V3`, and tries a line on phones in one place first.

## 2. The salesperson's notes

Six files come from sales calls. In five, a salesperson wrote sentences such as "Loves the speed". One is a transcript.

The five are added with `--words reported`, the transcript with `--words own`. On "Rota in minutes" the sheet then shows `for_own` 1 and `for_own_reported` 5, and the mark is `thin`.

With all six as own words the mark would have been `backed`. But "loves the speed" is what the salesperson heard, or hoped to hear. The report gives both counts in one sentence: "1 source in own words says it, and 5 reported notes say that a customer did." The move is of the kind `prove`: ask two of the five customers to say it themselves.

## 3. Backed, and faulted

A review mining run and 3 interviews give 63 sources about Larkshift. On "Calendar sync" 4 speak for it and 20 against it. No page claims it.

The mark is `said, not claimed`, and `P4` fires, because 4 is above this tool's own line at 3. Read alone, `P4` looks like an invitation to put calendar sync on the home page. The finding goes on: "20 sources speak against Larkshift on it", and a caution names the theme.

The move is `ask` and not `say`: find out which calendars fail before a word goes on a page. It rests on `theme:Calendar sync`, which holds both figures.

## 4. The quote that was almost right

The stored passage reads: "We had next week's rota done before the kettle boiled."

The agent types "we had next week's rota finished before the kettle boiled". `check` answers that no passage holds it, that the nearest one parts at word 6, and that the quote has "finished" where the note has "done". The agent copies the words.

Another point quotes "so you would say it saves you time". The message says that these are your own side's words: the interviewer said it, and the customer answered "I suppose". A yes to a leading question is no point. The agent leaves it out.

In the same note a line begins "Marnie:". Nobody named that label, so its words were counted with those of the speaker before it. `add-notes` had printed the label once. The file is read again with `--customer "Marnie"` and `--replace --label interview-1`, `prepare` carries the points over, and `check` tests them against the new passages.
