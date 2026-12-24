"""Evaluation of the ten publication gates from evidence on disk.

A gate is ``met`` only when its evidence was read and satisfies the criterion.
It is ``not_met`` when the evidence contradicts the criterion, and ``unknown``
when the evidence is missing, unreadable or malformed (ADR-INTEL-013, 016,
023). Only ``met`` lets a pack be published.

Reasons never quote an underlying error, and evidence strings pass through
``_token``: both end up in the gate report, which carries no absolute path,
corpus record, repository identity or secret.
"""

from __future__ import annotations

import json
import math
import re
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from l9_debt_intelligence.compilation.errors import CompilationError
from l9_debt_intelligence.compilation.regression import SDK_PACKAGE
from l9_debt_intelligence.compilation.scoring import Score
from l9_debt_intelligence.compilation.verify import verify_compilation
from l9_debt_intelligence.snapshots.hashing import sha256_bytes, sha256_file

from .assembler import assemble_pack
from .compatibility import parse_version
from .crypto import verify_digest
from .errors import PublicationError, PublicationGateError, SignatureVerificationError

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]

#: The gates `.l9/publication-contract.yaml` names, in its order.
GATES = (
    "schema_valid",
    "deterministic_build",
    "corpus_snapshot_pinned",
    "compiler_version_pinned",
    "leverage_threshold_met",
    "false_positive_budget_met",
    "compatibility_tested",
    "regression_tests_passed",
    "signature_verified",
    "rollback_available",
)

MET = "met"
NOT_MET = "not_met"
UNKNOWN = "unknown"

REPORT_SCHEMA_VERSION = "l9.defense-publication-gate-report/v1"

#: Documents of a pack directory and the schema each one must satisfy.
PACK_DOCUMENTS = {
    "defense-pack.json": "defense-pack.schema.json",
    "compatibility.json": "defense-compatibility.schema.json",
    "checksums.json": "defense-checksums.schema.json",
}
MANIFEST_SCHEMA = "publication-manifest.schema.json"
MANIFEST_SCHEMA_VERSION = "l9.defense-publication/v1"

#: Upper end of a score component; `false_positive_safety` is
#: ``(1 - ratio) * 5``, or 0.0 when the ratio is unknown (compilation/scoring).
_COMPONENT_SCALE = 5.0

_SHA256 = re.compile(r"[0-9a-f]{64}")
_TOKEN = re.compile(
    r"(?:l9[a-z0-9.-]*/[A-Za-z0-9._+-]{1,100}|[A-Za-z0-9][A-Za-z0-9._+-]{0,127})"
)

#: What reading malformed evidence raises. `json` and `yaml` decoding, a wrong
#: shape and a failed verification all mean the same: the evidence is unusable.
_UNREADABLE = (
    CompilationError,
    PublicationError,
    OSError,
    ValueError,
    LookupError,
    TypeError,
    AttributeError,
    RecursionError,
    yaml.YAMLError,
)


class EvidenceUnavailable(Exception):
    """Evidence for a gate is missing or unusable; the gate is unknown."""


@dataclass(frozen=True)
class GateEvaluation:
    """The outcome of one gate and the evidence it was decided on."""

    status: str
    reasons: tuple[str, ...] = ()
    evidence: Mapping[str, Any] = field(default_factory=dict)
    #: What a reader might assume from this gate and must not.
    not_claimed: tuple[str, ...] = ()

    @property
    def met(self) -> bool:
        return self.status == MET

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "reasons": list(self.reasons),
            "evidence": _safe(self.evidence),
            "not_claimed": list(self.not_claimed),
        }


def _token(value: object) -> str:
    """The value if it is a plain identifier, version or digest."""
    if isinstance(value, str) and _TOKEN.fullmatch(value):
        return value
    return "<withheld>"


