# Getting a free Podcast Index key

The tool asks the Podcast Index API for shows. It needs a key and a secret. Both are free. They are needed for `--term`, `--title` and `--peer`. Feeds that are given with `--feed`, `--feeds-file` or `--feed-file` need neither.

This part is for the user, not for the agent: it takes an email address, a captcha, and terms that the user should read first.

## Steps

1. Read the terms in force: `https://api.podcastindex.org/tos_v2.0.html`. They allow any lawful purpose, commercial use included. They bar pulling bulk data through the API, and a public service that only passes requests on.
2. Open `https://api.podcastindex.org/signup` and give an email address. The terms do not allow addresses from free email services, and ask for one that is tied to a project or an organization.
3. The key, the secret and a password are sent to that address. The page does not say how long this takes.

These pages were read on 2026-12-30. Nothing was signed up for while this tool was built.

## Set the two variables

In the terminal where the agent runs the tool. The single quotes matter, because a shell changes signs such as `$` in a secret without them:

```bash
export PODCASTINDEX_API_KEY='paste-the-key-here'
export PODCASTINDEX_API_SECRET='paste-the-secret-here'
```

To keep them for later sessions, add both lines to the shell profile, such as `~/.zshrc`, and open a new terminal.

Check that they are set, without showing them:

```bash
[ -n "$PODCASTINDEX_API_KEY" ] && [ -n "$PODCASTINDEX_API_SECRET" ] && echo "both are set" || echo "one is missing"
```

## Keep them safe

- Do not paste them into a chat, a document or a script.
- Do not commit them to a repository. The terms say that they are confidential, and name open-source repositories as a place where they may not stand.
- The tool reads them from the environment. It never prints them and never writes them to a file.

## When it does not work

| Message | Likely cause | What to do |
|---|---|---|
| No Podcast Index key found | A variable is not set in this terminal | Run both `export` lines again |
| The API answered 401 | The key or the secret is wrong, or the clock of the computer is off. The documentation names a 3 minute window | Copy both again, and check the clock |
| The API answered 429 | Probably a rate limit. The documentation does not list this status, and the size of the limits is not published | Run again later, with fewer shows |
| The API gave no answer | The network | Check the connection |
| The call budget of this run was used up | The tool stops at 120 calls, which is its own choice | Use fewer terms or a lower `--max-shows` |
