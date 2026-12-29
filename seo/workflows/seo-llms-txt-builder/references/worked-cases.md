# Worked cases

Every site, page and number here is invented.

## 1. A line that says nothing

The page `/repairs` of a bicycle workshop holds: "Drop-off on weekdays before 10. Most repairs are done in 2 working days. A check-up costs 35 euros, parts not included."

| Line | What is wrong or right |
|---|---|
| "Your bike deserves the best care in town!" | Praise. It names nothing the page holds |
| "Repairs" | It repeats the name. `finalize` refuses it |
| "Fast repairs within 24 hours" | The page says 2 working days. `finalize` refuses the 24 |
| "Drop-off times, repair time of about 2 working days, and the 35 euro price of a check-up" | An agent that is asked "what does a check-up cost" knows that the answer is here |

## 2. A file that is a sitemap

The workshop's shop system wrote a file with 640 links in one section, named after the titles, with no notes. `check` prints F15 (640 of 640 entries have no notes) and F20.

Each link works, so nothing is broken. The file still fails at its job: an agent that reads it knows no more than from the sitemap. The new file lists 34 pages in five sections. The report says so in one sentence: "The old file listed every product. The new one lists the ten groups of products and says what is in each."

What went into `left_out`: the single product pages that the tool had proposed, each with "covered by its group page".

## 3. A small file that is complete

```markdown
# Hollin Cycle Works

> Bicycle workshop and shop in the invented town of Hollin. Repairs, used bikes and hire by the day.

The workshop repairs pedal bikes and electric bikes. It does not repair motorcycles, and it does not ship bikes.

## Services

- [Repairs](https://www.example.com/repairs): Drop-off times, usual repair time and the price of a check-up
- [Hire](https://www.example.com/hire): Day rates for city bikes and trailers, the deposit, and what to bring

## Shop

- [Used bikes](https://www.example.com/used): What is for sale now, with frame size, year and price

## Contact

- [Visit us](https://www.example.com/visit): Opening hours, address, and how to come by train
```

The second paragraph is the part that no page says clearly. It came from the owner, who is asked about motorcycles every week. Such facts belong in `details`.

## 4. A file for the documentation only

A maker of a scheduling program wants a file for `/docs/`. `measure --site https://www.example.com/docs/` proposes only pages below `/docs/`, and the file belongs at `/docs/llms.txt`.

The site answers `/docs/install.md` with Markdown, so the tool finds a copy for 41 of 44 pages and links the copies. The three others are linked as pages, and the report names them.

One question of the test finds no link: "How do I move from the old version?" The page exists, and nothing links to it. The agent measures again with `--must /docs/upgrade`, then lists it.

## 5. The live file is a web page

`check --site https://www.example.com/llms.txt` prints one blocker, A4: the answer is a web page. The site answers every unknown address with its start page and the status 200. So there is no file, although the address "works" in a browser.

The report says two things. The file has to be served at its address as text. And the server should answer 404 for pages that do not exist, which is a matter for `seo-technical-audit`.

## 6. A later run

Four months on, the workshop runs `measure --previous llms-txt-out`. `since-last.csv` holds:

| Page | Change |
|---|---|
| `/repairs` | text changed |
| `/hire` | unchanged |
| `/used` | text changed |
| `/winter-storage` | new page |
| `/tours` | gone: it answers 404 |

The check-up now costs 39 euros. The line named the price only in words, so it still fits: the agent reads the page, leaves the line and sets `"reviewed": true`. A line with "35 euro" would have been refused, because the page does not hold that figure any more.

`/used` changes every week. Its line says what kind of thing the page holds and names no bike, so it stays right. Write lines for such pages that way.
