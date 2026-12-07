# History Shorts Automation Setup

## What this adds
- English historical and real-world story research via Wikipedia's public REST API.
- Optional Gemini text scripting when GEMINI_API_KEY is configured. Without it, a source-grounded excerpt-based narration fallback is used.
- 9:16, 720p narrated MP4 creation using the existing ClipForge FFmpeg + Edge TTS pipeline.
- Two GitHub Actions schedules: 10:00 AM and 6:00 PM IST (04:30 and 12:30 UTC).
- YouTube Data API resumable uploads.
- Duplicate-title check against the channel's recent uploads.

## Required Google setup
1. Open Google Cloud Console and create/select a project.
2. Enable **YouTube Data API v3**.
3. Configure the OAuth consent screen. Add your Google account as a test user while the app is in Testing.
4. Create an OAuth client ID of type **Desktop app** and download its JSON file.
5. Save that file locally as `client_secret.json` in the repository root. Do not commit it.
6. Install dependencies with `pip install -r requirements.txt`.
7. Run `python -m app.oauth_setup`, sign in to the Google account that owns the target YouTube channel, and approve YouTube upload and read access.
8. Copy the printed credentials JSON securely.

## GitHub Actions secrets and variables
In GitHub → Settings → Secrets and variables → Actions:

**Repository secrets**
- `YOUTUBE_TOKEN_JSON`: the complete JSON printed by oauth_setup.py. Treat it as a password.
- `GEMINI_API_KEY`: optional. Enables AI-written narration. Google AI Studio quotas and model availability vary; a free quota is not guaranteed.

**Repository variable**
- `PUBLISH_ENABLED`: keep `false` until credentials are added. Set to `true` only when ready to run an upload.
- `YOUTUBE_PRIVACY_STATUS`: set to `unlisted` for the first real upload test. The worker defaults to `unlisted` if this variable is missing. Change to `public` only after you verify the test video on the correct channel.

The workflow has no Render credentials and does not need them; it runs on GitHub Actions to avoid paying for Render cron execution. The web application itself remains hosted on Render.

## Render web-service environment
The existing Render web app can optionally receive:
- `GEMINI_API_KEY`: enables AI-written topic scripts through the research endpoints.
- `GEMINI_TEXT_MODEL`: optional model override (default gemini-2.0-flash).

Do not add OAuth client secrets or access tokens to frontend code. Do not commit .env files, client_secret.json, or token JSON.

## Test before public publishing
1. Add the `YOUTUBE_TOKEN_JSON` repository secret (and optional `GEMINI_API_KEY`).
2. Set `YOUTUBE_PRIVACY_STATUS=unlisted` and `PUBLISH_ENABLED=true`.
3. Run **History Shorts Automation** manually from the Actions tab. This creates one unlisted test video.
4. Verify the video appears on the intended channel and check its narration, visuals, title, and description.
5. Only after verification, change `YOUTUBE_PRIVACY_STATUS=public`. The two daily scheduled runs will then publish publicly.

## Important limits
- Wikimedia/Wikipedia content is a research starting point, not independent fact verification. Review sources and use the article's cited references before publishing sensitive or disputed history.
- The current video visuals are original designed scene cards, not photorealistic AI video. This keeps the default workflow free of paid video-generation credits. The existing Gemini video mode is separate and may incur costs.
- Edge TTS is a network-dependent service and is not a guaranteed commercial voice API; check its current terms before relying on it commercially.
- GitHub Actions scheduled runs can be delayed by GitHub. They are not a guaranteed exact-time broadcast scheduler.
- GitHub Actions runner storage is temporary. Completed MP4s are uploaded to YouTube and are not retained permanently by the workflow.
- Two videos daily may require significant rendering time and API availability. Failed runs are visible in Actions logs; no video is uploaded if research, generation, or authentication fails.
- YouTube's API may impose project verification and upload restrictions. Confirm the channel and OAuth app comply with YouTube API policies.
