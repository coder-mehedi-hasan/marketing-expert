# Two worked cases

Both sites are invented. The numbers come from runs of the script on them, and its tests repeat those runs, so you can check your reading of a run against them.

## Case 1: a shop with a Search Console export

**Kettlebrae** sells loose tea and kettles at `www.kettlebrae.example`. The owner gave a Pages export and a file of searches with their page. Brand: Kettlebrae.

The crawl met 25 pages and one redirect. The Pages export named one more address, `/kettles/temperature-control`, and the script read it: 26 pages that can be indexed.

**The links in numbers.** The median is 1 link from the text. The menu links to `/teas`, `/kettles` and `/guides` from every page. All 12 teas end with "View all teas" inside their main content. The rule for repeated links needs 10 pages here (30% of 26 is 8, and 10 is the least), so these 12 are template links, and `/teas` has no link from the text at all. It is sitewide, so that is no problem.

**Three pages have a reason:**

| Id | Page | Reasons | Links from the text | Depth | Impressions |
|---|---|---|---|---|---|
| t01 | `/kettles/temperature-control` | `no-links`, `few-links` | 0 | unknown | 1,300 |
| t02 | `/guides/cold-brew` | `deep` | 1 | 4 | 90 |
| t03 | `/guides/water` | `generic-words` | 2 | 1 | unknown |

- **t01** is the find of the run. Google shows the page, "temperature control kettle" stands at 13.4 with 800 impressions, and no page of the shop links to it. A crawl alone would not have found it.
- **t03** has two links, "Read more" and "Learn more". Neither says what the page is about.

**Pages without a reason.** `/kettles` stands at 12.5 with 640 impressions, but it is sitewide. `/teas/gunpowder` stands at 11.8 with 210, and its 1 link is not fewer than the median. "Gooseneck kettle" stands at 8.9, and that page has 2 links.

**Judging t01.** Four places were listed:

| Id | From | Sentence | Mark |
|---|---|---|---|
| t01-1 | `/kettles` | Every **temperature control kettle** we sell holds its heat for half an hour. | |
| t01-2 | `/teas/gunpowder` | A **kettle with temperature control** keeps this green tea sweet. | |
| t01-3 | `/guides/green-tea` | A **temperature control kettle** descaler belongs in the same cupboard as the kettle itself. | holds the name of another page, `/care/descaler`, and 1 more sentence on this page |
| t01-4 | `/care/descaler` | none | related page |

The first two were taken as they are. The third is about the descaler, so a link to the kettles would mislead. But the mark says that the page has another sentence. It stands below the table under "Other sentences", and it is the best of all: "Let the water cool, or use a kettle with a temperature control and set it to 75 degrees." The agent copied it into `sentence` and set the words to "kettle with a temperature control". The guide has 61 clicks, more than the other two. The fourth was left out.

**Judging t02.** One related page and no sentence. The agent wrote one for the end of `/guides/green-tea`: "On a hot day the same leaves make cold brew tea at home." It is true, and it tells a reader something without the link. The owner was asked to confirm it.

**Judging t03.** "Good water matters for tea more than the pot does", with the words "water matters for tea", was taken.

**The result:** 5 links to add for 3 pages, 1 in a new sentence, no caution. `/guides/green-tea` gets three of them, which is the most without a caution.

**Links to fix: 3 rows.** The two generic links to `/guides/water`, and one link through a redirect: the green tea guide links to `/old-kettles`.

**The first link:** row 1 of the sheet, from `/kettles` to the kettle page. No row has a caution, so the first one counts. The kettle page has the most impressions of the three, and no link at all.

**What the report did not say:** that five links would move the kettle from 13.4, or that three links are the right number.

## Case 2: a small blog without an export

**Fernmoor** is a garden blog at `fernmoor.example`. There is no Search Console export. The owner gave a list with one post they could not find on the site any more, `/leaf-mould`, and named `/compost-bin` as the page that matters.

7 pages were read. "Read this first" had four lines: the pages read, the rule for repeated links not used because it needs 20 pages, no export, and `few-links` not applied for that reason. `sitewide` stayed blank, because it needs 10 pages.

| Id | Page | Reasons | Links from the text | Places |
|---|---|---|---|---|
| t01 | `/compost-bin` | `priority` | 1 | 1 |
| t02 | `/leaf-mould` | `no-links` | 0 | 1 |
| t03 | `/tomatoes` | `generic-words` | 1 | none |

**A match that is no match.** For the compost bin the script offered this from `/slugs`: "Slugs love wet leaves, so keep the **compost away from the bin** and the beds." All words are there, and the sentence is about slugs. It was left out. Raised beds need compost, so the agent wrote a new sentence for `/raised-beds` under `extra_links`: "Ours comes from the compost bin we built from four pallets." The place: after the sentence that ends in "garden compost". The owner knows whether it is true, so it went under "Open questions".

**A simple one.** `/tomatoes` says "Feed them with **leaf mould** or compost from the second week on." It was taken.

**No place found.** For the tomatoes the script had nothing: the name is "Growing tomatoes outdoors", and no page has all three words. `02_links.md` said "No sentence found on another page", and that rewording the link the page has is the quickest fix. The agent also ran `page` on the other posts and found "Growing tomatoes in raised beds saves your back in summer" on `/raised-beds`. It went into `extra_links` with the words "Growing tomatoes".

**The result:** 3 links to add for 3 pages, 1 in a new sentence, no caution. **Links to fix: 1 row**, the word "here" that leads from the start page to the tomatoes.

**What the report said about rankings:** nothing was measured. It asked for a Pages export for the next run.
