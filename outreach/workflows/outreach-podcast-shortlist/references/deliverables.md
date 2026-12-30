# What is handed over

## The report: `podcast-shortlist.md`

You write it from `04_shortlist.md`, in the run folder. Leave out a section only where the template says so. Keep to what the files hold.

```markdown
# Podcast guest shortlist for [name]

[Date]. [n] shows looked at, [n] read, [n] to pitch, [n] for later, [n] dropped.

**Start with this:** [one action: which show to write to first, by which route, and what to offer]

## In short

[Three to five sentences: what kind of shows fit, how many publish a guest route, what is weak in the list]

## What this list can and cannot show

[From "What this can and cannot show" in 04_shortlist.md. Keep the lines on audience, on routes and on the labels]

## The shortlist

| Order | Show | Last episode | Rhythm | Guests seen | How to pitch |
|---|---|---|---|---|---|

## Show by show

### 1. [Show]

- **Why it fits:** [your sentence, with the episodes and their dates]
- **Recent guests:** [names, each with its episode]
- **How to pitch, in the show's own words:** "[quote]" [address, where it stands, when it was seen]
- **What to offer:** [the angle, with the episode it builds on]
- **Check first:** [the lines of "Check before you use it" that name this show]

## For later

[One line for each show: why it may fit, and what is missing]

## Dropped, and why

[By reason. One line for each reason, with the shows]

## What changed since last time

[Later runs only, from changes.csv and since-last.csv]

## Limits

[How many episodes were read of each show and when. What was found and not read. Searches that brought nothing. Pages that nobody could open. That the word lists are English]

## Open questions

[What you assumed, and what only the user can answer]
```

Rules for the text:

- Quote the show in quotation marks, and write nothing in quotation marks that it does not say.
- Write "none found in what was read", not "has no guest page".
- Call active, slow, silent and the rhythm this tool's labels once, near the first table.
- Give no figure on an audience, except as the show's own claim in quotation marks.
- Say who saw a page that came from a look, and when.
- Do not paste whole episode texts. The run folder is a working copy.

## The files of a run

| File | Written by | What it holds |
|---|---|---|
| `01_shows.json` | `collect`, `routes`, `look` | Everything that was read and counted. Never the key or the secret |
| `shows/s01.txt` | the same | The text of one show with line numbers: its description, then each episode |
| `pages/s01.guest.txt` | `routes`, `look` | One page of a show's site, or one look |
| `02_found.md` | the same | What the agent reads: problems first, then all shows, then show by show |
| `03_shortlist.json` | `collect`, then the agent | The agent's decisions |
| `since-last.csv` | `collect --previous` | One row a show: what changed since the earlier run |
| `shortlist.csv` | `finalize` | The shows to pitch in their order, then those for later |
| `shows.csv` | `finalize` | Every show considered, with its figures, the decision, the reason, or why it was not read |
| `guests.csv` | `finalize` | One row for each guest the agent named, with the signs the script had for that episode |
| `episodes.csv` | `finalize` | Every stored episode, with its signs, candidate names and subject words |
| `routes.csv` | `finalize` | Every stored line on guests and contact, and whether the agent's route uses it |
| `changes.csv` | `finalize`, on a later run | One row for each change |
| `04_shortlist.json`, `04_shortlist.md` | `finalize` | The counts, what to check, the shortlist with its evidence |

The CSV files open in a spreadsheet. A cell that begins with `=`, `+`, `-` or `@` gets an apostrophe in front, so that a text from a feed cannot run as a formula.

**How the head line of `04_shortlist.md` counts.** "To pitch", "for later" and "dropped" count the shows that were read, by their decision. A show that is dead in the index is not read. It counts under "not read", stands in the part "Found or given, and not read", and carries `drop` and `ended` in `shows.csv`.

## Columns that need a word

| Column | What it means |
|---|---|
| `episodes_in_last_90_days` | Full episodes 0 to 90 days before the day of the run. "20 or more" when the number of episodes read was the limit |
| `median_gap_days`, `rhythm` | From the latest 12 full episodes at most. No rhythm with fewer than 3 gaps |
| `late_for_own_rhythm` | Empty when there is no rhythm |
| `guest_sign_episodes` | Full episodes with any sign: a person tag, a name in the title, or words such as "my guest" |
| `subject_episodes` | Full episodes with any of the subject words in the title or the text |
| `route_seen` | The date of the newest episode that carries the words, or the day on which the show or the page was read |
| `check_first` in `shortlist.csv` | The lines of "Check before you use it" that belong to this show, with ` \| ` between them. For a route that comes from a look: who saw it, when, and the note. Empty when there are none. Lines on the whole run stand only in `04_shortlist.md` |
| `used` in `routes.csv` | The agent's route stands on this line |
