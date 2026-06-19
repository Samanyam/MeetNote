"""Minutes of Meeting routes - view, export, share."""
from uuid import UUID
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.api.routes.auth import get_current_user
from app.database import get_db
from app.models.models import MinutesOfMeeting, Meeting, User
from app.services.storage_service import PDFGenerator, DOCXGenerator
from app.services.notification_service import EmailService, SlackService

router = APIRouter(prefix="/mom", tags=["minutes"])


class ShareRequest(BaseModel):
    emails: Optional[List[str]] = None
    slack_channel: Optional[str] = None


@router.get("/{meeting_id}")
async def get_mom(meeting_id: UUID, db: AsyncSession = Depends(get_db),
                  current_user: User = Depends(get_current_user)):
    mom = await _get_mom_or_404(db, meeting_id, current_user.id)
    return {
        "id": str(mom.id),
        "meeting_id": str(mom.meeting_id),
        "title": mom.title,
        "date": mom.date.isoformat() if mom.date else None,
        "participants": mom.participants,
        "agenda": mom.agenda,
        "key_discussion_points": mom.key_discussion_points,
        "decisions_made": mom.decisions_made,
        "action_items": mom.action_items,
        "summary": mom.summary,
        "pdf_url": mom.pdf_url,
        "docx_url": mom.docx_url,
    }


@router.get("/{meeting_id}/export/pdf")
async def export_pdf(meeting_id: UUID, db: AsyncSession = Depends(get_db),
                     current_user: User = Depends(get_current_user)):
    mom = await _get_mom_or_404(db, meeting_id, current_user.id)
    pdf_bytes = PDFGenerator().generate(mom.raw_json or {}, str(meeting_id))
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=mom_{meeting_id}.pdf"},
    )


@router.get("/{meeting_id}/export/docx")
async def export_docx(meeting_id: UUID, db: AsyncSession = Depends(get_db),
                      current_user: User = Depends(get_current_user)):
    mom = await _get_mom_or_404(db, meeting_id, current_user.id)
    docx_bytes = DOCXGenerator().generate(mom.raw_json or {}, str(meeting_id))
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename=mom_{meeting_id}.docx"},
    )


@router.post("/{meeting_id}/share")
async def share_mom(meeting_id: UUID, req: ShareRequest,
                    db: AsyncSession = Depends(get_db),
                    current_user: User = Depends(get_current_user)):
    mom = await _get_mom_or_404(db, meeting_id, current_user.id)
    results = {}
    if req.emails:
        results["email"] = await EmailService().send_mom(req.emails, mom.raw_json or {}, mom.pdf_url)
        mom.sent_email = True
    if req.slack_channel:
        results["slack"] = await SlackService().send_mom(req.slack_channel, mom.raw_json or {})
        mom.sent_slack = True
    await db.flush()
    return {"shared": results}


async def _get_mom_or_404(db: AsyncSession, meeting_id: UUID, owner_id) -> MinutesOfMeeting:
    result = await db.execute(
        select(MinutesOfMeeting)
        .join(Meeting, Meeting.id == MinutesOfMeeting.meeting_id)
        .where(MinutesOfMeeting.meeting_id == meeting_id, Meeting.owner_id == owner_id)
    )
    mom = result.scalar_one_or_none()
    if not mom:
        raise HTTPException(status_code=404, detail="MoM not found")
    return mom