def _safe(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(item) for item in value]
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    return _token(value)


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _read(description: str, reader: Callable[[], Any]) -> Any:
    try:
        return reader()
    except EvidenceUnavailable:
        raise
    except _UNREADABLE as error:
        raise EvidenceUnavailable(
            f"{description} is missing, unreadable or malformed "
            f"({type(error).__name__})"
        ) from error


def _json_object(path: Path, description: str) -> dict[str, Any]:
    value = _read(description, lambda: json.loads(path.read_text(encoding="utf-8")))
    if not isinstance(value, dict):
        raise EvidenceUnavailable(f"{description} is not a JSON object")
    return value


def _contract_number(name: str, *keys: str) -> float:
    description = f".l9/{name} {'.'.join(keys)}"

    def read() -> Any:
        path = REPOSITORY_ROOT / ".l9" / name
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
        for key in keys:
            value = value[key]
        return value

    number = _number(_read(description, read))
    if number is None:
        raise EvidenceUnavailable(f"{description} is not a number")
    return number


@dataclass(frozen=True)
class Compilation:
    """A compilation directory whose hashes were verified again."""

    path: Path
    manifest: dict[str, Any]

    def artifact(self, key: str, relative: str) -> dict[str, Any]:
        """An artifact the verified manifest covers.

        `verify_compilation` checks the artifacts the manifest lists, so one
        the manifest omits is present but unverified.
        """
        if key not in self.manifest["artifact_hashes"]:
            raise EvidenceUnavailable(
                f"the compiler manifest does not cover {_token(relative)}"
            )
        return _json_object(self.path / relative, f"compiled {_token(relative)}")


class PublicationEvidence:
    """The evidence one build result names, each document read once."""

    def __init__(self, build_result_path: Path) -> None:
        self._build_result_path = build_result_path

    @cached_property
    def build(self) -> dict[str, Any]:
        return _json_object(self._build_result_path, "the build result")

    def _path(self, key: str) -> Path:
        value = _text(self.build.get(key))
        if value is None:
            raise EvidenceUnavailable(f"the build result has no {key}")
        return _read(f"the build result's {key}", lambda: Path(value).resolve())  # type: ignore[no-any-return]

    @property
    def archive_path(self) -> Path:
        return self._path("archive_path")

    @property
    def pack_path(self) -> Path:
        return self._path("pack_path")

    @cached_property
    def archive_sha256(self) -> str:
        path = self.archive_path
        return str(_read("the pack archive", lambda: sha256_file(path)))

    def document(self, name: str) -> dict[str, Any]:
        return _json_object(self.pack_path / name, name)

    @cached_property
    def pack(self) -> dict[str, Any]:
        return self.document("defense-pack.json")

    @cached_property
    def rules(self) -> list[dict[str, Any]]:
        """The packed rules. A pack with none proves nothing about any."""
        rules = self.pack.get("rules")
        if not isinstance(rules, list) or not rules:
            raise EvidenceUnavailable("the pack lists no rules")
        for rule in rules:
            if not isinstance(rule, dict) or _text(rule.get("candidate_id")) is None:
                raise EvidenceUnavailable("the pack has a rule with no candidate id")
        return rules

    @cached_property
    def compilation(self) -> Compilation:
        path = self._path("compilation_path")
        verified = _read(
            "the compilation, verified again,", lambda: verify_compilation(path)
        )
        if verified["compilation_id"] != self.pack.get("compilation_id"):
            raise EvidenceUnavailable(
                "the build result names a compilation the pack was not built from"
            )
        manifest = _json_object(path / "manifest.json", "the compiler manifest")
        return Compilation(path=path, manifest=manifest)

    @cached_property
    def candidates(self) -> dict[str, dict[str, Any]]:
        catalog = self.compilation.artifact("candidates", "candidates.json")
        rows = _rows(catalog, "candidates", "candidates.json")
        indexed = {str(row.get("candidate_id")): row for row in rows}
        if len(indexed) != len(rows):
            raise EvidenceUnavailable("candidates.json repeats a candidate id")
        return indexed

    def candidate(self, rule: dict[str, Any]) -> dict[str, Any]:
        """The compiled candidate of one packed rule.

        A row of another snapshot, analysis run or rule is not evidence about
        the packed one, so it is returned as empty and each gate reports a gap.
        """
        row = self.candidates.get(rule["candidate_id"], {})
        manifest = self.compilation.manifest
        contract = row.get("match_contract")
        named = (
            contract.get("canonical_rule_id") if isinstance(contract, dict) else None
        )
        same = (
            row.get("source_snapshot_id") == manifest["source_snapshot_id"]
            and row.get("analysis_run_id") == manifest["analysis_run_id"]
            and named == rule.get("canonical_rule_id")
        )
        return row if same else {}

    def fixture_ids(self, rule: dict[str, Any]) -> list[str]:
        """The fixtures the compiler planned for one packed rule."""
        catalog = self.compilation.artifact(
            "regression-fixtures", "regression-fixtures.json"
        )
        return sorted(
            str(row.get("fixture_id"))
            for row in _rows(catalog, "fixtures", "regression-fixtures.json")
            if row.get("candidate_id") == rule["candidate_id"]
        )


