# Module IA pour la Gestion Intelligente des Soutenances
from .smart_matcher import SmartJuryMatcher
from .report_summarizer import ReportSummarizer
from .copilot_service import ThesisCoPilot
from .student_oral_coach import OralDefenseCoach

__all__ = ["SmartJuryMatcher", "ReportSummarizer", "ThesisCoPilot", "OralDefenseCoach"]
