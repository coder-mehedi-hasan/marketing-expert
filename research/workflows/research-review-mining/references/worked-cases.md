# Worked cases

Every company, review and number here is invented.

## 1. The quote that was almost right

Fernbook makes rotas for small studios. One review reads: "Love it, but the sync with my work calendar breaks every other week."

The agent types: "sync with my calendar breaks every week". `check` answers that the review does not hold it, that the nearest passage parts at word 4, and that the quote has "calendar" where the review has "work".

The agent copies the passage: "the sync with my work calendar breaks every other week". The point stands. "Every other week" is half as often as "every week", and the first version would have gone into a report with quotation marks around it.

The same review also gives a second point, `praise`, but not with the quote "Love it": that is two words, and it says nothing about a theme. The agent leaves it out.

## 2. A difference that comes from the site

| | Fernbook | Tidewell |
|---|---|---|
| Site | An app store with one free text box | A software site that asks "What do you dislike?" |
| Coded reviews | 40 | 40 |
| Fault the price | 4 | 14 |

The mark is `clear`, and the finding is `D4`: Tidewell is faulted for its price in a clearly larger share.

It is tempting to write that customers find Tidewell dear. But every reviewer of Tidewell was asked for something they dislike, and nobody was asked that about Fernbook. The caution on different sites says so.

The report gives both counts, names the two sites in the same paragraph, and calls it a lead. The move is of the kind `ask`: "Ask three customers who came from Tidewell what they paid there". It rests on `D4` and forecasts nothing.

## 3. Pasted text, and a rival with few reviews

The agent first shows the user what the terms of that site say on copying, and the user decides that they allow it. Then the user copies 12 reviews of Oakslot by hand from a public page. The page shows the name of each reviewer, the stars, the text and a reply from Oakslot.

The agent saves the paste untouched as `oakslot-raw.txt`, outside the run folder. It makes a second file, cuts out the names and the replies, adds `rating:` lines and puts `---` between the reviews. `read --raw` refuses it: block 7 holds "The export is great and the reports are slow", and the raw copy has two sentences there. The agent had joined them. It splits them again as they stood, and the file is read.

With 12 coded reviews there is no share and no mark. Every pair with Oakslot reads `too few`. The report says "3 of 12 coded reviews of Oakslot praise the export", shows the quotes, and says that this is too little for a comparison. It does not write 25%.

## 4. A later run

Four months on, the user brings a new export of Fernbook. `since-last.csv` holds:

| Product | Coded last time | To code now | Carried over | New | To code again | No longer in the set | Changed by writer |
|---|---|---|---|---|---|---|---|
| Fernbook | 40 | 63 | 38 | 24 | 1 | 2 | 1 |

38 reviews need no work, and 38 and 24 and 1 make the 63. The one to code again had `same_as` last time, and the review it repeated is one of the 2 that are gone. `02_found.md` says so. It praises the price, and the agent codes that. The agent also codes the 24 new ones, one of which is an old review that its writer changed from "sync is broken" to "sync works since the update".

`changes.csv` has this line for complaints on Calendar sync: 12 of 40 last time, 13 of 63 now, 2 of 24 among the new reviews.

The report says that 2 of the 24 new reviews fault the sync, after 12 of 40 in the last run, and that Fernbook released a new sync in between, as the user told. It does not say that the release did it. People who were annoyed may simply have written already, and nobody chose these reviewers at random. The question goes under "Open questions": how many support mails on sync came in before and after?
