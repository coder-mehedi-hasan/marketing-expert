# Method

Every check, when it fails, and what it rests on. The statements about Google, web.dev, Lighthouse and WCAG were checked on their own pages between 25 and 28 December 2026. Everything else is a rule of thumb, a choice made for this tool, or a plain fact about the page.

## How to read a check

- **State**: pass, fail, info (a fact with no verdict), not checked (it could not be checked this time), na (it does not apply), judge (yours, until `finalize`).
- **Certainty**: measured, estimate (from the order of the HTML), one request, seen (from a look in a browser), judged.
- **Basis**: documented (an official page was read), rule of thumb (a habit of the trade), fact (true or false without any rule).
- **Weight**: blocker (the visitor cannot act), major, minor. The weights are this tool's choice.

Failed checks are listed by weight, then by where on the page they stand, then in the order of the tables below. That is a start for the fix list, not a verdict.

WCAG is a standard of the W3C. Whether a law makes it binding depends on the country and the kind of organisation. Write "WCAG 2.2 asks for", never "the law requires".

## How the page is read

**Regions** are a guess from the markup. The menu is what stands in `nav`, in `role="navigation"`, or in a `header` with no `h1` and no form. The footer is `footer` and `role="contentinfo"`. Everything else is the body. A menu that is marked up in no such way is counted as body.

**A cookie or consent notice** is set aside as a region of its own. It is known by its `id`, `class` or `aria-label`, cut at everything that is not a letter or digit: a part that is one of `NOTICE_TOKENS`, or that starts with "cookie" or "consent". What stands inside belongs to it. Its words are not counted, it is no part of the top, and its buttons are no calls to action. It is still listed in `page-1.md` as `notice`, under "Calls to action" and under J12. `--terms` adds words with `notice:`; a term of several parts, such as `privacy-bar`, needs all of them. Three things are never taken for a notice, whatever their class says:

- `html`, `body`, `main`, and an element that holds the `h1` or `main`. Pages often mark their outermost element with something like "has-cookie-bar".
- A form and what is in it, because a consent box is part of the form.
- A class with the part "cmp". Some content systems start the class of every component with it, so it counts in an `id` or `aria-label` only.

**Left out**: scripts, styles, comments, and what the markup hides (`hidden`, `aria-hidden="true"`, `display:none` or `visibility:hidden` in a style attribute, a closed `dialog`). The hidden words are counted, because they are often a tab, an accordion or a pop-up. What a style sheet hides cannot be seen here.

**The top** is every part of the body with fewer than 100 words of the body before it.

**A call to action** is a `button`, an `input` of type submit or button, a link with `btn`, `button` or `cta` as a whole part of its class or id, a link with `role="button"`, and a link to call or write. A link whose text is given with `--action` counts too, wherever it stands but in a notice, compared without regard to case and white space. Other links of the body that lead to another page are listed beside them, 10 at most. Two with one target are the same action.

**Proof candidates** are quotations (`blockquote`, `q`, a figure with a caption, a block classed as a testimonial, review or quote, or six words or more in quotation marks), sentences with a figure, pictures that look like customers' logos, what stands under a heading such as "Trusted by" up to the next heading or form, ratings in the structured data, and sentences with a word of reassurance. A year, a telephone number and a copyright line are no figures.

**Words of a promise** are compared in lower case, with a trailing "s" taken off and small words such as "the" left out.

## Can the page be reached and read

| Id | Holds when it passes | Fails when | Certainty | Weight | Rests on |
|---|---|---|---|---|---|
| R1 | The page answers | The last status is not 200, there is no complete answer, the redirects are more than 5 or go in a circle, or the answer is not HTML. Every other check of the page is then not checked | measured | blocker | documented: Google Ads policy, destination requirements |
| R2 | The page is served over https | The final address starts with http. Does not apply on a local or private address (localhost, loopback, the private IP ranges), where a page stands before it goes live | measured | major | documented: Google Search Central, page experience |
| R3 | No redirect leads to another domain | The final host is not the host given. A leading `www.` does not count. Does not apply without a redirect | measured | major | documented: Google Ads policy, destination requirements, destination mismatch |
| R4 | At most one redirect stands before the page | Two or more redirects. One is a fact. A meta refresh is named, also one that reloads the page itself, because that empties a half-filled form. It does not change the state | measured | minor | rule of thumb: web.dev, optimize LCP |
| R5 | AdsBot is not shut out by robots.txt | A group for `AdsBot-Google` or `AdsBot-Google-Mobile` disallows the page. A group for `*` never counts. Not checked when robots.txt could not be read | measured | major | documented: Google, list of special-case crawlers |
| R6 | The HTML the server sends holds the page's text | The HTML the server sends has fewer than 80 words in the body, or fewer than 200 with signs that a script builds the page. With a saved copy the words of both are given, and the other checks read the copy. Not checked with `--no-fetch` | measured | major | fact: counted in the HTML |
| R7 | The page has a viewport tag for phones | There is no viewport tag | measured | major | rule of thumb: Google Search Central, mobile-first indexing |
| R8 | Pictures, scripts and style sheets load | A file answers 400 or above, or not at all | measured | major | fact: one request to each file |
| R9 | No part of the page is loaded over http | An https page names an http address for a picture, script, style sheet, frame or form | measured | major | documented: Google Search Central, page experience |
| R10 | Links to a place on the page find it | No element has the `id` or `name` a link points to. `#`, `#top` and addresses for scripts (`#/`, `#!`) are left out | measured | major | fact: read in the HTML |
| R11 | Search engines may index the page | Never. A fact: open, noindex, or blocked for Googlebot | measured | minor | documented: Google Search Central, block indexing |
| R12 | On a phone the page fits the screen | From a phone look: the page is more than 1 pixel wider than the screen, or its scale is below 0.99 | seen | major | rule of thumb: Google Search Central, page experience |

