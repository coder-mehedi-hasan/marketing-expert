# Sources

What each source is, how to get it, and what it cannot show. The statements about Google, Stack Exchange and Wikimedia were checked on 25 December 2026, on the pages named or by calling the service.

| Source | Good for | Cannot show |
|---|---|---|
| The user's own questions | What real customers want to know | How many others ask. Questions of people who never made contact |
| Search Console queries | Searches the site already appears for | Searches it does not appear for |
| Google's suggestions | The words people type | How often they type them |
| Stack Exchange | Where people get stuck, in their own words | Searches. People outside that community |
| Google Trends, Wikipedia | The time of year | Counts of searches |

## The user's own questions

The strongest source and the one most often left out. Any of these will do:

- **A shared inbox.** Search it for the seed, open the last 50 messages, and copy the sentence with the question from each into a text file, one per line. Leave out names and addresses.
- **A help desk.** Most can export tickets as CSV. The script takes a column called question, query, text, subject, title, phrase or keyword, else the first one. A column called count, times, tickets, frequency or n says how often it was asked.
- **Sales calls.** Ask the person who takes them: "What are you asked every week?" Ten lines and a rough count beat nothing. Write in the report that the count is from memory.
- **Copied by hand** from a forum thread, or from the questions shown on a results page. Use a label such as `forum` or `people-also-ask`, so they are not counted as the user's own audience.

The same question on several lines is counted that many times. A line of more than 25 words is cut to its first question, or dropped when it has none. The table of sources says how many.

## Search Console queries

In Search Console, open the Performance report for search results, choose the last 3 months, and export. The Queries table is in the download, on its own or in a zip. The script reads either.

An export from that screen names queries and pages in separate tables, so it does not say which page was shown for which query. A file with both, from the API or a connector, lets the script name the page that Google already shows. The screen's export stops at 1,000 rows. When a file has reached that size, a missing query is unknown, not zero.

## Google's search suggestions

These are the phrases Google offers while somebody types. Its help page says that predictions reflect real searches, that they also depend on language, place and trending interest, that they may come from word patterns found across the web, that they do not simply show the most common searches, and that some are withheld under its policies (support.google.com/websearch/answer/7368877).

So a suggestion is good evidence that a phrase is searched, and none about how often.

The script calls the address a browser's search box calls. Google does not document it, publishes no limits for it, and promises nothing. It may refuse at any time. After three failures in a row the script leaves it alone. Then rely on the other sources, or type the seeds into Google and copy the suggestions by hand into a list with a label such as `suggestions`.

## Stack Exchange

A family of question sites, one per subject. To find one, search the web for "stackexchange" and the subject. `gardening.stackexchange.com` becomes `--stackexchange gardening`. Without a search tool, try the plain English word for the subject, such as coffee, gardening or cooking. A wrong name costs one request, and the script says so at once. If none fits, leave it out: a poor match brings in questions from another world.

The script makes one request per seed and site, for up to 50 questions, the best voted first, and keeps those whose title shares a word with the seed. No key is needed. A small daily number of requests is shared by everything on the same internet address, and the script prints how many are left. The service asks for the same request no more than once a minute.

- **Views** are views of that question page on that site since it was asked.
- **No accepted answer** can mean that nobody solved it. It can also mean that the person who asked never came back to accept one.
- The texts belong to their authors, under the licence given with each. The briefs list the links and the licence.

## Google Trends

There is no free API open to everybody. On the website, search for the seed, set the readers' country and a period of more than two years, and download "Interest over time" as a CSV. Pass the file with `--trends "worm bin=file.csv"`.

Google does not document the layout of that file. The script looks for the row that starts with a time word, takes the first term, and prints which one it took. Values run from 0 to 100 within one download. They cannot be compared between two downloads, and they are not counts.

## Wikipedia page views

Monthly views of one article, from Wikimedia's public service. Find the article yourself and give its exact title. The first search result is not always the right one, and a narrow subject may have no article. Views come from readers of an encyclopedia, who can be curious at another time of year than buyers.

Wikimedia's policy asks scripts to name a contact (an email address, a website or a wiki user) and says that others may be blocked. The script refuses this part without `--contact`, sends the contact to Wikimedia only, and does not write it to any file. The figures use the service's `user` setting, which sits beside `spider` and `automated`.

## Not fetched

- **Reddit.** Its robots.txt closes the whole site to tools.
- **DuckDuckGo's suggestions.** Its robots.txt closes the address they come from.

People may still read either and copy questions by hand into a list.
