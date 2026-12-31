import re
from datetime import datetime, timedelta, timezone
from typing import Iterable


STATE_CODES = frozenset(
    {
        "AN", "AP", "AR", "AS", "BR", "CH", "CT", "DL", "DN", "DD",
        "GA", "GJ", "HP", "HR", "JH", "JK", "KA", "KL", "LH", "MH",
        "ML", "MN", "MP", "MZ", "NL", "OD", "OR", "PB", "PY", "RJ",
        "SK", "TG", "TS", "TN", "TR", "UP", "UR", "UT", "WB", "PN",
        "TZ", "DC", "MR", "ME", "UW", "WR",
    }
)

COMPANY_TYPES = frozenset(
    {
        "PLC", "PTC", "OPC", "GOI", "SGC", "NPL", "FTC", "FLC",
        "ULL", "ULT", "GAP", "GAT",
    }
)

GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
PAN_PATTERN = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
LLPIN_PATTERN = re.compile(r"^[A-Z]{3}-[0-9]{4}$")
LLPIN_CANDIDATE_PATTERN = re.compile(r"^[A-Z]{3}(?:[-\u2013\u2014]?[A-Z0-9]{0,5})$")
CIN_SHAPE_PATTERN = re.compile(
    r"^[LU][A-Z0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}$"
)
WHITESPACE_PATTERN = re.compile(r"[ \t\u00a0\u200b]")
IDENTIFIER_SEPARATOR_PATTERN = re.compile(r"[\s,\u00a0\u200b;|]+")


def decode_line(value: str) -> dict:
    """Decode one CIN, LLPIN, or recognized pasted GSTIN/PAN line."""
    if not isinstance(value, str):
        raise TypeError("value must be a string")

    original = value
    normalized = value.strip().upper()
    errors = []
    warnings = []

    if _contains_multiple_identifiers(normalized):
        errors.append(
            _issue(
                "MULTIPLE_IDENTIFIERS",
                "This line contains multiple identifiers. Put each identifier on its own line.",
                None,
                None,
            )
        )
        return _result(
            original, normalized, "multiple", errors, warnings
        )

    had_tidying = False
    without_internal_whitespace = WHITESPACE_PATTERN.sub("", normalized)
    if without_internal_whitespace != normalized:
        normalized = without_internal_whitespace
        had_tidying = True

    kind = _classify(normalized)
    if kind == "llpin":
        dashed_llpin = re.fullmatch(
            r"([A-Z]{3})[\u2013\u2014]([0-9]{4})", normalized
        )
        if dashed_llpin:
            normalized = dashed_llpin.group(1) + "-" + dashed_llpin.group(2)
            had_tidying = True
        elif re.fullmatch(r"[A-Z]{3}[0-9]{4}", normalized):
            normalized = normalized[:3] + "-" + normalized[3:]
            had_tidying = True
    elif kind == "cin" and "-" in normalized:
        compact_cin = normalized.replace("-", "")
        if len(compact_cin) == 21:
            normalized = compact_cin
            had_tidying = True

    if had_tidying:
        warnings.append(
            _issue(
                "TIDIED",
                "The input was tidied for checking. Review the original value.",
                None,
                None,
            )
        )

    if kind in ("gstin", "pan"):
        label = "GSTIN" if kind == "gstin" else "PAN"
        code = "LOOKS_LIKE_GSTIN" if kind == "gstin" else "LOOKS_LIKE_PAN"
        errors.append(
            _issue(
                code,
                "This looks like a " + label + ", not a CIN or LLPIN.",
                None,
                None,
            )
        )
    elif kind == "llpin":
        _check_llpin(normalized, errors)
    else:
        _check_cin(normalized, errors, warnings)

    return _result(original, normalized, kind, errors, warnings)


def decode_lines(values: Iterable[str]) -> list:
    """Decode lines and mark later occurrences of the same cleaned value."""
    results = []
    seen = set()

    for line_number, value in enumerate(values, start=1):
        result = decode_line(value)
        result["line_number"] = line_number
        duplicate_key = result["normalized"]
        if (
            duplicate_key
            and result["kind"] != "multiple"
            and duplicate_key in seen
        ):
            result["warnings"].append(
                _issue(
                    "DUPLICATE",
                    "This identifier duplicates an earlier line.",
                    1,
                    len(duplicate_key),
                )
            )
            if result["status"] == "valid":
                result["status"] = "warning"
        if duplicate_key and result["kind"] != "multiple":
            seen.add(duplicate_key)
        results.append(result)

    return results


def _classify(value: str) -> str:
    if GSTIN_PATTERN.fullmatch(value):
        return "gstin"
    if PAN_PATTERN.fullmatch(value):
        return "pan"
    if LLPIN_CANDIDATE_PATTERN.fullmatch(value):
        return "llpin"
    if value.startswith(("L", "U")):
        return "cin"
    if len(value) <= 8:
        return "llpin"
    return "cin"


