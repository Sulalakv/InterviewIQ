import unittest
from copy import deepcopy
from datetime import datetime, timezone
from types import SimpleNamespace

from backend.app.services.analysis.roadmap_history import (
    prepare_saved_plan, progress_summary, apply_session_completion,
    serialize_saved_roadmap, list_owned_roadmaps, get_owned_roadmap,
)


def fixture():
    return {
        "total_days": 2, "minutes_per_day": 45, "total_study_minutes": 90,
        "total_study_hours": 1.5, "adaptive_feedback_used": True,
        "activity_generation": {"status": "llm_enriched"},
        "daily_plan": [
            {"day": day, "total_minutes": 45, "sessions": [
                {"duration_minutes": minutes, "activity": f"Study {day} {minutes}",
                 "topic_id": "T1", "requirement": "Git", "completion_criterion": "Explain it"}
                for minutes in (30, 15)
            ]}
            for day in (1, 2)
        ],
    }


def row_fixture(**kwargs):
    fields = dict(
        id=4, match_id=7, interview_id=3, include_ai_activities=True,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        plan_data=prepare_saved_plan(fixture()), completed_session_ids=[],
    )
    fields.update(kwargs)
    return SimpleNamespace(**fields)


class RoadmapProgressTests(unittest.TestCase):
    def test_prepare_plan_preserves_content_and_input(self):
        plan = fixture()
        original = deepcopy(plan)
        saved = prepare_saved_plan(plan)
        self.assertEqual(plan, original)
        self.assertEqual(
            [item["session_id"] for day in saved["daily_plan"] for item in day["sessions"]],
            ["D1S1", "D1S2", "D2S1", "D2S2"]
        )
        for day in saved["daily_plan"]:
            for item in day["sessions"]:
                item.pop("session_id")
        self.assertEqual(saved, original)

    def test_invalid_schedule_total_rejected(self):
        plan = fixture()
        plan["total_study_minutes"] = 89
        with self.assertRaises(ValueError):
            prepare_saved_plan(plan)

    def test_invalid_schedule_day_rejected(self):
        plan = fixture()
        plan["daily_plan"][1]["day"] = 1
        with self.assertRaises(ValueError):
            prepare_saved_plan(plan)

    def test_invalid_duration_rejected(self):
        plan = fixture()
        plan["daily_plan"][0]["sessions"][0]["duration_minutes"] = 29
        with self.assertRaises(ValueError):
            prepare_saved_plan(plan)

    def test_large_plan_never_rounds_to_complete_early(self):
        plan = {"daily_plan": [{"sessions": [
            {"session_id": str(i), "duration_minutes": 30} for i in range(480)
        ]}]}
        p = progress_summary(plan, [str(i) for i in range(479)])
        self.assertLess(p["progress_percent"], 100)
        self.assertEqual(p["status"], "in_progress")

    def test_new_plan_has_no_completed_sessions(self):
        p = progress_summary(row_fixture().plan_data, [])
        self.assertEqual((p["completed_sessions"], p["total_sessions"]), (0, 4))
        self.assertEqual(p["status"], "not_started")
        self.assertEqual(p["total_minutes"], 90)
        self.assertEqual(p["progress_percent"], 0)

    def test_partial_progress_counts_minutes_separately(self):
        p = progress_summary(row_fixture().plan_data, ["D1S2"])
        self.assertEqual(p["completed_sessions"], 1)
        self.assertEqual(p["progress_percent"], 25)
        self.assertEqual(p["completed_minutes"], 15)
        self.assertEqual(p["status"], "in_progress")

    def test_duplicate_and_unknown_completion_ids_ignored(self):
        p = progress_summary(row_fixture().plan_data, ["D2S2", "D1S1", "D2S2", "bad", {}, None])
        self.assertEqual(p["completed_session_ids"], ["D1S1", "D2S2"])
        self.assertEqual(p["completed_minutes"], 45)

    def test_mark_completed_is_idempotent_and_never_mutates_plan(self):
        row = row_fixture()
        before = deepcopy(row.plan_data)
        first = apply_session_completion(row, "D1S1", True)
        stamp = row.updated_at
        self.assertGreater(stamp, row.created_at)
        self.assertEqual(first, apply_session_completion(row, "D1S1", True))
        self.assertEqual(row.updated_at, stamp)
        self.assertEqual(row.plan_data, before)
        self.assertEqual(row.completed_session_ids, ["D1S1"])

    def test_uncheck_and_multiple_sessions_preserve_each_other(self):
        row = row_fixture()
        apply_session_completion(row, "D2S1", True)
        apply_session_completion(row, "D1S1", True)
        p = apply_session_completion(row, "D2S1", False)
        self.assertEqual(p["completed_session_ids"], ["D1S1"])
        p = apply_session_completion(row, "D1S1", False)
        self.assertEqual(p["status"], "not_started")

    def test_completion_of_all_tasks(self):
        row = row_fixture()
        for key in ["D1S1", "D1S2", "D2S1", "D2S2"]:
            p = apply_session_completion(row, key, True)
        self.assertEqual(p["status"], "completed")
        self.assertEqual(p["progress_percent"], 100)
        self.assertEqual(p["completed_minutes"], 90)

    def test_unknown_task_cannot_be_marked(self):
        row = row_fixture()
        with self.assertRaises(KeyError):
            apply_session_completion(row, "D999S999", True)
        self.assertEqual(row.completed_session_ids, [])

    def test_regenerated_plan_progress_is_independent(self):
        prior = row_fixture()
        apply_session_completion(prior, "D1S1", True)
        regenerated = row_fixture(id=5)
        self.assertEqual(progress_summary(prior.plan_data, prior.completed_session_ids)["progress_percent"], 25)
        self.assertEqual(progress_summary(regenerated.plan_data, regenerated.completed_session_ids)["progress_percent"], 0)

    def test_summary_omits_plan_and_details_include_it(self):
        row = row_fixture()
        summary = serialize_saved_roadmap(row, include_plan=False)
        self.assertNotIn("roadmap", summary)
        self.assertNotIn("plan_data", summary)
        self.assertEqual(summary["interview_id"], 3)
        self.assertEqual(summary["roadmap_id"], 4)
        self.assertEqual(serialize_saved_roadmap(row)["roadmap"], row.plan_data)

    def test_invalid_pagination_before_db_access(self):
        with self.assertRaises(ValueError):
            list_owned_roadmaps(None, user_id=1, roadmap_model=None, match_model=None,
                               job_model=None, resume_model=None, limit=101)


