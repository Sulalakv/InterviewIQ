from typing import Dict, Any

from backend.app.services.analysis.job_matcher import (
    JobMatchAnalyzer
)

from backend.app.services.analysis.rag_job_client import (
    RAGJobClient
)


class AIJobMatchAnalyzer(JobMatchAnalyzer):

    def __init__(self, cache_scope=None):

        self.ai_client = RAGJobClient(cache_scope=cache_scope)

    def match(
        self,
        resume_data: Dict[str, Any],
        job_description: str
    ) -> Dict[str, Any]:

        return self.ai_client.match_job(
            resume_data,
            job_description
        )
