# social-tools

Small YouTube + LinkedIn tools that run locally or on GitHub Actions.
Pure Python 3.10+ standard library: there is nothing to `pip install`.

## The tools

| Tool | What it does | Needs |
|---|---|---|
| `tools.yt_stats` | Channel report: subs, views, and per-video views/day, engagement %, outlier 🔥 flags. Markdown, CSV or JSON. | `YOUTUBE_API_KEY` |
| `tools.yt_to_linkedin` | Turns a YouTube video into a LinkedIn post draft (hook from title, bullets from chapters/description, CTA, hashtags from tags). | nothing (better with `YOUTUBE_API_KEY`) |
| `tools.yt_watch` | Watches a channel's RSS feed; each new upload becomes a LinkedIn draft, or a live post with `--publish`. Never posts your back catalogue. | nothing to draft; LinkedIn token to post |
| `tools.li_lint` | Lints LinkedIn drafts: 3,000-char limit, hook length, "see more" fold, wall-of-text paragraphs, hashtag count, links, AI-tell phrases, invisible characters, missing CTA. Exits 1 on errors, so it can gate CI. | nothing |
| `tools.li_post` | Posts a text file (optionally with a link card) via the LinkedIn Posts API. **Dry run unless `--publish`.** | `LINKEDIN_ACCESS_TOKEN` |

```bash
python -m tools.yt_stats @yourhandle --count 20
python -m tools.yt_to_linkedin https://youtu.be/VIDEO_ID -o drafts/my-video.md
python -m tools.li_lint drafts/*.md
python -m tools.li_post drafts/my-video.md            # preview the API payload
python -m tools.li_post drafts/my-video.md --publish  # actually post
python -m tools.yt_watch UCxxxxxxxxxxxxxxxxxxxxxx      # first run records existing videos
```

## GitHub Actions

| Workflow | When | What |
|---|---|---|
| `youtube-to-linkedin.yml` | every 2 h + manual | Runs `yt_watch`; commits `state/` and any new `drafts/`. Posts directly if `AUTO_PUBLISH=true` or you tick "publish" on a manual run. |
| `youtube-weekly-report.yml` | Mondays 08:00 UTC + manual | Commits `reports/YYYY-MM-DD.md` and `.csv`, and shows the report in the run summary. |
| `linkedin-drafts.yml` | PRs / pushes touching `drafts/` | Lints drafts on PRs. When `AUTO_PUBLISH=true`, posts drafts **you** add to `main` (merging the PR is the approval). Bot-committed drafts do not trigger it. |

### Setup

1. Push this folder to a new GitHub repo.
2. **Settings → Secrets and variables → Actions**
   - Variables: `YT_CHANNEL_ID` (the `UC…` id), optionally `AUTO_PUBLISH=true`
   - Secrets: `YOUTUBE_API_KEY`, `LINKEDIN_ACCESS_TOKEN`, optionally `LINKEDIN_AUTHOR_URN`
3. Run **YouTube -> LinkedIn** once by hand to record existing videos.

Leave `AUTO_PUBLISH` unset to start: you get drafts to review, edit, and post yourself.

### Getting the keys

- **YouTube API key:** Google Cloud Console → enable *YouTube Data API v3* → Credentials → API key. Free quota (10,000 units/day) is far more than these tools use.
- **LinkedIn token:** create an app at linkedin.com/developers, add the *Share on LinkedIn* and *Sign In with LinkedIn using OpenID Connect* products, then generate a token with scopes `openid profile w_member_social`. Tokens last 60 days, so refresh the secret when posting starts failing with 401.
- `LINKEDIN_VERSION` (optional, `YYYYMM`) pins the API version; by default the tool uses two months back.

## Notes

- `yt_to_linkedin` output is a starting point. Add your own take before posting.
- Use `--no-link` to keep the URL out of the post body and drop it in the first comment instead.
