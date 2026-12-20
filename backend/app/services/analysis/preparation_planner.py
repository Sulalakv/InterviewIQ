from collections import Counter, defaultdict


class PreparationPlanner:

    STATUS_WEIGHTS = {
        "matched": 1.0,
        "partial": 2.0,
        "unconfirmed": 3.0
    }

    PRIORITY_WEIGHTS = {
        "required": 2.0,
        "preferred": 1.0,
        "unspecified": 1.5
    }

    @staticmethod
    def normalize(text: str) -> str:
        return " ".join(text.casefold().split())

    def validate_schedule(
        self,
        days: int,
        minutes_per_day: int
    ):

        if type(days) is not int or not 1 <= days <= 30:
            raise ValueError(
                "Preparation days must be between 1 and 30."
            )

        if (
            type(minutes_per_day) is not int
            or not 15 <= minutes_per_day <= 480
            or minutes_per_day % 15 != 0
        ):
            raise ValueError(
                "Daily study time must be between "
                "15 and 480 minutes, in multiples of 15."
            )

    def build_interview_feedback(
        self,
        question_data=None,
        answer_data=None
    ):

        feedback = defaultdict(
            lambda: {
                "scores": [],
                "improvement_steps": [],
                "clarification_count": 0
            }
        )

        if isinstance(question_data, dict):
            questions = question_data.get("questions", [])
        else:
            questions = question_data or []

        answers = answer_data or {}

        for question in questions:

            question_id = question.get("question_id")
            requirement = question.get("requirement")

            if not question_id or not requirement:
                continue

            answer_record = answers.get(question_id) or {}

            evaluation = (
                answer_record.get("evaluation") or {}
            )

            if not evaluation:
                continue

            key = self.normalize(requirement)
            topic_feedback = feedback[key]

            if (
                evaluation.get("answer_mode")
                == "no_direct_experience"
            ):

                topic_feedback["clarification_count"] += 1

            else:

                score = evaluation.get("practice_score")

                if (
                    type(score) in (int, float)
                    and 0 <= score <= 100
                    and evaluation.get("scored_criteria", 1) > 0
                ):
                    topic_feedback["scores"].append(score)

            for step in evaluation.get(
                "improvement_steps", []
            ):

                if (
                    isinstance(step, str)
                    and step.strip()
                    and step not in topic_feedback[
                        "improvement_steps"
                    ]
                ):

                    topic_feedback[
                        "improvement_steps"
                    ].append(step)

        return dict(feedback)

    def calculate_priority(
        self,
        status: str,
        job_priority: str,
        practice_score=None
    ):

        status_weight = self.STATUS_WEIGHTS[status]

        job_weight = self.PRIORITY_WEIGHTS.get(
            job_priority,
            1.5
        )

        weight = status_weight * job_weight

        if practice_score is not None:

            performance_multiplier = (
                1 + (100 - practice_score) / 100
            )

            weight *= performance_multiplier

        return round(weight, 3)

    @staticmethod
    def priority_level(weight):

        if weight >= 3:
            return "high"

        if weight >= 1.5:
            return "medium"

        return "low"

    def build_topics(
        self,
        analysis,
        question_data=None,
        answer_data=None
    ):

        assessments = analysis.get(
            "requirement_assessments"
        ) or []

        if not assessments:
            raise ValueError(
                "A valid evidence-based job analysis "
                "is required."
            )

        feedback = self.build_interview_feedback(
            question_data,
            answer_data
        )

        requirement_counts = Counter(
            self.normalize(item["requirement"])
            for item in assessments
        )

        topics = []

        for index, assessment in enumerate(
            assessments,
            start=1
        ):

            requirement = assessment["requirement"]

            status = assessment.get("status")

            if status not in self.STATUS_WEIGHTS:

                raise ValueError(
                    f"Invalid requirement status: {status}"
                )

            job_priority = assessment.get(
                "priority",
                "unspecified"
            )

            key = self.normalize(requirement)

            # Avoid attaching interview feedback to
            # multiple ambiguous requirements.
            topic_feedback = {}

            if requirement_counts[key] == 1:

                topic_feedback = feedback.get(
                    key,
                    {}
                )

            scores = topic_feedback.get(
                "scores", []
            )

            practice_score = (
                round(sum(scores) / len(scores), 2)
                if scores
                else None
            )

            weight = self.calculate_priority(
                status,
                job_priority,
                practice_score
            )

            reasons = [
                f"Job priority: {job_priority}",
                f"Resume evidence status: {status}"
            ]

            if practice_score is not None:

                reasons.append(
                    f"Interview practice score: "
                    f"{practice_score}/100"
                )

            if topic_feedback.get(
                "clarification_count", 0
            ):

                reasons.append(
                    "Candidate provided experience "
                    "clarification. No penalty applied."
                )

            preparation_topic = (
                assessment.get("preparation_topic")
                or f"Prepare for {requirement}"
            )

            topics.append({
                "topic_id": f"T{index}",
                "requirement": requirement,
                "kind": assessment.get("kind"),
                "job_priority": job_priority,
                "requirement_status": status,
                "practice_score": practice_score,
                "priority_weight": weight,
                "preparation_priority":
                    self.priority_level(weight),
                "priority_reasons": reasons,
                "preparation_topic": preparation_topic,
                "improvement_steps": topic_feedback.get(
                    "improvement_steps", []
                ),
                "job_quote": assessment.get("job_quote"),
                "resume_evidence": assessment.get(
                    "resume_evidence", []
                ),
                "allocated_minutes": 0,
                "study_sessions": 0
            })

        topics.sort(
            key=lambda topic: (
                -topic["priority_weight"],
                topic["job_priority"] != "required"
            )
        )

        return topics

    @staticmethod
    def select_topic(topics):

        # Give each topic an initial study session
        # when the available time permits.
        for topic in topics:

            if topic["allocated_minutes"] == 0:
                return topic

        # Distribute additional time according to
        # priority and time already allocated.
        return max(
            topics,
            key=lambda topic: (
                topic["priority_weight"]
                / (
                    1
                    + topic["allocated_minutes"] / 30
                )
            )
        )

    @staticmethod
    def build_activity(topic):

        session_number = topic["study_sessions"]

        preparation_topic = topic["preparation_topic"]

        if session_number == 0:

            if topic["requirement_status"] == "unconfirmed":

                return (
                    "Confirm your current knowledge. "
                    "If preparation is needed, "
                    f"study: {preparation_topic}"
                )

            return f"Review: {preparation_topic}"

        if session_number % 3 == 1:

            return (
                f"Complete a practical exercise "
                f"related to {topic['requirement']}."
            )

        if session_number % 3 == 2:

            return (
                f"Practise explaining "
                f"{topic['requirement']} "
                "in an interview using honest examples "
                "or clearly hypothetical scenarios."
            )

        improvements = topic.get(
            "improvement_steps", []
        )

        if improvements:

            improvement_index = (
                (session_number // 3 - 1)
                % len(improvements)
            )

            return improvements[improvement_index]

        return (
            f"Test your understanding of "
            f"{topic['requirement']} and revise weak areas."
        )

    def generate_plan(
        self,
        analysis: dict,
        days: int,
        minutes_per_day: int,
        question_data=None,
        answer_data=None
    ) -> dict:

        self.validate_schedule(
            days,
            minutes_per_day
        )

        topics = self.build_topics(
            analysis,
            question_data,
            answer_data
        )

        daily_plan = []

        for day in range(1, days + 1):

            sessions = []
            remaining_minutes = minutes_per_day

            while remaining_minutes > 0:

                duration = min(
                    30,
                    remaining_minutes
                )

                topic = self.select_topic(topics)

                activity = self.build_activity(topic)

                sessions.append({
                    "topic_id": topic["topic_id"],
                    "requirement": topic["requirement"],
                    "priority": topic[
                        "preparation_priority"
                    ],
                    "duration_minutes": duration,
                    "activity": activity
                })

                topic["allocated_minutes"] += duration

                topic["study_sessions"] += 1

                remaining_minutes -= duration

            daily_plan.append({
                "day": day,
                "total_minutes": minutes_per_day,
                "sessions": sessions
            })

        unallocated_topics = [
            topic["requirement"]
            for topic in topics
            if topic["allocated_minutes"] == 0
        ]

        return {
            "match_score": analysis.get("match_score"),
            "total_days": days,
            "minutes_per_day": minutes_per_day,
            "total_study_minutes":
                days * minutes_per_day,
            "total_study_hours":
                round(days * minutes_per_day / 60, 2),
            "adaptive_feedback_used": any(
                topic["practice_score"] is not None
                or topic["improvement_steps"]
                for topic in topics
            ),
            "priority_topics": topics,
            "daily_plan": daily_plan,
            "unallocated_topics": unallocated_topics,
            "planning_type":
                "evidence_based_adaptive_preparation",
            "planning_explanation": (
                "Study time is allocated using job "
                "requirement priority, resume evidence "
                "status and available interview feedback. "
                "Unconfirmed skills are not assumed "
                "to be missing."
            )
        }