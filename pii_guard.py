"""Zero-dependency Sovereign PII/PHI Scanner, Redactor & Auto-Escalation Guard.

Uses only Python 3.12 standard library modules to detect sensitive PII/PHI
entities (SSN, Luhn-validated credit cards, emails, phone numbers, clinical
MRNs, and API keys), optionally redact them, and enforce automatic sovereignty
tier escalation to ``air_gapped`` whenever sensitive data is detected.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any

# Entity type constants
ENTITY_API_KEY = "API_KEY"
ENTITY_EMAIL = "EMAIL"
ENTITY_MRN = "MRN"
ENTITY_SSN = "SSN"
ENTITY_CREDIT_CARD = "CREDIT_CARD"
ENTITY_PHONE = "PHONE"

# Compiled regex patterns (ordered by specificity to avoid overlapping matches)
_API_KEY_RE = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16})\b"
)
_EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)
_MRN_RE = re.compile(
    r"\bMRN(?:[:\-]\s*|\s)?\d{6,10}\b",
    re.IGNORECASE,
)
_SSN_RE = re.compile(
    r"\b\d{3}-\d{2}-\d{4}\b"
)
_CREDIT_CARD_CANDIDATE_RE = re.compile(
    r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)"
)
_PHONE_RE = re.compile(
    r"(?:"
    # US / NANP formats: (555) 123-4567, 555-123-4567, +1-555-123-4567, 555.123.4567
    r"(?<!\d)(?:\+?1[-.\s]?)?(?:\(\d{3}\)[-.\s]?|\d{3}[-.\s])\d{3}[-.\s]\d{4}(?!\d)"
    r"|"
    # International formats with leading +: +44 20 7946 0958, +49-30-12345678
    r"(?<!\w)\+[1-9]\d{0,2}[-.\s](?:\(\d{1,4}\)[-.\s]?)?(?:\d[-.\s]?){6,12}\d(?!\d)"
    r")"
)


@dataclass(frozen=True, slots=True)
class _MatchSpan:
    start: int
    end: int
    entity_type: str
    value: str


def luhn_check(number: str) -> bool:
    """Return True if the digits in ``number`` pass the Luhn checksum."""
    digits = [int(ch) for ch in number if ch.isdigit()]
    if not (13 <= len(digits) <= 19):
        return False

    checksum = 0
    parity = len(digits) % 2
    for idx, digit in enumerate(digits):
        if idx % 2 == parity:
            digit *= 2
            if digit > 9:
                digit -= 9
        checksum += digit
    return checksum % 10 == 0


def _overlaps(start: int, end: int, existing: list[_MatchSpan]) -> bool:
    for span in existing:
        if start < span.end and end > span.start:
            return True
    return False


def _find_entities(text: str) -> list[_MatchSpan]:
    """Find non-overlapping PII/PHI spans in ``text`` in priority order."""
    spans: list[_MatchSpan] = []

    ordered_patterns: list[tuple[str, re.Pattern[str]]] = [
        (ENTITY_API_KEY, _API_KEY_RE),
        (ENTITY_EMAIL, _EMAIL_RE),
        (ENTITY_MRN, _MRN_RE),
        (ENTITY_SSN, _SSN_RE),
        (ENTITY_CREDIT_CARD, _CREDIT_CARD_CANDIDATE_RE),
        (ENTITY_PHONE, _PHONE_RE),
    ]

    for entity_type, pattern in ordered_patterns:
        for match in pattern.finditer(text):
            start, end = match.span()
            if _overlaps(start, end, spans):
                continue
            value = match.group(0)
            if entity_type == ENTITY_CREDIT_CARD and not luhn_check(value):
                continue
            spans.append(_MatchSpan(start=start, end=end, entity_type=entity_type, value=value))

    spans.sort(key=lambda s: s.start)
    return spans


def scan_and_redact_text(text: str, *, redact: bool = True) -> dict[str, Any]:
    """Scan ``text`` for PII/PHI entities and optionally redact them.

    Returns a dictionary containing:
      - ``pii_detected``: ``bool``
      - ``entity_counts``: ``dict[str, int]``
      - ``total_entities``: ``int``
      - ``recommended_sovereign_tier``: ``"air_gapped"`` if detected else ``"global"``
      - ``redacted_text``: ``str`` (redacted if ``redact=True``, else original ``text``)
      - ``scan_sha256``: ``str`` (SHA-256 hex digest of the scanned text)
    """
    spans = _find_entities(text)
    entity_counts: dict[str, int] = {}
    for span in spans:
        entity_counts[span.entity_type] = entity_counts.get(span.entity_type, 0) + 1

    total_entities = len(spans)
    pii_detected = total_entities > 0

    if redact and spans:
        parts: list[str] = []
        cursor = 0
        for span in spans:
            parts.append(text[cursor : span.start])
            parts.append(f"[REDACTED_{span.entity_type}]")
            cursor = span.end
        parts.append(text[cursor:])
        redacted_text = "".join(parts)
    else:
        redacted_text = text

    scan_sha256 = hashlib.sha256(text.encode("utf-8")).hexdigest()

    return {
        "pii_detected": pii_detected,
        "entity_counts": entity_counts,
        "total_entities": total_entities,
        "recommended_sovereign_tier": "air_gapped" if pii_detected else "global",
        "redacted_text": redacted_text,
        "scan_sha256": scan_sha256,
    }


def inspect_messages(
    messages: list[dict[str, Any]],
    *,
    requested_tier: str = "global",
    redact: bool = False,
) -> dict[str, Any]:
    """Inspect a list of chat messages for PII/PHI and compute sovereign tier escalation.

    If any PII/PHI is detected and ``requested_tier != "air_gapped"``, sets
    ``effective_sovereign_tier = "air_gapped"`` and ``auto_escalated = True``.
    Otherwise preserves ``requested_tier`` and sets ``auto_escalated = False``.
    """
    aggregate_counts: dict[str, int] = {}
    processed_messages: list[dict[str, Any]] = []
    hasher = hashlib.sha256()

    for message in messages:
        msg_copy = dict(message)
        content = msg_copy.get("content")

        if isinstance(content, str):
            hasher.update(content.encode("utf-8"))
            hasher.update(b"\x00")
            result = scan_and_redact_text(content, redact=redact)
            for entity_type, count in result["entity_counts"].items():
                aggregate_counts[entity_type] = aggregate_counts.get(entity_type, 0) + count
            if redact:
                msg_copy["content"] = result["redacted_text"]
        elif isinstance(content, list):
            new_blocks: list[Any] = []
            for block in content:
                if isinstance(block, dict) and isinstance(block.get("text"), str):
                    block_copy = dict(block)
                    block_text = block_copy["text"]
                    hasher.update(block_text.encode("utf-8"))
                    hasher.update(b"\x00")
                    result = scan_and_redact_text(block_text, redact=redact)
                    for entity_type, count in result["entity_counts"].items():
                        aggregate_counts[entity_type] = (
                            aggregate_counts.get(entity_type, 0) + count
                        )
                    if redact:
                        block_copy["text"] = result["redacted_text"]
                    new_blocks.append(block_copy)
                else:
                    new_blocks.append(block)
            if redact:
                msg_copy["content"] = new_blocks

        processed_messages.append(msg_copy)

    total_entities = sum(aggregate_counts.values())
    pii_detected = total_entities > 0

    if pii_detected and requested_tier != "air_gapped":
        effective_sovereign_tier = "air_gapped"
        auto_escalated = True
    else:
        effective_sovereign_tier = requested_tier
        auto_escalated = False

    return {
        "pii_detected": pii_detected,
        "entity_counts": aggregate_counts,
        "total_entities": total_entities,
        "requested_tier": requested_tier,
        "recommended_sovereign_tier": "air_gapped" if pii_detected else "global",
        "effective_sovereign_tier": effective_sovereign_tier,
        "auto_escalated": auto_escalated,
        "messages": processed_messages,
        "scan_sha256": hasher.hexdigest(),
    }
