# Worked cases

Two invented companies. The tests in `scripts/test_ai_site_audit.py` run both, so every number here follows from the rules.

## Case 1: Larkfield Pumps shuts out the wrong crawler

Larkfield Pumps sells pumps to farms. The owner says: "We want to turn up in AI search. We do not want anybody to train on our pages." So the intent is `search=allow,user=allow,training=block`. The site's robots.txt:

```
User-agent: *
Disallow: /cart/

User-agent: GPTBot
User-agent: OAI-SearchBot
User-agent: ChatGPT-User
Disallow: /

User-agent: Googlebot
Allow: /
```

Somebody put every name of one operator into one group. Three names, three different jobs.

| Check | Result | Why |
|---|---|---|
| A2 | fail, major | `OAI-SearchBot` is shut out. It is the one that shows sites in ChatGPT's search. Not a blocker, because Googlebot and bingbot may read the site |
| A3 | fail, major | `ChatGPT-User` is shut out. Its operator says robots.txt may not apply to it, so the line states a wish that nobody has |
| A4 | fail, major | Only `GPTBot` of the seven training names is shut out. The other six are allowed |
| A5 | fail, minor | No group names the shared signal |
| A8 | fail, major | The log has 14 requests of `PerplexityBot`, and 9 got 403. That is 64%. robots.txt allows it, so something else turns it away |

Nine rows of `access.csv` say "not as you want": the two above, the six training names, and the shared signal.

Two details of the table:

- `Applebot` is allowed by "Googlebot's group (Apple's rule)". Nobody named it, and Apple says that it then follows the rules for Googlebot.
- `/cart/` is shut to bingbot and open to Googlebot, because Googlebot has a group of its own and the `*` group no longer counts for it. A cart has nothing to quote, so this is a line for the report and no fix.

**The fixes, in order:**

1. Take `OAI-SearchBot` and `ChatGPT-User` out of the group with `GPTBot` (A2, A3). Small, developer.
2. Ask whoever runs the firewall why `PerplexityBot` gets 403, and let it through (A8). Medium, developer.
3. Add the other six training names and the shared signal to the group with `GPTBot` (A4, A5). Small, developer.

Fix 1 comes first because it undoes a mistake in the search the owner wants. Fix 3 carries out a wish and brings nobody to the site.

Before the new file went live, the draft was checked:

```bash
python3 "SKILL_DIR/scripts/ai_site_audit.py" robots --file draft.txt --intent training=block
```

No row says "not as you want". A2 to A5 pass in the next audit.

**What the report does not say:** that ChatGPT will now cite the site. It says that the crawler for its search may read it again, and that the operator gives about 24 hours for a change to count.

## Case 2: Tidemark Tea hides its price

Tidemark Tea sells tea to cafes. The owner gives three facts: the name, `price: $18 a kilo` and `founded: 2014`. The price page is named with `--page`.

| What | Result | Why |
|---|---|---|
| R1 on `/prices` | fail, major | The HTML holds 2 words, "Loading prices", and an empty element that a script fills |
| `name` | stated | It stands in the text of the start page |
| `founded` | image only | It stands in the alt text of a picture of the shop sign and in no sentence |
| `price` | nowhere | No page that was read holds $18 |
| F1 | fail, major | One fact stands nowhere |
| Near miss | "The price is $16 a kilo." | A sentence of the post about oolong, with another figure |

The look at `/prices` gives 412 words, the heading "Prices by the kilo" and the type `Product`. So R2 fails: 410 words more than the HTML, far over 100 words and 30%. R4 fails too, because the HTML holds no `Product`.

**What the agent judged:**

- F2: `contradicted`. The owner confirms that $16 was the price of last year.
- The post, J3: `fail`, with the quote "This is the best part." Lifted out of the page, nobody knows what "this" is.
- `/prices`, J1 to J4: `not_checked`. Two words cannot be judged, and R1 already says why.

**The rewrite:** "This is the best part. The price is $16 a kilo." becomes "Oolong from Tidemark Tea costs $18 a kilo." The figure comes from the owner's facts, so `finalize` accepts it. "$18 a kilo, cheaper than anywhere else" would pass the script too, because it holds no new figure, and would still be wrong: nobody confirmed it. That check is yours.

**The fixes, in order:**

1. Send the prices in the HTML of the price page (R1, R2, R4, F1). Medium, developer.
2. Correct the old price in the oolong post (F2, J3). Small, content.

The founding year is a smaller part of F1. It goes into the report as a line: write it once in a sentence, because an image should not be the only source of a fact.

**What was not known:** Google, Bing and Apple say that their crawlers can render a page, so they may see the price already. The other operators do not say. The report states it that way and does not write that AI tools cannot see the price.
