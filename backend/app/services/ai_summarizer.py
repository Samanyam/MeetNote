"""
AI Summarizer - Uses Anthropic Claude to generate structured Minutes of Meeting.
Supports incremental summarization during the meeting and final MoM generation.
"""
import json
import logging
import re
from typing import List, Optional
from anthropic import AsyncAnthropic
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

MOM_SCHEMA = {
    "title": "string",
    "date": "ISO8601 datetime string",
    "participants": ["list of participant names"],
    "agenda": ["detected agenda items or []"],
    "key_discussion_points": [
        {"topic": "string", "details": "string"}
    ],
    "decisions_made": ["list of decisions as strings"],
    "action_items": [
        {"task": "string", "owner": "string or Unknown", "deadline": "string or TBD", "priority": "high|medium|low"}
    ],
    "summary": "2-3 paragraph executive summary",
}

SYSTEM_PROMPT = """You are an expert meeting analyst and minute-taker for enterprise meetings.
Your job is to produce accurate, structured Minutes of Meeting (MoM) from meeting transcripts.
Be concise but complete. Identify all action items with owners and deadlines.
Extract decisions clearly. Use professional business language.
Output ONLY valid JSON matching the schema provided. Do not include markdown fences or any prose outside the JSON."""


def _extract_json(text: str) -> dict:
    """Parse a JSON object from the model's text output, tolerating stray fences/prose."""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


class AISummarizer:
    def __init__(self):
        self._client = AsyncAnthropic(api_key=settings.anthropic_api_key)
        self._incremental_summary: Optional[dict] = None

    @staticmethod
    def _text_from(response) -> str:
        """Concatenate all text blocks from a Claude response (skips thinking blocks)."""
        return "".join(b.text for b in response.content if b.type == "text").strip()

    async def generate_incremental_summary(self, transcript_text: str) -> dict:
        """Generate a running summary during the meeting (called every ~2 minutes)."""
        prompt = f"""Analyze this partial meeting transcript and extract what has been discussed so far.

TRANSCRIPT:
{transcript_text}

Return JSON with these fields only (partial data is fine):
- key_discussion_points: list of {{topic, details}}
- decisions_made: list of strings
- action_items: list of {{task, owner, deadline, priority}}
- summary: brief paragraph of what was discussed

Return valid JSON only, no markdown."""

        try:
            response = await self._client.messages.create(
                model=settings.anthropic_model,
                max_tokens=2048,
                system=SYSTEM_PROMPT,
                output_config={"effort": "low"},
                messages=[{"role": "user", "content": prompt}],
            )
            result = _extract_json(self._text_from(response))
            self._incremental_summary = result
            return result
        except Exception as e:
            logger.error("Incremental summarization failed: %s", e)
            return {}

    async def generate_full_mom(
        self,
        transcript_segments: list,
        meeting_title: str = "Meeting",
        meeting_date: str = "",
        participants: List[str] = None,
    ) -> dict:
        """Generate the complete, final Minutes of Meeting."""
        transcript_text = self._format_transcript(transcript_segments)
        participants_hint = ", ".join(participants) if participants else "see transcript"

        prompt = f"""Generate complete, professional Minutes of Meeting from this transcript.

MEETING TITLE: {meeting_title}
DATE: {meeting_date}
KNOWN PARTICIPANTS: {participants_hint}

FULL TRANSCRIPT:
{transcript_text}

OUTPUT SCHEMA:
{json.dumps(MOM_SCHEMA, indent=2)}

Instructions:
- Extract ALL action items with owners and deadlines. If deadline not mentioned, use "TBD".
- Identify who spoke and map to participant names when possible.
- Group discussion into clear topics.
- Decisions must be explicit statements made in the meeting.
- Summary should be 2-3 paragraphs suitable for stakeholders who did not attend.
- Return ONLY valid JSON, no markdown."""

        response = await self._client.messages.create(
            model=settings.anthropic_model,
            max_tokens=8000,
            system=SYSTEM_PROMPT,
            output_config={"effort": "high"},
            messages=[{"role": "user", "content": prompt}],
        )
        result = _extract_json(self._text_from(response))
        result.setdefault("title", meeting_title)
        result.setdefault("date", meeting_date)
        result.setdefault("participants", participants or [])
        return result

    def _format_transcript(self, segments: list) -> str:
        lines = []
        for seg in segments:
            speaker = seg.get("speaker_name") or seg.get("speaker_id", "Unknown")
            text = seg.get("text", "")
            start = seg.get("start_time", 0)
            minutes = int(start // 60)
            seconds = int(start % 60)
            lines.append(f"[{minutes:02d}:{seconds:02d}] {speaker}: {text}")
        return "\n".join(lines)

    async def extract_topics_realtime(self, recent_text: str) -> List[str]:
        """Quick topic extraction for live UI updates."""
        try:
            response = await self._client.messages.create(
                model=settings.anthropic_fast_model,
                max_tokens=200,
                messages=[
                    {"role": "user", "content": f"List the main topics discussed (one per line, max 5):\n\n{recent_text}"},
                ],
            )
            topics = self._text_from(response).split("\n")
            return [t.strip("- •123456789.").strip() for t in topics if t.strip()]
        except Exception:
            return []
