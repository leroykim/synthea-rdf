from datetime import datetime
import math
import pandas as pd
from rdflib import Literal
from rdflib.namespace import RDF, XSD
from abstract.namespace import SYN

_MISSING_STRING_ARTIFACTS = frozenset({"nan", "<na>"})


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


# Synthea Literals
def dateLiteral(date):
    value = _require_string_value(date, "dateLiteral")
    return Literal(datetime.strptime(value, "%Y-%m-%d"), datatype=XSD.dateTime)


def dateTimeLiteral(date):
    value = _require_string_value(date, "dateTimeLiteral")
    return Literal(datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ"), datatype=XSD.dateTime)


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


def integerLiteral(string):
    return Literal(_require_string_value(string, "integerLiteral"), datatype=XSD.int)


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
