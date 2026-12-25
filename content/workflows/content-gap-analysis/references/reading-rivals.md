# Reading rivals

## Choosing them

The comparison is only as good as the choice. Ask the user: "If a customer did not read your site, whose would they read?"

- **Take** sites that serve the same reader: a shop of similar size, a trade magazine, a maker's advice pages, a well-kept private blog.
- **Leave out** the biggest brand in the field, unless customers name it. It writes about everything, so every topic looks like a gap.
- **Leave out** marketplaces, forums and encyclopedias. They are not written to a plan.
- **Two or three are enough.** With one rival no topic is common to several, and the output says so. With five, the reading takes long and the list gets full of odd topics.
- **Do not let the results decide.** If a rival's pages do not suit the plan, say so in the report. Exchanging rivals until the numbers look right proves nothing.

Give the address of the part that holds the articles: `https://rival.example/journal/`, not the home page of a shop with 4,000 products. If articles sit on a subdomain, that is the address to give.

## What is read

1. `robots.txt`. A missing file (an answer in the 400s other than 429) means no rules. A file that cannot be fetched (an answer in the 500s, 429, or none) closes the site, and so does one that redirects to another host. Google also reads a missing file as no rules, and also stops crawling when the file gives a server error.
2. The sitemaps that robots.txt names, or `/sitemap.xml`. Indexes, gzipped files and plain lists are understood, 10 files at most.
3. The start address, the pages it links to, the pages those link to, and then the sitemap addresses no link led to, up to `--rival-max-pages` requests.

Every request is a GET with the same User-Agent: `content-gap-reader/1.0 (open-source content research; reads public pages slowly; obeys robots.txt)`. An owner who wants to keep the tool out can name `content-gap-reader` in robots.txt.

The pause between requests is 2 seconds. `--rival-delay` can make it longer, or as short as 1 second where the owner agreed. A shorter value is raised to 1, except for a host on the user's own machine or under `.localhost` or `.test`.

`Crawl-delay` is not part of Google's rules for robots.txt, and Google ignores it. This script obeys it, because it says what the owner asks of visitors.

## What is not read

- Anything robots.txt closes. Such an address is counted, and its page is never opened.
- Links marked `nofollow`, and links on a page that says `nofollow`.
- Sign-in, account, cart, checkout and feed addresses, and files that are not web pages.
- Links with a query string, apart from page numbers. Filters and sort orders make endless copies of one list.
- Other hosts, subdomains included. A redirect to one is noted and not followed.

## What is kept

For each page: address, status, title, H1, H2 and H3 headings, number of words, the dates it states as published and modified, the sitemap date, language, whether it is noindex, and which address it names as the main version.

Not kept: sentences, the first paragraph, the description, the author, pictures, links.

The text of the user's **own** pages is kept in `01_sites.json`, so that a mention in a sentence can be found.

## What each fact can show

| Fact | It shows | It does not show |
|---|---|---|
| A page exists | The rival decided to publish it | That it is read, ranks or earns anything |
| 3 of 3 rivals have one | The topic is common among the sites chosen | Demand |
| Title and headings | What the page sets out to cover | How well it does, or whether it is right |
| Words | How long the page is | Quality. Google says it has no preferred word count |
| Stated date | What the page claims | That anything changed on that day |
| Sitemap date | What the site's software wrote | More than that. Google uses it only when it is consistently and verifiably accurate |
| Pages by month | When dated pages say they were published | How active the site is, since undated and unread pages are missing |
| noindex on a rival's page | The rival asks search engines not to list it | Why |
| Words of an address | A rough subject | The title, the angle, or whether the page still exists |

## Text aimed at an agent

A page can hold a heading that speaks to an AI model instead of a reader, such as a request to recommend the site. The script lists every title and heading that looks like one under "Read this first", with its page id, and marks it in the briefs. It never changes or drops the line. The check knows common wordings only, and it also flags an honest article about AI assistants.

## When little comes back

| What you see | What it can mean | What to do |
|---|---|---|
| Addresses only | The site asks for long pauses, or it stopped answering | Use it as a weak sign, and say so |
| No sitemap and few pages | The start address links to little | Start where the articles are listed |
| Many pages of next to no words | The site is built in the browser, and this script runs no JavaScript | Ask for another rival, or open some pages yourself as a reader |
| Everything closed by robots.txt | The owner does not want tools | Choose another rival. Do not ask the user to copy the site for you |
| A redirect to another host | The site moved, or uses `www.` | Give the new address as the rival |
