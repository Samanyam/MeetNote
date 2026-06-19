"""
Celery worker - handles post-meeting heavy processing:
final MoM generation, export rendering, and notifications.
"""
import asyncio
import logging
from datetime import datetime
from celery import Celery
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

celery_app = Celery(
    "meetnote",
    broker=settings.redis_url,
    backend=settings.redis_url,
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    task_track_started=True,
    task_time_limit=1800,
)


def _run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(name="generate_final_mom", bind=True, max_retries=3)
def generate_final_mom(self, meeting_id: str, notify_emails: list = None, slack_channel: str = None):
    """Generate the final MoM from stored transcript and persist + notify."""
    try:
        return _run(_generate_final_mom_async(meeting_id, notify_emails, slack_channel))
    except Exception as e:
        logger.error("MoM generation failed for %s: %s", meeting_id, e)
        raise self.retry(exc=e, countdown=30)


async def _generate_final_mom_async(meeting_id: str, notify_emails: list, slack_channel: str):
    from sqlalchemy import select
    from app.database import AsyncSessionLocal
    from app.models.models import Meeting, MinutesOfMeeting, TranscriptSegment, MeetingStatus
    from app.services.ai_summarizer import AISummarizer
    from app.services.storage_service import StorageService
    from app.services.notification_service import EmailService, SlackService

    async with AsyncSessionLocal() as db:
        meeting = (await db.execute(select(Meeting).where(Meeting.id == meeting_id))).scalar_one_or_none()
        if not meeting:
            logger.error("Meeting %s not found", meeting_id)
            return

        segs = (await db.execute(
            select(TranscriptSegment)
            .where(TranscriptSegment.meeting_id == meeting_id)
            .order_by(TranscriptSegment.start_time)
        )).scalars().all()

        segments = [{"speaker_name": s.speaker_name, "speaker_id": s.speaker_id,
                     "text": s.text, "start_time": s.start_time} for s in segs]

        summarizer = AISummarizer()
        mom_data = await summarizer.generate_full_mom(
            segments,
            meeting_title=meeting.title,
            meeting_date=(meeting.started_at or datetime.utcnow()).isoformat(),
            participants=meeting.participants,
        )

        # Persist MoM
        mom = MinutesOfMeeting(
            meeting_id=meeting.id,
            title=mom_data.get("title", meeting.title),
            date=meeting.started_at or datetime.utcnow(),
            participants=mom_data.get("participants", []),
            agenda=mom_data.get("agenda", []),
            key_discussion_points=mom_data.get("key_discussion_points", []),
            decisions_made=mom_data.get("decisions_made", []),
            action_items=mom_data.get("action_items", []),
            summary=mom_data.get("summary", ""),
            raw_json=mom_data,
        )
        db.add(mom)

        # Exports
        storage = StorageService()
        urls = await storage.export_mom(mom_data, meeting_id)
        mom.pdf_url = urls.get("pdf_url")
        mom.docx_url = urls.get("docx_url")

        meeting.status = MeetingStatus.COMPLETED
        await db.commit()

        # Notifications (auto-send)
        if notify_emails:
            await EmailService().send_mom(notify_emails, mom_data, mom.pdf_url)
        if slack_channel:
            await SlackService().send_mom(slack_channel, mom_data)

        logger.info("MoM generated and distributed for meeting %s", meeting_id)
        return {"meeting_id": meeting_id, "status": "completed"}
