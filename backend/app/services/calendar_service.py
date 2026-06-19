"""
Calendar Service - Watches Google Calendar / Outlook for meetings with
video links and auto-schedules the bot to join.
"""
import logging
import re
from datetime import datetime, timedelta
from typing import List, Optional
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

MEETING_URL_PATTERNS = {
    "zoom": re.compile(r"https://[\w.-]*zoom\.us/j/\S+"),
    "teams": re.compile(r"https://teams\.microsoft\.com/l/meetup-join/\S+"),
    "google_meet": re.compile(r"https://meet\.google\.com/[\w-]+"),
}


def detect_platform_and_url(text: str) -> Optional[dict]:
    for platform, pattern in MEETING_URL_PATTERNS.items():
        match = pattern.search(text or "")
        if match:
            return {"platform": platform, "url": match.group(0)}
    return None


class GoogleCalendarService:
    async def get_upcoming_meetings(self, user_token: dict) -> List[dict]:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        creds = Credentials(
            token=user_token.get("access_token"),
            refresh_token=user_token.get("refresh_token"),
            token_uri="https://oauth2.googleapis.com/token",
            client_id=settings.google_client_id,
            client_secret=settings.google_client_secret,
        )
        service = build("calendar", "v3", credentials=creds)
        now = datetime.utcnow().isoformat() + "Z"
        end = (datetime.utcnow() + timedelta(days=7)).isoformat() + "Z"
        events = service.events().list(
            calendarId="primary", timeMin=now, timeMax=end,
            singleEvents=True, orderBy="startTime",
        ).execute().get("items", [])

        meetings = []
        for event in events:
            text = f"{event.get('description','')} {event.get('location','')} " \
                   f"{event.get('hangoutLink','')}"
            detected = detect_platform_and_url(text)
            if detected:
                meetings.append({
                    "title": event.get("summary", "Meeting"),
                    "platform": detected["platform"],
                    "url": detected["url"],
                    "start": event["start"].get("dateTime"),
                    "attendees": [a.get("email") for a in event.get("attendees", [])],
                })
        return meetings


class OutlookCalendarService:
    GRAPH_URL = "https://graph.microsoft.com/v1.0"

    async def get_upcoming_meetings(self, access_token: str) -> List[dict]:
        import httpx
        headers = {"Authorization": f"Bearer {access_token}"}
        start = datetime.utcnow().isoformat()
        end = (datetime.utcnow() + timedelta(days=7)).isoformat()
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.GRAPH_URL}/me/calendarView",
                headers=headers,
                params={"startDateTime": start, "endDateTime": end},
            )
            events = resp.json().get("value", [])

        meetings = []
        for event in events:
            online = event.get("onlineMeeting") or {}
            text = f"{event.get('body',{}).get('content','')} {online.get('joinUrl','')}"
            detected = detect_platform_and_url(text)
            if detected:
                meetings.append({
                    "title": event.get("subject", "Meeting"),
                    "platform": detected["platform"],
                    "url": detected["url"],
                    "start": event.get("start", {}).get("dateTime"),
                    "attendees": [a["emailAddress"]["address"]
                                  for a in event.get("attendees", [])],
                })
        return meetings
