"""Centralized CSV loading and missing-value handling utilities for Synthea CSV-to-RDF conversion."""

from decimal import Decimal
from pathlib import Path
import warnings
import numpy as np
import pandas as pd


# Explicit string dtypes for medical codes, code systems, identifiers, text columns,
# and exact decimal/monetary/count columns so pandas never introduces binary
# floating-point precision loss or nullable-int float coercion during CSV ingestion.
SYNTHEA_CSV_DTYPES: dict[str, dict[str, type]] = {
    "allergies.csv": {
        "PATIENT": str,
        "ENCOUNTER": str,
        "CODE": str,
        "SYSTEM": str,
        "DESCRIPTION": str,
        "REACTION1": str,
        "REACTION2": str,
    },
    "careplans.csv": {
        "Id": str,
        "PATIENT": str,
        "ENCOUNTER": str,
        "CODE": str,
        "DESCRIPTION": str,
        "REASONCODE": str,
        "REASONDESCRIPTION": str,
    },
    "claims.csv": {
        "Id": str,
        "PATIENTID": str,
        "PROVIDERID": str,
        "DEPARTMENTID": str,
        "PATIENTDEPARTMENTID": str,
        "DIAGNOSIS1": str,
        "DIAGNOSIS2": str,
        "DIAGNOSIS3": str,
        "DIAGNOSIS4": str,
        "DIAGNOSIS5": str,
        "DIAGNOSIS6": str,
        "DIAGNOSIS7": str,
        "DIAGNOSIS8": str,
    },
    "claims_transactions.csv": {
        "ID": str,
        "CLAIMID": str,
        "CHARGEID": str,
        "PATIENTID": str,
        "TYPE": str,
        "PLACEOFSERVICE": str,
        "PROCEDURECODE": str,
        "PROVIDERID": str,
    },
    "conditions.csv": {
        "PATIENT": str,
        "ENCOUNTER": str,
        "SYSTEM": str,
        "CODE": str,
        "DESCRIPTION": str,
    },
    "devices.csv": {
        "PATIENT": str,
        "ENCOUNTER": str,
        "CODE": str,
        "DESCRIPTION": str,
        "UDI": str,
    },
    "encounters.csv": {
        "Id": str,
        "PATIENT": str,
        "ORGANIZATION": str,
        "PROVIDER": str,
        "PAYER": str,
        "ENCOUNTERCLASS": str,
        "CODE": str,
        "DESCRIPTION": str,
        "BASE_ENCOUNTER_COST": str,
        "TOTAL_CLAIM_COST": str,
        "PAYER_COVERAGE": str,
        "REASONCODE": str,
        "REASONDESCRIPTION": str,
    },
    "imaging_studies.csv": {
        "Id": str,
        "PATIENT": str,
        "ENCOUNTER": str,
        "SERIES_UID": str,
        "BODYSITE_CODE": str,
        "BODYSITE_DESCRIPTION": str,
        "MODALITY_CODE": str,
        "MODALITY_DESCRIPTION": str,
        "INSTANCE_UID": str,
        "SOP_CODE": str,
        "SOP_DESCRIPTION": str,
        "PROCEDURE_CODE": str,
    },
    "immunizations.csv": {
        "PATIENT": str,
        "ENCOUNTER": str,
        "CODE": str,
        "DESCRIPTION": str,
        "BASE_COST": str,
    },
    "medications.csv": {
        "PATIENT": str,
        "PAYER": str,
        "ENCOUNTER": str,
        "CODE": str,
        "DESCRIPTION": str,
        "BASE_COST": str,
        "PAYER_COVERAGE": str,
        "DISPENSES": str,
        "TOTALCOST": str,
        "REASONCODE": str,
        "REASONDESCRIPTION": str,
    },
    "observations.csv": {
        "PATIENT": str,
        "ENCOUNTER": str,
        "CODE": str,
        "DESCRIPTION": str,
        "VALUE": str,
        "TYPE": str,
    },
    "organizations.csv": {
        "Id": str,
        "NAME": str,
        "ADDRESS": str,
        "CITY": str,
        "ZIP": str,
        "REVENUE": str,
        "UTILIZATION": str,
        "NPI": str,
    },
    "patients.csv": {
        "Id": str,
        "SSN": str,
        "FIRST": str,
        "LAST": str,
        "RACE": str,
        "ETHNICITY": str,
        "GENDER": str,
        "BIRTHPLACE": str,
        "ADDRESS": str,
        "CITY": str,
        "STATE": str,
        "FIPS": str,
        "ZIP": str,
        "HEALTHCARE_EXPENSES": str,
        "HEALTHCARE_COVERAGE": str,
        "INCOME": str,
    },
    "payer_transitions.csv": {
        "PATIENT": str,
        "PAYER": str,
        "MEMBERID": str,
        "SECONDARY_PAYER": str,
    },
    "payers.csv": {
        "Id": str,
        "NAME": str,
        "ZIP": str,
        "AMOUNT_COVERED": str,
        "AMOUNT_UNCOVERED": str,
        "REVENUE": str,
        "COVERED_ENCOUNTERS": str,
        "UNCOVERED_ENCOUNTERS": str,
        "COVERED_MEDICATIONS": str,
        "UNCOVERED_MEDICATIONS": str,
        "COVERED_PROCEDURES": str,
        "UNCOVERED_PROCEDURES": str,
        "COVERED_IMMUNIZATIONS": str,
        "UNCOVERED_IMMUNIZATIONS": str,
        "UNIQUE_CUSTOMERS": str,
        "QOLS_AVG": str,
        "MEMBER_MONTHS": str,
    },
    "procedures.csv": {
        "PATIENT": str,
        "ENCOUNTER": str,
        "SYSTEM": str,
        "CODE": str,
        "DESCRIPTION": str,
        "BASE_COST": str,
        "REASONCODE": str,
        "REASONDESCRIPTION": str,
    },
    "providers.csv": {
        "Id": str,
        "ORGANIZATION": str,
        "NAME": str,
        "GENDER": str,
        "SPECIALITY": str,
        "ADDRESS": str,
        "CITY": str,
        "ZIP": str,
        "ENCOUNTERS": str,
        "PROCEDURES": str,
        "NPI": str,
    },
    "supplies.csv": {
        "PATIENT": str,
        "ENCOUNTER": str,
        "CODE": str,
        "DESCRIPTION": str,
        "QUANTITY": str,
    },
}

