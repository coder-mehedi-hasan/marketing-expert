---
name: youtube-thumbnail-brief
description: Turns a video topic and title into three distinct YouTube thumbnail concepts a designer can build, each with a layout sketch, subject, text of four words or fewer, colours, emotion and a small-size check, plus a test plan. Use this whenever someone needs a thumbnail idea, a thumbnail brief for a designer, feedback on an existing thumbnail, wants to know why a video has a low click rate, or is preparing a thumbnail test in YouTube Studio, even if they only say "what should the thumbnail be". Can review thumbnail images the user provides.
---

# YouTube thumbnail concept brief

Produce three thumbnail concepts that differ in idea, written so a designer can build them without a follow-up call.

The thumbnail and title are read together in about a second, mostly on a phone, next to other videos competing for the same tap. The thumbnail's job is to stop the scroll and show what the title cannot. A good brief is specific about one focal point and honest about what the video contains.

## What to collect

Read `youtube-channel-brief.md` from the working folder if it exists.

Then make sure you have:

1. **The title**, or the shortlist from `youtube-title-writer`. The thumbnail is designed against the title, never alone.
2. **What the video shows.** A script, outline or description. You need to know what real footage, screens or results exist.
3. **Brand constraints.** Colours, fonts, whether a person appears, any existing thumbnail style.
4. **Who can be photographed**, and whether custom photos are possible or it must come from video frames and screenshots.
5. **The viewer**, in one line. Take it from the channel brief, or work it out from the title and say that you did.

Ask once for anything missing. If no answer comes, write the brief anyway and list what you assumed under "Open questions", so the designer knows what to confirm before building.

Useful if available: the channel's best-performing past thumbnails, and screenshots of the videos that currently rank for the target search. If the user provides images, look at them and describe what the competing thumbnails have in common, so the concepts can stand apart.

## Principles

**One focal point.** The eye should land on one thing first. Limit the frame to three elements: a subject, one supporting object or context, and optional text. Every added element makes each one smaller on a phone.

**Readable small.** Most impressions are a few centimetres wide. Judge every concept at small size: can the subject be recognised and the text read? If not, simplify.

**Text is optional and short.** Four words or fewer, large, high contrast. Text should add something the title does not say. If the text repeats the title, remove it or change it. The limit is for text added to the image. Words inside a photo or screenshot do not count, but crop them out unless they can be read at small size.

**Keep clear of the bottom-right corner.** YouTube places the video length there and it will cover whatever sits beneath. The bottom edge can also carry a progress bar for returning viewers. Keep faces and text away from both. YouTube publishes no size for these areas. As a working margin, leave the bottom-right fifth of the width by a sixth of the height empty.

**Show, do not decorate.** The strongest thumbnails show the result, the problem or the object the video is about. Arrows and circles help only when they point at something real that the viewer would otherwise miss.

**Emotion must match the promise.** A face helps when the expression tells the viewer how to feel about the subject: relief, surprise, frustration. A neutral face adds nothing, and an exaggerated face on a calm tutorial reads as clickbait. Many strong tutorial and B2B thumbnails have no face at all.

**Stand apart from the neighbours.** If every ranking video uses a dark background with a face on the left, a light background with a product close-up will be seen first. Difference is relative to the search results, so check them.

**Be truthful.** Show only what the video contains. A fake result, a staged screen or an object that never appears costs trust and breaks YouTube's policy on misleading thumbnails.

## Step 1: find the visual idea

Before layouts, write one sentence for each concept answering: *what is the single image that makes this viewer need to know more?*

Pull candidates from the video itself:

- The end result (a finished thing, a number on a real dashboard)
- The problem at its worst (the error, the mess, the bad "before")
- A contrast (before and after, cheap and expensive, wrong and right)
- A surprising object or moment that appears in the video
- The person, reacting to one of the above

See `references/concept-types.md` for nine concept types with when each fits.

## Step 2: write three concepts that differ in idea

Three colour variations of one layout are one concept. Make each of the three a different type, for example a result close-up, a before and after split, and a face with an object. This is what makes a later test useful.

For each concept specify every field in the output template. For the layout, draw a simple sketch in a text grid so positions are unambiguous. The sketch shows where things sit, not exact proportions:

