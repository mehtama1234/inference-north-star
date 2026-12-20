"""Unit tests for pii_guard — Sovereign PII/PHI Scanner, Redactor & Auto-Escalation Guard."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pytest

# Ensure project root is importable regardless of pytest invocation working directory
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pii_guard import inspect_messages, luhn_check, scan_and_redact_text


class TestScanAndRedactText:
    def test_clean_text_stays_global(self) -> None:
        text = "Summarize Q4 inference latency benchmarks for cluster us-west-2."
        res = scan_and_redact_text(text)

        assert res["pii_detected"] is False
        assert res["entity_counts"] == {}
        assert res["total_entities"] == 0
        assert res["recommended_sovereign_tier"] == "global"
        assert res["redacted_text"] == text
        assert res["scan_sha256"] == hashlib.sha256(text.encode("utf-8")).hexdigest()

    def test_ssn_detection_and_redaction(self) -> None:
        text = "Applicant SSN is 123-45-6789 for payroll onboarding."
        res = scan_and_redact_text(text)

        assert res["pii_detected"] is True
        assert res["entity_counts"] == {"SSN": 1}
        assert res["total_entities"] == 1
        assert res["recommended_sovereign_tier"] == "air_gapped"
        assert res["redacted_text"] == "Applicant SSN is [REDACTED_SSN] for payroll onboarding."

    @pytest.mark.parametrize(
        "card",
        [
            "4532015112830366",      # 16-digit Visa (Luhn valid)
            "4532-0151-1283-0366",   # hyphenated
            "4532 0151 1283 0366",   # space-separated
            "378282246310005",       # 15-digit Amex (Luhn valid)
        ],
    )
    def test_luhn_valid_credit_card_detected(self, card: str) -> None:
        assert luhn_check(card) is True
        res = scan_and_redact_text(f"Charge card {card} immediately.")

        assert res["pii_detected"] is True
        assert res["entity_counts"] == {"CREDIT_CARD": 1}
        assert res["total_entities"] == 1
        assert res["recommended_sovereign_tier"] == "air_gapped"
        assert res["redacted_text"] == "Charge card [REDACTED_CREDIT_CARD] immediately."

    @pytest.mark.parametrize(
        "invalid_card",
        [
            "4532015112830367",      # wrong check digit
            "4532-0151-1283-0367",   # hyphenated invalid
            "1234 5678 9012 3456",   # classic invalid sequence
            "123456789012",          # only 12 digits (too short)
        ],
    )
    def test_luhn_invalid_credit_card_ignored(self, invalid_card: str) -> None:
        assert luhn_check(invalid_card) is False
        text = f"Reference tracking number {invalid_card} logged."
        res = scan_and_redact_text(text)

        assert res["pii_detected"] is False
        assert res["entity_counts"] == {}
        assert res["total_entities"] == 0
        assert res["recommended_sovereign_tier"] == "global"
        assert res["redacted_text"] == text

    @pytest.mark.parametrize(
        "mrn",
        [
            "MRN-123456",
            "mrn:9876543210",
            "MRN 65432178",
            "mrn1234567",
        ],
    )
    def test_mrn_clinical_phi_detection(self, mrn: str) -> None:
        res = scan_and_redact_text(f"Patient chart {mrn} ready for oncology review.")

        assert res["pii_detected"] is True
        assert res["entity_counts"] == {"MRN": 1}
        assert res["total_entities"] == 1
        assert res["recommended_sovereign_tier"] == "air_gapped"
        assert res["redacted_text"] == "Patient chart [REDACTED_MRN] ready for oncology review."

    @pytest.mark.parametrize(
        "api_key",
        [
            "sk-proj_AbCdEf1234567890_xyz",
            "sk-1234567890abcdef1234567890",
            "AKIAIOSFODNN7EXAMPLE",
        ],
    )
    def test_api_key_detection_and_redaction(self, api_key: str) -> None:
        res = scan_and_redact_text(f"Exported secret={api_key} in CI log.")

        assert res["pii_detected"] is True
        assert res["entity_counts"] == {"API_KEY": 1}
        assert res["total_entities"] == 1
        assert res["recommended_sovereign_tier"] == "air_gapped"
        assert res["redacted_text"] == "Exported secret=[REDACTED_API_KEY] in CI log."

    def test_email_detection_and_redaction(self) -> None:
        res = scan_and_redact_text("Send lab results to dr.jane.doe+icu@hospital.org today.")

        assert res["pii_detected"] is True
        assert res["entity_counts"] == {"EMAIL": 1}
        assert res["total_entities"] == 1
        assert res["recommended_sovereign_tier"] == "air_gapped"
        assert res["redacted_text"] == "Send lab results to [REDACTED_EMAIL] today."

    @pytest.mark.parametrize(
        "phone",
        [
            "555-123-4567",
            "(555) 123-4567",
            "+1-555-123-4567",
            "+44 20 7946 0958",
        ],
    )
    def test_phone_detection_and_redaction(self, phone: str) -> None:
        res = scan_and_redact_text(f"Callback number: {phone}.")

        assert res["pii_detected"] is True
        assert res["entity_counts"] == {"PHONE": 1}
        assert res["total_entities"] == 1
        assert res["recommended_sovereign_tier"] == "air_gapped"
        assert res["redacted_text"] == "Callback number: [REDACTED_PHONE]."

    def test_redact_false_preserves_original_text(self) -> None:
        text = "Patient MRN-445566 SSN 987-65-4321"
        res = scan_and_redact_text(text, redact=False)

        assert res["pii_detected"] is True
        assert res["entity_counts"] == {"MRN": 1, "SSN": 1}
        assert res["total_entities"] == 2
        assert res["recommended_sovereign_tier"] == "air_gapped"
        assert res["redacted_text"] == text

    def test_multi_entity_combined_redaction(self) -> None:
        text = (
            "Patient MRN-102938 (SSN 111-22-3333) email alice@clinic.org "
            "phone (415) 555-0199 card 4532-0151-1283-0366 key AKIAIOSFODNN7EXAMPLE"
        )
        res = scan_and_redact_text(text, redact=True)

        assert res["pii_detected"] is True
        assert res["total_entities"] == 6
        assert res["entity_counts"] == {
            "MRN": 1,
            "SSN": 1,
            "EMAIL": 1,
            "PHONE": 1,
            "CREDIT_CARD": 1,
            "API_KEY": 1,
        }
        assert res["redacted_text"] == (
            "Patient [REDACTED_MRN] (SSN [REDACTED_SSN]) email [REDACTED_EMAIL] "
            "phone [REDACTED_PHONE] card [REDACTED_CREDIT_CARD] key [REDACTED_API_KEY]"
        )


class TestInspectMessages:
    def test_auto_escalates_global_to_air_gapped_on_phi(self) -> None:
        messages = [
            {"role": "system", "content": "You are a clinical assistant."},
            {"role": "user", "content": "Review labs for MRN-887766 and email nurse@med.org."},
        ]
        res = inspect_messages(messages, requested_tier="global", redact=False)

        assert res["pii_detected"] is True
        assert res["entity_counts"] == {"MRN": 1, "EMAIL": 1}
        assert res["total_entities"] == 2
        assert res["requested_tier"] == "global"
        assert res["recommended_sovereign_tier"] == "air_gapped"
        assert res["effective_sovereign_tier"] == "air_gapped"
        assert res["auto_escalated"] is True
        # Unredacted by default
        assert res["messages"][1]["content"] == messages[1]["content"]

    def test_already_air_gapped_does_not_mark_auto_escalated(self) -> None:
        messages = [
            {"role": "user", "content": "SSN 123-45-6789 needs local enclave verification."},
        ]
        res = inspect_messages(messages, requested_tier="air_gapped", redact=False)

        assert res["pii_detected"] is True
        assert res["effective_sovereign_tier"] == "air_gapped"
        assert res["auto_escalated"] is False

    def test_clean_messages_preserve_requested_tier(self) -> None:
        messages = [
            {"role": "user", "content": "Explain KV-cache quantization in FP8."},
        ]
        res = inspect_messages(messages, requested_tier="global", redact=False)

        assert res["pii_detected"] is False
        assert res["total_entities"] == 0
        assert res["recommended_sovereign_tier"] == "global"
        assert res["effective_sovereign_tier"] == "global"
        assert res["auto_escalated"] is False

    def test_inspect_messages_with_redaction_does_not_mutate_input(self) -> None:
        original_content = "Key sk-live_9876543210abcdef1234 leaked."
        messages = [{"role": "user", "content": original_content}]

        res = inspect_messages(messages, requested_tier="global", redact=True)

        assert res["auto_escalated"] is True
        assert res["effective_sovereign_tier"] == "air_gapped"
        assert res["messages"][0]["content"] == "Key [REDACTED_API_KEY] leaked."
        # Original caller list remains untouched
        assert messages[0]["content"] == original_content

    def test_inspect_messages_structured_content_blocks(self) -> None:
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Patient MRN: 55443322"},
                    {"type": "text", "text": "No sensitive data here."},
                ],
            }
        ]
        res = inspect_messages(messages, requested_tier="regional", redact=True)

        assert res["pii_detected"] is True
        assert res["entity_counts"] == {"MRN": 1}
        assert res["effective_sovereign_tier"] == "air_gapped"
        assert res["auto_escalated"] is True
        assert res["messages"][0]["content"][0]["text"] == "Patient [REDACTED_MRN]"
