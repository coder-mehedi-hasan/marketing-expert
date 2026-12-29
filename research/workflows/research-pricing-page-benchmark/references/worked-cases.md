# Worked cases

Every company, page and number here is invented.

## 1. A saving that is smaller than stated

Lumo plans rooms for small studios. Its page says "Save 20%" beside the yearly switch. The markup hides the yearly prices at load.

| Plan | Billed monthly | Billed yearly, a month | Worked out |
|---|---|---|---|
| Solo | $12 | $10 | 16.7%, or 2 months |
| Studio | $29 | $24 | 17.2%, or 2.1 months |

G6 says: "The page states a saving of 20%. Its listed prices give 16.7% for Solo and 17.2% for Studio."

The move is of the kind `say`: "Write a saving that the prices give". It rests on `G6`. The first step is to ask who set the 20%, because the price could be the mistake and not the label. The report does not call it misleading. It says that the two figures do not agree.

## 2. Prices that cannot be compared

| Site | Entry price | Compared with Lumo |
|---|---|---|
| Lumo | $12 per user a month, billed monthly | |
| Tarn | $15 per user a month, billed monthly | Yes |
| Fell | 49 euros a month for the whole team | No: another currency, another unit |
| Rill | $9 per user a month, billed yearly only | No: another billing view |

It is tempting to write that Lumo is cheaper than Fell for a team of four. That needs an exchange rate and a team size, and neither is on a page. Only one rival can be compared, so D3 is silent too.

The report sets the four side by side, says why two were left out, and leaves the sum to the reader. If the user wants it for their usual team size, that is their own calculation with their own figure, and it is marked as such.

## 3. A page that no tool may open, and one that a script draws

Tarn's page answers, and its HTML holds 11 words and an empty element with the id `root`. The state is "read, prices need a script". The agent opens the same address once in a browser, saves the text as `tarn.txt`, flips the switch, and saves it again as `tarn-yearly.txt`. Two `look` commands store them as the views `seen` and `yearly`, with the country and a note on the switch.

Fell's robots.txt closes `/pricing`. The agent does not try its browser. It asks the user: "Fell does not want tools on its pricing page. You can open it yourself and paste the text, or we leave Fell out." The user pastes it, and `look --seen-in owner` stores it.

The report says under "Limits" that Tarn was seen in a browser and Fell pasted by the user, both with the day and the country.

## 4. A later run

Three months on, `since-last.csv` holds:

| Site | Change | Came | Gone |
|---|---|---|---|
| Lumo | unchanged | | |
| Tarn | price mentions changed | page: $17 | page: $15 |
| Rill | text changed, same price mentions | | |

Lumo's rows are carried over, and nothing has to be done. Tarn and Rill have `"read_again": false`.

Tarn's row still says $15, so `finalize` refuses it: the page does not hold that price any more. The agent reads the page, writes 17 and "$17", and sets `read_again` to `true`. On Rill's page only a sentence about support changed, so its rows stay.

`changes.csv` then has one line: Tarn, Team, monthly, changed, price, from "$15 USD, per month, seat" to "$17 USD, per month, seat".

The report says that Tarn's list price for Team went from $15 to $17 between the two readings. It does not say why, or what it did to Tarn's sales. Nobody outside Tarn can see that. The agent writes a move only if it matters to Lumo's buyers, and here it wrote none.
