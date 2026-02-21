"""
redundancy_scan_mini
RedundancyScan Mini - 冗長表現の候補を出すMini
"""
from .service import app
from .redundancy_scan_core import scan_redundancy, DropCandidate

__all__ = ["app", "scan_redundancy", "DropCandidate"]



