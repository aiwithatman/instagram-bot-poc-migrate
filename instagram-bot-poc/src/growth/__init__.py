"""Growth automation — duplicate detection, batch planning, and analytics."""

from src.growth.duplicate_check import DuplicateContentError, assert_fresh_content
from src.growth.smart_batch import PlannedItem, save_plan

__all__ = [
    "DuplicateContentError",
    "assert_fresh_content",
    "PlannedItem",
    "save_plan",
]
