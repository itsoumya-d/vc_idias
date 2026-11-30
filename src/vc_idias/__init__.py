"""
vc_idias - Venture Evaluation & Specification Engine with Verify-and-Repair Quality Loop.
"""

from .repair import EvaluationReport, RepairResult, verify, repair

__version__ = "0.1.0"
__all__ = ["EvaluationReport", "RepairResult", "verify", "repair"]
