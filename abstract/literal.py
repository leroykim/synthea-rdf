from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
import math
import re
import pandas as pd
from rdflib import Literal
from rdflib.namespace import RDF, XSD
from abstract.namespace import SYN

_MISSING_STRING_ARTIFACTS = frozenset({"nan", "<na>"})
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ISO_TZ_RE = re.compile(r"(Z|z|[+-]\d{2}:\d{2})$")


def _require_non_missing(value, literal_name: str):
    """Validate that *value* is not missing before constructing an RDF Literal.

    Rejects ``None``, ``NaN``/``pd.NA``/``pd.NaT``, empty/whitespace-only strings,
    and pandas stringified missing artifacts (``"nan"``, ``"<NA>"``).
    Preserves valid values such as ``0``, ``0.0``, ``"0"``, and ``False``.
    """
    if value is None:
        raise ValueError(f"Cannot build {literal_name} from missing value: None")
    if isinstance(value, str):
        if not value.strip() or value.strip().lower() in _MISSING_STRING_ARTIFACTS:
            raise ValueError(
                f"Cannot build {literal_name} from missing or blank value: {value!r}"
            )
        return value
    if isinstance(value, bool):
        return value
    if isinstance(value, Decimal):
        if value.is_nan():
            raise ValueError(f"Cannot build {literal_name} from missing value: Decimal('NaN')")
        return value
    if isinstance(value, float) and math.isnan(value):
        raise ValueError(f"Cannot build {literal_name} from missing value: NaN")
    try:
        na_check = pd.isna(value)
    except (TypeError, ValueError):
        na_check = False
    if isinstance(na_check, bool) and na_check:
        raise ValueError(f"Cannot build {literal_name} from missing value: {value!r}")
    if hasattr(na_check, "item") and bool(na_check):
        raise ValueError(f"Cannot build {literal_name} from missing value: {value!r}")
    return value


def _require_string_value(value, literal_name: str) -> str:
    """Validate *value* is non-missing and return its string lexical form."""
    validated = _require_non_missing(value, literal_name)
    if isinstance(validated, str):
        return validated
    return str(validated)


def _format_utc_datetime(dt: datetime) -> str:
    """Format a timezone-aware datetime normalized to UTC with trailing ``Z``."""
    dt_utc = dt.astimezone(timezone.utc)
    base = dt_utc.strftime("%Y-%m-%dT%H:%M:%S")
    if dt_utc.microsecond:
        frac = f"{dt_utc.microsecond:06d}".rstrip("0")
        return f"{base}.{frac}Z"
    return f"{base}Z"


# Synthea Literals
def dateLiteral(value):
    """Build an ``xsd:date`` literal from a calendar date without time or timezone."""
    validated = _require_non_missing(value, "dateLiteral")
    if isinstance(validated, datetime):
        raise ValueError(
            f"dateLiteral expects a date-only value, not datetime: {validated!r}"
        )
    if isinstance(validated, date):
        return Literal(validated.isoformat(), datatype=XSD.date)
    text = str(validated).strip()
    if not _ISO_DATE_RE.fullmatch(text):
        raise ValueError(
            f"Invalid calendar date format for dateLiteral (expected YYYY-MM-DD): {value!r}"
        )
    try:
        parsed = date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"Invalid calendar date for dateLiteral: {value!r}") from exc
    return Literal(parsed.isoformat(), datatype=XSD.date)


def dateTimeLiteral(value):
    """Build a timezone-aware ``xsd:dateTime`` literal normalized to UTC.

    Timezone-aware ``xsd:dateTime`` is used instead of ``xsd:dateTimeStamp`` for
    full interoperability with RDFLib 7.6.0 (native Python ``datetime`` mapping
    and SPARQL temporal comparisons) and pySHACL 0.40.2 (``sh:lessThanOrEquals``),
    paired with explicit SHACL timezone pattern validation.
    """
    validated = _require_non_missing(value, "dateTimeLiteral")
    if isinstance(validated, datetime):
        if validated.tzinfo is None or validated.utcoffset() is None:
            raise ValueError(
                f"dateTimeLiteral requires a timezone-aware datetime: {validated!r}"
            )
        return Literal(_format_utc_datetime(validated), datatype=XSD.dateTime)
    if isinstance(validated, date):
        raise ValueError(
            f"dateTimeLiteral expects a timezone-aware datetime, not date: {validated!r}"
        )
    text = str(validated).strip()
    if "T" not in text and "t" not in text:
        raise ValueError(
            f"Invalid ISO-8601 timestamp for dateTimeLiteral (missing time component): {value!r}"
        )
    if not _ISO_TZ_RE.search(text):
        raise ValueError(
            f"Timezone-naive timestamp rejected by dateTimeLiteral: {value!r}"
        )
    iso_text = text[:-1] + "+00:00" if text[-1] in ("Z", "z") else text
    try:
        parsed = datetime.fromisoformat(iso_text)
    except ValueError as exc:
        raise ValueError(
            f"Invalid ISO-8601 timestamp for dateTimeLiteral: {value!r}"
        ) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(
            f"Timezone-naive timestamp rejected by dateTimeLiteral: {value!r}"
        )
    return Literal(_format_utc_datetime(parsed), datatype=XSD.dateTime)