def _rows(document: dict[str, Any], key: str, name: str) -> list[dict[str, Any]]:
    rows = document.get(key)
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise EvidenceUnavailable(f"{name} has no list of {key}")
    return rows


def _evaluate(evaluator: Callable[[], GateEvaluation]) -> GateEvaluation:
    """Run one evaluator; evidence it cannot use makes the gate unknown."""
    try:
        return evaluator()
    except EvidenceUnavailable as error:
        return GateEvaluation(UNKNOWN, (str(error),))
    except _UNREADABLE as error:
        return GateEvaluation(
            UNKNOWN, (f"the evidence is malformed ({type(error).__name__})",)
        )


def _decide(
    *,
    contradicted: list[str],
    missing: list[str],
    evidence: Mapping[str, Any],
    not_claimed: tuple[str, ...] = (),
) -> GateEvaluation:
    """A contradiction outweighs a gap, and a gap outweighs everything else."""
    status = NOT_MET if contradicted else UNKNOWN if missing else MET
    return GateEvaluation(
        status, (*contradicted, *missing), dict(evidence), not_claimed
    )


def unevaluated(reason: str) -> GateEvaluation:
    return GateEvaluation(UNKNOWN, (reason,))


def _schema_violations(name: str, document: dict[str, Any], schema: str) -> list[str]:
    root = REPOSITORY_ROOT / "schemas" / "intelligence"
    names = {schema, "defense-compatibility.schema.json"}
    schemas = {item: _json_object(root / item, item) for item in names}
    registry: Registry[Any] = Registry().with_resources(
        (str(value["$id"]), Resource.from_contents(value)) for value in schemas.values()
    )
    validator = Draft202012Validator(schemas[schema], registry=registry)
    # The schema's own path, never the message: a message quotes the document.
    return sorted(
        {
            f"{name} violates {schema} at "
            + "/".join(str(part) for part in error.absolute_schema_path)
            for error in validator.iter_errors(document)
        }
    )


def evaluate_schema_valid(
    evidence: PublicationEvidence, manifest: dict[str, Any] | None = None
) -> GateEvaluation:
    """The pack's documents, and the publication manifest once it exists."""

    def evaluate() -> GateEvaluation:
        violations: list[str] = []
        missing: list[str] = []
        validated: list[str] = []
        documents: list[tuple[str, str, Callable[[], dict[str, Any]]]] = [
            (name, schema, lambda name=name: evidence.document(name))  # type: ignore[misc]
            for name, schema in PACK_DOCUMENTS.items()
        ]
        if manifest is not None:
            documents.append(
                ("publication-manifest", MANIFEST_SCHEMA, lambda: manifest)
            )
        for name, schema, load in documents:
            try:
                found = _schema_violations(name, load(), schema)
            except EvidenceUnavailable as error:
                missing.append(str(error))
                continue
            violations.extend(found)
            if not found:
                validated.append(name)
        return _decide(
            contradicted=violations,
            missing=missing,
            evidence={"validated": validated},
        )

    return _evaluate(evaluate)


