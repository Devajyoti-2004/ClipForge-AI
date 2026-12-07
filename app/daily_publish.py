"""Scheduled history Shorts producer. Invoked by GitHub Actions at 04:30 and 12:30 UTC."""
import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from app.history_studio import research_topic, create_script
from app.main import RenderRequest, build_video, JOBS

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]

def youtube_client():
    raw = os.getenv("YOUTUBE_TOKEN_JSON")
    if not raw:
        raise RuntimeError("Missing YOUTUBE_TOKEN_JSON. Complete OAuth setup and add the token JSON as a GitHub Actions secret.")
    info = json.loads(raw)
    credentials = Credentials.from_authorized_user_info(info, SCOPES)
    if not credentials.valid:
        from google.auth.transport.requests import Request
        credentials.refresh(Request())
    return build("youtube", "v3", credentials=credentials, cache_discovery=False)

def already_published(youtube, title: str):
    response = youtube.channels().list(part="contentDetails", mine=True).execute()
    items = response.get("items", [])
    if not items:
        raise RuntimeError("The connected Google account has no accessible YouTube channel.")
    playlist = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    recent = youtube.playlistItems().list(part="snippet", playlistId=playlist, maxResults=30).execute()
    needle = title.casefold()
    return any(needle in x.get("snippet", {}).get("title", "").casefold() for x in recent.get("items", []))

def publish_video(youtube, mp4: Path, title: str, description: str):
    privacy = os.getenv("YOUTUBE_PRIVACY_STATUS", "unlisted").lower()
    if privacy not in {"private", "unlisted", "public"}:
        raise RuntimeError("YOUTUBE_PRIVACY_STATUS must be private, unlisted, or public.")
    body = {
        "snippet": {
            "title": title[:100],
            "description": (description + "\n\nSources and further reading are listed above.").strip()[:5000],
            "tags": ["history", "real stories", "documentary", "restoration", "shorts"],
            "categoryId": "27",
            "defaultLanguage": "en"
        },
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}
    }
    media = MediaFileUpload(str(mp4), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()
    return response.get("id")

async def main():
    if os.getenv("PUBLISH_ENABLED", "false").lower() != "true":
        print("PUBLISH_ENABLED is not true; safe no-op. No videos generated or uploaded.")
        return
    now = datetime.now(timezone.utc)
    slot = "morning" if now.hour < 9 else "evening"
    category = "history" if slot == "morning" else "restoration"
    # Offset changes by UTC date and slot to reduce repeated subjects.
    offset = int(now.strftime("%j")) * 2 + (0 if slot == "morning" else 1)
    research = research_topic(category, offset)
    script = create_script(research)
    youtube = youtube_client()
    title = research["title"] + " | History in 60 Seconds"
    if already_published(youtube, title):
        print(f"Skipping duplicate: {title}")
        return
    job_id = "history-" + now.strftime("%Y%m%d") + "-" + slot
    request = RenderRequest(title=title, script=script, voice=os.getenv("TTS_VOICE", "en-US-AriaNeural"),
                            format="9:16", quality="720p", visual_mode="cards")
    JOBS[job_id] = {"job_id": job_id, "status": "running", "stage": "Scheduled history video", "progress": 0, "current_scene": 0, "total_scenes": 0}
    mp4, captions, duration, scenes = await build_video(job_id, request)
    if duration < 25 or duration > 70:
        raise RuntimeError(f"Generated narration duration {duration:.1f}s is outside the 25-70 second safety range.")
    description = f"{script}\n\nResearch source: {research['source_url']}\n\n#History #Documentary #Shorts"
    video_id = publish_video(youtube, mp4, title, description)
    print(json.dumps({"status": "published", "video_id": video_id, "title": title,
                      "duration_seconds": round(duration, 1), "source": research["source_url"]}))

if __name__ == "__main__":
    asyncio.run(main())
