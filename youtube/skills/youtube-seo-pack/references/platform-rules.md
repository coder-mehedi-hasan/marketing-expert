# YouTube platform rules for listings

Limits and rules that the listing must meet. The hard limits table was checked against the linked official pages on 2026-12-25. The other sections are working knowledge of how YouTube behaves: confirm them in YouTube Studio or Help before relying on one for a decision. YouTube changes rules without notice.

## Hard limits

| Field | Rule | Source |
|---|---|---|
| Title | 100 characters maximum. The characters `<` and `>` are not allowed. | [Data API: videos](https://developers.google.com/youtube/v3/docs/videos) |
| Description | 5,000 characters maximum. The characters `<` and `>` are not allowed. | [Data API: videos](https://developers.google.com/youtube/v3/docs/videos) |
| Tags | 500 characters in total. Each separator between tags counts as one character. A tag that contains a space counts two extra characters. | [Data API: videos](https://developers.google.com/youtube/v3/docs/videos) |
| Hashtags | More than 60 on one video and YouTube ignores every hashtag on it. No spaces inside a hashtag. Unrelated or misleading hashtags can lead to removal. | [Hashtags help page](https://support.google.com/youtube/answer/6390658) |
| Chapters | First timestamp `0:00`. At least three timestamps in ascending order. Each chapter at least 10 seconds. | [Video chapters help page](https://support.google.com/youtube/answer/9884579) |

## Things that are guidance, not limits

- **Title length that displays in full**: varies by device and surface. Keeping to about 60 characters, with the meaning in the first 40, is a practical working rule, not a YouTube limit.
- **Description preview**: only the first line or two show before "more". Put the promise and primary link there.
- **Tags**: YouTube's own guidance is that tags matter mostly for commonly misspelled words and otherwise play a small role.
- **Hashtag count**: two or three relevant ones is a sensible working number. The only hard rule is the limit of 60.

## Links

- Links in a description become clickable only when the channel meets YouTube's requirements for that feature. After publishing, check that links on the live video can be clicked.
- On Shorts, links in the description and in the comments are not clickable. On a long video, a link in the pinned comment can be clicked.
- Use `https` links and tag links to your own site with UTM parameters. Links to YouTube itself need no tags.

## Chapters: why they sometimes do not appear

1. The list does not start at `0:00`.
2. Fewer than three timestamps.
3. Two timestamps are less than 10 seconds apart.
4. Timestamps are out of order.
5. Chapters are switched off for the video in Studio, or the channel is not eligible.
6. The timestamp format is inconsistent. Use `m:ss` or `h:mm:ss` at the start of each line, followed by a space and the chapter name.

## End screens and cards

- An end screen can occupy the last 5 to 20 seconds. The video must be at least 25 seconds long.
- A video can carry up to five cards.
- Linking an end screen or card to an external website requires membership of the YouTube Partner Program.
- End screens and cards are not available on videos set as made for kids.

## Upload settings checklist

| Setting | What to confirm |
|---|---|
| Audience | "Made for kids" or not. This is required, and the wrong choice disables comments and other features. |
| Paid promotion | Tick the box when the video contains a sponsorship, paid product placement or endorsement. |
| Altered or synthetic content | Disclose when the video contains realistic content that was meaningfully altered or generated with AI. |
| Language | Set the video language so captions and translations work. |
| Captions | Review automatic captions, or upload a caption file. |
| Category | Choose the closest match. |
| Playlist | Add to the right playlist. |
| Visibility and schedule | Public, unlisted or private, or a scheduled time. |
| Comments | On, held for review, or off. |
| Thumbnail | Custom thumbnail uploaded. |
| End screen and cards | Added after upload processing finishes. |
| Location and recording date | Optional. Useful for local businesses. |

## Thumbnails

1280 x 720 pixels or larger, 16:9, JPG or PNG. The file size limit has changed over time, so check the limit shown in Studio's upload dialog.

## Shorts

- Titles follow the same 100-character limit, but far fewer characters show in the Shorts feed. Keep them short.
- Links in the description are not clickable. Use a related-video link to send viewers to a long video.
- Chapters, end screens and cards do not apply.

## Google and AI search

A video can appear in Google results and be cited by AI assistants. What helps:

- Chapters with descriptive names, which Google can show as key moments.
- An accurate transcript. Captions are text that search systems can read.
- A description that states plainly what the video answers.
- Embedding the video on a relevant page of your own site, with the transcript or a summary on that page.

## Test and Compare

YouTube Studio can test up to three titles and up to three thumbnails on one video. The winner is the variant with the largest share of watch time, not the highest click rate. A test needs enough impressions to finish, so it suits videos that already get regular views.
