from sqlalchemy import (
    Column,
    Integer,
    ForeignKey,
    DateTime,
    func
)

from sqlalchemy.dialects.postgresql import JSONB

from backend.app.database.database import Base


class InterviewSession(Base):

    __tablename__ = "interview_sessions"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    match_id = Column(
        Integer,
        ForeignKey(
            "job_matches.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    question_data = Column(
        JSONB,
        nullable=False
    )

    answer_data = Column(
        JSONB,
        nullable=False,
        default=dict
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )