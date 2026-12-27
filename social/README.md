# Social

Tools for planning and writing posts for social networks, whichever networks you use.

- **1 built**: the social content calendar, below.
- Tools for one network only live in that network's own folder, such as [youtube/](../youtube/) and [facebook/](../facebook/).

## Start here

| If you want to | Use |
|---|---|
| Know what to post next month, with every post written and dated | [social-content-calendar](workflows/social-content-calendar/) |
| Learn from an export of your past posts what did clearly better or worse | [social-content-calendar](workflows/social-content-calendar/), its `learn` step |
| Check after the month what went out and how it did | [social-content-calendar](workflows/social-content-calendar/), its `review` step |

The calendar is the last step of the content pack. The [content tools](../content/) decide which pages to write and rework. The calendar takes their run folders and turns each page that goes live in the month into posts.

## Workflows

### [social-content-calendar](workflows/social-content-calendar/)

Plans and writes a month of posts from your own dates, pages, themes and past results, and compares the plan with what was posted afterwards.

- **You give**: the networks and how many posts a week you can really make on each. Better with your themes and their shares, your dates (launches, events, offers), the pages to share, and an export of your past posts from each network.
- **You get**: `social-calendar.md` with every post written out, `calendar.csv` for whoever posts, `assets.csv` with every picture and video to make and its due date, and `calendar.ics` for Google Calendar, Outlook or Apple Calendar.
- **Where the posts come from**: a launch gets a teaser, a reminder, the day and a follow-up. An event gets an announcement, a reminder, the day and what came out of it. An offer gets its first and last day. A new page gets the day it goes live and a second look. An idea of yours without a page or a date gets a free place. The places left go to your themes, by their shares.
- **What it learns from your past posts**: which format, theme, weekday or kind of first line did clearly better or worse than your own usual post, with the count behind each finding. When two findings rest on the same posts, such as "Wednesdays" and "posts that open with a question", it says that the figures cannot tell them apart. It never moves a post to a weekday because that day did well. It does tell you when the plan's weekdays differ from the days you posted on, so you can keep your habit.
- **What it checks before you schedule**: the length of each text against the network's limit, links in the wrong place, placeholders that were left in, a figure that stands in none of your confirmed facts, the same words on two networks, more pictures or videos than you can make, and the share of posts that sell.
- **After the month**: give it a new export, and it matches each planned post with what went out: posted, posted with a change, not found, or outside the file. Posts that waited or were not found come back in next month's form as ideas, marked as carried, for you to keep or delete.
- **Cost**: nothing. No key, no account and no login. The script makes no request to any server: it reads only files you give it.
- **What it will not do**: publish or schedule a post, tell you the best time to post, or compare you with other accounts. It has no figures from other accounts, so every comparison is with your own posts. It makes no length check for Facebook and Google Business Profile, because no limit was found on their own pages, unless you set one.

## What free data can and cannot do here

| This tool has | This tool does not have |
|---|---|
| Your own posts with their results, from each network's export or from a sheet you keep by hand | Results of other accounts, industry averages, or "best times to post" |
| The length limits that the networks publish, each with the page it was read on | A limit for Facebook and Google Business Profile. A way to test a post in the app |
| Your own plans from the content tools: pages to publish, rework and share again | A list of holidays or awareness days. A date you do not give is not in the calendar |
| A count of what was planned and what went out | A way to post or schedule. You post by hand or with your own scheduler |

Paid calendars add two things this tool cannot: publishing to the networks, and figures from other accounts. The planning, the writing and the learning from your own results work the same without them.

## Reading an export

Every network names the columns of its export in its own way, and the help pages do not list them. The reader, [postsexport.py](workflows/social-content-calendar/scripts/postsexport.py), finds columns by the words in their headers and prints which header it used for each figure, so the match can be checked and corrected. It reads CSV and XLSX with Python's standard library. An empty cell stays "unknown" and is never counted as zero.

[exports.md](workflows/social-content-calendar/references/exports.md) says where each network's export is, as its own help page described it on the day it was read.