def evaluate_deterministic_build(evidence: PublicationEvidence) -> GateEvaluation:
    """Assemble the pack again elsewhere and compare it with the archive."""

    def evaluate() -> GateEvaluation:
        recorded = evidence.build.get("archive_sha256")
        archive = evidence.archive_sha256
        pack = evidence.pack
        compilation = evidence.compilation
        pack_path = evidence.pack_path
        with tempfile.TemporaryDirectory(prefix="l9-defense-rebuild.") as directory:
            rebuilt = _read(
                "a second assembly from the same inputs",
                lambda: assemble_pack(
                    compilation_path=compilation.path,
                    output_root=Path(directory),
                    version=pack["version"],
                    taxonomy_version=pack["taxonomy_version"],
                    sdk_contract_version=pack["SDK_contract_version"],
                    compatibility_path=pack_path / "compatibility.json",
                ),
            )
            second = sha256_file(Path(rebuilt["archive_path"]))
            # The other gates read these documents, so they must be the ones
            # inside the archive that is signed.
            changed = [
                name
                for name in PACK_DOCUMENTS
                if (pack_path / name).read_bytes()
                != (Path(rebuilt["pack_path"]) / name).read_bytes()
            ]
        contradicted = [f"{name} differs from the second assembly" for name in changed]
        missing = []
        if archive != second:
            contradicted.append("the archive differs from the second assembly")
        if _text(recorded) is None:
            missing.append("the build result has no archive digest")
        elif archive != recorded:
            contradicted.append("the archive changed after assembly")
        # The manifest takes these three from the build result.
        for key in ("pack_id", "pack_version", "archive_name"):
            named = _text(evidence.build.get(key))
            if named is None:
                missing.append(f"the build result has no {key}")
            elif named != rebuilt[key]:
                contradicted.append(
                    f"the build result's {key} differs from the second assembly"
                )
        return _decide(
            contradicted=contradicted,
            missing=missing,
            evidence={"archive_sha256": archive, "rebuilt_archive_sha256": second},
            not_claimed=(
                "a rebuild under another Python or zlib version was not tried",
            ),
        )

    return _evaluate(evaluate)


def evaluate_corpus_snapshot_pinned(evidence: PublicationEvidence) -> GateEvaluation:
    def evaluate() -> GateEvaluation:
        packed = _text(evidence.pack.get("corpus_snapshot"))
        compiled = _text(evidence.compilation.manifest.get("source_snapshot_id"))
        missing = []
        contradicted = []
        if packed is None:
            missing.append("the pack names no corpus snapshot")
        if compiled is None:
            missing.append("the compilation names no corpus snapshot")
        if packed and compiled and packed != compiled:
            contradicted.append("the pack and its compilation name different snapshots")
        for rule in evidence.rules:
            lineage = rule.get("lineage")
            value = (
                lineage.get("corpus_snapshot") if isinstance(lineage, dict) else None
            )
            candidate = _token(rule["candidate_id"])
            if _text(value) is None:
                missing.append(f"{candidate} names no corpus snapshot")
            elif compiled and value != compiled:
                contradicted.append(f"{candidate} names another corpus snapshot")
        return _decide(
            contradicted=contradicted,
            missing=missing,
            evidence={
                "pack": packed,
                "compilation": compiled,
                "rules_checked": len(evidence.rules),
            },
        )

    return _evaluate(evaluate)