# Pandas stringified missing-value artifacts that should be treated as missing.
# Legitimate domain strings such as "Unknown", "NA", or "None" are NOT included here.
_MISSING_STRING_ARTIFACTS = frozenset({"nan", "<na>"})


def get_csv_dtypes(filename: str) -> dict[str, type] | None:
    """Return the explicit column dtype mapping for a Synthea CSV filename."""
    return SYNTHEA_CSV_DTYPES.get(Path(filename).name)


def read_synthea_csv(
    csv_path: str | Path,
    *,
    filename: str | None = None,
    nrows: int | None = None,
) -> pd.DataFrame:
    """Load a Synthea CSV file while preserving medical codes and identifiers as strings.

    Disables pandas' default NA string recognition (e.g., ``"NA"``, ``"None"``, ``"n/a"``)
    and treats only empty CSV fields (``""``) as missing values, matching Synthea's
    ``CSVExporter`` output semantics.
    """
    path = Path(csv_path)
    target_name = filename or path.name
    dtypes = get_csv_dtypes(target_name)
    return pd.read_csv(
        path,
        dtype=dtypes,
        nrows=nrows,
        keep_default_na=False,
        na_values=[""],
    )


def is_missing(value) -> bool:
    """Return True if *value* represents a missing value, False for any valid value.

    Treats ``None``, ``pandas.NA``, ``numpy.nan``, ``float('nan')``, ``pandas.NaT``,
    empty strings, whitespace-only strings, and pandas stringified missing-value
    artifacts (``"nan"``, ``"<NA>"``) as missing.

    Preserves valid values including ``0``, ``0.0``, ``"0"``, ``False``,
    ``"Unknown"``, ``"NA"``, and ``"None"`` (as non-null strings).
    """
    if value is None:
        return True
    if isinstance(value, str):
        stripped = value.strip()
        return not stripped or stripped.lower() in _MISSING_STRING_ARTIFACTS
    if isinstance(value, (bool, np.bool_)):
        return False
    try:
        na_result = pd.isna(value)
    except (TypeError, ValueError):
        return False
    if isinstance(na_result, (bool, np.bool_)):
        return bool(na_result)
    return False


