# Worked cases

Both cases are invented, with their companies, numbers and sites. They show the judgment, which the script cannot do.

## Case 1: a pottery with past posts

**Fernhill Pottery** (`fernhill.example.com`) makes tableware. One person runs the accounts beside the kiln. The owner wants engagement, posts on Instagram and Pinterest, and has an export for Instagram only. A set of winter mugs goes on sale on Wednesday, 20 January 2027.

### Cutting the wish down

The owner asks for a post every day on both networks. The agent asks what they can photograph in a week, and the answer is four pictures and one short video. The brief says 3 posts a week on Instagram and 2 on Pinterest. That is 20 posts in four weeks, and it leaves room for a bad week.

Themes: Making 50, Pieces 30, Studio 20.

### Reading the past posts

The facts hold two clear findings for Instagram, with a note under each:

> Weekday: Sunday is clearly above. Middle index 1.60 over 11 posts.
> Overlap: 10 of the 11 Sunday posts were also short video posts: the two findings cannot be told apart. This may be what was posted, not when.

The owner says: "So we should post on Sundays." The agent answers: "Your Sunday posts did better, and nearly all of them were videos from the wheel. It may be the day or the video. If you can film one on another day, next month will show it." The owner agrees to one video on a Wednesday. The brief gets no weekdays.

The table by format shows a second thing. Videos were seen 2.1 times as often as the middle post, and their rate was close to the middle. The agent says both: videos bring more views, and the views bring likes at the usual rate.

### Placing the posts

The mugs are an item of kind `launch` on both networks. The script gives them seven places: a teaser, a reminder, the day and a follow-up on Instagram, and a teaser, the day and a follow-up on Pinterest. The reminder on Pinterest found no place, because the only free one that week had moved to the launch day. The agent leaves it: a reminder makes little sense on a network where people save pictures for later.

One warning remains. The launch brings 7 posts to the theme Pieces, and its share allows 6. The owner says that January is about the mugs, so it stays, and the report says so in one line.

### Writing

| Slot | What the agent did |
|---|---|
| Teaser, Instagram | "Forty mugs are drying on the top shelf. You can see them on the 20th." The owner had confirmed the number. It went into `facts` first |
| The day, Instagram and Pinterest | Two texts. Instagram tells why the handle is so wide. Pinterest names what a person would search: a wide-handled winter mug, dark blue glaze, 350 ml |
| A post on the theme Studio | The agent had a good line about the kiln breaking down on Christmas Eve. Nobody had told it so. It became `needs_input`: "One true story from the studio in December, from the owner" |

The first run of `finalize` listed three problems at once: two Pins without a title, and `[LINK]` left in a text. After the correction it asked about one figure: "350 ml" stood in no fact. The owner measured a mug.

### A month later

The review shows 17 posts as planned, 1 a day late and 2 not found. The agent asks before it calls them forgotten. One was, and the other had been rewritten on the phone in quite other words. An unplanned photo of a cracked bowl did 2.4 times as well as the middle post. That is one post, so the agent calls it a story, and offers a question for next month: what went wrong this week?

## Case 2: an accountant with nothing to learn from

**Oakline Accounting** (`oakline.example.com`) serves small companies. The owner wrote six posts last year, and has two hours a week. There is an online evening on tax returns on Thursday, 21 January 2027.

There is no export, and six posts would teach nothing: a network needs 10 for any finding. The agent skips `learn` and says in the report that the plan rests on no past results.

LinkedIn, twice a week, for four weeks: 8 places, on Tuesdays and Thursdays from the even spread. The tax evening takes four of them: the announcement two weeks before, a reminder on Tuesday, the day itself, and what came out of it. The other four go to the themes, Explained 75 and Office 25.

What the agent decided:

- **It did not add networks.** The owner asked whether they should be on Instagram as well. Two hours a week make two good posts on one network.
- **It let the recap wait.** What people will ask on the evening is not known yet. The entry is `needs_input`: "Two questions that came up on the evening, from the owner". Writing it now would mean inventing them.
- **It treated a deadline as open.** The agent remembered a date for a tax return and did not write it down as fact. Deadlines differ by country and change. The entry waits for the owner, who knows the right one.
- **It said no to a figure.** The owner wanted "nine out of ten companies overpay". There was no source. The post now says what the owner sees in their own work: "The receipt we miss most often is the one for the phone."

The report is one page. "Do first" has two lines: put the sign-up page online, and send the right deadline. After the month, the eight posts become the first file that `review` can read. It will count what went out. For findings it will take two more months.
