# How to fix each finding

For every check: what to do, who usually does it, and how to see that it worked. The owners are the four words the plan takes: `developer`, `hosting` (whoever runs the server or the domain), `content` (whoever edits the pages) and `seo` (whoever decides what should be found). In a small firm one person can be all four.

Three habits save work:

- **Look for the template.** Two hundred pages with one fault usually have one cause. Fix it once.
- **Fix the cause, not each symptom.** A wrong site address in the settings can explain http links, http canonicals and wrong sitemap entries together.
- **Change one thing, then look.** Open the page and look at its source before going on. Make a backup before any change to all pages at once.

"View source" means the page as the server sends it, which most browsers show from the right-click menu. The network panel and the console are in the browser's developer tools. "The next audit" means a new crawl with `checks --previous`.

## Access: can the site be reached and crawled

| Check | What to do | Who, usually | How to see that it worked |
|---|---|---|---|
| `robots-unreachable` | Find out why the server fails on this one address. A firewall or a security plugin that blocks unknown visitors is a common cause. It should answer 200 with the file, or 404 if there is none. | hosting | Open `/robots.txt` in a browser: it shows the file, or a 404 |
| `robots-blocks-all` | Find out first whether this is the live site or a test copy. On the live site remove the line `Disallow: /`. In many site builders it is a switch such as "discourage search engines". A test copy belongs behind a password. | developer | `/robots.txt` has no `Disallow: /` line for `*` or Googlebot |
| `robots-redirect-limit` | Serve the file directly on the host. If all of the host redirects, shorten the chain to one hop. | developer | The address shows the file without a change in the address bar |
| `robots-is-html` | The server sends its normal page for any address. Put a text file there, or let it answer 404. Look at `soft-404-site` too: the cause is often the same. | developer | `/robots.txt` shows plain text, or answers 404 |
| `robots-too-big` | Replace long lists of single addresses with patterns. Put the most important rules first until that is done. | developer | The file is under 500 KiB |
| `robots-unknown-lines` | Correct typing errors. For every `noindex` line, put a noindex tag on the page and let the page be crawled. | developer | The next audit lists no such line, or only those meant for another crawler |
| `robots-crawl-delay` | Ask why the line is there. It also slows down this crawl. Remove it if nobody knows. | developer | Nothing to check |
| `robots-missing` | Optional. A file with `User-agent: *`, an empty `Disallow:` and a `Sitemap:` line is enough. | developer | `/robots.txt` shows the file |
| `blocked-in-sitemap` | Decide for each group. Wanted in search: remove the rule. Not wanted: take the address out of the sitemap. | seo | The next audit lists none |
| `blocked-linked` | Read the rules, not each address. Carts, filters and internal search may stay blocked. Narrow a rule that catches pages meant for search. | seo | No page meant for search is on the list |
| `blocked-assets` | Remove the rule for the folder, or add an `Allow:` line for its scripts and stylesheets. | developer | URL Inspection in Search Console shows the page with its design |
| `host-not-single` | Choose https, with or without www. Redirect the other three to it with 301, page by page and not all to the home page. | hosting | All four forms, typed into a browser, end at one address |
| `host-variant-error` | Add the missing entry at the domain provider and include the name in the certificate. Then redirect it to the main form. | hosting | The form opens the site without a warning |
| `host-redirect-weak` | Change 302 to 301, and send http without www straight to https with www (or the other way round) in one hop. | hosting | `redirects.csv` or a redirect checker shows one hop with 301 |
| `soft-404-site` | Many sites redirect missing pages to the home page. Turn that off. Keep the friendly page and send it with status 404. | developer | Type an invented address: the server answers 404 |
| `needs-javascript` | Ask the developer for server-side rendering or pre-built pages. Look at one page with URL Inspection first, to see what Google got. | developer | "View source" in the browser shows the text of the page |

## Links, status codes and redirects

