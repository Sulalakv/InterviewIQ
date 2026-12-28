from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, func
from sqlalchemy.dialects.postgresql import JSONB

from backend.app.database.database import Base


class PreparationRoadmap(Base):
    """Immutable generated plan with independently editable study completion."""

    __tablename__ = "preparation_roadmaps"

    id = Column(Integer, primary_key=True)
    match_id = Column(
        Integer, ForeignKey("job_matches.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    interview_id = Column(
        Integer, ForeignKey("interview_sessions.id", ondelete="SET NULL"),
        nullable=True, index=True
    )
    include_ai_activities = Column(Boolean, nullable=False)
    plan_data = Column(JSONB, nullable=False)
    completed_session_ids = Column(JSONB, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
