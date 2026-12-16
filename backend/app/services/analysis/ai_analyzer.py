from typing import Dict, Any

from backend.app.services.analysis.analyzer import ResumeAnalyzer
from backend.app.services.analysis.rule_based_client import RuleBasedClient


class AIResumeAnalyzer(ResumeAnalyzer):

    def __init__(self):
        self.ai_client = RuleBasedClient()

    def analyze(
        self,
        resume_data: Dict[str, Any]
    ) -> Dict[str, Any]:

        return self.ai_client.analyze_resume(resume_data)