```
+--------------------------------+
|                    |           |
|   SUBJECT          |  TEXT     |
|   (waveform,       |  "20 MIN" |
|    close-up)       |           |
|                    |      [x]  |
+--------------------------------+
[x] = keep clear, video length sits here
```

## Step 3: check each concept

Run every concept through these checks and report the result. A brief has no image yet, so Small size and Contrast cannot be passed here. Design for them, mark them "confirm on the built file", and tell the designer how: shrink the finished thumbnail to about 160 pixels wide and look at it on a light and a dark background.

| Check | Pass when |
|---|---|
| Small size | Subject recognisable and text readable at phone width |
| One focal point | A stranger could say where the eye goes first |
| Adds to the title | Thumbnail and title together say more than either alone |
| Clear corner | Nothing important in the bottom-right or along the bottom edge |
| Contrast | Subject separates from the background in both light and dark mode |
| Truthful | Everything shown appears in the video |
| Buildable | The photo, frame or screenshot exists or can be made |

Drop or fix a concept that fails Truthful.

Buildable has three results:

- **Pass**: the photo, frame or screenshot exists, or the user has said it can be made.
- **Fix needed**: it cannot be made as described. Change the concept.
- **Asset to confirm**: the concept depends on something nobody has said exists, such as a saved recording or a product still on hand for a reshoot. Keep at most one concept in this state, do not recommend it as the first to build, and name the asset under "Open questions".

Check the title as well, and report it on the "Title check" line. If the title promises more than the video shows, do not design a thumbnail that repeats the overclaim: show what the video does contain and suggest a title that matches. If a claim in the title cannot be confirmed from what you were given, say what the user has to confirm before using it.

## Step 4: plan the test

YouTube Studio's Test and Compare can run up to three thumbnails and picks the one with the largest share of watch time, so a thumbnail that attracts the wrong viewers does not win on clicks alone. Recommend which concepts to test and say what each tests, for example "result close-up against face and object". Test two when one concept is clearly weaker or costs much more to build, and all three when they are close. Suggest testing the title separately, since changing both at once hides which change mattered.

## Output

Save as `thumbnail-brief.md` using this template.

```markdown
# Thumbnail brief: [video title]

Viewer: [one line]. Title it pairs with: "[title]".
What the competing thumbnails have in common: [one or two lines, or "not checked"].
Title check: [fits the video / overclaims: why, and a title that fits / to confirm: which claim].

## Concept A: [type], [idea in one sentence]

[Layout sketch]

- **Subject**: [what, how large, where]
- **Background**: [what, colour, blur or plain]
- **Text**: "[four words or fewer]" or none. [Font weight, colour, position]
- **Colours**: [hex codes, from the brand kit where given]
- **Emotion**: [what the viewer should feel, and what shows it]
- **Assets needed**: [photo to shoot, video frame at mm:ss, screenshot of X. Mark each "have" or "to make"]
- **Checks**: [results of the seven checks: pass, fix needed, confirm on the built file, or asset to confirm]
- **Risk**: [the main way this could underperform]

## Concept B: ...

## Concept C: ...

## Recommendation
Build [X] first because [reason]. Test [X] against [Y] (and [Z], if all three are close) to learn [what].

## File specifications
1280 x 720 pixels or larger, 16:9, JPG or PNG. Check the current file size limit in the Studio upload dialog, since YouTube has changed it over time.

## Open questions
- [What you assumed, and what the user or designer has to confirm. "None" if nothing.]
```

## Reviewing an existing thumbnail

When the user shares a thumbnail image, look at it and run the seven checks first. Describe what the eye lands on first and whether that is the right thing. Then give the two changes that would help most before offering new concepts. Specific feedback such as "the text is six words and unreadable at phone size: cut to 'FIX THE ECHO'" is more useful than a general rating.

## Ground rules

- Do not promise a click rate. Say what each concept is designed to do and how to test it.
- Do not put real people's faces, logos or brand marks in a concept unless the user has the right to use them. A product the video reviews can appear as it looks in the footage, with its own branding. Do not add a company's logo as a separate graphic, and do not suggest the company endorses the video.
- If the video has nothing visual to show, say so, and suggest what to capture during filming so the next video has a strong thumbnail frame.

## Reference

`references/concept-types.md`: nine concept types, when each fits, and what each needs from the shoot.