def normalize_string(value) -> str | None:
    """Return a preserved string value, or None if *value* is missing.

    Preserves string values verbatim (after stripping surrounding whitespace),
    never converting string codes to integers or floats and never stripping
    ``.0`` from strings. For manually constructed DataFrames where pandas
    inferred a float for an integer-valued code (e.g., ``609328004.0``),
    converts whole-number floats cleanly to integer strings.
    """
    if is_missing(value):
        return None
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (bool, np.bool_)):
        return str(bool(value))
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    if isinstance(value, (float, np.floating)):
        if value.is_integer():
            return str(int(value))
        return str(value)
    text = str(value).strip()
    if not text or text.lower() in _MISSING_STRING_ARTIFACTS:
        return None
    return text


def normalize_code(value) -> str | None:
    """Return a preserved lexical medical code string, or None if missing."""
    return normalize_string(value)


def normalize_integer(value) -> str | None:
    """Return an integer string representation, or None if missing or boolean."""
    if is_missing(value):
        return None
    if isinstance(value, (bool, np.bool_)):
        return None
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    if isinstance(value, (float, np.floating)):
        if value.is_integer():
            return str(int(value))
        return str(value)
    text = str(value).strip()
    if not text or text.lower() in _MISSING_STRING_ARTIFACTS:
        return None
    return text


def normalize_decimal(value) -> str | None:
    """Return an exact decimal string representation, or None if missing or boolean.

    Preserves string lexical representations verbatim (without passing through
    binary float) so ``decimalLiteral`` can parse exact CSV values.
    """
    if is_missing(value):
        return None
    if isinstance(value, (bool, np.bool_)):
        return None
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped or stripped.lower() in _MISSING_STRING_ARTIFACTS:
            return None
        return stripped
    if isinstance(value, Decimal):
        if value.is_nan():
            return None
        return str(value)
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    if isinstance(value, (float, np.floating)):
        return str(float(value))
    text = str(value).strip()
    if not text or text.lower() in _MISSING_STRING_ARTIFACTS:
        return None
    return text


def normalize_float(value) -> str | None:
    """Return a floating-point string representation, or None if missing or boolean."""
    if is_missing(value):
        return None
    if isinstance(value, (bool, np.bool_)):
        return None
    if isinstance(value, (int, np.integer, float, np.floating)):
        return str(value)
    text = str(value).strip()
    if not text or text.lower() in _MISSING_STRING_ARTIFACTS:
        return None
    return text


def add_optional_literal(
    graph,
    subject,
    predicate,
    value,
    literal_fn,
    *,
    normalizer=normalize_string,
) -> bool:
    """Add an RDF literal triple if *value* is present; omit silently if missing."""
    normalized = normalizer(value)
    if normalized is None:
        return False
    graph.add((subject, predicate, literal_fn(normalized)))
    return True


def add_required_literal(
    graph,
    subject,
    predicate,
    value,
    literal_fn,
    *,
    resource_name: str,
    field_name: str,
    row_index,
    normalizer=normalize_string,
    stacklevel: int = 3,
) -> bool:
    """Add a required RDF literal triple, or emit a warning and omit it if missing.

    Omitting the missing required property ensures no placeholder literal is written
    and allows SHACL validation to flag the missing required property.
    """
    normalized = normalizer(value)
    if normalized is None:
        warnings.warn(
            f"Missing required {field_name} value for {resource_name} row {row_index}.",
            UserWarning,
            stacklevel=stacklevel,
        )
        return False
    graph.add((subject, predicate, literal_fn(normalized)))
    return True


def get_required_id(
    value,
    *,
    resource_name: str,
    field_name: str,
    row_index,
    raise_on_missing: bool = False,
    stacklevel: int = 3,
) -> str | None:
    """Extract a required identifier string without generating placeholder IRIs.

    If *raise_on_missing* is True (e.g., for a primary subject identifier), raises
    ``ValueError``. Otherwise emits a ``UserWarning`` and returns ``None`` so the
    caller can omit the corresponding triples and let SHACL detect the omission.
    """
    normalized = normalize_string(value)
    if normalized is None:
        message = (
            f"Missing required {field_name} value for {resource_name} row {row_index}."
        )
        if raise_on_missing:
            raise ValueError(message)
        warnings.warn(message, UserWarning, stacklevel=stacklevel)
        return None
    return normalized
