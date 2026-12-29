# Conversion

Tools for the pages that ask a visitor to do something: sign up, book, buy, get in touch.

- **1 built**: the landing page audit, below.
- The reference catalog has 33 conversion skills. A `NEEDS.md` for this area, written from marketers' real needs, is still to come.

## Start here

| If you want to | Use |
|---|---|
| Know what stands between a visitor and the action a page asks for | [conversion-landing-page-audit](workflows/conversion-landing-page-audit/) |
| Check whether a page keeps the promise of the ad, email or search that sends its visitors | [conversion-landing-page-audit](workflows/conversion-landing-page-audit/), with `--promise` |
| Know whether a change in your conversion rate is more than chance | [conversion-landing-page-audit](workflows/conversion-landing-page-audit/), its `rate` step |
| See what changed on a page since the last audit | [conversion-landing-page-audit](workflows/conversion-landing-page-audit/), with `--previous` |
| Set your pricing page beside those of your rivals | [research-pricing-page-benchmark](../research/workflows/research-pricing-page-benchmark/), in the research pack |
| Check a whole site for search engines | [seo-technical-audit](../seo/workflows/seo-technical-audit/) |

The two audits ask different questions. The [technical SEO audit](../seo/workflows/seo-technical-audit/) crawls hundreds of pages and asks whether Google can find and index them. The landing page audit reads up to five pages and asks whether a person who has arrived can understand the page and act.

## Workflows

### [conversion-landing-page-audit](workflows/conversion-landing-page-audit/)

Reads one to five pages closely, for the visitor, and says what to fix first.

- **You give**: the addresses of one to five pages. Better with one line each on the offer, the audience and what counts as a conversion, the text of the ad, keyword or email that sends the visitors, the facts you have confirmed (customers you may name, results, prices), and your own counts of visits and conversions.
- **You get**: `landing-page-audit.md` with the fixes in order, `checks.csv` with every check and what it rests on, `fixes.csv` for whoever does the work, and `rewrites.csv` with three options for each headline or button whose wording failed.
- **What it checks**: 53 points. Whether the page can be reached: it answers, over https, without a chain of redirects, with a viewport tag for phones, and open to Google's ad crawler. The message: a main heading, a title, and the words and figures of the promise that sent the visitor. The calls to action: whether there is a button, how early it comes, whether every target works, and whether the words say what happens. The proof: named customers, a result as a figure, a quoted customer. The form: labels, field types, autofill, nothing asked twice. The speed: the first byte, heavy and lazy pictures, scripts that block the first paint, and a lab test when you have a free key. Then 12 questions the agent judges as a stranger would, each with the page's own words as evidence.
- **What each check rests on**: every row says `documented` (an official page of Google, web.dev or WCAG 2.2 asks for it), `fact` (read or tried on the page, such as a button whose address answers with an error) or `rule of thumb`. Advice on landing pages is mostly habit, and the sheet shows which is which.
- **The first screen**: from the HTML alone it is an estimate, the first 100 words outside menus. When the agent has a browser tool, a short script that comes with the tool measures what is drawn on a phone and on a computer: where the main button starts, whether something lies over it, whether the page fits the screen, and how big the button is to tap. Words that lie under a cookie notice or another layer are set aside, so they cannot count as seen.
- **A call to action that is a plain link**: the tool counts what is marked up as a button. It also lists the plain links of the body, and one named with `--action` is treated as a call to action, so its address is tested too.
- **Your figures**: a rate comes with the range that fits its count, and a difference with how often chance alone would give one that large. Two periods are never called a test.
- **Also noticed**: the report has a place for what no check covers, such as two figures on the page that contradict each other. The agent is asked to read the page's figures against each other and against your facts.
- **After the changes**: run it again with the first folder. It names each check that was fixed or broke, a new main heading, and which rewrite now stands on the page.
- **Cost**: nothing. No key and no account. Only the optional lab speed test needs a free PageSpeed Insights key. It asks for each named page, each of its files and each button target once, and never sends a form.
- **What it will not do**: give the page a score, forecast a conversion rate, invent a customer, a figure or a quotation, submit a form, or change anything on the site. It names no number of fields, words or links that is "too many", because no official page read for it gives one.
- **How far it was tested**: on five invented pages with planted faults, against a key made by hand, and its script for looking at a page was run in a real browser on those pages. A fresh agent then audited three of those pages from the instructions alone, in a real browser, and what it stumbled on was changed. The changed instructions were not tried by a second fresh agent. The tool has not read a real website yet, and its speed test has not been tried with a real key.

## What free data can and cannot do here

| This tool has | This tool does not have |
|---|---|
| The HTML the server sends, with each file and each button target asked for once | Text that a script adds in the browser, unless you save the rendered page or the agent looks in a browser |
| What is drawn on the first screen, when the agent has a browser tool | A rendering service of its own. Without a browser tool the first screen stays an estimate, and the report says so |
| Your own counts of visits and conversions | Any rate you did not give. Heatmaps, recordings, and what visitors do on the page |
| A lab speed test with a free key, or runs you type in from the public test page | Google's own verdict on an ad's landing page. Only you can see it, in the "Landing page exp." column of the keyword table in Google Ads |
| The rules that official pages give, each beside its source | A rule for the number of fields, the length of a headline or the place of a button. None was found |

Paid audits add one thing this tool cannot bring: a rendering service that opens every page in a browser without the agent. The checks, the judgment and the rewrites work the same without it.

## Where the rules come from

[SOURCES.md](../SOURCES.md#rules-for-landing-pages-forms-and-rates-that-the-conversion-tools-rely-on) lists each documented rule with the page it was read on, and what no official page says. The tool's own [method.md](workflows/conversion-landing-page-audit/references/method.md) lists every check with its threshold.
