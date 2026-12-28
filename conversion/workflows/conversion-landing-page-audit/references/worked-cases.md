# Worked cases

Both companies are invented. The pages stand in `scripts/test_landing_audit.py`, and the tests repeat the figures given here.

## Case 1: an ad promises one figure, the page gives another

Tidewater Freight sells truck planning to warehouse teams. An ad says "Cut empty truck space by 20%". The page opens with "Welcome to the future of freight" and a button "Learn more". Further down stand two customers, one result, and a form with three fields and the button "Submit".

**Measure** with `--promise "ad: Cut empty truck space by 20%"` finds ten failed checks, in this order:

| Check | Weight | Found |
|---|---|---|
| M3 | major | 20% is not on the page |
| A4 | major | 2 of 2 buttons do not say what happens: "Learn more", "Submit" |
| F1 | major | 2 of 3 fields have no label: the email and phone fields have a placeholder only |
| F5 | major | the form's button is "Submit" |
| S4 | minor | 1 script in the head |
| S2 | minor | the first picture is lazy-loaded |
| S3 | minor | 1 of 1 picture without both sizes |
| F2 | minor | the email field has type text |
| F3 | minor | 2 of 3 fields without autocomplete |
| S5 | minor | the first picture has 640 KB |

M4 passes: "cut", "empty", "truck" and "space" all stand at the top. The words match and the figure does not. The page says that Oakline Foods cut empty truck space by 18%.

**The judgment.** The line under the headline, "helps warehouse teams plan full trucks from one screen", tells a stranger what it is and who it is for. J1 and J2 pass on it. J3 fails, because nothing at the top says what the team gets. J4 fails on the figure. J6 fails, because "Learn more" does not say what comes next.

**What not to do.** The quick repair would be a headline with 20%. Nobody has shown that 20% is true. The page's own figure is 18%, so the script accepts "Cut empty truck space by 18%, as Oakline Foods did". It refuses a headline with 40%, which stands nowhere. One with the 20% of the ad it accepts with a caution: ask the user whether that figure still stands. Whether the ad or the page is right goes to the user under "Open questions".

**The rewrites** of the headline lead with different things:

1. The outcome: "Send fewer half-empty trucks"
2. The audience: "Truck planning for warehouse teams"
3. The proof: "Cut empty truck space by 18%, as Oakline Foods did"

**The fixes.** Buttons first, because both leave the visitor guessing at the moment of the click (A4, F5, J6). Then labels for the email and phone fields (F1). Then the headline and the figure (J3, J4, M3).

**The counts.** October had 30 conversions from 1,000 visits, November 48 from 1,000:

- October: 3.00%, and 2.11% to 4.25% fits that count.
- November: 4.80%, and 3.64% to 6.31% fits.
- If both rates were truly equal, a difference at least this large would come up about 1 in 27 times. That is unlikely to be chance alone.

The report still does not say that the page did it. These are two months, and the ads, the season and the visitors may have changed with the page.

## Case 2: a page that is mostly right

Fernhill sells rota software to cafes and runs a page for one newsletter. It has the headline "Plan next week's rota in ten minutes", one button "Start a free 14-day trial", and under it "No credit card needed. Cancel any time." A cafe manager is quoted. There is no menu and no form.

The script read a saved copy with `--no-fetch`. It found no failed check in the 105 words of the copy. Everything that needs a request is "not checked", which is not the same as fine.

**The judgment.** J1, J2, J3, J5, J6, J9 and J11 pass, each with a quote. J7 fails: the quotation names a cafe, but the page has no customer it presents as such. J8 fails: "5 to 50 staff" is a figure and no result. P2 passes all the same, because one kind of proof is enough. Nobody looked in a browser, so J12 is "not checked".

**The outcome** is no fix of weight major or blocker, and two minor checks to mention. That is a complete audit. A list of ten small changes would only hide that the page is sound. The useful next step is a look on a phone.

**The counts.** The first newsletter brought 3 trials from 90 visits, the second 8 from 95:

- 3.33%, and 1.14% to 9.35% fits that count.
- 8.42%, and 4.33% to 15.75% fits.

The second rate looks more than twice as good. If both were truly equal, a difference at least this large would still come up about 1 in 5 times, so it could well be chance. The sentence for the user: "These counts cannot tell the two apart. Collect more visits before you decide."