def evaluate_compiler_version_pinned(evidence: PublicationEvidence) -> GateEvaluation:
    def evaluate() -> GateEvaluation:
        packed = _text(evidence.pack.get("compiler_version"))
        compiled = _text(evidence.compilation.manifest.get("compiler_version"))
        missing = []
        contradicted = []
        if packed is None:
            missing.append("the pack names no compiler version")
        if compiled is None:
            missing.append("the compilation names no compiler version")
        if packed and compiled and packed != compiled:
            contradicted.append("the pack and its compilation name different compilers")
        return _decide(
            contradicted=contradicted,
            missing=missing,
            evidence={"pack": packed, "compilation": compiled},
        )

    return _evaluate(evaluate)


def _component_total(candidate: dict[str, Any]) -> float | None:
    """The score the compiler's own formula gives for the recorded components."""
    components = candidate.get("score_components")
    names = Score.__dataclass_fields__
    if not isinstance(components, dict) or set(components) != set(names):
        return None
    values = {name: _number(components[name]) for name in names}
    known = {name: value for name, value in values.items() if value is not None}
    return Score(**known).total if len(known) == len(names) else None


def evaluate_leverage_threshold_met(evidence: PublicationEvidence) -> GateEvaluation:
    def evaluate() -> GateEvaluation:
        threshold = _contract_number(
            "compiler-contract.yaml", "scoring", "thresholds", "promotion_eligible"
        )
        missing = []
        contradicted = []
        rows = []
        for rule in evidence.rules:
            candidate = _token(rule["candidate_id"])
            compiled = evidence.candidate(rule)
            score = _number(compiled.get("score"))
            packed = _number(rule.get("score"))
            rows.append(
                {
                    "candidate_id": candidate,
                    "compiled_score": score,
                    "packed_score": packed,
                }
            )
            if score is None:
                missing.append(f"{candidate} has no score in the verified catalog")
            elif score < threshold:
                contradicted.append(f"{candidate} scores below the threshold")
            if score is not None and score != _component_total(compiled):
                missing.append(f"{candidate} has a score its components do not give")
            if packed is None:
                missing.append(f"{candidate} has no score in the pack")
            elif score is not None and packed != score:
                contradicted.append(f"{candidate} is packed with another score")
        return _decide(
            contradicted=contradicted,
            missing=missing,
            evidence={"threshold": threshold, "rules": rows},
        )

    return _evaluate(evaluate)


def evaluate_false_positive_budget_met(evidence: PublicationEvidence) -> GateEvaluation:
    """Every packed rule's observed false-positive ratio is under budget.

    The compiler keeps the ratio only as ``false_positive_safety``. Its 0.0
    means either "unknown" or "every classified finding was false"; neither
    meets the budget, and the evidence cannot say which one it is.
    """

    def evaluate() -> GateEvaluation:
        budget = _contract_number(
            "effectiveness-contract.yaml",
            "recommendations",
            "default_thresholds",
            "false_positive_ratio",
            "rollback",
        )
        missing = []
        contradicted = []
        rows = []
        for rule in evidence.rules:
            candidate = _token(rule["candidate_id"])
            compiled = evidence.candidate(rule)
            components = compiled.get("score_components")
            safety = (
                _number(components.get("false_positive_safety"))
                if isinstance(components, dict)
                else None
            )
            ratio = None
            if safety is None or not 0.0 <= safety <= _COMPONENT_SCALE:
                missing.append(f"{candidate} has no usable false-positive component")
            elif safety == 0.0:
                missing.append(
                    f"{candidate} has a false-positive component of 0, which the "
                    "compiler writes both for an unknown ratio and for 100 percent"
                )
            else:
                # The component is rounded to six places; so is the ratio, or a
                # ratio exactly at the budget would read as just below it.
                ratio = round(1.0 - safety / _COMPONENT_SCALE, 6)
                if ratio >= budget:
                    contradicted.append(f"{candidate} is not below the budget")
            rows.append(
                {
                    "candidate_id": candidate,
                    "false_positive_safety": safety,
                    "false_positive_ratio": ratio,
                }
            )
        return _decide(
            contradicted=contradicted,
            missing=missing,
            evidence={"budget": budget, "rules": rows},
            not_claimed=(
                "the number of classified findings behind a ratio is not recorded",
                "a rule with no effectiveness row of its own takes the compiler's "
                "unattributed row, and the catalog does not say which one was used",
            ),
        )

    return _evaluate(evaluate)


