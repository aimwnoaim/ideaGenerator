"""Checkpoint reuse rules for reruns after a specific user change."""

from copy import deepcopy
from typing import Any

CHECKPOINTS = {
    "initial_search",
    "final_search",
    "features",
    "plan",
    "result",
    "deep_search_authorized",
    "deep_search_cost_charged",
    "deep_search_complete",
}


def invalidated_checkpoints(changed_fields: list[str]) -> set[str]:
    """Return only checkpoints downstream of the declared input changes."""
    fields = set(changed_fields)
    if "idea" in fields or "evidence" in fields or "niche" in fields:
        return CHECKPOINTS.copy()
    if fields & {
        "profile",
        "profile.hours_per_week",
        "profile.skills",
        "profile.goal",
        "profile.compute",
        "profile.team_size",
        "profile.weeks_available",
        "profile.interests",
        "clarification",
    }:
        return {"plan", "result"}
    if "whatif" in fields:
        return {"result"}
    raise ValueError(
        "changed_fields must identify idea, evidence, niche, profile, clarification, or whatif"
    )


def reusable_checkpoint(checkpoint: dict[str, Any], changed_fields: list[str]) -> dict[str, Any]:
    """Copy persisted results and remove stale dependencies before a new run."""
    result = deepcopy(checkpoint)
    for key in invalidated_checkpoints(changed_fields):
        result.pop(key, None)
    result.pop("terminal_status", None)
    result.pop("terminal_error", None)
    return result


def clarification_can_change_verdict(sensitivity: dict[str, Any]) -> bool:
    """Ask only if the verdict engine reports at least one sensitivity flip."""
    return int(sensitivity.get("flipped", 0)) > 0
