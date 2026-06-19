"""
Bot Service - Joins meetings as "AI Notetaker" via platform APIs or Playwright automation.
Supports Zoom (via REST API), Microsoft Teams (Graph API), and Google Meet (Playwright).
"""
import asyncio
import logging
from enum import Enum
from typing import Optional
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class BotJoinResult(Enum):
    SUCCESS = "success"
    WAITING_ROOM = "waiting_room"
    DENIED = "denied"
    FAILED = "failed"


class ZoomBotService:
    """
    Zoom bot via Zoom REST API with Server-to-Server OAuth.
    Joins as a bot user via Zoom's Real-time Transcription / Meeting SDK.
    """

    BASE_URL = "https://api.zoom.us/v2"

    def __init__(self):
        self._token: Optional[str] = None

    async def _get_access_token(self) -> str:
        if self._token:
            return self._token
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://zoom.us/oauth/token",
                params={"grant_type": "account_credentials", "account_id": settings.zoom_account_id},
                auth=(settings.zoom_client_id, settings.zoom_client_secret),
            )
            resp.raise_for_status()
            self._token = resp.json()["access_token"]
            return self._token

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10))
    async def join_meeting(self, meeting_url: str, bot_name: str = "AI Notetaker") -> BotJoinResult:
        """Join a Zoom meeting and start real-time transcription."""
        meeting_id = self._extract_meeting_id(meeting_url)
        if not meeting_id:
            logger.error("Could not extract Zoom meeting ID from URL: %s", meeting_url)
            return BotJoinResult.FAILED

        token = await self._get_access_token()
        headers = {"Authorization": f"Bearer {token}"}

        async with httpx.AsyncClient() as client:
            # Start live transcription via Zoom API
            resp = await client.patch(
                f"{self.BASE_URL}/meetings/{meeting_id}/live_transcription",
                headers=headers,
                json={"action": "start"},
            )
            if resp.status_code in (200, 204):
                logger.info("Successfully started Zoom live transcription for meeting %s", meeting_id)
                return BotJoinResult.SUCCESS
            logger.warning("Zoom join response %s: %s", resp.status_code, resp.text)
            return BotJoinResult.FAILED

    def _extract_meeting_id(self, url: str) -> Optional[str]:
        import re
        match = re.search(r"/j/(\d+)", url)
        return match.group(1) if match else None


class TeamsBotService:
    """
    Microsoft Teams bot via Azure Bot Framework + Graph API.
    Joins as a calling bot using Azure Communication Services.
    """

    GRAPH_URL = "https://graph.microsoft.com/v1.0"

    def __init__(self):
        self._token: Optional[str] = None

    async def _get_access_token(self) -> str:
        import msal
        app = msal.ConfidentialClientApplication(
            settings.azure_client_id,
            authority=f"https://login.microsoftonline.com/{settings.azure_tenant_id}",
            client_credential=settings.azure_client_secret,
        )
        result = app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
        if "access_token" not in result:
            raise RuntimeError(f"Failed to get MS token: {result.get('error_description')}")
        return result["access_token"]

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10))
    async def join_meeting(self, meeting_url: str, bot_name: str = "AI Notetaker") -> BotJoinResult:
        """Join a Teams meeting via Graph API calling endpoint."""
        token = await self._get_access_token()
        join_info = self._parse_teams_url(meeting_url)
        if not join_info:
            return BotJoinResult.FAILED

        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        payload = {
            "@odata.type": "#microsoft.graph.call",
            "callbackUri": f"{settings.frontend_url}/api/teams/callback",
            "requestedModalities": ["audio"],
            "mediaConfig": {
                "@odata.type": "#microsoft.graph.serviceHostedMediaConfig",
            },
            "chatInfo": join_info,
            "meetingInfo": {
                "@odata.type": "#microsoft.graph.organizerMeetingInfo",
                "organizer": {"@odata.type": "#microsoft.graph.identitySet"},
            },
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{self.GRAPH_URL}/communications/calls", headers=headers, json=payload)
            if resp.status_code == 201:
                logger.info("Teams bot joined meeting successfully")
                return BotJoinResult.SUCCESS
            logger.warning("Teams join failed: %s %s", resp.status_code, resp.text)
            return BotJoinResult.FAILED

    def _parse_teams_url(self, url: str) -> Optional[dict]:
        import re, urllib.parse
        match = re.search(r"meetingId=([^&]+)", url)
        thread_match = re.search(r"threadId=([^&]+)", url)
        if match:
            return {
                "threadId": urllib.parse.unquote(thread_match.group(1)) if thread_match else "",
                "messageId": "0",
                "replyChainMessageId": "0",
            }
        return None


class GoogleMeetBotService:
    """
    Google Meet bot using Playwright browser automation.
    Since Google Meet has no public bot API, we use a headless Chromium
    instance with virtual audio capture via PulseAudio/BlackHole loopback.
    """

    async def join_meeting(self, meeting_url: str, bot_name: str = "AI Notetaker") -> BotJoinResult:
        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=True,
                    args=[
                        "--use-fake-ui-for-media-stream",
                        "--use-fake-device-for-media-stream",
                        "--no-sandbox",
                        "--disable-setuid-sandbox",
                        "--disable-dev-shm-usage",
                        "--autoplay-policy=no-user-gesture-required",
                    ],
                )
                context = await browser.new_context(
                    permissions=["camera", "microphone"],
                    record_video_dir=None,
                )
                page = await context.new_page()

                # Navigate to meeting
                await page.goto(meeting_url, timeout=30000)
                await asyncio.sleep(3)

                # Set bot name if prompted
                name_input = page.locator("input[placeholder*='name'], input[aria-label*='name']")
                if await name_input.count() > 0:
                    await name_input.fill(bot_name)

                # Click "Join" button
                join_btn = page.locator("button:has-text('Join'), button:has-text('Ask to join')")
                if await join_btn.count() > 0:
                    await join_btn.first.click()
                    logger.info("Google Meet bot clicked Join")
                    return BotJoinResult.SUCCESS

                return BotJoinResult.WAITING_ROOM
        except Exception as e:
            logger.error("Google Meet bot failed: %s", e)
            return BotJoinResult.FAILED


class BotService:
    """Unified bot service that routes to platform-specific implementations."""

    def __init__(self):
        self.zoom = ZoomBotService()
        self.teams = TeamsBotService()
        self.meet = GoogleMeetBotService()

    async def join_meeting(self, platform: str, meeting_url: str, bot_name: str = "AI Notetaker") -> BotJoinResult:
        logger.info("Bot joining %s meeting: %s", platform, meeting_url)
        if platform == "zoom":
            return await self.zoom.join_meeting(meeting_url, bot_name)
        elif platform == "teams":
            return await self.teams.join_meeting(meeting_url, bot_name)
        elif platform == "google_meet":
            return await self.meet.join_meeting(meeting_url, bot_name)
        else:
            logger.error("Unsupported platform: %s", platform)
            return BotJoinResult.FAILED