class RouteRegressionTests(unittest.TestCase):
    def test_static_history_routes_are_not_shadowed_by_job_id(self):
        import ast
        from pathlib import Path
        from starlette.routing import compile_path

        api = Path(__file__).resolve().parents[1] / "app" / "api"
        get_paths = {}
        for name in ["job.py", "interview.py"]:
            tree = ast.parse((api / name).read_text(encoding="utf-8-sig"))
            get_paths[name] = [
                dec.args[0].value for node in tree.body
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                for dec in node.decorator_list
                if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)
                and dec.func.attr == "get" and dec.args
                and isinstance(dec.args[0], ast.Constant)
            ]
        for path in ["/interviews", "/preparation-roadmaps", "/preparation-roadmaps/2"]:
            url = "/jobs" + path
            self.assertFalse(any(compile_path("/jobs" + item)[0].match(url)
                                 for item in get_paths["job.py"]), url)
            matching = [item for item in get_paths["interview.py"]
                        if compile_path("/jobs" + item)[0].match(url)]
            self.assertEqual(len(matching), 1, url)


try:
    from sqlalchemy import create_engine, Column, Integer, String, JSON, Boolean, DateTime
    from sqlalchemy.orm import declarative_base, Session
    HAS_SQLALCHEMY = True
except ImportError:
    HAS_SQLALCHEMY = False


