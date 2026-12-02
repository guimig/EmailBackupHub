"""Conservative public-artifact masking. Never log the original identifiers.

This module recognizes valid formatted CPF anywhere, unformatted CPF only with
an explicit label, and numeric SIAPE only with an explicit SIAPE label. It does
not infer identifiers from generic account/document numbers or claim to detect
all personal data. It does not rewrite Git history or existing source files.
"""
import re

FORMATTED_CPF = re.compile(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)")
LABELED_CPF = re.compile(r"(?i)(\bCPF(?:\s*n[º°o.]?)?\s*[:#=.-]?\s*)(\d{11})(?!\d)")
LABELED_SIAPE = re.compile(r"(?i)(\bSIAPE(?:\s*n[º°o.]?)?\s*[:#=.-]?\s*)(\d{6,9})(?!\d)")


def valid_cpf(value):
    digits = re.sub(r"\D", "", value)
    if len(digits) != 11 or len(set(digits)) == 1:
        return False
    for size in (9, 10):
        total = sum(int(digits[i]) * (size + 1 - i) for i in range(size))
        digit = (total * 10) % 11
        if (0 if digit == 10 else digit) != int(digits[size]):
            return False
    return True


def masked_cpf(value):
    digits = re.sub(r"\D", "", value)
    return f"***.{digits[3:6]}.{digits[6:9]}-**"


def identifier_counts(text):
    """Return counts only; do not return matched values or original text."""
    return {
        "formatted_cpf": sum(valid_cpf(m.group()) for m in FORMATTED_CPF.finditer(text)),
        "labeled_cpf": sum(valid_cpf(m.group(2)) for m in LABELED_CPF.finditer(text)),
        "labeled_siape": sum(1 for _ in LABELED_SIAPE.finditer(text)),
    }


def mask_personal_identifiers(text):
    if not isinstance(text, str):
        return text
    text = FORMATTED_CPF.sub(lambda m: masked_cpf(m.group()) if valid_cpf(m.group()) else m.group(), text)
    text = LABELED_CPF.sub(lambda m: m.group(1) + masked_cpf(m.group(2)) if valid_cpf(m.group(2)) else m.group(), text)
    return LABELED_SIAPE.sub(lambda m: m.group(1) + "*" * (len(m.group(2)) - 3) + m.group(2)[-3:], text)


def redact_public_value(value):
    """Copy a generated payload, preserving numeric types and financial keys.

    Source UID fields are kept with null for compatibility; they are not needed
    for the public financial report. Existing source/cache history is not purged.
    """
    if isinstance(value, str):
        return mask_personal_identifiers(value)
    if isinstance(value, list):
        return [redact_public_value(item) for item in value]
    if isinstance(value, dict):
        return {key: None if key == "fonte_email_uid" else redact_public_value(item)
                for key, item in value.items()}
    return value
