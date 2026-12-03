"""Conservative, source-separated diagnostic follow-up."""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Literal, TypeGuard


ARRAY_SKILL = "2:Arrays as Addition"
ARRAY_LESSON = "2.OA.C.4"
ARRAY_SIGNAL = "array_add_dimensions"
DIAGNOSTIC_LIMIT = 20
DIAGNOSTIC_EXPOSURE_LIMIT = 100
DiagnosticStatus = Literal["probe", "instruction", "retest", "not_supported", "inconclusive",
                           "retest_correct", "retest_incorrect"]
STATUSES = ("probe", "instruction", "retest", "not_supported", "inconclusive",
            "retest_correct", "retest_incorrect")

STATUS_TEXT: dict[DiagnosticStatus, str] = {
    "probe": "A fresh follow-up is pending after one possible array error.",
    "instruction": "Two distinct first responses showed the same possible array error; guided equal-row practice is recommended.",
    "retest": "Guided equal-row practice was completed; a fresh check is pending.",
    "not_supported": "The follow-up did not repeat the same error pattern.",
    "inconclusive": "The follow-up was assisted, so its result is inconclusive.",
    "retest_correct": "The first response on the fresh post-practice check was correct.",
    "retest_incorrect": "The first response on the fresh post-practice check was incorrect.",
}

OPERATION_OBJECTIVES = frozenset({
    "1.NBT.C.4", "1.NBT.C.5", "2.NBT.B.5", "2.NBT.B.7",
    "3.NBT.A.2", "4.NBT.B.4", "5.NBT.B.7",
})
DIAGNOSTIC_PATTERNS = {
    **{key: "opposite_operation" for key in OPERATION_OBJECTIVES},
    "K.OA.A.2": "opposite_operation",
    "K.CC.B.4b": "count_off_one",
    "K.CC.B.5": "count_off_one",
    "1.OA.B.3": "omit_leftover",
    "2.NBT.A.4": "reverse_comparison",
    "5.NBT.A.3a": "decimal_shift",
    "5.NF.A.1": "fraction_add_parts",
}
OPERATION_INSTRUCTION = (
    "Check the action and the operation sign. Adding combines amounts; subtracting finds what remains "
    "or the difference. Model the quantities first, then calculate and check whether the result makes sense."
)
OPERATION_STATUSES = ("probe", "instruction", "retest", "not_supported", "inconclusive",
                      "retest_correct", "retest_incorrect", "unavailable", "transfer",
                      "transfer_support", "transfer_complete", "transfer_unavailable")
OPERATION_UNRESOLVED = ("probe", "instruction", "retest", "transfer", "transfer_support", "transfer_unavailable")
OPERATION_STATUS_TEXT = {
    "probe": "One response may reflect using the opposite operation. Try a different problem; this is not a diagnosis.",
    "instruction": "Two different responses suggest checking addition versus subtraction; this is not a diagnosis.",
    "retest": "After instruction and guided practice, try a different problem without help.",
    "not_supported": "The follow-up did not repeat the possible operation error.",
    "inconclusive": "The follow-up was assisted or lacked a usable response, so its result is inconclusive.",
    "retest_correct": "The first response on the fresh post-practice check was correct; this does not establish mastery.",
    "retest_incorrect": "The first response on the fresh post-practice check was incorrect; further support may help.",
    "unavailable": "A fresh diagnostic problem was unavailable. Continue with clearly labeled authored practice.",
    "transfer": "The fresh post-practice check was correct. Try a fresh check in the other lesson context without help.",
    "transfer_support": "The other-context check was incorrect or assisted. Revisit guided practice before another fresh check.",
    "transfer_complete": "A fresh other-context check was correct without help; this does not establish mastery or delayed transfer.",
    "transfer_unavailable": "No fresh other-context check is available. The transfer requirement remains unverified; guided practice can retry availability.",
}
PATTERN_INSTRUCTION = {
    "opposite_operation": OPERATION_INSTRUCTION,
    "count_off_one": "Choose a path through the set. Point to or mark each object once as you count, then use the last count for the whole set.",
    "omit_leftover": "When you make ten, keep both parts of the split group. After making ten, add the leftover counters too; check that no counters disappeared.",
    "reverse_comparison": "Compare hundreds first, then tens and ones if needed. The open side of the symbol faces the greater amount; check which person has more.",
    "decimal_shift": "Name the place in the fraction. Hundredths need two places after the decimal point and thousandths need three; use zeros as placeholders.",
    "fraction_add_parts": (
        "A denominator names the size of the equal parts, not a count to add. Rename both fractions "
        "in equal-sized units, add their numerators, and keep the common denominator. For example, "
        "2/3 + 3/4 = 8/12 + 9/12 = 17/12."
    ),
}
PATTERN_NAME = {
    "opposite_operation": "using the opposite operation",
    "count_off_one": "a count that is one too high or too low",
    "omit_leftover": "omitting the leftover after making ten",
    "reverse_comparison": "reversing a comparison",
    "decimal_shift": "placing decimal digits one place too far left or right",
    "fraction_add_parts": "adding the numerators and denominators separately",
}


@dataclass
class TransferAttempt:
    form_id: str
    at: float
    outcome: str

    @classmethod
    def from_data(cls, data: object) -> TransferAttempt:
        if not _object_dict(data) or set(data) != {"form_id", "at", "outcome"}:
            raise ValueError("Invalid transfer attempt fields")
        form_id, at, outcome = _identity(data["form_id"]), _timestamp(data["at"]), data["outcome"]
        if not form_id or not at or not isinstance(outcome, str) or outcome not in ("correct", "incorrect", "inconclusive"):
            raise ValueError("Invalid transfer attempt")
        return cls(form_id, at, outcome)


@dataclass
class OperationEpisode:
    stage: str
    operation: int
    status: str
    trigger_id: str
    trigger_at: float
    active_id: str = ""
    probe_id: str = ""
    probe_at: float = 0.0
    teaching_at: float = 0.0
    guided_at: float = 0.0
    retest_id: str = ""
    retest_at: float = 0.0
    pattern: str = "opposite_operation"
    transfers: list[TransferAttempt] = field(default_factory=list[TransferAttempt])
    transfer_guided_at: float = 0.0

    @property
    def transfer_stage(self) -> str:
        return "application" if self.stage == "independent" else "independent"

    @classmethod
    def from_data(cls, data: object) -> OperationEpisode:
        if not _object_dict(data):
            raise ValueError("Invalid operation diagnostic fields")
        if set(data) == set(cls.__dataclass_fields__) - {"pattern", "transfers", "transfer_guided_at"}:
            data = dict(data, pattern="opposite_operation")
        if set(data) == set(cls.__dataclass_fields__) - {"transfers", "transfer_guided_at"}:
            data = dict(data, transfers=[], transfer_guided_at=0.0)
        if set(data) != set(cls.__dataclass_fields__):
            raise ValueError("Invalid operation diagnostic fields")
        stage, operation, status, pattern = data["stage"], data["operation"], data["status"], data["pattern"]
        if (stage not in ("independent", "application") or type(operation) is not int
                or operation not in (0, 1) or not isinstance(status, str) or status not in OPERATION_STATUSES
                or not isinstance(pattern, str) or pattern not in PATTERN_INSTRUCTION):
            raise ValueError("Invalid operation diagnostic configuration")
        trigger, active, probe, retest = (_identity(data[key]) for key in
                                          ("trigger_id", "active_id", "probe_id", "retest_id"))
        trigger_at, probe_at, teaching_at, guided_at, retest_at = (_timestamp(data[key]) for key in
            ("trigger_at", "probe_at", "teaching_at", "guided_at", "retest_at"))
        transfer_guided_at = _timestamp(data["transfer_guided_at"])
        raw_transfers = data["transfers"]
        if not _list(raw_transfers) or len(raw_transfers) > DIAGNOSTIC_LIMIT:
            raise ValueError("Invalid transfer history")
        transfers = [TransferAttempt.from_data(item) for item in raw_transfers]
        transfer_ids = [item.form_id for item in transfers]
        transfer_times = [item.at for item in transfers]
        if (not trigger or not trigger_at or bool(probe) != bool(probe_at)
                or bool(retest) != bool(retest_at) or active and status not in ("probe", "retest", "transfer")
                or len({value for value in (trigger, active, probe, retest) if value})
                   != sum(bool(value) for value in (trigger, active, probe, retest))
                or len(set(transfer_ids)) != len(transfer_ids)
                or any(identifier in (trigger, active, probe, retest) for identifier in transfer_ids)
                or any(item.outcome == "correct" for item in transfers[:-1])
                or transfer_times != sorted(transfer_times)
                or transfer_times and (not retest_at or transfer_times[0] < retest_at)
                or transfer_guided_at and (not transfers or transfer_guided_at < transfer_times[0])
                or probe_at and probe_at < trigger_at or teaching_at and (not probe_at or teaching_at < probe_at)
                or guided_at and (not teaching_at or guided_at < teaching_at)
                or retest_at and (not guided_at or retest_at < guided_at)):
            raise ValueError("Inconsistent operation diagnostic sequence")
        transfer_status = status in ("transfer", "transfer_support", "transfer_complete", "transfer_unavailable")
        if ((status == "probe" and (probe or teaching_at or guided_at or retest))
                or (status == "instruction" and (not probe or guided_at or retest))
                or (status == "retest" and (not probe or not teaching_at or not guided_at or retest))
                or (status == "not_supported" and (not probe or teaching_at or guided_at or retest))
                or (status in ("retest_correct", "retest_incorrect") and not retest)
                or (status == "inconclusive" and (not probe or bool(guided_at) != bool(retest)
                                                  or bool(teaching_at) != bool(retest)))
                or (status == "unavailable" and (active or retest))
                or (not transfer_status and (transfers or transfer_guided_at))
                or (transfer_status and not retest)
                or (status == "transfer_support" and (not transfers or transfers[-1].outcome == "correct"))
                or (status == "transfer_complete" and (not transfers or transfers[-1].outcome != "correct"))
                or (status == "transfer_unavailable" and active)
                or (status == "transfer_unavailable" and transfers and transfers[-1].outcome == "correct")
                or (status == "transfer" and transfers
                    and (transfers[-1].outcome == "correct" or transfer_guided_at < transfers[-1].at))):
            raise ValueError("Operation diagnostic status does not match its evidence")
        return cls(stage, operation, status, trigger, trigger_at, active, probe, probe_at,
                   teaching_at, guided_at, retest, retest_at, pattern, transfers, transfer_guided_at)


def diagnostic_text(episode: OperationEpisode) -> str:
    if episode.status == "probe":
        return f"One response may reflect {PATTERN_NAME[episode.pattern]}. Try a different problem; this is not a diagnosis."
    if episode.status == "instruction":
        return f"Two different responses suggest revisiting {PATTERN_NAME[episode.pattern]}; this is not a diagnosis."
    return OPERATION_STATUS_TEXT[episode.status]


def transfer_summary(episode: OperationEpisode) -> str:
    counts = {outcome: sum(item.outcome == outcome for item in episode.transfers)
              for outcome in ("correct", "incorrect", "inconclusive")}
    return (f"Other-context first responses: {len(episode.transfers)}; "
            f"correct: {counts['correct']}; incorrect: {counts['incorrect']}; inconclusive: {counts['inconclusive']}.")


def _mapping(value: object) -> TypeGuard[dict[object, object]]:
    return isinstance(value, dict)


def _list(value: object) -> TypeGuard[list[object]]:
    return isinstance(value, list)


def _object_dict(value: object) -> TypeGuard[dict[str, object]]:
    return _mapping(value) and all(isinstance(key, str) for key in value)


def _status(value: object) -> TypeGuard[DiagnosticStatus]:
    return isinstance(value, str) and value in STATUSES


def _identity(value: object) -> str:
    if not isinstance(value, str) or (value and (
            len(value) != 64 or any(character not in "0123456789abcdef" for character in value))):
        raise ValueError("Invalid diagnostic mathematical identity")
    return value


def _timestamp(value: object) -> float:
    if (not isinstance(value, (int, float)) or isinstance(value, bool)
            or not math.isfinite(value) or not 0 <= value <= 253402300799):
        raise ValueError("Invalid diagnostic timestamp")
    return float(value)


@dataclass
class DiagnosticEpisode:
    status: DiagnosticStatus
    trigger_key: str
    trigger_at: float
    probe_key: str = ""
    probe_at: float = 0.0
    instruction_at: float = 0.0
    retest_key: str = ""
    retest_at: float = 0.0
    issued_keys: list[str] = field(default_factory=lambda: list[str]())
    active_key: str = ""

    @classmethod
    def from_data(cls, data: object) -> DiagnosticEpisode:
        if not _object_dict(data) or set(data) != set(cls.__dataclass_fields__):
            raise ValueError("Invalid diagnostic episode fields")
        status = data["status"]
        if not _status(status):
            raise ValueError("Invalid diagnostic episode status")
        trigger_key, probe_key, retest_key = (
            _identity(data[field]) for field in ("trigger_key", "probe_key", "retest_key"))
        active_key = _identity(data["active_key"])
        raw_issued = data["issued_keys"]
        if not _list(raw_issued) or len(raw_issued) > DIAGNOSTIC_EXPOSURE_LIMIT:
            raise ValueError("Invalid diagnostic exposure history")
        issued = [_identity(value) for value in raw_issued]
        if (any(not value for value in issued) or len(set(issued)) != len(issued)
                or trigger_key in issued or active_key and active_key not in issued
                or probe_key and probe_key not in issued or retest_key and retest_key not in issued
                or active_key and status not in ("probe", "retest")
                or active_key and active_key in (probe_key, retest_key)):
            raise ValueError("Inconsistent diagnostic exposure history")
        trigger_at, probe_at, instruction_at, retest_at = (
            _timestamp(data[field]) for field in ("trigger_at", "probe_at", "instruction_at", "retest_at"))
        if not trigger_key or not trigger_at or bool(probe_key) != bool(probe_at) or bool(retest_key) != bool(retest_at):
            raise ValueError("Incomplete diagnostic episode")
        if (probe_key and (probe_key == trigger_key or probe_at < trigger_at)
                or instruction_at and (not probe_at or instruction_at <= probe_at)
                or retest_key and (not instruction_at or retest_at <= instruction_at
                                   or retest_key in (trigger_key, probe_key))):
            raise ValueError("Inconsistent diagnostic sequence")
        if ((status == "probe" and (probe_key or instruction_at or retest_key))
                or (status == "instruction" and (not probe_key or instruction_at or retest_key))
                or (status == "retest" and (not probe_key or not instruction_at or retest_key))
                or (status == "not_supported" and (not probe_key or instruction_at or retest_key))
                or (status in ("retest_correct", "retest_incorrect") and not retest_key)
                or (status == "inconclusive" and (not probe_key or bool(instruction_at) != bool(retest_key)))):
            raise ValueError("Diagnostic status does not match its evidence")
        return cls(status, trigger_key, trigger_at, probe_key, probe_at, instruction_at, retest_key, retest_at,
                   issued, active_key)