@unittest.skipUnless(HAS_SQLALCHEMY, "SQLAlchemy not installed")
class RoadmapDatabaseTests(unittest.TestCase):
    def setUp(self):
        Base = declarative_base()

        class Job(Base):
            __tablename__ = "jobs"
            id = Column(Integer, primary_key=True)
            user_id = Column(Integer)
            title = Column(String)
            company = Column(String)

        class Resume(Base):
            __tablename__ = "resumes"
            id = Column(Integer, primary_key=True)
            user_id = Column(Integer)
            original_filename = Column(String)

        class Match(Base):
            __tablename__ = "matches"
            id = Column(Integer, primary_key=True)
            job_id = Column(Integer)
            resume_id = Column(Integer)

        class Roadmap(Base):
            __tablename__ = "roadmaps"
            id = Column(Integer, primary_key=True)
            match_id = Column(Integer)
            interview_id = Column(Integer)
            include_ai_activities = Column(Boolean)
            plan_data = Column(JSON)
            completed_session_ids = Column(JSON)
            created_at = Column(DateTime)
            updated_at = Column(DateTime)

        self.models = dict(roadmap_model=Roadmap, match_model=Match,
                           job_model=Job, resume_model=Resume)
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add_all([
            Job(id=1, user_id=1, title="Python Developer", company="Test"),
            Job(id=2, user_id=2, title="Other", company="Test"),
            Resume(id=1, user_id=1, original_filename="mine.pdf"),
            Resume(id=2, user_id=2, original_filename="other.pdf"),
            Match(id=1, job_id=1, resume_id=1),
            Match(id=2, job_id=2, resume_id=2),
            Match(id=3, job_id=1, resume_id=2),
            Match(id=4, job_id=2, resume_id=1),
        ])
        for identity, match in [(1, 1), (2, 1), (3, 2), (4, 3), (5, 4)]:
            f = row_fixture(id=identity, match_id=match)
            self.db.add(Roadmap(**vars(f)))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def list(self, user_id=1, **kwargs):
        return list_owned_roadmaps(self.db, user_id=user_id, **self.models, **kwargs)

    def get(self, roadmap_id, user_id=1, lock=False):
        return get_owned_roadmap(self.db, roadmap_id=roadmap_id, user_id=user_id,
                                 lock=lock, **self.models)

    def test_list_isolation_both_owners_and_metadata(self):
        result = self.list()
        self.assertEqual([item["roadmap_id"] for item in result["items"]], [2, 1])
        self.assertEqual(result["items"][0]["resume_filename"], "mine.pdf")
        self.assertEqual([item["roadmap_id"] for item in self.list(2)["items"]], [3])

    def test_cross_account_and_mixed_owner_lookup_excluded(self):
        for identity in [3, 4, 5, 999]:
            self.assertIsNone(self.get(identity, lock=True))
        self.assertIsNone(self.get(1, user_id=2))
        self.assertEqual(self.list(match_id=3)["items"], [])
        self.assertEqual(self.list(match_id=2)["items"], [])

    def test_paginated_history(self):
        first = self.list(limit=1)
        self.assertTrue(first["has_more"])
        self.assertEqual(first["next_offset"], 1)
        second = self.list(limit=1, offset=1)
        self.assertEqual(second["items"][0]["roadmap_id"], 1)
        self.assertFalse(second["has_more"])

    def test_progress_persists_across_sessions_without_affecting_other_plan(self):
        row = self.get(1, lock=True)
        apply_session_completion(row, "D1S2", True)
        self.db.commit()
        self.db.close()
        self.db = Session(self.engine)
        self.assertEqual(self.get(1).completed_session_ids, ["D1S2"])
        self.assertEqual(self.get(2).completed_session_ids, [])


if __name__ == "__main__":
    unittest.main()