def decimalLiteral(value):
    """Build an exact ``xsd:decimal`` literal preserving numerical precision.

    Rejects missing values, booleans, ``NaN``, and ``Infinity``. Converts valid
    scientific notation into an exact fixed-point ``xsd:decimal`` lexical form
    without binary floating-point rounding.
    """
    validated = _require_non_missing(value, "decimalLiteral")
    if isinstance(validated, bool):
        raise ValueError(f"Cannot build decimalLiteral from boolean: {validated!r}")
    if isinstance(validated, Decimal):
        dec = validated
    elif isinstance(validated, int):
        dec = Decimal(validated)
    elif isinstance(validated, float):
        if not math.isfinite(validated):
            raise ValueError(
                f"Cannot build decimalLiteral from non-finite float: {validated!r}"
            )
        dec = Decimal(str(validated))
    else:
        text = str(validated).strip()
        try:
            dec = Decimal(text)
        except InvalidOperation as exc:
            raise ValueError(
                f"Invalid decimal representation for decimalLiteral: {value!r}"
            ) from exc
    if not dec.is_finite():
        raise ValueError(
            f"Non-finite decimal rejected by decimalLiteral: {value!r}"
        )
    lexical = format(dec, "f")
    return Literal(lexical, datatype=XSD.decimal)


def integerLiteral(value):
    """Build an ``xsd:integer`` literal without silently truncating fractional values.

    Accepts exact integers and mathematically integral decimal/float values (e.g.,
    ``3`` or ``3.0``), while rejecting fractional values (e.g., ``3.5``), booleans,
    ``NaN``, and ``Infinity``.
    """
    validated = _require_non_missing(value, "integerLiteral")
    if isinstance(validated, bool):
        raise ValueError(f"Cannot build integerLiteral from boolean: {validated!r}")
    if isinstance(validated, int):
        return Literal(str(validated), datatype=XSD.integer)
    if isinstance(validated, float):
        if not math.isfinite(validated):
            raise ValueError(
                f"Cannot build integerLiteral from non-finite float: {validated!r}"
            )
        if not validated.is_integer():
            raise ValueError(
                f"Fractional value rejected by integerLiteral: {validated!r}"
            )
        return Literal(str(int(validated)), datatype=XSD.integer)
    if isinstance(validated, Decimal):
        dec = validated
    else:
        text = str(validated).strip()
        try:
            dec = Decimal(text)
        except InvalidOperation as exc:
            raise ValueError(
                f"Invalid integer representation for integerLiteral: {value!r}"
            ) from exc
    if not dec.is_finite():
        raise ValueError(
            f"Non-finite value rejected by integerLiteral: {value!r}"
        )
    if dec != dec.to_integral_value():
        raise ValueError(
            f"Fractional value rejected by integerLiteral: {value!r}"
        )
    return Literal(str(int(dec)), datatype=XSD.integer)


def dicomDcmLiteral(string):
    return Literal(
        _require_string_value(string, "dicomDcmLiteral"),
        datatype=SYN["dicom:DICOM-DCM"],
    )


def dicomSopLiteral(string):
    return Literal(
        _require_string_value(string, "dicomSopLiteral"),
        datatype=SYN["dicom:DICOM-SOP"],
    )


def dicomUidLiteral(string):
    return Literal(
        _require_string_value(string, "dicomUidLiteral"),
        datatype=SYN["dicom:UID"],
    )


def fdaUdiLiteral(string):
    return Literal(
        _require_string_value(string, "fdaUdiLiteral"),
        datatype=SYN["fda:UDI"],
    )


def floatLiteral(string):
    return Literal(_require_string_value(string, "floatLiteral"), datatype=XSD.float)


def hl7CvxLiteral(string):
    return Literal(
        _require_string_value(string, "hl7CvxLiteral"),
        datatype=SYN["hl7:CVX"],
    )


def loincLiteral(string):
    return Literal(
        _require_string_value(string, "loincLiteral"),
        datatype=SYN["loinc:LOINC"],
    )


def plainLiteral(string):
    return Literal(
        _require_string_value(string, "plainLiteral"),
        datatype=RDF.PlainLiteral,
    )


def snomedCtLiteral(string):
    return Literal(
        _require_string_value(string, "snomedCtLiteral"),
        datatype=SYN["snomed:SNOMED-CT"],
    )


def umlsRxnormLiteral(string):
    return Literal(
        _require_string_value(string, "umlsRxnormLiteral"),
        datatype=SYN["umls:RxNorm"],
    )


def urnUuidLiteral(string):
    # https://rdflib.readthedocs.io/en/stable/apidocs/rdflib.namespace.html#rdflib.namespace.Namespace
    return Literal(
        _require_string_value(string, "urnUuidLiteral"),
        datatype=SYN["urn:uuid"],
    )
