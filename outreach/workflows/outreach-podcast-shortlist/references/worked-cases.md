# Four worked cases

All shows, people and companies here are invented.

## 1. A clean pitch

`02_found.md` says of `s02 Till Room`: active, latest episode 4 days ago, weekly, guest signs in 14 of 20 full episodes, "pricing" in 6. One line under "Lines on guests and contact":

> [guest] show: "Want to be a guest? Tell us your story at pitch@tillroom.example". Addresses: pitch@tillroom.example

The agent reads `shows/s02.txt`. Episode `s02/e03` is "Raising prices with Ana Berg". The guest of this run, Mia Holt, has raised prices three times and can talk about what went wrong.

- `decision` pitch, `takes_guests` yes, one guest row: Ana Berg, `s02/e03`.
- `route`: kind `guest route`, words "Want to be a guest? Tell us your story at", where `show`, address `pitch@tillroom.example`.
- `angle`: "Ana Berg told how a price rise went well. Offer the other side: a rise that went wrong and what was changed." Tied to `s02/e03`.

The angle holds no number that the text does not hold. "Three times" is a fact on the guest and not on the show, so `finalize` would refuse the digit 3 in `angle` unless the show's text or figures hold it. The agent leaves it out and puts it into the report.

## 2. Names in every title, and no guest

`s05 Fell and Tarn` has "with Tom Hale" in 18 of 20 titles. The script lists Tom Hale as a repeated name and counts no guest sign from it. The other two episodes have the title pattern "with Kim Lo".

The agent reads the text. Tom Hale presents every episode, and Kim Lo stood in for him twice. There was no guest.

- `decision` drop, `drop_reason` `no guests`, `takes_guests` no.

The opposite happens too. `s06 Plain Numbers` has no guest sign at all, because its titles are only topics. Its texts say "Li Wei runs a bakery and tells us how". The agent writes the guest row for Li Wei with the episode. The name stands in the text, so the row is accepted, and a caution says that the script had counted no sign there.

## 3. A route that is only a contact, and a site that says no

`s08 Northline` publishes monthly and fits well. Its feed says "Get in touch: hello@northline.example". Nothing there mentions guests.

`routes` says: closed by robots.txt. The agent does not open the site in its browser. It asks the user, who opens the page on their own computer, copies the text into a file and hands it over:

```bash
python3 "SKILL_DIR/scripts/podcast_shortlist.py" look --out podcast-out --show s08 --label contact --file northline.txt --seen-in owner
```

The page says "We are not accepting guest pitches this season."

- `route`: kind `says no`, with these words, where `page:contact`.
- `decision` drop, `drop_reason` `says no to pitches`.

Without that page the honest row would have been `general contact` with the address from the feed, and a caution in the result. It would not have been `guest route`.

## 4. A later run

Two months later the agent runs `collect --previous`. `since-last.csv` says:

- `s02 Till Room`: new episodes, 8. The references moved with their episodes: `s02/e03` is now `s02/e11`, and the row says so.
- `s04 Ledger Hour`: status changed, from active to slow. Its row has `"read_again": false`, and `finalize` refuses until it is dealt with.

The agent reads `s04` again. The latest episode says that the show takes a break until spring. The decision changes from pitch to later, `order` becomes null, and `read_again` becomes true. The next show moves up in the order.

`changes.csv` then holds the changed decision, the changed status and the new episodes, and the report gets the section "What changed since last time".
