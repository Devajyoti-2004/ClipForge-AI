"""History and real-world story research helpers for ClipForge AI."""
import json
import os
import re
import urllib.parse
import urllib.request
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/history", tags=["history-studio"])
TOPIC_POOLS = {
    "history": ["forgotten historical places", "ancient engineering discoveries", "lost cities archaeology", "historic bridges restoration", "remarkable real historical rescues"],
    "restoration": ["historic building restoration case study", "famous monument conservation", "restored railway stations history", "historic ship restoration", "real-world heritage restoration"],
}

def _get_json(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": "ClipForgeAI/1.0 (historical research; contact: project owner)"})
    with urllib.request.urlopen(request, timeout=25) as response:
        return json.loads(response.read().decode("utf-8"))

def research_topic(category: str = "history", offset: int = 0):
    """Fetch a real Wikipedia article summary and return its source URL."""
    pool = TOPIC_POOLS.get(category, TOPIC_POOLS["history"])
    query = pool[offset % len(pool)]
    search_url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "list": "search", "srsearch": query, "srlimit": 8, "format": "json"
    })
    results = _get_json(search_url).get("query", {}).get("search", [])
    if not results:
        raise RuntimeError("No research results found. Try again later.")
    # Deterministic selection allows the two daily runs to use different candidates.
    item = results[offset % len(results)]
    title = item["title"]
    summary_url = "https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(title.replace(" ", "_"))
    summary = _get_json(summary_url)
    extract = re.sub(r"<[^>]+>", "", summary.get("extract", "")).strip()
    if len(extract) < 120:
        raise RuntimeError("The selected source did not contain enough information for a short documentary.")
    page_url = summary.get("content_urls", {}).get("desktop", {}).get("page", "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")))
    return {"title": title, "summary": extract[:6000], "source_url": page_url, "thumbnail_url": summary.get("thumbnail", {}).get("source")}

def create_script(research: dict):
    """Create a short English narration. Gemini is optional; deterministic source-grounded fallback remains available."""
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if api_key:
        model = os.getenv("GEMINI_TEXT_MODEL", "gemini-2.0-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        prompt = (
            "Write an original 30-60 second English YouTube Shorts documentary narration, about 90-115 words. "
            "Use ONLY the verified facts in the source excerpt. Do not invent dates, dialogue, motives, statistics, "
            "or dramatic details. Start with a compelling but accurate hook. Explain what happened and why it matters. "
            "End with a short question for comments. No headings, citations, or stage directions.\n\n"
            f"ARTICLE: {research['title']}\nSOURCE EXCERPT: {research['summary']}"
        )
        payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.35, "maxOutputTokens": 260}}
        req = urllib.request.Request(url + "?key=" + urllib.parse.quote(api_key), data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=60) as response:
            data = json.loads(response.read().decode())
        text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
        if len(text.split()) < 55:
            raise RuntimeError("AI returned a script that was too short. Retry the topic.")
        return text
    # Fallback is deliberately factual and does not fabricate a scene or quote.
    excerpt = research["summary"]
    sentences = re.split(r"(?<=[.!?])\s+", excerpt)
    chosen = " ".join(sentences[:5]).strip()
    return (
        f"Here is the story of {research['title']}. {chosen} "
        "It is a reminder of how real events can shape the places and lives around us. "
        "What part of this story surprised you most?"
    )[:1200]

class ResearchRequest(BaseModel):
    category: str = Field(default="history", pattern="^(history|restoration)$")
    offset: int = Field(default=0, ge=0, le=10000)

@router.get("/status")
async def history_status():
    return {
        "channel_style": "history and real-world stories",
        "language": "English",
        "duration_target_seconds": "30-60",
        "daily_schedule_ist": ["10:00", "18:00"],
        "research_source": "Wikipedia REST API",
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")),
        "youtube_configured": bool(os.getenv("YOUTUBE_TOKEN_JSON")),
        "publishing_enabled": os.getenv("PUBLISH_ENABLED", "false").lower() == "true",
        "note": "Public publishing remains disabled until credentials are configured and a test upload succeeds."
    }

@router.post("/research")
async def history_research(body: ResearchRequest):
    try:
        return research_topic(body.category, body.offset)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Research lookup failed: {str(exc)[:400]}")

@router.post("/draft")
async def history_draft(body: ResearchRequest):
    try:
        research = research_topic(body.category, body.offset)
        return {**research, "script": create_script(research), "duration_target_seconds": "30-60", "language": "English"}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Draft generation failed: {str(exc)[:400]}")
