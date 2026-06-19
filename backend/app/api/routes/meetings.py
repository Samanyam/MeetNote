"""Meeting management routes - CRUD + bot control."""
import asyncio
from datetime import datetime
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from app.api.routes.auth import get_current_user
from app.database import get_db
from app.models.models import Meeting, MeetingStatus, MeetingPlatform, User
from app.services.bot_service import BotService
from app.services.audio_processor import AudioProcessor
from app.services.transcription_service import TranscriptionService
from app.services.ai_summarizer import AISummarizer
from app.services.storage_service import StorageService
from app.services.notification_service import EmailService, SlackService
from app.websockets.connection_manager import manager

router = APIRouter(prefix="/meetings", tags=["meetings"])

# In-memory store of active meeting processors (meeting_id -> services)
_active_meetings: dict = {}


class MeetingCreate(BaseModel):
    title: str = "New Meeting"
    platform: MeetingPlatform
    meeting_url: str
    scheduled_at: Optional[datetime] = None
    bot_join_name: str = "AI Notetaker"


class MeetingResponse(BaseModel):
    id: str
    title: str
    platform: str
    meeting_url: str
    status: str
    scheduled_at: Optional[datetime]
    started_at: Optional[datetime]
    ended_at: Optional[datetime]
    participants: list
    created_at: datetime


@router.post("/", response_model=MeetingResponse)
async def create_meeting(
    data: MeetingCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    meeting = Meeting(
        owner_id=current_user.id,
        title=data.title,
        platform=data.platform,
        meeting_url=str(data.meeting_url),
        scheduled_at=data.scheduled_at,
        bot_join_name=data.bot_join_name,
    )
    db.add(meeting)
    await db.flush()
    return _to_response(meeting)


@router.get("/", response_model=List[MeetingResponse])
async def list_meetings(
    skip: int = 0, limit: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Meeting)
        .where(Meeting.owner_id == current_user.id)
        .order_by(desc(Meeting.created_at))
        .offset(skip).limit(limit)
    )
    return [_to_response(m) for m in result.scalars().all()]


@router.get("/{meeting_id}", response_model=MeetingResponse)
async def get_meeting(meeting_id: UUID, db: AsyncSession = Depends(get_db),
                      current_user: User = Depends(get_current_user)):
    meeting = await _get_meeting_or_404(db, meeting_id, current_user.id)
    return _to_response(meeting)


@router.post("/{meeting_id}/join")
async def join_meeting(
    meeting_id: UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    meeting = await _get_meeting_or_404(db, meeting_id, current_user.id)
    if meeting.status == MeetingStatus.ACTIVE:
        raise HTTPException(status_code=400, detail="Meeting already active")

    meeting.status = MeetingStatus.JOINING
    await db.flush()

    background_tasks.add_task(_run_meeting_pipeline, str(meeting_id), meeting.platform.value,
                               meeting.meeting_url, meeting.bot_join_name)
    return {"message": "Bot joining meeting", "meeting_id": str(meeting_id)}


@router.post("/{meeting_id}/end")
async def end_meeting(
    meeting_id: UUID,
    notify_emails: List[str] = None,
    slack_channel: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    meeting = await _get_meeting_or_404(db, meeting_id, current_user.id)
    mid = str(meeting_id)

    if mid in _active_meetings:
        ctx = _active_meetings[mid]
        ctx["running"] = False

    meeting.status = MeetingStatus.PROCESSING
    meeting.ended_at = datetime.utcnow()
    await db.flush()

    await manager.send_meeting_event(mid, "meeting_ended", {})
    return {"message": "Meeting ended, generating MoM", "meeting_id": mid}


@router.get("/{meeting_id}/transcript")
async def get_transcript(meeting_id: UUID, db: AsyncSession = Depends(get_db),
                         current_user: User = Depends(get_current_user)):
    from app.models.models import TranscriptSegment
    meeting = await _get_meeting_or_404(db, meeting_id, current_user.id)
    result = await db.execute(
        select(TranscriptSegment)
        .where(TranscriptSegment.meeting_id == meeting_id)
        .order_by(TranscriptSegment.start_time)
    )
    segments = result.scalars().all()
    return [{"speaker": s.speaker_name or s.speaker_id, "text": s.text,
             "start": s.start_time, "end": s.end_time} for s in segments]


async def _run_meeting_pipeline(meeting_id: str, platform: str, meeting_url: str, bot_name: str):
    """Background task: joins meeting, transcribes, generates MoM."""
    bot = BotService()
    audio = AudioProcessor(meeting_id)
    transcription = TranscriptionService(meeting_id)
    summarizer = AISummarizer()

    ctx = {"running": True}
    _active_meetings[meeting_id] = ctx

    result = await bot.join_meeting(platform, meeting_url, bot_name)
    await manager.send_meeting_event(meeting_id, "bot_joined", {"result": result.value})

    # Start transcription listener
    asyncio.create_task(transcription.listen_and_process())

    # Incremental summary every 2 minutes
    async def _incremental_loop():
        import time
        while ctx["running"]:
            await asyncio.sleep(120)
            segments = transcription.get_full_transcript()
            if segments:
                text = " ".join([s.text for s in segments[-30:]])
                summary = await summarizer.generate_incremental_summary(text)
                await manager.send_summary_update(meeting_id, summary)

    asyncio.create_task(_incremental_loop())


def _get_meeting_or_404(db, meeting_id, owner_id):
    async def _inner():
        result = await db.execute(
            select(Meeting).where(Meeting.id == meeting_id, Meeting.owner_id == owner_id)
        )
        meeting = result.scalar_one_or_none()
        if not meeting:
            raise HTTPException(status_code=404, detail="Meeting not found")
        return meeting
    return _inner()


def _to_response(m: Meeting) -> MeetingResponse:
    return MeetingResponse(
        id=str(m.id), title=m.title, platform=m.platform.value,
        meeting_url=m.meeting_url, status=m.status.value,
        scheduled_at=m.scheduled_at, started_at=m.started_at,
        ended_at=m.ended_at, participants=m.participants or [],
        created_at=m.created_at,
    )
