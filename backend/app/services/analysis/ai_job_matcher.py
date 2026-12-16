from typing import Dict, Any

from backend.app.services.analysis.job_matcher import (
    JobMatchAnalyzer
)

from backend.app.services.analysis.llm_job_client import (
    LLMJobClient
)


class AIJobMatchAnalyzer(JobMatchAnalyzer):

    def __init__(self):

        self.ai_client = LLMJobClient()

    def match(
        self,
        resume_data: Dict[str, Any],
        job_description: str
    ) -> Dict[str, Any]:

        return self.ai_client.match_job(
            resume_data,
            job_description
        )