| Check | What to do | Who, usually | How to see that it worked |
|---|---|---|---|
| `broken-internal-links` | Start with a target that many pages link to: it is usually in the menu, the footer or a template. For the rest go through `broken-links.csv`. | content | The next audit counts them as fixed |
| `server-errors` | Try the address again first. If it fails again, look in the error log. If it was 429, crawl again with a longer `--delay`. | hosting | The address opens, and the server log shows no new error |
| `links-to-redirects` | Change the links in the menu and in templates first. Links in old texts can wait. | content | The next audit counts them as fixed |
| `redirect-chains` | Point each old address straight at the last one. Chains often come from two moves, one after the other. | developer | `redirects.csv` shows kind `ok` |
| `redirect-broken` | Look for two rules that send to each other, such as one that adds a slash and one that removes it. | developer | The address opens a page, or answers 404 or 410 |
| `redirect-temporary` | Ask which moves are for good. Many redirect plugins use 302 unless told otherwise. A redirect by language or login stays temporary. | developer | The status is 301 or 308 |
| `meta-refresh` | Set up a redirect on the server or in the redirect settings of the content system, then remove the tag. | developer | The address answers 301 |
| `broken-assets` | Files used on many pages come first. Images inside texts are for whoever edits pages. | developer | The page shows the picture, and the browser console shows no missing file |
| `broken-external-links` | Open the link in a browser first. Replace it with a better source, or remove the link and keep the words. | content | The link opens a page that fits |
| `mixed-content` | Search the content and the theme for `http://`, and replace it with `https://` once you know the file exists there. | developer | The browser shows no warning, and the console names no insecure file |
| `http-links` | One search and replace in the database usually does it. Make a backup first. | developer | The next audit counts them as fixed |
| `empty-anchor-links` | Look at the pattern: a logo, an arrow or a picture in a list. One change in the template covers all of them. | developer | A screen reader reads a name for the link |
| `nofollow-internal` | Decide by target. Leave login and cart links as they are. | seo | The link has no `nofollow` |

## Indexing: what the pages ask search engines to do

| Check | What to do | Who, usually | How to see that it worked |
|---|---|---|---|
| `noindex-in-sitemap` | Ask for each page: should people find it in search? The answer says which of the two has to go. | seo | The page has no noindex, or is out of the sitemap |
| `noindex-pages` | Compare with what should stay out of search. A page with clicks, or with many links, is suspicious. The setting is usually in the SEO plugin or the page settings. | seo | URL Inspection says that indexing is allowed |
| `noindex-blocked` | Open the page in robots.txt. Close it again only once it has left the results, if at all. | developer | robots.txt lets Googlebot read the page, and the noindex is still there |
| `robots-meta-conflict` | Find out who sets which: theme, plugin or server. Keep one. | developer | The page has one set of rules |
| `robots-meta-unused` | Leave it, unless a rule is a typing error for one that is needed. | developer | Nothing to check |
| `canonical-missing` | Turn on canonicals in the SEO plugin or add one line to the template. One change covers all pages. | developer | "View source" shows one canonical with the page's own address |
| `canonical-multiple` | Look for two plugins that do the same job, and turn one off. | developer | "View source" shows one canonical |
| `canonical-outside-head` | Look above the canonical for an image, an iframe or text in the head. Move that, or put the canonical first. | developer | The canonical stands before `</head>`, and nothing before it belongs in the body |
| `canonical-relative` | Put the address of the site in front, in the template. | developer | The canonical starts with `https://` |
| `canonical-fragment` | Cut the address at the `#`. | developer | The canonical has no `#` |
| `canonical-broken` | Open the canonical. If the page has moved, name the new address. Most pages should name themselves. | developer | The canonical opens a page with status 200 |
| `canonical-chain` | Correct the pages at the start of the chain. Check that C is the page you want to see in results. | developer | A names C |
| `canonical-to-http` | Change the site address in the settings of the content system. Look at the sitemap and the links too: they often have the same cause. | developer | The canonical starts with `https://` |
| `canonical-other-host` | Ask whether the text belongs to the other site. If it does, leave it. | seo | The host is the one you mean |
| `canonical-many-to-one` | Look at the template: the address of one page, often the home page, stands there as fixed text. | developer | Three pages of different kinds each name themselves |
| `canonical-elsewhere` | Go by the detail. A page with the same text as the target is usually right. A page with a text of its own, and above all one with clicks, should name itself. Look at the template when many pages of one kind are listed. | seo | "View source" shows the page's own address as canonical |
| `canonicalised-in-sitemap` | Decide first which of the two is wrong. A page that should be found needs its own address as canonical, and stays in the sitemap. A page that should not be found leaves the sitemap. | developer | The sitemap holds only pages that name themselves |
| `duplicate-pages` | Keep the address with the most clicks or links. Redirect when nobody needs the others, use a canonical when they must stay. | seo | One address stays, and the others redirect or name it as canonical |
| `duplicate-main-content` | Look at three groups. Place pages and product variants with one text are the usual case. Decide by kind of page. | content | The texts differ, or one page is left |
| `url-variants` | Set one redirect rule on the server for each kind of variant, then correct the links. | developer | Only one spelling answers 200 |
| `parameter-urls` | Go through the parameters, not the addresses: does this one change the content? If not, add a canonical without it. | developer | Sorted and filtered lists name the plain address as canonical |
| `orphan-pages` | Link to pages worth finding from a related page. Old campaign pages can be redirected or removed. If the page limit was reached, crawl more first. | content | The next audit counts them as fixed |
| `deep-pages` | Long lists split over many pages are the usual reason. Link to the pages that earn money from a category or the home page. | content | The page is reached in 3 clicks |
| `http-pages` | Set one rule on the server that sends every http address to https with 301. | hosting | The http address leads to https |

