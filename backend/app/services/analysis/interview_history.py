"""Read-only, user-scoped interview history summaries."""

import math


def summarize_interview(interview, job_title, company, match_score, resume_filename):
    question_data = interview.question_data
    questions = question_data.get("questions", []) if isinstance(question_data, dict) else []
    if not isinstance(questions, list):
        questions = []
    question_ids = {
        item["question_id"] for item in questions
        if isinstance(item, dict) and isinstance(item.get("question_id"), str)
        and item["question_id"]
    }
    answers = interview.answer_data if isinstance(interview.answer_data, dict) else {}
    answered = 0
    clarified = 0
    scores = []
    for key in question_ids:
        entry = answers.get(key)
        if not isinstance(entry, dict):
            continue
        answer = entry.get("answer")
        evaluation = entry.get("evaluation")
        if not isinstance(answer, str) or not answer.strip() or not isinstance(evaluation, dict) or not evaluation:
            continue
        answered += 1
        if (evaluation.get("answer_mode") == "no_direct_experience"
                or evaluation.get("analysis_type") == "interview_experience_clarification"):
            clarified += 1
            continue
        score = evaluation.get("practice_score")
        scored_criteria = evaluation.get("scored_criteria", 1)
        if (type(score) in (int, float) and 0 <= score <= 100
                and math.isfinite(score)
                and type(scored_criteria) is int and scored_criteria > 0):
            scores.append(score)

    total = len(question_ids)
    status = "completed" if total and answered == total else (
        "in_progress" if answered else "not_started"
    )
    # Intentionally whitelist only summary fields. No answers, hidden rubrics,
    # resume evidence, full job descriptions, account details or AI calls.
    return {
        "interview_id": interview.id,
        "match_id": interview.match_id,
        "job_title": job_title,
        "company": company,
        "resume_filename": resume_filename,
        "match_score": match_score,
        "created_at": interview.created_at,
        "total_questions": total,
        "answered_count": answered,
        "status": status,
        "scored_answer_count": len(scores),
        "clarification_count": clarified,
        "average_practice_score": round(sum(scores) / len(scores), 1) if scores else None,
        "model": question_data.get("model") if isinstance(question_data, dict) else None,
    }


def list_owned_interview_summaries(
    db, *, user_id, interview_model, match_model, job_model, resume_model,
    match_id=None, offset=0, limit=20
):
    # Models are passed explicitly by the API, allowing isolated in-memory
    # database tests without importing the real database configuration.
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Invalid interview history page size.")
    if type(offset) is not int or offset < 0:
        raise ValueError("Invalid interview history offset.")
    query = (
        db.query(
            interview_model, job_model.title, job_model.company,
            match_model.match_score, resume_model.original_filename
        )
        .select_from(interview_model)
        .join(match_model, interview_model.match_id == match_model.id)
        .join(job_model, match_model.job_id == job_model.id)
        .join(resume_model, match_model.resume_id == resume_model.id)
        .filter(job_model.user_id == user_id, resume_model.user_id == user_id)
    )
    if match_id is not None:
        query = query.filter(interview_model.match_id == match_id)
    rows = (
        query.order_by(interview_model.created_at.desc(), interview_model.id.desc())
        .offset(offset).limit(limit + 1).all()
    )
    has_more = len(rows) > limit
    items = [summarize_interview(*row) for row in rows[:limit]]
    return {
        "items": items,
        "offset": offset,
        "limit": limit,
        "has_more": has_more,
        "next_offset": offset + len(items) if has_more else None,
    }
