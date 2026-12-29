# Sources

What goes in, what each document says, and what no document says. The pages were read between 2026-12-25 and 2026-12-29. They can change, so look again before you quote one.

## What you give the tool

| Input | Option | What it adds |
|---|---|---|
| The site, or a part of it | `--site` | Required. A path such as `/docs/` makes a file for that part only |
| Pages that have to be in | `--must` | They are asked for first and placed first |
| Paths to leave out | `--leave-out` | Pages under them are not asked for |
| The pages export of Search Console | `--gsc` | Search clicks, so that pages people find come earlier |
| An earlier run | `--previous` | The lines that still fit are carried over |

**The export.** In Search Console open the Performance report for search results. Choose a long period, show the table of pages and export it. Menus and names of buttons change, so look for these things and not for exact words. Give the zip or the CSV with the pages. The screen exports at most 1,000 rows, so a page that is missing there may still have clicks. Without the export the order rests on the site's own links.

**`--must` as a file.** One address in each line. Lines that start with `#` are skipped.

## What each source says

**The proposal** (llmstxt.org, "The /llms.txt file, v2.1", by Jeremy Howard, first published 2024-09-03).

- It calls itself a proposal and an informal overview.
- The file lies at `/llms.txt` or at a path below, such as `/docs/llms.txt`. It covers the addresses under its path.
- Only the H1 with the name is required. A summary, more detail, and sections with lists of links may follow.
- Links should point to content that suits a language model, such as Markdown versions of pages.
- The file is a curated overview and stays small enough to fit in context. No number is given.
- It asks for clear language, brief and informative descriptions, no unexplained jargon, and it advises a test: ask an agent questions about the content with only the file to start from.
- It says that the files are used most heavily for software documentation, where coding agents follow them, and that the same structure can serve other sites. It names OpenAI, Anthropic and Gemini as publishers of files for their own developer documentation.

**Its list of changes** (llmstxt.org/changes.html). Version 2, August 2026: the link relations, files below the root, and the end of the special meaning of a section named `Optional`. Version 2.1, November 2026: relative addresses with an optional `Base URL:` line, headings of level 3 and deeper in the top part, and a summary for each section.

**Its Python parser** (llmstxt.org/core.html and intro.html). It reads one line of summary directly after the title, knows only `-` as a list marker, reads notes only after a colon that follows the link directly, and drops every line of a section that holds no link, without an error. That includes the section summary that version 2.1 allows.

**Google** (developers.google.com, the guide to generative AI features in Search). llms.txt is among the things that are not needed. Google Search does not use it. Making one for other services neither helps nor harms Search.

**Chrome's Lighthouse** (developer.chrome.com, agentic browsing). It has an audit for the file in a category that it calls experimental. A 404 is "not applicable", because the file is optional for now. A server error is flagged. The page names no check of the content.

**Mintlify** (mintlify.com/docs/ai/llmstxt). It generates `llms.txt` and `llms-full.txt` for documentation, and splits the first when it would pass 100,000 characters. The page does not say where the convention of `llms-full.txt` comes from.

**One study of server logs** (ahrefs.com/blog/llmstxt-study/, 2026-06-15). A vendor's study of its own customers, not an official source.

- 137,210 domains with traffic in May 2026. The study says that these customers know more about technology and SEO than the web at large.
- 97% of the domains with a valid file got no request for it that month.
- Of the requests the others got, 19.5% came from AI systems by the study's own grouping. Agents were the largest group among them, with 10.5%.
- Its own limits: a request is no proof that anything read the file, and the group of files with requests is small. It measured no citations, no traffic from assistants and no rankings.

## What no page that was read says

- That a crawler or an assistant of OpenAI, Anthropic, Perplexity, Microsoft, Google or anyone else reads the llms.txt of other sites.
- That the file changes a ranking, a citation, or how often an assistant names a site.
- Which size, which number of links or which content type the proposal wants.
- What `llms-full.txt` has to look like.

Say "not stated" when somebody asks for one of these.

## What the tool cannot see

- **Pages built by a script.** It runs none. Such a page looks nearly empty, and the tool says so instead of calling it poor. Open it in a browser.
- **Pages that nothing names.** It finds pages through links, sitemaps and the current file. Name others with `--must`.
- **What a login, a country or a device changes.** It is one client, in one place, with no cookies.
- **What the Markdown loses.** Images and their texts, video, forms, text drawn by styles, merged table cells, and bold or italic type. Content that a page keeps outside `<main>` is not read.
- **Whether a claim is true.** It compares figures and words with the page. The owner knows the rest.

## What this tool does not use

- **Paid estimates of search traffic.** The site's own links and the owner's own export take their place.
- **A language model.** The script counts and checks. The agent writes the lines.
- **Another tool's parser or generator.** The reader and the converter were written for this workflow.
