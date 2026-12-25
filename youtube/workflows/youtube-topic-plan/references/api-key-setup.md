# Getting a free YouTube API key

The workflows read public YouTube data through the YouTube Data API v3. A key is free and takes about five minutes. No billing account or card is needed for the free quota.

## Five steps

1. Open the [Google Cloud Console](https://console.cloud.google.com/) and sign in with a Google account.
2. Create a project: use the project menu at the top, choose **New project**, name it (for example "youtube-research") and create it.
3. Enable the API: open **APIs and services**, then **Library**, search for **YouTube Data API v3**, open it and choose **Enable**.
4. Create the key: open **APIs and services**, then **Credentials**, choose **Create credentials**, then **API key**. Copy the key.
5. Restrict the key: on the key's page, under **API restrictions**, choose **Restrict key**, tick **YouTube Data API v3** only, and save. A restricted key is useless for anything else if it leaks.

Google's own walkthrough is on the [YouTube Data API getting started page](https://developers.google.com/youtube/v3/getting-started). The console's layout changes from time to time, so follow the names of the pages if a button has moved.

## Give the key to the workflow

Set it as an environment variable in the terminal where the workflow runs:

```bash
export YOUTUBE_API_KEY="paste-your-key-here"
```

To keep it for future sessions, add that line to your shell profile, such as `~/.zshrc`.

Check that it is set, without showing it:

```bash
[ -n "$YOUTUBE_API_KEY" ] && echo "key is set" || echo "key is missing"
```

## Keep the key safe

- Do not paste the key into a chat, a document or a script.
- Do not commit it to a repository. This repository's `.gitignore` excludes `.env` files.
- If a key leaks, delete it on the Credentials page and create a new one.

## What the free quota allows

YouTube counts two things for each project. Both reset at midnight Pacific Time.

- **Searches**: 100 a day. Each search uses one.
- **Everything else**: 10,000 units a day, shared.

| Request | Cost | Used for |
|---|---|---|
| Search | 1 of the 100 searches | The results for one search |
| Video details | 1 unit for up to 50 videos | Views, length, publish date |
| Channel details | 1 unit for up to 50 channels | Subscribers, uploads |
| A channel's upload list | 1 unit for up to 50 videos | Listing a channel's videos |
| Comments | 1 unit for up to 100 comments | Top comments on a video |

Source: [YouTube Data API quota costs](https://developers.google.com/youtube/v3/determine_quota_cost), read on 2026-12-25. Older guides say a search costs 100 of the 10,000 units. That was the earlier rule.

What that means in practice:

| Run | Approximate cost |
|---|---|
| Topic plan with 20 searches | 20 searches and about 40 units |
| Topic plan with 40 searches | 40 searches and about 55 units |
| Competitor audit of 5 channels, 50 videos each | 15 units |
| Competitor audit of 5 channels, 200 videos each | 45 units |

Searches are the tight limit. Everything else is close to free.

## Common errors

| Message | Cause | Fix |
|---|---|---|
| No API key found | The variable is not set in this terminal | Run the `export` line again |
| Access was refused, or permission denied | The API is not enabled for the project, or the key is restricted to another API | Repeat steps 3 and 5 |
| The API key was rejected | The key was copied incompletely | Copy it again from the Credentials page |
| A daily allowance is used up | 100 searches or 10,000 units spent today | Wait for the reset, or run fewer searches |
