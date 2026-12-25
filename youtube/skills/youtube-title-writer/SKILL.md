---
name: youtube-title-writer
description: Writes ten YouTube title options for one video, scores each on clarity, promise, curiosity, length and truthfulness, picks the best three and builds an A/B test set. Use this whenever someone needs a YouTube title, wants a title improved or reviewed, asks why a video gets impressions but few clicks, wants title ideas for a topic, or is preparing a title test in YouTube Studio, even if they only say "what should I call this video". Works from a topic, an outline, a script or a transcript.
---

# YouTube title writer

Write titles a viewer can understand in one glance, that make a specific promise the video keeps. Return ten scored options, the best three, and a test set.

A title has one job: earn the click from the right viewer. A clever title that attracts the wrong viewer hurts the video, because those viewers leave early and YouTube reads that as a weak video.

## What to collect

Read `youtube-channel-brief.md` from the working folder if it exists. It gives the viewer and the first traffic source.

Then make sure you have:

1. **What the video delivers.** A script, transcript, outline or a few sentences. You need this to keep titles truthful.
2. **Who it is for.** From the brief, or ask.
3. **The search it answers**, if it is a search-led video. Ask for the phrase as a viewer would type it.
4. **The thumbnail idea or text**, if one exists, so the title does not repeat it.

If the user gives only a topic, write the titles and state what the video would have to deliver for each one to be honest.

Ask once for anything else that is missing. If no answer comes, carry on and list what you assumed in the output.

## Step 1: choose the mode

Decide this before writing, because the two modes pull in opposite directions.

| Mode | Use when | What leads the title |
|---|---|---|
| **Search-led** | The viewer types a question or task. New and small channels. How-to, comparisons, "best X for Y". | The phrase they type, near the front, close to their wording. Clarity beats curiosity. |
| **Browse-led** | The video will be recommended to people who were not looking for it. Channels with an audience. Stories, opinions, experiments. | A gap the viewer wants closed: a result, a stake, a contrast. Curiosity beats keywords. |

A title can serve both, but pick the primary one. If the brief names the first traffic source, follow it.

## Step 2: write ten candidates

Use at least five different patterns from `references/title-patterns.md` so the options differ in idea, not just in wording. Ten rewordings of one idea give the user nothing to choose between.

Apply these while writing:

- **One idea per title.** Two promises joined by "and" split attention. Pick the stronger one.
- **Put the meaning in the first 40 characters.** Titles are cut short on phones and in the suggested column, and the cut-off point varies by device. Whatever is lost should be the less important part.
- **Aim for 60 characters or fewer.** YouTube allows 100, but long titles get cut short on most surfaces.
- **Be specific.** A number, a time frame, a named result or a named audience does more than an adjective. "Edit a podcast in 20 minutes" beats "Edit podcasts faster".
- **Use the viewer's words.** If they say "invoice", do not write "billing document".
- **Do not repeat the thumbnail.** The thumbnail shows, the title tells. Together they should say more than either alone.
- **Open a question only if the video closes it.** Curiosity that the video does not pay off gets the click and loses the viewer.
- **Skip the brand name** unless people search for the brand. It spends the best characters on a word strangers do not know. The model of a product the video is about is different: include it when the viewer owns that model and would type its name.
- **Avoid hype words** such as "ultimate", "insane" and "you won't believe". They read as clickbait and say nothing specific.
- **Use capitals and punctuation normally.** One capitalised word for emphasis at most. No stacked exclamation marks.
- **Add a year only when freshness matters** to the viewer, such as software tutorials or buying guides.

## Step 3: score

Save the candidates one per line in a text file, then run the mechanical checks. Run it from the user's working folder, so their files stay where they expect them. `SKILL_DIR` in the command stands for the folder that holds this SKILL.md: put the full path in its place and keep the quotes, because folder names often contain spaces.

```bash
python3 "SKILL_DIR/scripts/score_titles.py" titles.txt --keyword "the search phrase" --thumb-text "thumbnail words"
```

`--keyword` and `--thumb-text` are optional. The script reports character counts, whether the search phrase sits in the first 40 characters, hype words, shouting, repeated thumbnail words and near-duplicates. Counting by eye is unreliable, so use the script's numbers.

Reading the search phrase column: `front` and `variant` both mean the phrase is there near the front, in the viewer's words or in another form such as "descaling" for "descale". `later` and `scattered` mean it is there but late. `missing` means a word of the phrase is absent, which is fine for a browse-led title.

Reading the flags: "opens like #2" or "same angle as #2" means two candidates make the same point, so replace one with a different idea. Search-led titles that share only the search phrase are not flagged, because they are meant to share it.

Then score each title out of 10:

| Criterion | 0 | 1 | 2 |
|---|---|---|---|
| **Clarity** | A stranger could not say what the video is | Clear after a moment | Clear in one glance |
| **Specific promise** | Vague benefit | Some detail | Named result, number or audience |
| **Pull** (curiosity or stakes) | No reason to click now | Mild interest | A gap the viewer wants closed |
| **Mechanics** | Take this from the script's `mechanics` column | | |
| **Truthful** | The video does not deliver it | Delivers most of it | Delivers it in full, early |

A title that scores 0 on Truthful is out, whatever its total. For a search-led video, weigh Clarity above Pull when two titles tie. For a browse-led video, do the reverse. If they still tie, prefer the shorter title.

## Step 4: build the test set

YouTube Studio's Test and Compare can run up to three titles on one video and picks the one that earns the largest share of watch time. Pick three titles that differ in one clear way, such as pattern or promise, so the result teaches something that can be reused. Three near-identical titles produce a winner and no lesson.

Start from the three highest scores. If two of them make the same point, swap one for the next highest title with a different idea, and say that you did: a test needs variety more than it needs one extra point. In search-led mode keep the search phrase in every variant and change what follows it, so the test changes one thing.

Say what each variant tests in a few words, for example "result first", "mistake framing", "question".

## Output

Save as `titles.md` using this template.

```markdown
# Titles: [working topic]

Mode: [search-led / browse-led]. Search phrase: [phrase or none].
Viewer: [one line].
Assumptions: [what you assumed because it was not given, or "none"].

## Ten options

| # | Title | Pattern | Chars | Score /10 | Note |
|---|---|---|---|---|---|

## Best three

1. **[Title]**: [why, one sentence]. Pairs with thumbnail text: "[the user's thumbnail text, or 2 to 4 new words if there is none]".
2. ...
3. ...

## Test set for Test and Compare

| Variant | Title | What it tests |
|---|---|---|

## What the video must deliver

[For each of the best three: the thing the first 30 seconds has to show or say to keep the promise.]
```

## Ground rules

- If the user already has a thumbnail, keep its text the same across the best three and the test set. A title test should change the title only.
- Never promise something the video does not contain. If the material given does not support a strong title, say what is missing and what footage or fact would fix it.
- Do not claim a title will reach any click rate. Results depend on the topic, the thumbnail and the audience.
- If the user asks for a review of an existing title, score it with the same table first, then offer alternatives.

## Reference

`references/title-patterns.md` lists twelve title patterns with when to use each, an example and the common way each one goes wrong. Read it before writing candidates.
