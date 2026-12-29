from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class LearningObservation:
    record_id: str
    producer_id: str
    event_class: str
    producer_contract: str
    occurrence_scope: str
    recurrence_fingerprint: str
    canonical_rule_id: str | None = None
    repository_identity: str | None = None
    component: str | None = None
    remediation_class: str | None = None
    effort_minutes: int | None = None
    validation_outcome: str | None = None
    false_positive_disposition: str | None = None
    pack_version: str | None = None
    #: The kind of run the observation came from, when its producer stated it
    #: (ADR-INTEL-037). `None` is the explicit unknown: not stated. It is never
    #: read as a stage; `analytics.metrics` counts it as default-branch because
    #: every observation before the field existed came from a nightly run.
    observed_stage: str | None = None

    def as_dict(self) -> dict[str, Any]:
        document: dict[str, Any] = {
            "schema_version": "l9.learning-observation/v1",
            "record_id": self.record_id,
            "producer_id": self.producer_id,
            "event_class": self.event_class,
            "producer_contract": self.producer_contract,
            "occurrence_scope": self.occurrence_scope,
            "recurrence_fingerprint": self.recurrence_fingerprint,
            "canonical_rule_id": self.canonical_rule_id,
            "repository_identity": self.repository_identity,
            "component": self.component,
            "remediation_class": self.remediation_class,
            "effort_minutes": self.effort_minutes,
            "validation_outcome": self.validation_outcome,
            "false_positive_disposition": (self.false_positive_disposition),
            "pack_version": self.pack_version,
        }
        # Stated or absent, never null: the stored form (`ingestion.learning`).
        if self.observed_stage is not None:
            document["observed_stage"] = self.observed_stage
        return document