def _inside(version: str, minimum: str, maximum: str) -> bool:
    executed = parse_version(version)
    lowest = parse_version(minimum)
    # A pre-release sorts before its release, which `parse_version` drops.
    if executed == lowest and "-" in version and version != minimum:
        return False
    return lowest <= executed < parse_version(maximum)


def evaluate_compatibility_tested(evidence: PublicationEvidence) -> GateEvaluation:
    """An SDK inside the declared range executed every rule's held-out set."""

    def evaluate() -> GateEvaluation:
        compatibility = evidence.pack["compatibility"]
        minimum = compatibility["sdk"]["minimum_version"]
        maximum = compatibility["sdk"]["maximum_version_exclusive"]
        missing = []
        contradicted = []
        rows = []
        for rule in evidence.rules:
            candidate_id = rule["candidate_id"]
            candidate = _token(candidate_id)
            row: dict[str, Any] = {"candidate_id": candidate, "executed_sdk": None}
            rows.append(row)
            try:
                key = f"semgrep-references/{candidate_id}"
                reference = evidence.compilation.artifact(key, f"{key}.json")
                executed = reference["sdk"]["executed"]
                results = _rows(reference, "held_out_results", "the reference")
            except EvidenceUnavailable:
                missing.append(f"{candidate} has no verified execution record")
                continue
            except _UNREADABLE:
                missing.append(f"{candidate} has a malformed execution record")
                continue
            # The record is found by file name, which does not say what it is of.
            lineage = reference.get("lineage")
            manifest = evidence.compilation.manifest
            if (
                reference.get("candidate_id") != candidate_id
                or reference.get("canonical_rule_id") != rule.get("canonical_rule_id")
                or not isinstance(lineage, dict)
                or lineage.get("source_snapshot_id") != manifest["source_snapshot_id"]
                or lineage.get("analysis_run_id") != manifest["analysis_run_id"]
            ):
                missing.append(f"{candidate} has the execution record of another rule")
                continue
            ran = [
                item
                for item in results
                if item.get("status") in {"passed", "failed"}
                and isinstance(item.get("observed"), bool)
            ]
            row["held_out_executed"] = len(ran)
            if not results or len(ran) != len(results):
                missing.append(f"{candidate} has held-out fixtures nothing executed")
            if _fixture_ids(results) != evidence.fixture_ids(rule):
                missing.append(f"{candidate} was not run on the fixtures it was given")
            # `regression-results.json` is another document, so no other gate
            # sees a failure recorded only here.
            if any(item.get("status") == "failed" for item in results):
                contradicted.append(f"{candidate} failed a held-out fixture")
            if any(_unshown_pass(item) for item in results):
                missing.append(
                    f"{candidate} has a passed held-out fixture whose observation "
                    "does not show it"
                )
            version = executed.get("version") if isinstance(executed, dict) else None
            if version is None or executed.get("package") != SDK_PACKAGE:
                missing.append(f"{candidate} records no executed SDK version")
                continue
            row["executed_sdk"] = version
            row["executed_sdk_revision"] = executed.get("revision")
            try:
                inside = _inside(version, minimum, maximum)
            except (PublicationGateError, TypeError):
                missing.append(
                    f"{candidate} has an SDK version that cannot be compared"
                )
                continue
            if not inside:
                contradicted.append(
                    f"{candidate} was executed by an SDK outside the declared range"
                )
        return _decide(
            contradicted=contradicted,
            missing=missing,
            evidence={
                "sdk_minimum_version": minimum,
                "sdk_maximum_version_exclusive": maximum,
                "rules": rows,
                "not_tested": {
                    "core_contract": compatibility["core"]["minimum_contract"],
                    "lsp_contract": compatibility["lsp"]["minimum_contract"],
                    "platforms": compatibility["platforms"],
                },
            },
            not_claimed=(
                "the Core consumer contract was not tested",
                "the language-server consumer contract was not tested",
                "no listed platform was tested, and the one that ran is not recorded",
                "SDK versions in the range other than the executed one were not tested",
            ),
        )

    return _evaluate(evaluate)


def _fixture_ids(results: list[dict[str, Any]]) -> list[str]:
    return sorted(str(item.get("fixture_id")) for item in results)


def _unshown_pass(item: dict[str, Any]) -> bool:
    """A result marked passed although it did not observe what it expected."""
    return item.get("status") == "passed" and (
        not isinstance(item.get("observed"), bool)
        or item["observed"] is not item.get("expected")
    )


#: Whether a fixture of each class must be reported by the rule.
_FIXTURE_EXPECTS_MATCH = {"positive_fixture": True, "negative_fixture": False}


def evaluate_regression_tests_passed(evidence: PublicationEvidence) -> GateEvaluation:
    """Every packed rule has positive and negative fixtures, all passed."""

    def evaluate() -> GateEvaluation:
        catalog = evidence.compilation.artifact(
            "regression-results", "regression-results.json"
        )
        results = _rows(catalog, "results", "regression-results.json")
        missing = []
        contradicted = []
        rows = []
        for rule in evidence.rules:
            candidate = _token(rule["candidate_id"])
            named = [
                item
                for item in results
                if item.get("candidate_id") == rule["candidate_id"]
            ]
            own = [
                item
                for item in named
                if item.get("canonical_rule_id") == rule.get("canonical_rule_id")
            ]
            if len(own) != len(named):
                missing.append(f"{candidate} has a result of another rule")
            # A result that was dropped would otherwise hide a failure.
            if _fixture_ids(own) != evidence.fixture_ids(rule):
                missing.append(
                    f"{candidate} does not have one result for each of its fixtures"
                )
            classes = [item.get("fixture_class") for item in own]
            statuses = [item.get("status") for item in own]
            rows.append(
                {
                    "candidate_id": candidate,
                    "positive_fixtures": classes.count("positive_fixture"),
                    "negative_fixtures": classes.count("negative_fixture"),
                    "passed": statuses.count("passed"),
                    "failed": statuses.count("failed"),
                }
            )
            for fixture_class, expected in _FIXTURE_EXPECTS_MATCH.items():
                if fixture_class not in classes:
                    missing.append(f"{candidate} has no {fixture_class} result")
                if any(
                    item.get("fixture_class") == fixture_class
                    and item.get("expected") is not expected
                    for item in own
                ):
                    missing.append(
                        f"{candidate} has a {fixture_class} that expects the opposite"
                    )
            if "failed" in statuses:
                contradicted.append(f"{candidate} has a failed fixture")
            if any(status not in ("passed", "failed") for status in statuses):
                missing.append(f"{candidate} has a fixture that was not run")
            if any(_unshown_pass(item) for item in own):
                missing.append(
                    f"{candidate} has a passed fixture whose observation does not "
                    "show it"
                )
        return _decide(
            contradicted=contradicted,
            missing=missing,
            evidence={"rules": rows},
        )

    return _evaluate(evaluate)


def evaluate_signature_verified(
    evidence: PublicationEvidence, *, signature: str, public_key: str
) -> GateEvaluation:
    """Verify the manifest's signature over the archive read back from disk."""

    def evaluate() -> GateEvaluation:
        path = evidence.archive_path
        content: bytes = _read("the signed archive", path.read_bytes)
        digest = sha256_bytes(content)
        contradicted = []
        try:
            verify_digest(digest_hex=digest, signature=signature, public_key=public_key)
        except SignatureVerificationError:
            contradicted.append("the signature does not verify against the archive")
        return _decide(
            contradicted=contradicted,
            missing=[],
            evidence={"archive_sha256": digest, "archive_size": len(content)},
            not_claimed=("whether a consumer trusts this key is the consumer's check",),
        )

    return _evaluate(evaluate)


