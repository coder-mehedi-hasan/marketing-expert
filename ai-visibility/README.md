# AI visibility

Tools for one question: can the AI answer engines read your site, and do they find on it what an answer needs?

- **1 built**: the site audit for AI answer engines, below.
- **4 more are mapped** in [group 5 of the roadmap](../ROADMAP.md#5-ai-answers). They ask whether AI tools mention and cite you, from answers you collect by hand.
- The reference catalog has 27 AI visibility skills. A `NEEDS.md` for this area, written from marketers' real needs, is still to come.

## Start here

| If you want to | Use |
|---|---|
| Know which AI crawlers may read your site, and whether that is what you want | [ai-visibility-site-audit](workflows/ai-visibility-site-audit/) |
| Check a new robots.txt before it goes live | [ai-visibility-site-audit](workflows/ai-visibility-site-audit/), its `robots` step. It sends no request |
| Know what the AI crawlers really got from your server | [ai-visibility-site-audit](workflows/ai-visibility-site-audit/), with `--log` and your server's access log |
| Find out why AI tools get facts about your company wrong | [ai-visibility-site-audit](workflows/ai-visibility-site-audit/), with `--facts` |
| See what changed since the last audit | [ai-visibility-site-audit](workflows/ai-visibility-site-audit/), with `--previous` |
| Write an `llms.txt`, or check the one you have | [seo-llms-txt-builder](../seo/workflows/seo-llms-txt-builder/), in the SEO pack. It says first what the file can and cannot do |
| Check a whole site for search engines | [seo-technical-audit](../seo/workflows/seo-technical-audit/) |
| Know whether ChatGPT or Perplexity cites you today | Not built yet. No tool here asks an AI tool anything |

Run the [technical SEO audit](../seo/workflows/seo-technical-audit/) too. Google and Bing both say that their AI features rest on their ordinary index, so a page that is not indexed is not in an AI answer either.

## Workflows

### [ai-visibility-site-audit](workflows/ai-visibility-site-audit/)

Reads a site the way an AI crawler does, and says what to fix first.

- **You give**: the address of the site. Better with the pages that matter most, what you want (should AI search show your pages, should an assistant open a page for a user, should AI companies train on them), one line on your audience, five to ten facts an answer about you should get right, and a server access log.
- **You get**: `ai-site-audit.md` with the fixes in order, `access.csv` with one row for each crawler, `page-sheet.csv` with every page, `checks.csv` with every check and what it rests on, `passages.csv` with new wording for passages that failed, and `facts.csv` with where each of your facts stands.
- **Who may read the site**: robots.txt is read for 24 crawler names of 11 operators: OpenAI, Anthropic, Perplexity, Google, Microsoft, Apple, Amazon, Meta, Mistral, DuckDuckGo and Common Crawl. Each name is sorted by what it is for. Search, a page a user asked for, and training are three different doors, and shutting one does not shut the others. The table says which rule decides for each name.
- **What each check rests on**: every row of `checks.csv` says `documented` (an operator's own page says it, and the row names the page), `fact` (read from the site or the log), `rule of thumb` or `this tool's choice`. 27 of the 39 checks are documented. No operator gives a rule, a number or a guarantee for being cited, and the tool says so.
- **Blocking is your choice**: the tool asks what you want and reports only where robots.txt says something else. A training crawler that is shut out is no fault unless you want training. Without an answer it lists facts and calls nothing wrong.
- **What limits a page**: `noindex`, `nosnippet`, `max-snippet`, `data-nosnippet`, `noarchive` and `nocache`, and Microsoft's new values `ai-training` and `ai-grounding` with the dates from which they count.
- **What a crawler without scripts gets**: how much text the HTML holds, and signs that a script builds the page. When the agent has a browser tool, a short script that comes with the tool counts what a visitor sees, and the `look` step stores the answer, so the difference is measured. Only Google, Bing and Apple say that their crawler can render a page.
- **Markup and facts**: structured data is held against the visible text, and a price or a rating that stands only in the markup is named. Each of your facts is looked for on every page: stated in the text, only in markup, only in an image, or nowhere. A sentence that names another figure is shown to the agent to judge.
- **Passages**: for up to 25 key pages the agent judges six questions, among them whether the opening gives the main answer and whether each passage makes sense when it is lifted out of the page. A pass needs the page's own words as a quote. A passage that fails gets new wording, and the script refuses a figure that stands neither on the site nor in your facts.
- **Text written for AI models**: hidden text and comments that give orders to a model are found and reported. Bing names that as abuse.
- **Your server log**: with a log in the Combined Log Format the tool counts what each crawler asked for and how often the server turned it away. A crawler whose every request was refused is named from three requests on. A firewall that blocks a crawler cannot be seen any other way. The log stays on your computer, and no address of a visitor is written down.
- **After the changes**: run it again with the first folder. It names each check that was fixed or broke, each crawler whose access changed, and which new wording now stands on the page.
- **Cost**: nothing. No key and no account.
- **What it will not do**: ask an AI tool anything, give a score, forecast a citation, ask for a page under another crawler's name, or change anything on the site. It never says that an llms.txt, a type of markup or a length of an answer gets a page cited, because no operator page read for it says so.
- **How far it was tested**: on an invented site of 16 pages with planted faults, a planted robots.txt and an invented server log, against a key made by hand (357 points after the first step, 166 after the judging, 70 spoiled or unusual audit files). Its script for looking at a page was run in a real browser on the one page of that site that a script builds. A fresh agent then audited the site from the instructions alone, in a real browser, and what it stumbled on was changed: among other things, a crawler whose every request was refused is now named from three requests on. The changed instructions were not tried by a second fresh agent. The tool has not read a real website or a real server log yet. The operators' pages change often, and the register of crawlers is as it stood on 2026-12-28

## What free data can and cannot do here

| This tool has | This tool does not have |
|---|---|
| robots.txt and what each operator says about its crawlers, read on the operators' own pages | What a crawler really did. Allowed means it may come, not that it came |
| Your own server log, when you give one | A view behind a firewall or a content network without that log |
| The HTML the server sends | Text that a script adds, unless the agent looks at the page in a browser |
| Your answer about Google's Search generative AI control | The setting itself. No way to read it from outside Search Console was found |
| The rules that operators document, each beside its source | A rule for what gets a page cited. None was found |

A paid audit of this kind rents a rendering service, which opens every page in a browser without the agent. The one read for this tool also sends requests under the names of AI crawlers, on a site the user owns. This tool does not: such a request shows how a server treats a name, not what the crawler gets.

## Where the rules come from

[SOURCES.md](../SOURCES.md#what-the-operators-of-ai-crawlers-document) lists each documented rule with the page it was read on, and what no operator page says. The tool's own [crawlers.md](workflows/ai-visibility-site-audit/references/crawlers.md) holds the register of crawler names, and its [method.md](workflows/ai-visibility-site-audit/references/method.md) lists every check with its threshold.