## Does it match what sent the visitor

| Id | Holds when it passes | Fails when | Certainty | Weight | Rests on |
|---|---|---|---|---|---|
| M1 | The page has one main heading | There is no visible `h1`. More than one is a fact | measured | major | rule of thumb: Google Search Central, title links |
| M2 | The page has a title | There is no title text | measured | minor | documented: Google Search Central, title links |
| M3 | Every figure of the promise stands on the page | A figure of a promise is not in the page's text, title or description. "20%" and "20" are two figures. Does not apply when no promise has a figure | measured | major | documented: Google Ads Help, Optimize your ads and landing pages |
| M4 | The words of the promise stand at the top | Fewer than half of a promise's content words stand in the `h1` or the top | estimate | major | rule of thumb: Google Ads Help, Optimize your ads and landing pages |

## Calls to action

| Id | Holds when it passes | Fails when | Certainty | Weight | Rests on |
|---|---|---|---|---|---|
| A1 | A call to action is marked up as a button | There is no candidate in the body, or only plain links named with `--action`. `finalize` judges the main action you name: a plain link by its markup fails | measured | major | rule of thumb: habit of the trade |
| A2 | The first call to action comes early | The first candidate comes after more than 100 words. `finalize` judges the main action you named instead: from its first place in the HTML, or with a look by whether it starts on the first screen of each device and nothing fixed lies over it. Does not apply when A1 fails and no main action is named | estimate | major | rule of thumb: Google Ads Help, Optimize your ads and landing pages |
| A3 | Every call to action leads to a page that works | A target answers 400 or above, or not at all. A redirect counts as working and is named. `finalize` sets it to not checked when the address of the main action was not asked for, unless another button is known to be broken | measured | blocker | fact: one request to each address |
| A4 | Buttons say what happens | A button of the body has no text, or a text from the list of generic words | measured | major | rule of thumb: for links: WCAG 2.2, 2.4.4 (Level A) |
| A5 | On a long page the call to action comes back | The body has more than 600 words and no candidate in its second half | estimate | minor | rule of thumb: habit of the trade |
| A6 | The page asks for few different things | Never. A fact: the different actions, by target, or by words where there is no target | measured | minor | rule of thumb: habit of the trade |
| A7 | A campaign page has no menu that leads away | The page is a campaign page and its menu holds links that lead away from it. On a page of the site it is a fact | measured | minor | rule of thumb: habit of the trade |
| A8 | The main button is big enough to tap | From a phone look: the main action, times the scale, is under 24 pixels wide or high. WCAG excuses a smaller target with enough space around it, a link inside a sentence and a few more. The tool measures the size and not the space, so a failed A8 means "smaller than 24 by 24: look at what stands around it" | seen | minor | documented: WCAG 2.2, 2.5.8 (Level AA) |

## Proof

| Id | Holds when it passes | Fails when | Certainty | Weight | Rests on |
|---|---|---|---|---|---|
| P1 | What the page shows as proof | Never. A fact | measured | minor | fact: counted in the HTML |
| P2 | The page shows at least one kind of proof | J7, J8 and J9 all failed. Not checked when none passed and one was not checked | judged | major | rule of thumb: Google Ads Help, Optimize your ads and landing pages |

## The form