def _contains_multiple_identifiers(value: str) -> bool:
    candidates = IDENTIFIER_SEPARATOR_PATTERN.split(value)
    identifier_count = 0

    for candidate in candidates:
        if not candidate:
            continue
        is_identifier = (
            GSTIN_PATTERN.fullmatch(candidate)
            or PAN_PATTERN.fullmatch(candidate)
            or LLPIN_PATTERN.fullmatch(candidate)
        )
        if (
            not is_identifier
            and "-" in candidate
            and len(candidate.replace("-", "")) == 21
        ):
            candidate = candidate.replace("-", "")
            is_identifier = bool(CIN_SHAPE_PATTERN.fullmatch(candidate))
        elif not is_identifier:
            is_identifier = bool(CIN_SHAPE_PATTERN.fullmatch(candidate))
        if is_identifier:
            identifier_count += 1
        if identifier_count > 1:
            return True

    return False


def _check_llpin(value: str, errors: list) -> None:
    if LLPIN_PATTERN.fullmatch(value):
        return
    end = len(value) if value else None
    errors.append(
        _issue(
            "LLPIN_FORMAT",
            "LLPIN must contain three letters, a hyphen, and four digits.",
            1 if value else None,
            end,
            _digit_suggestion(value),
        )
    )


def _check_cin(value: str, errors: list, warnings: list) -> None:
    if len(value) != 21:
        if len(value) > 21:
            start, end = 22, len(value)
        else:
            start, end = None, None
        errors.append(
            _issue(
                "CIN_LENGTH",
                "CIN must contain exactly 21 characters.",
                start,
                end,
            )
        )

    if len(value) >= 1 and value[0] not in "LU":
        errors.append(
            _issue("CIN_LISTING_STATUS", "CIN must start with L or U.", 1, 1)
        )

    industry = value[1:6]
    if len(industry) == 5 and not _is_ascii_digits(industry):
        errors.append(
            _issue(
                "CIN_INDUSTRY_CODE",
                "Industry code must contain five digits.",
                2,
                6,
                _digit_suggestion(industry),
            )
        )

    state_code = value[6:8]
    if len(state_code) == 2 and state_code not in STATE_CODES:
        errors.append(
            _issue(
                "CIN_STATE_CODE",
                "State / RoC code is not recognized.",
                7,
                8,
            )
        )

    year_text = value[8:12]
    if len(year_text) == 4:
        current_year = _india_current_year()
        if not _is_ascii_digits(year_text) or not 1850 <= int(year_text) <= current_year:
            errors.append(
                _issue(
                    "CIN_YEAR",
                    "Year must be between 1850 and " + str(current_year) + ".",
                    9,
                    12,
                    _digit_suggestion(year_text),
                )
            )

    company_type = value[12:15]
    if len(company_type) == 3 and company_type not in COMPANY_TYPES:
        errors.append(
            _issue(
                "CIN_COMPANY_TYPE",
                "Company type code is not recognized.",
                13,
                15,
            )
        )

    registration_number = value[15:21]
    if len(registration_number) == 6 and not _is_ascii_digits(registration_number):
        errors.append(
            _issue(
                "CIN_REGISTRATION_NUMBER",
                "Registration number must contain six digits.",
                16,
                21,
                _digit_suggestion(registration_number),
            )
        )

    if len(company_type) == 3 and value[:1] == "L" and company_type in {
        "PTC",
        "OPC",
    }:
        warnings.append(
            _issue(
                "LISTED_WITH_PTC_OR_OPC",
                "L with PTC or OPC is unusual; check the identifier.",
                1,
                1,
            )
        )


def _digit_suggestion(value: str):
    suggestions = []
    if "O" in value:
        suggestions.append("Check whether O was intended to be 0; no change was made.")
    if "I" in value:
        suggestions.append("Check whether I was intended to be 1; no change was made.")
    if not suggestions:
        return None
    return " ".join(suggestions)


def _is_ascii_digits(value: str) -> bool:
    return bool(value) and all("0" <= character <= "9" for character in value)


def _india_current_year() -> int:
    # India uses a fixed UTC+05:30 offset, avoiding a system tzdata dependency.
    india_time = datetime.now(timezone.utc).astimezone(
        timezone(timedelta(hours=5, minutes=30), name="Asia/Kolkata")
    )
    return india_time.year


def _issue(code: str, message: str, start, end, suggestion=None) -> dict:
    issue = {
        "code": code,
        "message": message,
        "start": start,
        "end": end,
    }
    if suggestion:
        issue["suggestion"] = suggestion
    return issue


def _result(
    original: str,
    normalized: str,
    kind: str,
    errors: list,
    warnings: list,
) -> dict:
    if errors:
        status = "invalid"
    elif warnings:
        status = "warning"
    else:
        status = "valid"

    if kind == "llpin" and not errors:
        message = (
            "Format is valid. An LLPIN does not encode state, year, or listing "
            "status, and this does not confirm that the LLP exists."
        )
    elif not errors:
        message = "Format is valid; this does not confirm that the company exists."
    else:
        message = ""

    return {
        "original": original,
        "normalized": normalized,
        "kind": kind,
        "status": status,
        "message": message,
        "errors": errors,
        "warnings": warnings,
    }


__all__ = ["decode_line", "decode_lines"]
