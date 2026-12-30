# Worked cases

Four invented cases. The sites, products and companies do not exist. In all of them the user sells Fernbook, an invoicing tool, and names the rivals Tidewell and Owlbill.

## 1. A list that asks for tools and earns a commission

Ledgerly Review lists three tools under numbered headings. Line 6 says "We may earn a commission when you buy through our links", line 15 says "Did we miss a tool? Write to us" with a mail link, and the advertising page says "Rankings cannot be bought".

- Rows: three entries, L1 in `paid`, L2 in `ask`, L3 in `paid` too, because money goes there also when a line refuses it, and the route `tips@ledgerly.test` from its `[mailto]` line. The text of the list names Fernbook once, in the entry of Owlbill, so its status is `named`.
- Verdict: `pitch`, resting on `signal:S3`, L2 and L3. The page takes no money for a place, and the user wants to be tested. Had the page said "We take no guest posts", that line would go into `refuses`, and a pitch without it in `rests_on` would be refused.
- First step: "Write to the address for tools and offer a test account". It does not speak of money.
- What the plan does not say: that the commission line is good enough, or that it is not. It shows the words and the fixed sentence.

## 2. A rival's own "best of" page

A page called "7 best invoicing tools" stands on `blog.tidewell.test`. Tidewell is number 1. Nothing on the page invites a suggestion.

- Signal S14 fires, because the list stands on the site of a rival that the user named.
- Verdict: `drop`, resting on `signal:S14`. Why: the list stands on a rival's own site and nothing read invites a suggestion.
- It is tempting to write that the page breaks a rule on independent reviews. The tool makes no such finding. `sources.md` has what the page on that rule says, and that it depends.

## 3. A place that costs money

Birch Guide has a page "Get listed" with the line "Featured listings from EUR 300 a year" and a form. The list page has no numbers and shows no date.

- Rows: L1 in `paid` with the words of that line, and a route of the kind `form`. A text that said "about 350 euros" would be refused, because 350 stands in nothing behind it.
- Signals S4 and S10 fire, and S18 says that the order of the page is not called a rank. The report says "entry 2 of 9 in the order of the page", not "number 2".
- Verdict: `hold`, with a question in `ask`: is a paid place something you want? The report points to `sources.md`, because rules on paid places depend on the country.

## 4. A later run: the product is on the list

Two months later the user measures again with `--previous`. Ledgerly Review now has a fourth heading, "4. Fernbook".

- The list comes with `"read_again": false`, and `since-last.csv` shows the lines that came. The agent reads the page, adds the entry row, corrects the lines that moved and sets the mark to `true`.
- With the old verdict typed in again, `finalize` refuses: Fernbook is an entry, numbered 4 by the page, so the verdict is `listed`.
- `changes.csv` holds the row: your product, Fernbook, changed, `named`, `entry 4`.
- What the report may not say: that the request led to the entry. The tool sees that the page changed, not why.
