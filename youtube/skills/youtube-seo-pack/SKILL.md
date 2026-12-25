---
name: youtube-seo-pack
description: Turns a finished video's transcript into a complete YouTube listing with title, description, chapters with timestamps, tags, hashtags, pinned comment, end screen and card plan, caption corrections and an upload settings checklist, then validates it against YouTube's limits. Use this whenever someone is about to upload or has just uploaded a video and needs a description, chapters, timestamps, tags or hashtags, asks for "YouTube SEO", wants a video optimised for search, or wants an old video's listing improved, even if they only paste a transcript and say "write the description".
---

# YouTube SEO pack

Write everything that surrounds a finished video on its YouTube page, grounded in what the video says. Deliver one file, `listing.md`, checked against YouTube's limits.

Be clear with the user about what this does. The listing helps YouTube and viewers understand what the video is and who it is for. It does not make a weak video rank: YouTube promotes videos that viewers choose and keep watching. A good listing makes sure a good video is understood, found for the right searches and clicked by the right people.

## What to collect

Read `youtube-channel-brief.md` from the working folder if it exists.

Then make sure you have:

1. **The transcript or captions, with timestamps.** This is the source for everything. Accurate chapter times need it.
2. **The video's length.**
3. **The main search or question** the video answers, in the viewer's words. If unknown, propose one from the transcript and say why.
4. **Links to include**: the call to action, resources mentioned, related videos or playlists.
5. **Names that must be spelled right**: brand, product, people, technical terms.
6. **Anything to disclose**: a sponsor, affiliate links, free products received.
7. **One line about the channel** and who it is for, from the channel brief or the channel's About page.

Ask once for anything missing. If no answer comes, write the listing anyway and put each assumption under "Open questions". For an unknown disclosure, do not guess: leave the line out and ask.

If only a script without timestamps is available, write everything except chapter times, list the chapter names in order marked `[time needed]`, and say so. Never guess a timestamp: a wrong chapter sends viewers to the wrong moment.

## Step 1: find what the video answers

Read the transcript and write down:

- **The main question** the video answers, as a viewer would type it.
- **Two or three related questions** it also answers.
- **Where the main answer first appears** (the timestamp). For a list or an answer in several parts, use the time the first item starts.

If the main answer arrives late, tell the user. A viewer who searched for an answer and waits two minutes for it often leaves. Suggest a chapter that jumps to it, and note it as an edit to consider for the next video.

Everything written below should use the wording of these questions. Use the viewer's words, not internal product language.

## Step 2: write the listing

### Title

If `youtube-title-writer` has produced a title (look for `titles.md` in the working folder), use it. Otherwise write three options following these rules: the search phrase near the front, the meaning inside the first 40 characters, 60 characters or fewer where possible, a specific promise, nothing the video does not deliver. YouTube's limit is 100 characters.

### Description

Up to 5,000 characters, but only the first line or two show before the viewer taps "more", so the opening carries most of the weight. Structure:

1. **First two lines**: what the viewer gets, using the main question's wording in a natural sentence, followed by the primary link. Write it for a person. Do not list keywords.
2. **A short paragraph** (two to four sentences) on what the video covers, naturally including the related questions. This is what helps YouTube, Google and AI assistants understand the video.
3. **Chapters** (see below).
4. **Links and resources** mentioned in the video, each labelled.
5. **About line**: one sentence on the channel and who it is for.
6. **Disclosures**: affiliate links, sponsorship, anything legally required.
7. **Two or three hashtags** at the end.

Tag every link to the user's own site with UTM parameters so clicks can be measured, for example `?utm_source=youtube&utm_medium=video&utm_campaign=[video-slug]`. Use the user's naming convention if they have one, and this pattern if they do not. Add `utm_content=description` or `utm_content=pinned-comment` so clicks from the two places can be told apart. Leave links to YouTube itself (videos, playlists, the channel) untagged: the tags do nothing there.

### Chapters

Chapters let viewers jump to what they need, and Google can show them as key moments in search results. YouTube shows chapters only when all of these hold:

- The first timestamp is `0:00`
- There are at least three timestamps, in ascending order
- Each chapter is at least 10 seconds long

Name each chapter with a short descriptive phrase a searcher might use ("Fix echo with a noise gate"), not a label ("Part 2"). Take the times from the transcript. Aim for a chapter every one to three minutes, and give the main answer its own chapter.

### Tags

Tags play a small role in discovery. YouTube says they matter mostly for commonly misspelled words. Write five to eight: the main phrase, two or three variations, the brand name and any common misspellings. The total limit is 500 characters. Do not spend effort here.

