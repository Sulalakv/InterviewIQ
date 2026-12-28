import importlib.util
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

from backend.app.services.analysis.interview_history import (
    list_owned_interview_summaries,
    summarize_interview,
)


def answer(score, **extra):
    return {"answer": "private candidate response",
            "evaluation": {"practice_score": score, "scored_criteria": 2, **extra}}


def session(answers=None, questions=None, **extra):
    return SimpleNamespace(
        id=2, match_id=26, created_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
        question_data={"questions": questions if questions is not None else [
            {"question_id": "Q1", "expected_points": ["private rubric"]},
            {"question_id": "Q2"}, {"question_id": "Q3"}
        ], "model": "qwen3:4b"},
        answer_data=answers or {}, **extra
    )


def summary(item):
    return summarize_interview(item, "Python Developer", "Example", 75, "resume.pdf")


class TestInterviewHistorySummary(unittest.TestCase):
    def test_unstarted_session(self):
        result = summary(session())
        self.assertEqual(result["status"], "not_started")
        self.assertEqual(result["total_questions"], 3)
        self.assertEqual(result["answered_count"], 0)
        self.assertIsNone(result["average_practice_score"])

    def test_in_progress(self):
        result = summary(session({"Q1": answer(80)}))
        self.assertEqual(result["status"], "in_progress")
        self.assertEqual(result["answered_count"], 1)
        self.assertEqual(result["average_practice_score"], 80)

    def test_completed_including_unscored_and_genuine_zero(self):
        result = summary(session({
            "Q1": answer(0), "Q2": answer(80),
            "Q3": answer(None, answer_mode="no_direct_experience", scored_criteria=0)
        }))
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["answered_count"], 3)
        self.assertEqual(result["scored_answer_count"], 2)
        self.assertEqual(result["clarification_count"], 1)
        self.assertEqual(result["average_practice_score"], 40)

    def test_no_numeric_score_is_not_zero(self):
        result = summary(session({
            "Q1": answer(None, analysis_type="interview_experience_clarification"),
            "Q2": answer(None, scored_criteria=0),
        }))
        self.assertIsNone(result["average_practice_score"])
        self.assertEqual(result["scored_answer_count"], 0)
        self.assertEqual(result["clarification_count"], 1)

    def test_invalid_extra_answer_keys_do_not_inflate_progress(self):
        result = summary(session({
            "Q1": answer(100), "Q999": answer(100), "Q2": {"answer": ""},
        }))
        self.assertEqual(result["answered_count"], 1)
        self.assertEqual(result["average_practice_score"], 100)

    def test_invalid_scores_excluded(self):
        result = summary(session({"Q1": answer(True), "Q2": answer(-1),
                                  "Q3": answer(101)}))
        self.assertEqual(result["scored_answer_count"], 0)
        self.assertEqual(result["answered_count"], 3)

    def test_malformed_or_duplicate_questions_are_safe(self):
        result = summary(session({"Q1": answer(75)}, [
            {"question_id": "Q1"}, {"question_id": "Q1"}, {}, "bad", None
        ]))
        self.assertEqual(result["total_questions"], 1)
        self.assertEqual(result["status"], "completed")

    def test_only_summary_fields_are_returned(self):
        result = summary(session({"Q1": answer(80)}))
        for key in ("answers", "answer_data", "question_data", "questions", "expected_points"):
            self.assertNotIn(key, result)
        self.assertNotIn("private", repr(result))
        self.assertEqual(result["job_title"], "Python Developer")
        self.assertEqual(result["resume_filename"], "resume.pdf")


class Field:
    def __init__(self, name):
        self.name = name

    def __eq__(self, other):
        return (self.name, "eq", other.name if isinstance(other, Field) else other)

    def desc(self):
        return (self.name, "desc")


class TestInterviewHistoryQuery(unittest.TestCase):
    def test_query_filters_both_owners_and_match_before_pagination(self):
        db = MagicMock()
        query = db.query.return_value
        for name in ("select_from", "join", "filter", "order_by", "offset", "limit"):
            getattr(query, name).return_value = query
        query.all.return_value = [(session(), "Title", "Company", 75, "resume.pdf")]
        im = SimpleNamespace(id=Field("interview.id"), match_id=Field("interview.match_id"),
                             created_at=Field("interview.created_at"))
        mm = SimpleNamespace(id=Field("match.id"), job_id=Field("match.job_id"),
                             resume_id=Field("match.resume_id"), match_score=Field("match.score"))
        jm = SimpleNamespace(id=Field("job.id"), user_id=Field("job.user_id"),
                             title=Field("job.title"), company=Field("job.company"))
        rm = SimpleNamespace(id=Field("resume.id"), user_id=Field("resume.user_id"),
                             original_filename=Field("resume.filename"))
        result = list_owned_interview_summaries(
            db, user_id=11, interview_model=im, match_model=mm, job_model=jm,
            resume_model=rm, match_id=26, offset=2, limit=1
        )
        query.filter.assert_any_call(("job.user_id", "eq", 11), ("resume.user_id", "eq", 11))
        query.filter.assert_any_call(("interview.match_id", "eq", 26))
        query.order_by.assert_called_once_with(("interview.created_at", "desc"), ("interview.id", "desc"))
        query.offset.assert_called_once_with(2)
        query.limit.assert_called_once_with(2)
        self.assertEqual(result["items"][0]["interview_id"], 2)
        self.assertFalse(result["has_more"])
        self.assertIsNone(result["next_offset"])
        db.commit.assert_not_called()

    def test_invalid_page_rejected_before_query(self):
        db = MagicMock()
        args = dict(user_id=11, interview_model=None, match_model=None, job_model=None, resume_model=None)
        for override in ({"limit": 0}, {"limit": 101}, {"offset": -1}, {"limit": True}):
            with self.subTest(override=override), self.assertRaises(ValueError):
                list_owned_interview_summaries(db, **args, **override)
        db.query.assert_not_called()


