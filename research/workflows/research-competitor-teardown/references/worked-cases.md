# Worked cases

Every company, page and number here is invented.

## 1. A claim, a count and a reading

Lumo sells class booking to yoga studios and wants to know why it loses deals to Tidewell.

| Id | Kind | Statement | What stands behind it |
|---|---|---|---|
| T1 | quote | Leads with speed: a booking in under a minute | "Book a client in under a minute" (home line 3) |
| T2 | quote | Says that 1,200 studios trust it | "Trusted by 1,200 studios" (home line 5), its own figure |
| L1 | quote | Promises classes without paperwork | "Classes without the paperwork" (Lumo, home line 2) |
| R1 | reading | Speed is the pitch, and 2 release rows carry the theme Booking | T1, `count:Tidewell:releases.theme.Booking` |

The first draft of R1 said "Tidewell is growing fast and its revenue must be rising". `finalize` refused the word "revenue". The agent then dropped "growing fast" too. No check caught that part, but nothing on the pages holds it.

The move: "Name our own booking time on the home page", of the kind `say`. It rests on T1 and L1. The first step is to time ten bookings. If Lumo turns out to be slow, the move becomes another one, and that is worth knowing before the page is written.

## 2. A careers page on a job board

The tool reports for Fernhill: jobs, on another host, `boards.example/fernhill`. The home page of Fernhill links there with the word "Careers", so the agent fetches it. The title carries Fernhill's name, so the page stays in the run. Without the name, `forget` would have taken it out.

It holds five links. Four are roles: three in sales, one in engineering. The fifth is "Join our talent pool" and gets no row. S5 says that 3 of the 4 open roles are in sales.

| Written | Kept |
|---|---|
| Fernhill is building a big sales team | No. The page shows openings, not the size of a team |
| 3 of the 4 roles that Fernhill advertises are in sales | Yes. It rests on `signal:S5:Fernhill` |

The move is of the kind `ask`: find out from two lost customers whether a salesperson called them. The report names the caution that the page is on another host.

## 3. A short page, a script page and a closed page

| Page of Brackwater | State | What the agent does |
|---|---|---|
| Pricing, 18 words: "Every studio is different. Contact sales for a quote." | read, and marked short | Quotes it. A page can be complete at that length. S3 fires because it shows no price and points to sales |
| Product, an empty `div` with the id `root` | read, needs a look | Opens it once in the browser, saves the text, and stores it with `look --seen-in browser` |
| Customers, answered 403 | refused | Does not open it. Asks the user, who opens it and pastes the text: `look --seen-in owner` |

The report says which lines rest on a look in a browser and which on a page that a person saw and pasted, and when. Without the user's help the customers page would have stayed out, and the report would have said so.

## 4. A later run

Three months later Lumo measures Tidewell again with `--previous`. The site has `"read_again": false`, and `since-last.csv` names two pages with another text: home and changelog.

- T1 is refused: the words are gone. The home page now says "The calm way to run a studio". The agent rewrites T1 with the new words.
- T2 is refused with a hint: the words stand on line 6 now. The agent corrects the number.
- Two entries are new on the changelog. The agent adds two release rows.

`changes.csv` lists the first heading before and after, T1 as changed, two new releases, and the counts that moved. The old move on speed is not carried over, and that is right: the rival no longer leads with speed. The new reading says that the promise changed from speed to calm. It does not say why, because no page does.
