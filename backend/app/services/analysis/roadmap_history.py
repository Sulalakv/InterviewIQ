"""Persistence helpers; never infer study completion from interview scores."""
from copy import deepcopy
from datetime import datetime, timezone


def session_catalog(plan):
    """Return valid stable session IDs and durations, in scheduled order."""
    catalog = {}
    for day in plan.get("daily_plan", []):
        for item in day["sessions"]:
            session_id = item["session_id"]
            minutes = item["duration_minutes"]
            if (
                not isinstance(session_id, str) or not session_id
                or session_id in catalog or type(minutes) is not int or minutes <= 0
            ):
                raise ValueError("Invalid roadmap session data.")
            catalog[session_id] = minutes
    return catalog


def prepare_saved_plan(plan):
    """Assign identity only after all schedule/enrichment processing is finished."""
    saved = deepcopy(plan)
    daily = saved["daily_plan"]
    if not daily or len(daily) != saved["total_days"]:
        raise ValueError("Invalid roadmap schedule.")
    for day_no, day in enumerate(daily, start=1):
        if day["day"] != day_no or not day["sessions"]:
            raise ValueError("Invalid roadmap day.")
        for session_no, session in enumerate(day["sessions"], start=1):
            session["session_id"] = f"D{day_no}S{session_no}"
        if sum(item["duration_minutes"] for item in day["sessions"]) != saved["minutes_per_day"]:
            raise ValueError("Invalid daily study duration.")
    if sum(session_catalog(saved).values()) != saved["total_study_minutes"]:
        raise ValueError("Invalid total study duration.")
    return saved


def progress_summary(plan, completed_ids):
    catalog = session_catalog(plan)
    checked = {
        value for value in (completed_ids or [])
        if isinstance(value, str) and value in catalog
    }
    total = len(catalog)
    completed = len(checked)
    return {
        "completed_session_ids": [key for key in catalog if key in checked],
        "completed_sessions": completed,
        "total_sessions": total,
        "completed_minutes": sum(catalog[key] for key in checked),
        "total_minutes": sum(catalog.values()),
        "progress_percent": 100 * completed // total if total else 0,
        "status": (
            "completed" if total and completed == total
            else "in_progress" if completed else "not_started"
        ),
    }


def apply_session_completion(row, session_id, completed):
    """Set desired state, rather than toggle; safe to retry the same request.

    Caller must hold an owner-scoped row lock until transaction commit.
    """
    catalog = session_catalog(row.plan_data)
    if session_id not in catalog:
        raise KeyError(session_id)
    previous = progress_summary(row.plan_data, row.completed_session_ids)
    checked = set(previous["completed_session_ids"])
    if completed:
        checked.add(session_id)
    else:
        checked.discard(session_id)
    if checked != set(previous["completed_session_ids"]):
        row.completed_session_ids = [key for key in catalog if key in checked]
        row.updated_at = datetime.now(timezone.utc)
    return progress_summary(row.plan_data, row.completed_session_ids)


def serialize_saved_roadmap(row, *, include_plan=True):
    plan = row.plan_data
    result = {
        "roadmap_id": row.id,
        "match_id": row.match_id,
        "interview_id": row.interview_id,
        "include_ai_activities": row.include_ai_activities,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
        "total_days": plan["total_days"],
        "minutes_per_day": plan["minutes_per_day"],
        "adaptive_feedback_used": bool(plan.get("adaptive_feedback_used")),
        "activity_generation_status": (plan.get("activity_generation") or {}).get("status"),
        "progress": progress_summary(plan, row.completed_session_ids),
    }
    if include_plan:
        result["roadmap"] = plan
    return result


def owned_roadmap_query(db, *, user_id, roadmap_model, match_model, job_model, resume_model):
    """Both job and resume must belong to the authenticated user."""
    return (
        db.query(roadmap_model)
        .join(match_model, roadmap_model.match_id == match_model.id)
        .join(job_model, match_model.job_id == job_model.id)
        .join(resume_model, match_model.resume_id == resume_model.id)
        .filter(job_model.user_id == user_id, resume_model.user_id == user_id)
    )


def list_owned_roadmaps(db, *, user_id, roadmap_model, match_model, job_model,
                        resume_model, match_id=None, offset=0, limit=20):
    if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Invalid roadmap pagination.")
    q = owned_roadmap_query(
        db, user_id=user_id, roadmap_model=roadmap_model, match_model=match_model,
        job_model=job_model, resume_model=resume_model
    )
    if match_id is not None:
        q = q.filter(roadmap_model.match_id == match_id)
    rows = (
        q.add_columns(job_model.title, job_model.company, resume_model.original_filename)
        .order_by(roadmap_model.created_at.desc(), roadmap_model.id.desc())
        .offset(offset).limit(limit + 1).all()
    )
    items = []
    for roadmap, title, company, filename in rows[:limit]:
        items.append({
            **serialize_saved_roadmap(roadmap, include_plan=False),
            "job_title": title, "company": company, "resume_filename": filename,
        })
    has_more = len(rows) > limit
    return {
        "items": items, "offset": offset, "limit": limit,
        "has_more": has_more, "next_offset": offset + limit if has_more else None,
    }


def get_owned_roadmap(db, *, roadmap_id, user_id, roadmap_model, match_model,
                      job_model, resume_model, lock=False):
    q = owned_roadmap_query(
        db, user_id=user_id, roadmap_model=roadmap_model, match_model=match_model,
        job_model=job_model, resume_model=resume_model
    ).filter(roadmap_model.id == roadmap_id).populate_existing()
    if lock:
        q = q.with_for_update(of=roadmap_model)
    return q.first()
