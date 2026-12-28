from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query

from pydantic import BaseModel, ConfigDict, Field

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from typing import Literal

from backend.app.database.dependencies import get_db
from backend.app.core.oauth2 import get_current_user

from backend.app.models.user import User
from backend.app.models.job import Job
from backend.app.models.resume import Resume
from backend.app.models.job_match import JobMatch
from backend.app.models.interview_session import InterviewSession
from backend.app.models.preparation_roadmap import PreparationRoadmap

from backend.app.services.analysis.interview_coach import (
    InterviewCoach
)

from backend.app.services.analysis.answer_evaluator import (
    InterviewAnswerEvaluator
)

from backend.app.services.analysis.ollama_client import (
    OllamaError
)
from copy import deepcopy

from backend.app.services.analysis.interview_history import (
    list_owned_interview_summaries
)
from backend.app.services.analysis.roadmap_history import (
    prepare_saved_plan, serialize_saved_roadmap, list_owned_roadmaps,
    get_owned_roadmap, apply_session_completion
)

from backend.app.services.analysis.preparation_planner import (
    PreparationPlanner
)

from backend.app.services.analysis.preparation_activity_generator import (
    PreparationActivityGenerator
)


router = APIRouter(
    prefix="/jobs",
    tags=["Interviews"]
)


class InterviewAnswerRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    answer: str = Field(
        min_length=1,
        max_length=2500
    )

    answer_mode: Literal[
        "standard",
        "no_direct_experience"
    ] = "standard"

class PreparationRoadmapRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    days: int = Field(
        ge=1,
        le=30
    )

    minutes_per_day: int = Field(
        ge=15,
        le=480,
        multiple_of=15
    )

    interview_id: int | None = Field(
        default=None,
        gt=0
    )

    include_ai_activities: bool = True

class RoadmapCompletionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    completed: bool


def get_owned_match(
    db: Session,
    match_id: int,
    user_id: int
):

    match = (
        db.query(JobMatch)
        .join(
            Job,
            JobMatch.job_id == Job.id
        )
        .join(
            Resume,
            JobMatch.resume_id == Resume.id
        )
        .filter(
            JobMatch.id == match_id,
            Job.user_id == user_id,
            Resume.user_id == user_id
        )
        .first()
    )

    if not match:

        raise HTTPException(
            status_code=404,
            detail="Job match not found."
        )

    return match


def get_owned_interview(
    db: Session,
    interview_id: int,
    user_id: int,
    lock: bool = False
):

    query = (
        db.query(InterviewSession)
        .join(
            JobMatch,
            InterviewSession.match_id == JobMatch.id
        )
        .join(
            Job,
            JobMatch.job_id == Job.id
        )
        .join(
            Resume,
            JobMatch.resume_id == Resume.id
        )
        .filter(
            InterviewSession.id == interview_id,
            Job.user_id == user_id,
            Resume.user_id == user_id
        )
        .populate_existing()
    )

    if lock:

        query = query.with_for_update(
            of=InterviewSession
        )

    interview = query.first()

    if not interview:

        raise HTTPException(
            status_code=404,
            detail="Interview session not found."
        )

    return interview


def serialize_interview(interview):

    question_data = interview.question_data

    answers = interview.answer_data or {}

    public_questions = []

    for question in question_data["questions"]:

        # Keep the evaluation rubric on the server
        # until the candidate submits an answer.
        public_questions.append({
            key: value
            for key, value in question.items()
            if key != "expected_points"
        })

    return {
        "interview_id": interview.id,
        "match_id": interview.match_id,
        "total_questions": len(public_questions),
        "answered_count": len(answers),
        "questions": public_questions,
        "answers": answers,
        "generation_type": question_data.get(
            "generation_type"
        ),
        "model": question_data.get("model"),
        "created_at": interview.created_at
    }


# =========================================================
# GENERATE INTERVIEW SESSION
# =========================================================