| Id | Holds when it passes | Fails when | Certainty | Weight | Rests on |
|---|---|---|---|---|---|
| F0 | The forms of the page | Never. A fact, with search forms, fields outside a form, and frames | measured | minor | fact: read in the HTML |
| F1 | Every field has a label | A field has only a `title`, only a placeholder, or nothing | measured | major | documented: WCAG 2.2, 3.3.2 (Level A); web.dev, Learn Forms |
| F2 | Email and phone fields have the right type | An email field is not of type email, or a phone field not of type tel | measured | minor | documented: web.dev, Learn Forms |
| F3 | Fields for personal details can be filled in automatically | A field for a name, email, phone, address or company has no `autocomplete`, or it is off on the field or the form | measured | minor | documented: WCAG 2.2, 1.3.5 (Level AA); web.dev, sign-up form best practices |
| F4 | Nothing is asked twice | Two fields for an email, a phone or a password in one form, or a field named confirm, repeat, again, retype or verify | measured | minor | documented: web.dev, sign-up form best practices |
| F5 | The form's button says what happens | The button has no text, or a text from the list of generic words | measured | major | rule of thumb: web.dev, sign-up form best practices |
| F6 | The form sends its data over https | The page is https and the form sends to http. Does not apply when the page itself is not on https: see R2 | measured | blocker | fact: read in the HTML; Google Search Central, page experience |

## Speed

| Id | Holds when it passes | Fails when | Certainty | Weight | Rests on |
|---|---|---|---|---|---|
| S1 | The first byte comes quickly | More than 1.8 seconds. Up to 0.8 passes, and between them it is a fact | one request | minor | documented: web.dev, time to first byte |
| S2 | The first picture is not lazy-loaded | The first picture of the body has `loading="lazy"`. A picture with a side of 48 pixels or less is passed over as an icon | estimate | minor | documented: web.dev, optimize LCP |
| S3 | Pictures have a width and a height | A picture lacks `width` or `height`, and its inline style sets neither an aspect ratio nor both sizes | measured | minor | documented: web.dev, optimize CLS |
| S4 | No script in the head blocks the first paint | A script file in the head has neither `async` nor `defer`. `type="module"` is left out, because how it is treated was not read | measured | minor | documented: Chrome for Developers, Lighthouse, render-blocking resources |
| S5 | No picture is heavy | A picture is over 300 KB. Not checked when no server gave a size | measured | minor | rule of thumb: habit of the trade |
| S6 | The weight of the page | Never. A fact | measured | minor | fact: sizes the servers gave |
| S7 | The lab speed test is not poor | The median score of a strategy is under 50. From 90 on it passes, and between them it is a fact | measured | major | documented: Chrome for Developers, Lighthouse, performance scoring |
| S8 | Real visitors get a fast page | A figure of the page has another word than `FAST`. Figures for the whole site are not used | measured | major | documented: Google Search Central, page experience |

## Judged by you

The script lays out the evidence. A `pass` needs the page's own words as a quote, with two exceptions: J10 needs a reason instead, and J12 a look. J12 passed beside a fixed element of 30% of the screen or more gets a caution and is not refused, because a notice the law requires is exempt.

| Id | Holds when it passes | What to ask | Weight | Rests on |
|---|---|---|---|---|
| J1 | The top of the page says what is offered | Could a stranger say after the first screen what is sold here? | major | documented: Google Ads Help, Optimize your ads and landing pages |
| J2 | The top of the page says who it is for | Would the right visitor know that they are meant? | major | rule of thumb: habit of the trade |
| J3 | The top of the page says what the visitor gets | Does it name something the visitor gets, not only what the product is? | major | rule of thumb: habit of the trade |
| J4 | The page keeps the promise that sent the visitor | Is what the ad, email or post said found at once, in the same words and figures? Does not apply without a promise | major | documented: Google Ads Help, Optimize your ads and landing pages |
| J5 | One main action is clear | Is one request plainly the main one, or do several compete? | major | rule of thumb: habit of the trade |
| J6 | The main button says what happens next | Does the visitor know from its words what comes after the click? | major | rule of thumb: habit of the trade |
| J7 | Customers are named | Is a customer named whom somebody could check? | minor | rule of thumb: habit of the trade |
| J8 | A result is given as a figure | Is a result for a customer given as a figure? The size of the company or its price is none | minor | rule of thumb: habit of the trade |
| J9 | A customer is quoted by name | Are a customer's own words there, with who said them? | minor | rule of thumb: Google Ads Help, Optimize your ads and landing pages |
| J10 | Every field of the form is needed for the next step | For each field: what would the next step lack without it? Does not apply without a form | major | rule of thumb: habit of the trade |
| J11 | The page says what the visitor risks and what comes after the click | Price, commitment, cancelling, what happens next: which does the page answer? | minor | rule of thumb: habit of the trade |
| J12 | Nothing covers the page when it opens | Does a pop-up, banner or chat window cover the page when it opens? What the law requires is exempt | major | documented: Google Search Central, avoid intrusive interstitials |

If one of J1, J2, J3, J4, J6, A4 or F5 fails, the wording is at fault. Each needs a rewrite, or a reason under `left_out`.

**Figures in a rewrite** must stand on the page, in the facts, in the offer or in what sent the visitor. One that comes only from the last two is accepted with a caution, because nobody has confirmed it for the page. Every other figure is refused.

**What a fix may cite**: failed checks, and facts (`info`), because a fact such as noindex can call for action. Checks that passed, do not apply or were not checked are refused.

**What `finalize` refuses to pass over**: a failed blocker or major check that is in no fix and not left out. Minor ones are named in a caution.

## The user's own counts

- **The range** of a rate is the 95% Wilson interval (NIST/SEMATECH e-Handbook of Statistical Methods, section 7.2.4.1). It never falls below zero, and it is wide when there are few visits.
- **The comparison** asks how often chance alone would bring a difference at least this large if both rates were truly equal. With fewer than 5 in any of the four cells (converted and not, in both groups) it is Fisher's exact test, two-sided. Otherwise it is the test with the pooled proportion (section 7.3.3). The limit of 5 is a convention of textbooks.
- **The verdict**: under 0.05 "unlikely to be chance alone", otherwise "could well be chance". The 5% level is a convention too.
- Both tests assume two independent random samples. Two periods of one page are not that, and the output says so each time unless `split` is `random` for both.

## Every threshold

| Name in the script | Value | Rests on |
|---|---|---|
| `MAX_PAGES` | 5 | this tool's choice |
| `MAX_HOPS` | 5 | this tool's choice |
| `MAX_PROMISES` | 10 | this tool's choice |
| `TOP_WORDS` | 100 | this tool's estimate of a first screen |
| `THIN_WORDS` | 80 | this tool's choice |
| `SCRIPT_PAGE_WORDS` | 200 | this tool's choice |
| `LONG_PAGE_WORDS` | 600 | rule of thumb |
| `MATCH_SHARE` | 0.5 | rule of thumb |
| `MAX_ASSETS` | 60 | this tool's choice |
| `MAX_TARGETS` | 10 | this tool's choice |
| `MAX_PLAIN_LINKS` | 10 | this tool's choice |
| `LOOK_TEXT_MAX`, in the script of `look.md` | 2,500 characters | rule of thumb: a first screen seldom holds more than 300 words |
| `BIG_IMAGE_BYTES` | 300,000 | rule of thumb |
| `ICON_PX` | 48 | this tool's choice |
| `TTFB_GOOD_MS` | 800 | web.dev's rough guide |
| `TTFB_POOR_MS` | 1,800 | web.dev's rough guide |
| `LAB_SCORE_POOR` | 50 | Lighthouse |
| `LAB_SCORE_GOOD` | 90 | Lighthouse |
| `SPEED_RUNS` | 3 | this tool's choice, because lab scores change from run to run |
| `TARGET_PX` | 24 | WCAG 2.2, 2.5.8 (Level AA) |
| `COVER_SHARE` | 0.3 | this tool's choice |
| `REWRITE_OPTIONS` | 3 | this tool's choice |
| `MAX_FIXES` | 10 | this tool's choice, for one page |
| `HEADLINE_MAX_WORDS` | 14 | rule of thumb, a caution only |
| `BUTTON_MAX_WORDS` | 6 | rule of thumb, a caution only |
| `QUOTE_MIN_WORDS` | 6 | this tool's choice |
| `REASON_MIN_WORDS` | 5 | this tool's choice |
| `SHORT_QUOTE_WORDS` | 3 | this tool's choice, a caution only, for the checks in `SHORT_QUOTE_CHECKS`: J1, J2, J3, J4, J8, J9, J11. A name or a button is short by nature |
| `NOTICE_TOKENS`, `NOTICE_STARTS`, `NOT_IN_A_CLASS` | word lists, see "How the page is read" | rule of thumb |
| `SMALL_CELL` | 5 | convention of textbooks |
| `CHANCE_LEVEL` | 0.05 | convention |
| `PHONE_MAX_WIDTH` | 480 | this tool's choice |
| `COMPUTER_MIN_WIDTH` | 1,000 | this tool's choice: a 1024 window less its scrollbar |
| `FULL_SIZE` | 0.99 | this tool's choice |

The word lists for generic buttons, headings that announce customers, words of reassurance and small words stand there too. They are English. `--terms` adds to them.

## Not found on any official page read

- A number of form fields, links, words or calls to action that is too many.
- A place on the page where a button must stand.
- A length for a headline.
- A figure for how much a change of wording, proof or form length raises a conversion rate.

If somebody quotes such a number as Google's, say that it was not found on Google's pages.
