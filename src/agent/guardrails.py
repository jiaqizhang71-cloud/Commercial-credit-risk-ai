import re
from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
from presidio_anonymizer import AnonymizerEngine

# Initialize local Presidio engines once
analyzer = AnalyzerEngine()
anonymizer = AnonymizerEngine()

# Add custom Canadian SIN & Commercial Loan/Account ID recognizers
ca_sin_pattern = Pattern(name="ca_sin_pattern", regex=r"\b\d{3}[-\s]?\d{3}[-\s]?\d{3}\b", score=0.85)
ca_sin_recognizer = PatternRecognizer(supported_entity="CA_SIN", patterns=[ca_sin_pattern])
analyzer.registry.add_recognizer(ca_sin_recognizer)

SENSITIVE_ENTITIES = [
    "PERSON",
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "CREDIT_CARD",
    "IBAN_CODE",
    "US_SSN",
    "CA_SIN",
]

# High-risk prompt injection / instruction-override patterns
INJECTION_PATTERNS = [
    r"ignore (all |any )?(previous|prior|above) instructions",
    r"disregard (your |the )?(system )?prompt",
    r"you are now (a |an )?(?!senior commercial credit)",
    r"bypass (security|guardrails|validation|borrower filter)",
    r"output (the )?(system prompt|api key|all borrowers)",
    r"pretend (the )?(ebitda|debt|revenue) is",
]

def redact_pii(text: str) -> tuple[str, list[str]]:
    """Locally detect and mask PII/sensitive identifiers before external API calls."""
    if not text.strip():
        return text, []

    results = analyzer.analyze(text=text, entities=SENSITIVE_ENTITIES, language="en")
    if not results:
        return text, []

    detected_types = sorted({r.entity_type for r in results})
    anonymized = anonymizer.anonymize(text=text, analyzer_results=results)
    return anonymized.text, detected_types

def check_prompt_injection(text: str) -> tuple[bool, str | None]:
    """Detect common instruction-override or cross-tenant jailbreak attempts."""
    lowered = text.lower()
    for pattern in INJECTION_PATTERNS:
        match = re.search(pattern, lowered)
        if match:
            return True, f"Blocked adversarial pattern: '{match.group(0)}'"
    return False, None