## Sitemaps

| Check | What to do | Who, usually | How to see that it worked |
|---|---|---|---|
| `sitemap-none` | Most content systems can make one. Submit it in Search Console. | developer | The address of the sitemap opens in a browser |
| `sitemap-not-in-robots` | Add the line, or check in Search Console that the sitemap was submitted. | developer | `/robots.txt` has a `Sitemap:` line |
| `sitemap-errors` | Delete the entry of a file that is gone. Let the tool write a broken file anew. | developer | The file opens, and Search Console reports no error |
| `sitemap-bad-urls` | Correct the site address in the settings, then let the tool write the file again. | developer | Every entry starts with the address of the site |
| `sitemap-non-200` | A tool that writes the sitemap by itself should not list such pages. A file made by hand has to be written again. | developer | The next audit counts them as fixed |
| `sitemap-missing-pages` | Look at which section is missing, and switch it on. | developer | The kind of page is in the sitemap |
| `sitemap-lastmod` | Use the date of the last change in the content system. If that is not possible, leave the date out. | developer | The dates differ and fit the pages |

## Tags: what each page says about itself

| Check | What to do | Who, usually | How to see that it worked |
|---|---|---|---|
| `title-missing` | If a whole kind of page is affected, the template lacks the tag. That is one job for a developer. | content | The browser tab shows a name |
| `title-duplicate` | Page 2 and 3 of a list may add the number. Look at `duplicate-pages` too: pages with one title are sometimes one page. | content | Each title says which page it is |
| `title-multiple` | Turn off one of the two sources. A `title` inside a drawing (SVG) is not counted. | developer | "View source" shows one title, in the head |
| `title-length` | Change it only on pages that are shown in search, and see whether the click rate moves. | content | The title fits in a search result |
| `description-missing` | Start with the home page and the pages with the most impressions. | content | The page has a description of its own |
| `description-duplicate` | Often the template gives every page the text of the home page. Empty is better than that. | content | Each description fits one page |
| `description-length` | Leave long ones alone when the first sentence is good. | content | The first sentence says why to visit |
| `h1-missing` | Often the theme uses a plain box for the title. One change in the template. | developer | The visible title is an h1 |
| `h1-multiple` | A logo marked as h1 on every page is worth changing. Otherwise leave it. | developer | Nothing to check |
| `lang-missing` | One change in the template. On a site in several languages, each version names its own. | developer | "View source" shows `lang` on the first line |
| `viewport-missing` | Add `<meta name="viewport" content="width=device-width, initial-scale=1">`. An old design may need more work than the tag. | developer | The page can be read on a phone without zooming |
| `images-no-alt` | Start with product pictures and diagrams. In templates, give decoration an empty `alt`. | content | Pictures that say something have a text |
| `images-no-dimensions` | Many content systems add the size when the picture comes from the media library. | developer | The text does not jump while the page loads |
| `thin-pages` | Open them. Leave contact and gallery pages. Remove empty category and tag pages, or fill them. | content | Each page gives the visitor what the title promises |
| `structured-data-invalid` | A quotation mark inside a product name often breaks it. The template has to escape such characters. | developer | The Rich Results Test reads the block |
| `open-graph-missing` | One default picture for the site is a good start. | developer | A link pasted into a chat shows a title and a picture |
| `url-form` | Set the pattern for new pages. Leave old addresses alone. | seo | New pages follow the pattern |
| `html-too-big` | Look for pictures written into the HTML as text, long data blocks, and lists that should be split. | developer | The page is under 2MB |