### Hashtags

Two or three, at the end of the description: the topic, the category and optionally the brand. YouTube may show up to three near the title. More than 60 on one video and YouTube ignores all of them. Unrelated hashtags can get a video removed.

### Pinned comment

One comment the channel pins at the top. Use it for one purpose:

- **The call to action** with its link, when the goal is leads or sales, or
- **A specific question** to start replies, when the goal is engagement

Keep it to two or three lines. The first line is what shows.

### End screen and cards

- **End screen** (last 5 to 20 seconds; the video must be at least 25 seconds long): recommend one specific next video with a one-line reason the viewer would want it, plus the subscribe element. One clear choice beats four.
- **Cards** (up to five): suggest one only where the video mentions another video or resource, with the timestamp. None is a fine answer.
- **Spoken cues**: if the presenter says something like "it's on screen now", check that the line falls inside the end screen's window. If it comes earlier, say so, and suggest a card at that time. A transcript gives the time a passage starts, not each sentence, so mark a card or cue time "confirm in the editor" when it needs to be exact.
- **Playlist**: name the playlist this belongs in, or suggest creating one if three or more related videos exist.

### Caption corrections

Scan the transcript for errors that automatic captions typically make: brand and product names, people's names, numbers, technical terms and homophones. List each as wrong text, correct text and timestamp. Recommend fixing them in Studio's subtitle editor or uploading a corrected caption file, since captions are part of how the video is understood and are what deaf and hard-of-hearing viewers rely on.

### Upload settings checklist

List the settings to confirm in Studio. See `references/platform-rules.md` for the full list. Always include: audience (made for kids or not), paid promotion box if sponsored, altered or synthetic content disclosure if realistic AI-generated or altered material is used, language, category, and the scheduled time.

## Step 3: validate

Save the listing in the layout below and run the validator. Run it from the user's working folder, so their files stay where they expect them. `SKILL_DIR` in the command stands for the folder that holds this SKILL.md: put the full path in its place and keep the quotes, because folder names often contain spaces.

```bash
python3 "SKILL_DIR/scripts/check_listing.py" listing.md --keyword "main search phrase" --duration 12:34 --require-utm theirsite.com
```

`--require-utm` takes the user's own domain and warns about links to it that carry no UTM tag. Leave it out when the listing has no links to their site.

It checks the title, description and tag limits, the chapter rules, the hashtag count, the links and leftover markers, and prints PASS, WARN or FAIL for each. Fix every FAIL before delivering. Character counts and chapter gaps are easy to get wrong by eye, so rely on the script.

## Output

Use these headings exactly. The validator reads them.

````markdown
# Listing: [working title]

Main question: [question]. First answered at [m:ss].
Related questions: [list].

## Title
[The title on one line]

Alternatives:
- [option]
- [option]

## Description
```
[The full description, ready to paste, including chapters and hashtags]
```

## Tags
[comma-separated tags on one line]

## Pinned comment
[text]

## End screen and cards
- End screen: [next video and reason], plus subscribe
- Cards: [timestamp and target, or none]
- Playlist: [name]

## Caption corrections
| Time | Captions say | Should be |
|---|---|---|

## Upload settings
- [ ] Audience: [setting]
- [ ] ...

## Notes for next time
[Anything the transcript revealed that the next video should fix, such as a late answer or an opening that does not match the title]

## Open questions
- [What you assumed and what the user has to confirm before publishing. "None" if nothing.]
````

The title, description, tags and pinned comment are pasted onto YouTube as they are, so keep `[CHECK]` and other markers out of them. Word those parts so they need no marker, or leave the doubtful detail out, and put the question under "Open questions". The validator fails a listing with a marker in a pasted part.

## Improving an old video's listing

When the video is already published:

1. Ask for its current title, description and, if available, its impressions click-through rate and top traffic sources from Studio.
2. Change the description, chapters, captions and pinned comment freely. These carry little risk.
3. Be careful with the title and thumbnail of a video that already performs well. Recommend Studio's Test and Compare instead of an outright change, so a working package is not replaced by a worse one.

## Ground rules

- Take every fact and timestamp from the transcript. Mark anything unconfirmed with [CHECK], in the parts that are not pasted onto YouTube.
- Do not add keywords the video does not cover. Misleading metadata breaks YouTube's policies and brings viewers who leave.
- Do not promise rankings or views.
- Keep a consistent voice with the channel brief.

## Reference

`references/platform-rules.md`: YouTube's limits and rules with links to the official pages, the full upload settings list, and notes on Shorts and on Google and AI search. Read it when a limit or setting is in question, and check the linked page if a rule may have changed.