@router.post("/matches/{match_id}/interview")
def create_interview(
    match_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    user_id = current_user.id

    match = get_owned_match(
        db,
        match_id,
        user_id
    )

    analysis = match.analysis_data

    if (
        not isinstance(analysis, dict)
        or not analysis.get("requirement_assessments")
    ):

        raise HTTPException(
            status_code=422,
            detail=(
                "A valid evidence-based job analysis "
                "is required."
            )
        )

    # Release the database transaction before
    # running potentially slow AI inference.
    db.rollback()

    try:

        coach = InterviewCoach()

        result = coach.generate_questions(
            analysis
        )

    except OllamaError as error:

        raise HTTPException(
            status_code=503,
            detail=(
                "Interview question generation failed. "
                "Please try again."
            )
        ) from error

    except ValueError as error:

        raise HTTPException(
            status_code=422,
            detail=str(error)
        ) from error

    # Recheck ownership before saving.
    get_owned_match(
        db,
        match_id,
        user_id
    )

    interview = InterviewSession(
        match_id=match_id,
        question_data=result,
        answer_data={}
    )

    try:

        db.add(interview)
        db.commit()
        db.refresh(interview)

    except SQLAlchemyError as error:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to save the interview session."
        ) from error

    return serialize_interview(interview)


# =========================================================
# RETRIEVE INTERVIEW SESSION
# =========================================================

@router.get("/interviews")
def list_interviews(
    match_id: int | None = Query(default=None, gt=0),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List only the authenticated user's saved interview summaries."""
    try:
        return list_owned_interview_summaries(
            db,
            user_id=current_user.id,
            interview_model=InterviewSession,
            match_model=JobMatch,
            job_model=Job,
            resume_model=Resume,
            match_id=match_id,
            offset=offset,
            limit=limit
        )
    except SQLAlchemyError as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to load saved interviews."
        ) from error


