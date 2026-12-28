# Worked cases

Two invented sites. The tests run both, so the numbers here are what the script gives.

## Case 1: a shop that changed its domain

**The site.** Brackwater Kites sells kites at `https://www.brackwater.example/`. Until two years ago it was at `brackwater-kites.example`. The owner has a list of eight old addresses and says that the old domain is still theirs.

```bash
python3 "SKILL_DIR/scripts/redirect_audit.py" measure --site https://www.brackwater.example/ --out redirect-audit-out --also-host brackwater-kites.example --urls old.txt --no-param-test
```

**What was found.** 20 addresses were followed: 4 forms of the host, 8 from the list, and 8 that the pages link to.

| Id | Class | Findings | Pattern or final page | Addresses | Fix kind |
|---|---|---|---|---|---|
| G1 | problem | C6 | `=> 404` | 1 | target |
| G2 | improve | K1 | `302 path => page` | 1 | decide |
| G3 | improve | S1 | internal links to redirecting addresses | 1 | links |
| G4 | improve | L1 | `301 scheme > 301 host > 301 path => page` | 6 | rows |
| G5 | improve | L1 | `301 scheme > 301 www => page` | 1 | rows |
| G6 | improve | S4 | forms of the host | 1 | front |
| G7 | improve | T1 | the start page | 1 | page |
| G8 | note | S5 | no HSTS header | 1 | front |

**How to read it.** G4 is the story of the site: first https, then the new domain, then `/shop/` became `/kites/`. Every move was right when it was made, and together they are three hops. G4 has six addresses with one pattern and is still no `rule`, because its hops change the host and the path. Each address gets its own rows.

G5 and G6 are the same thing seen twice: `http://brackwater.example/` needs two hops to reach the main form. One fix covers both.

**The decisions.**

- **G1, `fix`.** `/shop/sled-kites` on the old domain answers 404. The script offers `/kites/sled`, which holds two of the three words. Its title is "Sled kites", so the subject is the same, and it becomes the target.
- **G2, `ask`.** `/repairs` leads to `/service` with a 302. Is that move for good? Only the owner knows.
- **G3, `ask`.** The link to `/repairs` waits for the answer on G2.
- **G7, `keep`.** `/sale-2019` ends on the start page. The sale is over and nothing took its place. The caution in `04_summary.md` says that 1 old address keeps ending there. Google's page on site moves warns about many old addresses sent to one page that does not fit, and says nothing about a single one. To let it answer 404 would be right too.
- **G8, `ask`.** A browser that knows the host as an HSTS host uses https before it loads the address (RFC 6797), so every page has to work on https first. The choice is the owner's.

**The fixes.**

1. Send the old shop addresses straight to the kite pages (G4, G1).
2. Send http without www straight to the main form in one 301 (G5, G6).

**The map** has 14 rows. Twelve come from G4: the six addresses of the list, and the six https addresses in the middle, which are two hops from the end themselves. They are nowhere in the owner's list, but other sites may link to them. One row comes from G1 and one from G5.

**What not to say.** That the three hops cost the shop its rankings. Nothing that was read gives a figure. "Three hops where one would do, and Google advises to go straight to the end" is what can be said.

## Case 2: a move that was half carried out

**The site.** Tallow and Finch teaches languages at `https://www.tallowfinch.example/`. In spring the old `.php` pages were replaced. The owner has the plan with five rows, and one address that stands in all their ads: `/start`.

```bash
python3 "SKILL_DIR/scripts/redirect_audit.py" measure --site https://www.tallowfinch.example/ --out redirect-audit-out --no-crawl --map map.csv --landing ads.txt
```

**The map check.**

| Old | New | State | What happens |
|---|---|---|---|
| `/german.php` | `/courses/german` | `as mapped` | One 301 |
| `/french.php` | `/courses/french` | `by a chain` | Over `/french`, so two hops |
| `/latin.php` | `/courses/latin` | `temporary` | One 302 |
| `/fees.php` | `/prices` | `elsewhere` | It ends on the start page |
| `/greek.php` | `/courses/greek` | `new address fails` | The new page answers 404 |

One row of five does what the plan says. Without the plan, `/fees.php` would only be an address that ends on the start page. With it, the right target is known.

**The parameter test.** `/start` leads to `/prices` in one 301, which looks fine. With parameters it leads to `/prices` without them: `dropped`, `utm_source` and `gclid`, at hop 1. Google's help for Ads says that campaign information is lost when a redirect does not pass it on.

**The order of the fixes.**

1. Pass the parameters on at `/start`, or put `/prices` into the ads. The ads run today.
2. Publish the Greek course at `/courses/greek`, or change the plan. Its `/greek.php` gets a target only once that page exists. Until then it stays `null`, with that reason as the `why`.
3. Send `/fees.php` to `/prices`. The map check is decided `fix`, which means: do what the map says.
4. Make `/latin.php` a 301, and send `/french.php` straight to the course.

**The map** has four rows. The one for `/start` goes where the redirect goes today. Its `note` says what has to change: "Pass the query string on unchanged. Today utm_source and gclid are dropped at hop 1."

**The next audit.** After the change, `measure` with `--previous` and the same map. Rows that were carried out are `done`, and the map check should say `as mapped` for all five.

**What not to say.** That the ads have wasted money. The test shows that the parameters are lost on the way. It does not show how many clicks that touched.
