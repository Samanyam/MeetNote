import uuid
from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import (
    Column, String, DateTime, Text, Integer, Float,
    ForeignKey, Boolean, Enum, JSON, Uuid
)
from sqlalchemy.orm import relationship
from app.database import Base


class MeetingStatus(str, PyEnum):
    SCHEDULED = "scheduled"
    JOINING = "joining"
    ACTIVE = "active"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class MeetingPlatform(str, PyEnum):
    ZOOM = "zoom"
    TEAMS = "teams"
    GOOGLE_MEET = "google_meet"
    WEBEX = "webex"


class User(Base):
    __tablename__ = "users"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    hashed_password = Column(String(255))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # OAuth tokens
    google_token = Column(JSON, nullable=True)
    ms_token = Column(JSON, nullable=True)
    zoom_token = Column(JSON, nullable=True)
    slack_token = Column(String(512), nullable=True)

    meetings = relationship("Meeting", back_populates="owner")


class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id = Column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
    title = Column(String(500), nullable=False, default="Untitled Meeting")
    platform = Column(Enum(MeetingPlatform), nullable=False)
    meeting_url = Column(String(2048), nullable=False)
    meeting_id_external = Column(String(255))
    status = Column(Enum(MeetingStatus), default=MeetingStatus.SCHEDULED)
    scheduled_at = Column(DateTime, nullable=True)
    started_at = Column(DateTime, nullable=True)
    ended_at = Column(DateTime, nullable=True)
    duration_seconds = Column(Integer, nullable=True)
    participants = Column(JSON, default=list)
    bot_join_name = Column(String(100), default="AI Notetaker")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    owner = relationship("User", back_populates="meetings")
    transcript_segments = relationship("TranscriptSegment", back_populates="meeting", cascade="all, delete-orphan")
    minutes = relationship("MinutesOfMeeting", back_populates="meeting", uselist=False, cascade="all, delete-orphan")


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    meeting_id = Column(Uuid(as_uuid=True), ForeignKey("meetings.id"), nullable=False)
    speaker_id = Column(String(100), nullable=True)
    speaker_name = Column(String(255), nullable=True)
    text = Column(Text, nullable=False)
    start_time = Column(Float, nullable=False)  # seconds from meeting start
    end_time = Column(Float, nullable=False)
    confidence = Column(Float, default=1.0)
    language = Column(String(10), default="en")
    created_at = Column(DateTime, default=datetime.utcnow)

    meeting = relationship("Meeting", back_populates="transcript_segments")


class MinutesOfMeeting(Base):
    __tablename__ = "minutes_of_meeting"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    meeting_id = Column(Uuid(as_uuid=True), ForeignKey("meetings.id"), unique=True, nullable=False)
    title = Column(String(500))
    date = Column(DateTime)
    participants = Column(JSON, default=list)
    agenda = Column(JSON, default=list)
    key_discussion_points = Column(JSON, default=list)
    decisions_made = Column(JSON, default=list)
    action_items = Column(JSON, default=list)
    summary = Column(Text)
    raw_json = Column(JSON)
    pdf_url = Column(String(2048), nullable=True)
    docx_url = Column(String(2048), nullable=True)
    sent_email = Column(Boolean, default=False)
    sent_slack = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    meeting = relationship("Meeting", back_populates="minutes")