@router.get("/interviews/{interview_id}")
def get_interview(
    interview_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    interview = get_owned_interview(
        db,
        interview_id,
        current_user.id
    )

    return serialize_interview(interview)


# =========================================================
# EVALUATE AND SAVE AN ANSWER
# =========================================================

@router.post(
    "/interviews/{interview_id}/questions/{question_id}/answer"
)
def answer_interview_question(
    interview_id: int,
    question_id: str,
    request: InterviewAnswerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    user_id = current_user.id

    interview = get_owned_interview(
        db,
        interview_id,
        user_id
    )

    question = next(
        (
            item
            for item in interview.question_data["questions"]
            if item["question_id"] == question_id
        ),
        None
    )

    if question is None:

        raise HTTPException(
            status_code=404,
            detail="Interview question not found."
        )

    # Read the rubric from the saved question rather
    # than accepting evaluation criteria from the client.
    db.rollback()

    try:

        evaluator = InterviewAnswerEvaluator()

        evaluation = evaluator.evaluate(
            question,
            request.answer,
            answer_mode=request.answer_mode
        )

    except OllamaError as error:

        raise HTTPException(
            status_code=503,
            detail=(
                "Answer evaluation failed. "
                "Please try again."
            )
        ) from error

    except ValueError as error:

        raise HTTPException(
            status_code=422,
            detail=str(error)
        ) from error

    # Lock only during the save operation, not inference.
    interview = get_owned_interview(
        db,
        interview_id,
        user_id,
        lock=True
    )

    answers = dict(
        interview.answer_data or {}
    )

    answer_record = {
        "answer": request.answer,
        "evaluation": evaluation,
        "answered_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    answers[question_id] = answer_record

    # Assign a new dictionary so SQLAlchemy
    # detects the JSONB change.
    interview.answer_data = answers

    try:

        db.commit()

    except SQLAlchemyError as error:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to save the answer evaluation."
        ) from error

    return {
        "message": "Answer evaluated successfully",
        "interview_id": interview_id,
        "question_id": question_id,
        "answer": request.answer,
        "evaluation": evaluation,
        "answered_at": answer_record["answered_at"],
        "answered_count": len(answers)
    }


# =========================================================
# GENERATE PERSONALIZED PREPARATION ROADMAP
# =========================================================

@router.post("/matches/{match_id}/preparation-roadmap")
def generate_preparation_roadmap(
    match_id: int,
    request: PreparationRoadmapRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    user_id = current_user.id

    try:

        # Verify ownership of the job match.
        match = get_owned_match(
            db=db,
            match_id=match_id,
            user_id=user_id
        )

        analysis = deepcopy(
            match.analysis_data
        )

        if (
            not isinstance(analysis, dict)
            or not analysis.get(
                "requirement_assessments"
            )
        ):

            raise HTTPException(
                status_code=422,
                detail=(
                    "Evidence-based job analysis is "
                    "required to generate a preparation "
                    "roadmap. Please analyze the job "
                    "match again."
                )
            )

        question_data = None

        answer_data = None

        # Optionally use an existing interview session.
        if request.interview_id is not None:

            interview = get_owned_interview(
                db=db,
                interview_id=request.interview_id,
                user_id=user_id
            )

            # Prevent feedback from an unrelated
            # job match being used in the roadmap.
            if interview.match_id != match_id:

                raise HTTPException(
                    status_code=404,
                    detail=(
                        "Interview session not found "
                        "for this job match."
                    )
                )

            question_data = deepcopy(
                interview.question_data
            )

            answer_data = deepcopy(
                interview.answer_data or {}
            )

        # Release the read-only database transaction
        # before potentially slow AI inference.
        db.rollback()

    except HTTPException:

        db.rollback()
        raise

    except SQLAlchemyError as error:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail=(
                "Unable to retrieve preparation data."
            )
        ) from error

    # -----------------------------------------------------
    # Generate deterministic preparation schedule
    # -----------------------------------------------------

    try:

        planner = PreparationPlanner()

        roadmap = planner.generate_plan(
            analysis=analysis,
            days=request.days,
            minutes_per_day=request.minutes_per_day,
            question_data=question_data,
            answer_data=answer_data
        )

    except ValueError as error:

        raise HTTPException(
            status_code=422,
            detail=str(error)
        ) from error

    # -----------------------------------------------------
    # Optionally enrich the schedule using the local LLM
    # -----------------------------------------------------

    if request.include_ai_activities:

        activity_generator = (
            PreparationActivityGenerator()
        )

        roadmap = activity_generator.enrich_plan(
            roadmap
        )

    else:

        roadmap["activity_generation"] = {
            "status": "not_requested",
            "model": None,
            "enriched_topic_count": 0,
            "fallback_topics": [],
            "warnings": []
        }

    # Save an immutable snapshot after AI inference; no transaction was
    # held during inference. Re-check ownership before writing.
    try:
        saved_plan = prepare_saved_plan(roadmap)
        get_owned_match(db, match_id, user_id)
        if request.interview_id is not None:
            interview = get_owned_interview(db, request.interview_id, user_id)
            if interview.match_id != match_id:
                raise HTTPException(status_code=404, detail="Interview session not found for this job match.")
        saved = PreparationRoadmap(
            match_id=match_id,
            interview_id=request.interview_id,
            include_ai_activities=request.include_ai_activities,
            plan_data=saved_plan,
            completed_session_ids=[]
        )
        db.add(saved)
        db.flush()
        db.refresh(saved)
        result = serialize_saved_roadmap(saved)
        db.commit()
        return {"message": "Preparation roadmap generated and saved successfully", **result}
    except HTTPException:
        db.rollback()
        raise
    except (SQLAlchemyError, ValueError, KeyError, TypeError) as error:
        db.rollback()
        raise HTTPException(
            status_code=500, detail="Unable to save the preparation roadmap."
        ) from error


# =========================================================
# SAVED PREPARATION ROADMAPS
# =========================================================

def roadmap_models():
    return dict(
        roadmap_model=PreparationRoadmap, match_model=JobMatch,
        job_model=Job, resume_model=Resume
    )


@router.get("/preparation-roadmaps")
def list_preparation_roadmaps(
    match_id: int | None = Query(default=None, gt=0),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        return list_owned_roadmaps(
            db, user_id=current_user.id, match_id=match_id,
            offset=offset, limit=limit, **roadmap_models()
        )
    except SQLAlchemyError as error:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to load saved roadmaps.") from error


@router.get("/preparation-roadmaps/{roadmap_id:int}")
def retrieve_preparation_roadmap(
    roadmap_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        row = get_owned_roadmap(
            db, roadmap_id=roadmap_id, user_id=current_user.id, **roadmap_models()
        )
        if row is None:
            raise HTTPException(status_code=404, detail="Preparation roadmap not found.")
        return serialize_saved_roadmap(row)
    except SQLAlchemyError as error:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to load the saved roadmap.") from error


@router.patch("/preparation-roadmaps/{roadmap_id:int}/sessions/{session_id}")
def update_roadmap_session(
    roadmap_id: int,
    session_id: str,
    request: RoadmapCompletionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        row = get_owned_roadmap(
            db, roadmap_id=roadmap_id, user_id=current_user.id,
            lock=True, **roadmap_models()
        )
        if row is None:
            raise HTTPException(status_code=404, detail="Preparation roadmap not found.")
        try:
            apply_session_completion(row, session_id, request.completed)
        except KeyError:
            raise HTTPException(status_code=404, detail="Study session not found.")
        db.flush()
        result = serialize_saved_roadmap(row, include_plan=False)
        db.commit()
        return result
    except HTTPException:
        db.rollback()
        raise
    except SQLAlchemyError as error:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to save study progress.") from error