def evaluate_rollback_available(
    evidence: PublicationEvidence, previous_manifest_path: Path | None
) -> GateEvaluation:
    """The contract requires rollback metadata on every channel."""

    def evaluate() -> GateEvaluation:
        if previous_manifest_path is None:
            return GateEvaluation(
                NOT_MET, ("no previous publication manifest was supplied",)
            )
        previous = _json_object(
            previous_manifest_path, "the previous publication manifest"
        )
        if previous.get("schema_version") != MANIFEST_SCHEMA_VERSION:
            raise EvidenceUnavailable(
                "the previous publication manifest is another kind of document"
            )
        version = _text(previous.get("pack_version"))
        digest = _text(previous.get("archive_sha256"))
        missing = []
        contradicted = []
        if version is None:
            missing.append("the previous manifest has no pack version")
        else:
            _read("the previous pack version", lambda: parse_version(version))
        if digest is None or not _SHA256.fullmatch(digest):
            missing.append("the previous manifest has no archive digest")
        elif digest == evidence.archive_sha256:
            contradicted.append("the previous pack is this pack")
        signed = _text(previous.get("signature")) is not None
        if not signed:
            missing.append("the previous manifest has no signature")
        return _decide(
            contradicted=contradicted,
            missing=missing,
            evidence={
                "previous_pack_version": version,
                "previous_pack_sha256": digest,
                "previous_signature_present": signed,
            },
            not_claimed=(
                "the previous archive was not fetched and its signature was not "
                "verified here",
            ),
        )

    return _evaluate(evaluate)


def evaluate_before_signing(
    evidence: PublicationEvidence, previous_manifest_path: Path | None
) -> dict[str, GateEvaluation]:
    """The eight gates that need no signature."""
    return {
        "deterministic_build": evaluate_deterministic_build(evidence),
        "corpus_snapshot_pinned": evaluate_corpus_snapshot_pinned(evidence),
        "compiler_version_pinned": evaluate_compiler_version_pinned(evidence),
        "leverage_threshold_met": evaluate_leverage_threshold_met(evidence),
        "false_positive_budget_met": evaluate_false_positive_budget_met(evidence),
        "compatibility_tested": evaluate_compatibility_tested(evidence),
        "regression_tests_passed": evaluate_regression_tests_passed(evidence),
        "rollback_available": evaluate_rollback_available(
            evidence, previous_manifest_path
        ),
    }


def unmet_gates(evaluations: Mapping[str, GateEvaluation]) -> dict[str, str]:
    """Every gate that is not met, by name; one never evaluated is unknown."""
    statuses = {
        gate: evaluations[gate].status if gate in evaluations else UNKNOWN
        for gate in GATES
    }
    return {gate: status for gate, status in statuses.items() if status != MET}


def gate_report(
    *,
    evidence: PublicationEvidence,
    channel: str,
    evaluations: Mapping[str, GateEvaluation],
) -> dict[str, Any]:
    def optional(read: Callable[[], object], pattern: str) -> str | None:
        try:
            value = read()
        except EvidenceUnavailable:
            return None
        matches = isinstance(value, str) and re.fullmatch(pattern, value)
        return str(value) if matches else None

    never = unevaluated("no evaluation was recorded")
    return {
        "schema_version": REPORT_SCHEMA_VERSION,
        "pack_id": optional(lambda: evidence.build.get("pack_id"), "pack_[0-9a-f]{64}"),
        "pack_version": optional(
            lambda: evidence.build.get("pack_version"),
            r"[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9.-]+)?",
        ),
        "archive_sha256": optional(lambda: evidence.archive_sha256, "[0-9a-f]{64}"),
        "channel": channel,
        "decision": "refused" if unmet_gates(evaluations) else "permitted",
        "gates": {gate: evaluations.get(gate, never).as_dict() for gate in GATES},
    }
