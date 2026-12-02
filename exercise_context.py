"""Evidence-aware exercise metadata; extraction date is not accounting period."""
from __future__ import annotations

import datetime as dt
import re

# Keep the existing extraction-series horizon as a configurable compatibility
# default; this is not the exercise used in financial comparisons.
DEFAULT_SERIES_START = "2026-01-01"
MIN_HISTORY_DATE = dt.date(2024, 1, 1)
YEAR = re.compile(r"\b(20\d{2})\b")
PERIOD = re.compile(
    r"(?<![A-Za-z0-9/])(?:JAN|FEV|MAR|ABR|MAI|JUN|JUL|AGO|SET|OUT|NOV|DEZ|00[0-9]|01[0-4]|0[1-9]|1[0-2])/(20\d{2})(?!\d)",
    re.I,
)


def series_start_date(value=None):
    try:
        parsed = dt.date.fromisoformat(value or DEFAULT_SERIES_START)
    except (TypeError, ValueError) as error:
        raise ValueError("SERIES_START_DATE must be a valid ISO date (YYYY-MM-DD)") from error
    if parsed < MIN_HISTORY_DATE:
        raise ValueError("SERIES_START_DATE cannot precede 2024-01-01")
    return parsed


def exercise_reference(title, report_date, columns=()):
    title_years = {int(year) for year in YEAR.findall(str(title or ""))}
    period_years = {int(match.group(1)) for column in columns or ()
                    for match in PERIOD.finditer(str(column))}
    evidence = sorted(title_years | period_years)
    result = {"year": None, "status": "unconfirmed", "source": "report_date_only",
              "evidence_years": evidence, "report_date_year": report_date.year}
    if len(evidence) > 1:
        return {**result, "status": "ambiguous", "source": "multiple_or_conflicting_years"}
    if len(evidence) == 1:
        source = "title_and_column_periods" if title_years and period_years else "title" if title_years else "column_periods"
        return {**result, "year": evidence[0], "status": "indicated", "source": source}
    return result


def exercise_fields(title, report_date, columns=()):
    reference = exercise_reference(title, report_date, columns)
    # Retain the legacy extraction-year fallback for consumers that need an
    # exercise field, but expose the lack of evidence explicitly.
    year = reference["year"] if reference["status"] == "indicated" else None if reference["status"] == "ambiguous" else report_date.year
    return {"exercicio": year, "exercise_reference": reference}
