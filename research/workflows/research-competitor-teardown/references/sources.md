# Sources

What goes in, what each page says, and what no page says. The pages were read on 2026-12-30 unless another day is named. They can change, so look again before you quote one.

## What you give the tool

| Input | Option | What it adds |
|---|---|---|
| The rival's home page | `--rival` | The teardown |
| The own home page | `--own` | Where a rival names the user, and signal S9. Two sites or more give a side by side, so two rivals get one without it |
| A page the user knows | `--page` or `fetch` | A page the home page does not link to, or one on another host |
| A feed | `fetch` | Releases, with a date where the feed gives one |
| What a browser or a person saw | `look` | A page that a script draws, or one that no tool may open |
| An earlier run | `--previous` | The rows are carried over, and changes are listed |

## Reading a site

- **RFC 9309**, the robots exclusion protocol (read on 2026-12-28). A crawler finds its rules by its name. Rules that answer with a 4xx status count as none, and rules that cannot be reached close the whole site. At least five redirects should be followed. `Crawl-delay` is not defined there. The RFC says that the rules are not a form of access authorization.
- **Google's page on robots.txt** (read on 2026-12-25) treats 429 like a server error, and does not support `crawl-delay`. That this tool obeys it is its own choice.
- **Google's page on JavaScript** (read on 2026-12-25) says that rendering is a phase of its own, after crawling. A reader that runs no scripts sees only what the server sends.

## Feeds (read on 2026-12-26)

- **RSS 2.0 specification**: an item needs a title or a description, and may come without a date. Dates follow RFC 822. It does not say how many items a feed holds.
- **RFC 4287, Atom**: every entry has one `updated`, which is the last change the publisher finds significant. `published` is optional. Dates follow RFC 3339. This tool takes `published` first.
- **The HTML standard** (read from a summary): a `link rel="alternate"` with an RSS or Atom type points to a feed.

## Job posts in a page's markup

**schema.org, `JobPosting`** (version 30.1, 2026-09-16). It describes a job opening. `datePosted` is the day the listing went online, and `validThrough` the day after which it no longer holds. `jobLocationType` has the example value TELECOMMUTE. `totalJobOpenings` is a figure for one posting, not for a company, and this tool does not add such figures up.

**Google Search Central, job posting structured data** (about three quarters of the page were read as written):

- `datePosted`, `description`, `hiringOrganization`, `jobLocation` and `title` are required. `validThrough` is recommended, and is left out when a job does not expire or the date is not known.
- The markup belongs on the page of a single job, not on a page that lists jobs. So a careers page that lists jobs need not carry it.
- A job that is no longer open has to be expired: with a `validThrough` in the past, with an answer of 404 or 410, or by taking the markup away. Signal S8 rests on this. Whether a site follows it cannot be seen from outside.

## What markup states about an organization

**schema.org, `Organization`** (read in part) has `numberOfEmployees`, `foundingDate`, `slogan` and `award`. When a rival's page carries one, it is the rival's own statement. Signal S7 shows it as that.

## Naming a rival in your own marketing

Three official pages, for context. They are about what a business publishes once it compares itself with a rival, not about reading a rival's pages. This tool makes no finding from them. For a decision, ask someone qualified in the country concerned.

| Page | What it says | What it does not say |
|---|---|---|
| United States, Federal Trade Commission, "Statement of Policy Regarding Comparative Advertising", 13 August 1979 | It encourages advertising that names competitors, and asks for clarity and, where needed, disclosure, so that consumers are not deceived. Such advertising is judged like any other | Any later revision, and how it is enforced today |
| European Union, summary of Directive 2006/114/EC, last update 24 October 2016 | Comparative advertising must not mislead. A comparison should be between goods or services for the same need or purpose, be objective about features that are material, relevant, verifiable and representative, avoid confusion, and not discredit or exploit a competitor's trade mark or name | How each country applies it, and penalties |
| United Kingdom, GOV.UK, "Marketing and advertising: the law", the part on regulations that affect advertising, no date on the page | Advertising must be accurate and honest and must not make misleading comparisons. Its two examples: using a competitor's logo or trademark or something very like it, and comparing with a product that is not the same | A standard for comparisons beyond these lines |

Addresses: `ftc.gov/legal-library/browse/statement-policy-regarding-comparative-advertising`, `eur-lex.europa.eu/EN/legal-content/summary/misleading-and-comparative-advertising.html`, `gov.uk/marketing-advertising-law/regulations-that-affect-advertising`.

## What a paid teardown does otherwise

One paid teardown whose product page was read says that it reads the pages as a visitor from a country picked from a list, and that it reads Google's results and reviews with their ratings. This one does not. A new user has no free, official way to get Google's results by program (read 2026-12-27), so no search results are read. The paid page names no job posts and no changelog, which this tool reads.

## What no page that was read says

- How to tell a company's plans from its job posts, how many posts stand for growth, or how long a post stays up.
- How often a changelog is updated, how complete it is, or what a gap means.
- A way to work out revenue, traffic, headcount, ad spend, funding or market share from public pages.
- Which words on a page are a claim, a proof or a positioning. The nine sections are this tool's own choice.
- How many pages are enough for a teardown.

A code of ethics of an association for competitive intelligence was looked for and not found: both addresses that were tried answered 404. The rules of honesty in SKILL.md are this tool's own choice and are nobody's code.

A job board's documented interface for reading jobs by program was read and is not used, because the vendor's terms for others were not read. The tool reads the page a visitor sees.

## Currencies

The list of currency codes is the euro and the 29 currencies of the European Central Bank's reference rates, read on 2026-12-29. Nothing is converted.