@unittest.skipUnless(importlib.util.find_spec("sqlalchemy"), "SQLAlchemy not installed")
class TestInterviewHistorySQLite(unittest.TestCase):
    """Real SQL execution using isolated SQLite JSON test models; no project DB."""
    def setUp(self):
        from sqlalchemy import Column, Integer, String, DateTime, JSON, create_engine
        from sqlalchemy.orm import declarative_base, Session
        base = declarative_base()

        class Job(base):
            __tablename__ = "jobs"
            id = Column(Integer, primary_key=True)
            user_id = Column(Integer)
            title = Column(String)
            company = Column(String)

        class Resume(base):
            __tablename__ = "resumes"
            id = Column(Integer, primary_key=True)
            user_id = Column(Integer)
            original_filename = Column(String)

        class Match(base):
            __tablename__ = "matches"
            id = Column(Integer, primary_key=True)
            job_id = Column(Integer)
            resume_id = Column(Integer)
            match_score = Column(Integer)

        class Interview(base):
            __tablename__ = "interviews"
            id = Column(Integer, primary_key=True)
            match_id = Column(Integer)
            created_at = Column(DateTime)
            question_data = Column(JSON)
            answer_data = Column(JSON)

        engine = create_engine("sqlite:///:memory:")
        self.addCleanup(engine.dispose)
        base.metadata.create_all(engine)
        db = Session(engine)
        self.addCleanup(db.close)
        self.db = db
        self.models = dict(interview_model=Interview, match_model=Match,
                           job_model=Job, resume_model=Resume)
        db.add_all([Job(id=1, user_id=11, title="Own job", company="A"),
                    Job(id=2, user_id=12, title="Other job", company="B"),
                    Resume(id=1, user_id=11, original_filename="own.pdf"),
                    Resume(id=2, user_id=12, original_filename="other.pdf"),
                    Match(id=1, job_id=1, resume_id=1, match_score=75),
                    Match(id=2, job_id=2, resume_id=2, match_score=80),
                    Match(id=3, job_id=1, resume_id=2, match_score=100),
                    Match(id=4, job_id=2, resume_id=1, match_score=100),
                    Match(id=5, job_id=1, resume_id=1, match_score=60)])
        db.add_all([
            Interview(id=idx, match_id=mid, created_at=datetime(2026, 12, 27),
                      question_data={"questions": [{"question_id": "Q1", "expected_points": ["private"]}]},
                      answer_data={"Q1": answer(80)} if idx == 5 else {})
            for idx, mid in [(1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 1)]
        ])
        db.commit()

    def fetch(self, user_id=11, **kwargs):
        return list_owned_interview_summaries(self.db, user_id=user_id, **self.models, **kwargs)

    def test_real_query_ownership_excludes_mixed_and_other_accounts(self):
        self.assertEqual([item["interview_id"] for item in self.fetch()["items"]], [6, 5, 1])
        self.assertEqual([item["interview_id"] for item in self.fetch(12)["items"]], [2])
        self.assertEqual(self.fetch(999)["items"], [])

    def test_real_query_filter_nonowned_or_mixed_match_is_empty(self):
        for mid in (2, 3, 4, 999):
            with self.subTest(mid=mid):
                self.assertEqual(self.fetch(match_id=mid)["items"], [])
        self.assertEqual([item["interview_id"] for item in self.fetch(match_id=1)["items"]], [6, 1])

    def test_real_query_stable_pagination_and_score_summary(self):
        page = self.fetch(limit=2)
        self.assertEqual([item["interview_id"] for item in page["items"]], [6, 5])
        self.assertTrue(page["has_more"])
        self.assertEqual(page["next_offset"], 2)
        self.assertEqual(page["items"][1]["average_practice_score"], 80)
        self.assertEqual(page["items"][1]["status"], "completed")
        next_page = self.fetch(offset=page["next_offset"], limit=2)
        self.assertEqual([item["interview_id"] for item in next_page["items"]], [1])
        self.assertFalse(next_page["has_more"])
        self.assertNotIn("private", repr(page))


if __name__ == "__main__":
    unittest.main()
