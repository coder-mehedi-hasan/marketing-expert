# Worked cases

Every company, ad and number here is invented.

## 1. An ad that promises more than its page

Lumo sells mattresses. Its own ad B2 says "30% off all beds" and leads to `https://lumo.example/beds`. The landing step reads the page: 412 words, a form, and no 30.

L1 says: "Lumo: https://lumo.example/beds does not hold a figure that its ad names: B2 says "30% off all beds", and the page lacks 30."

The agent opens the page and finds the 30% in a banner that is a picture. So the offer is there for the eye, and the finding is still a fact about the text. The move is of the kind `fix`: "Write the 30% as text on the beds page". It rests on `L1` and `Lumo / B2`. The report says that the banner shows the offer. It does not say how many buyers were lost, because nobody here can know that.

## 2. A long run that proves little

| Advertiser | Oldest active ad | Days |
|---|---|---|
| Tarn | A1, "Sleep better from the first night" | 211 |
| Fell | A4, "Free returns for a year" | 134 |
| Lumo | B1, "Beds made by hand" | 26 |

P1 names the ads of Tarn and Fell, and D7 says that Lumo's oldest active ad is younger than that of every rival.

It is tempting to write that Tarn's ad is a winner. The library does not say so. The ad may have a tiny budget, or nobody may have looked at it since spring. The report says that Tarn has kept it running for 211 days.

The agent still finds it worth a test, for a reason of Lumo's own: buyers mention their first night in reviews. The move is a `test`, rests on `Tarn / A1`, and its `watch` is the cost of a sale in Lumo's account beside the present ad.

## 3. A library that no tool may open

The run has one library, Meta. The user asks: "Just open the Meta Ad Library and get Tarn's ads." The agent does not, and says why: "Meta closes its library to tools, and a browser that I drive is one. You can open it. It takes one search for Tarn and one for Fell. Set the country to Denmark, scroll to the end, select all, copy, and paste into a text file."

The user sends `tarn.txt` and a screenshot of a video ad with words in the picture. The agent stores two views:

- `tarn.txt` with `--seen-in person --how copied`;
- the words of the video, typed into `tarn-video.txt`, with `--seen-in person --how typed --view video`.

"Read this first" says that the library speaks of 45 and that no line of the text repeats more than 18 times. The user had stopped scrolling. They send the rest, and `look` stores it as another view. Three ads stand in both, and each gets one row.

The user has no time for Fell. Its source stays without a view, and the report says under "Limits" that Fell was not looked at in Meta's library. With one rival left there are no findings on differences, and the report says that too.

## 4. A later run

A month on, the user saves Tarn's ads again, with the same country and filters. `look` prints: "Carried over from the last run: A1, A2 and A5."

`finalize` refuses A2: its offer "20% off" is not in the new view. The agent reads the text, finds "25% off" beside the same library id, and corrects the row. Two ads are new and get rows of their own.

| Ad | Change | Field | Before | After |
|---|---|---|---|---|
| A1 | still running | | | |
| A2 | changed | offer | 20% off | 25% off |
| A5 | still running | | | |
| A6 | new | | | |
| A7 | new | | | |
| A3 | not in this look | | | |

The report says that A2 went from 20% to 25% between the two looks, and that A3 was not seen this time. It does not say that A3 failed, or that it stopped. It may have, and it may also stand further down than the user scrolled.