## International: hreflang

| Check | What to do | Who, usually | How to see that it worked |
|---|---|---|---|
| `hreflang-invalid-code` | Use the code named in the detail: `en-GB` and not `en-UK`. For Latin America use `es` alone, or one country each. | developer | `hreflang.csv` shows `valid` as true |
| `hreflang-no-self` | Write the same full list into every version. | developer | The page is in its own list |
| `hreflang-no-return` | Check that both lists hold the same addresses, letter by letter. A missing last slash is enough to break the pair. | developer | `hreflang.csv` shows `returns` as true |
| `hreflang-broken-target` | Name the final address. Drop versions that no longer exist. | developer | `target_status` is 200 |
| `hreflang-relative` | Put the address of the site in front, in the template. | developer | Every tag starts with `https://` |
| `hreflang-duplicate-code` | Two versions for one language need regions, such as `en-GB` and `en-US`, or one of them has to go. | developer | Each code stands once |
| `hreflang-no-x-default` | Add it when there is a page that suits everybody else. | developer | The list has an `x-default` line |
| `hreflang-mixed-methods` | Keep the one the content system writes by itself. | developer | One method is left |

## Speed

| Check | What to do | Who, usually | How to see that it worked |
|---|---|---|---|
| `slow-response` | Measure again at a quiet hour first. If it stays slow, turn on page caching, then ask the host. | hosting | A second crawl at another hour shows lower figures |
| `no-compression` | Turn it on for HTML, CSS and JavaScript. Pictures need none. | hosting | The browser's network panel shows `content-encoding` |
| `large-images` | Make the picture as wide as it is shown, then compress it. An image plugin can do this for old pictures. | content | The files are smaller, and the pictures still look good |
| `large-scripts-styles` | Check that the file is sent compressed. Then look for plugins that load on every page and are used on one. | developer | The files are smaller or gone |
| `no-cache-headers` | Set a long time for files whose name changes with each version, and a short one for the rest. | hosting | The network panel shows `cache-control` |
| `hsts-missing` | Start with a short time and raise it later. While it lasts, browsers refuse the http form. | hosting | The network panel shows the header |
| `cwv-field-not-good` | LCP: the largest picture or text comes late. INP: scripts keep the page busy. CLS: something moves while the page loads. | developer | The figures improve in the weeks after the fix, not the next day |
| `lab-performance-poor` | Work on what the test names first for that page. A template covers many pages at once. | developer | Three runs after the fix are above the old score |

## After the fixes

Google has to crawl a page again before a change counts, and nobody outside Google can say when. For a few important pages, URL Inspection in Search Console can ask for it. Do not promise a result or a date.
