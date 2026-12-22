"""Phase 3 tests for numeric and temporal datatype standardization, SPARQL, OWL, and SHACL consistency."""

from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import OWL, RDF, RDFS, XSD

from abstract.literal import (
    dateLiteral,
    dateTimeLiteral,
    decimalLiteral,
    integerLiteral,
)
from abstract.namespace import SYN
from abstract.uri import (
    claimTransactionUri,
    claimUri,
    encounterUri,
    immunizationUri,
    medicationUri,
    observationUri,
    patientUri,
    payertransitionUri,
    supplyUri,
)
from synthea_rdf.csv_utils import read_synthea_csv
from synthea_rdf.resource import (
    Allergy,
    CarePlan,
    Claim,
    ClaimTransaction,
    Condition,
    Device,
    Encounter,
    ImagingStudy,
    Immunization,
    Medication,
    Observation,
    Organization,
    Patient,
    Payer,
    PayerTransition,
    Procedure,
    Provider,
    Supply,
)

ONTOLOGY_PATH = Path("./synthea_ontology/synthea_ontology.ttl")
SHAPES_PATH = Path("./synthea_ontology/synthea_shapes.ttl")
SH = "http://www.w3.org/ns/shacl#"

PATIENT_UUID = "11111111-1111-1111-1111-111111111111"
ENCOUNTER_UUID = "22222222-2222-2222-2222-222222222222"
PROVIDER_UUID = "33333333-3333-3333-3333-333333333333"
ORG_UUID = "44444444-4444-4444-4444-444444444444"
PAYER_UUID = "55555555-5555-5555-5555-555555555555"
CLAIM_UUID = "66666666-6666-6666-6666-666666666666"
CAREPLAN_UUID = "77777777-7777-7777-7777-777777777777"
IMAGING_UUID = "88888888-8888-8888-8888-888888888888"
TX_UUID = "99999999-9999-9999-9999-999999999999"


def _validate_shacl(data_graph: Graph, *, meta_shacl: bool = False):
    pyshacl = pytest.importorskip("pyshacl")
    shapes_graph = Graph()
    shapes_graph.parse(SHAPES_PATH, format="turtle")
    return pyshacl.validate(
        data_graph,
        shacl_graph=shapes_graph,
        inference="none",
        abort_on_first=False,
        meta_shacl=meta_shacl,
    )


def _roundtrip_turtle(graph: Graph) -> Graph:
    ttl = graph.serialize(format="turtle")
    parsed = Graph()
    parsed.parse(data=ttl, format="turtle")
    return parsed


def _require_literal(node) -> Literal:
    assert isinstance(node, Literal), f"Expected rdflib.Literal, got {node!r}"
    return node


# ---------------------------------------------------------------------------
# 8.1 Monetary Precision Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw_value",
    [
        "0",
        "0.00",
        "0.10",
        "142.58",
        "35334.10",
        "850183.10",
        "0.123456789",
        "123456789012345.67",
    ],
)
def test_monetary_precision_exact_decimal_roundtrip(tmp_path, raw_value):
    csv_file = tmp_path / "patients.csv"
    csv_file.write_text(
        "Id,BIRTHDATE,SSN,FIRST,LAST,RACE,ETHNICITY,GENDER,BIRTHPLACE,ADDRESS,CITY,STATE,"
        "HEALTHCARE_EXPENSES,HEALTHCARE_COVERAGE,INCOME\n"
        f"{PATIENT_UUID},1990-01-01,999-00-0001,Alice,Smith,white,nonhispanic,F,"
        f"Boston MA US,1 Main St,Boston,Massachusetts,{raw_value},{raw_value},50000\n",
        encoding="utf-8",
    )
    df = read_synthea_csv(csv_file)
    g = Graph()
    Patient(df).convert(g)

    g_rt = _roundtrip_turtle(g)
    p = patientUri(PATIENT_UUID)
    exp = _require_literal(g_rt.value(p, SYN.healthcareExpense))
    cov = _require_literal(g_rt.value(p, SYN.healthcareCoverage))

    assert exp.datatype == XSD.decimal
    assert cov.datatype == XSD.decimal
    assert Decimal(str(exp)) == Decimal(raw_value)
    assert Decimal(str(cov)) == Decimal(raw_value)

    conforms, _, report = _validate_shacl(g_rt)
    assert conforms, report


def test_decimal_arithmetic_and_edge_cases():
    a = decimalLiteral("0.1")
    b = decimalLiteral("0.2")
    assert a.toPython() + b.toPython() == Decimal("0.3")

    # Scientific notation converted to fixed-point xsd:decimal without precision loss
    sci_small = decimalLiteral("1.2345E-4")
    assert sci_small.datatype == XSD.decimal
    assert "e" not in str(sci_small).lower()
    assert Decimal(str(sci_small)) == Decimal("0.00012345")

    sci_large = decimalLiteral("1.5E+5")
    assert sci_large.datatype == XSD.decimal
    assert "e" not in str(sci_large).lower()
    assert Decimal(str(sci_large)) == Decimal("150000")

    # Reject NaN, Infinity, booleans, invalid strings
    for bad in ("NaN", "Infinity", "-Infinity", "INF", float("nan"), float("inf"), float("-inf"), Decimal("NaN"), Decimal("Infinity"), True, False, "abc"):
        with pytest.raises(ValueError):
            decimalLiteral(bad)


def test_shacl_rejects_plain_literal_and_float_for_monetary():
    df = pd.DataFrame(
        [
            {
                "Id": PATIENT_UUID,
                "BIRTHDATE": "1990-01-01",
                "SSN": "999-00-0001",
                "FIRST": "Alice",
                "LAST": "Smith",
                "RACE": "white",
                "ETHNICITY": "nonhispanic",
                "GENDER": "F",
                "BIRTHPLACE": "Boston",
                "ADDRESS": "1 Main St",
                "CITY": "Boston",
                "STATE": "MA",
                "HEALTHCARE_EXPENSES": "35334.10",
                "HEALTHCARE_COVERAGE": "850183.10",
                "INCOME": "50000",
            }
        ]
    )
    for bad_lit in (
        Literal("35334.10", datatype=RDF.PlainLiteral),
        Literal("35334.10", datatype=XSD.float),
        Literal("-1.00", datatype=XSD.decimal),
    ):
        g = Graph()
        Patient(df).convert(g)
        g.remove((patientUri(PATIENT_UUID), SYN.healthcareExpense, None))
        g.add((patientUri(PATIENT_UUID), SYN.healthcareExpense, bad_lit))
        conforms, _, _ = _validate_shacl(g)
        assert not conforms


# ---------------------------------------------------------------------------
# 8.2 Integer Tests
# ---------------------------------------------------------------------------


def test_integer_literal_validation():
    assert integerLiteral(0) == Literal("0", datatype=XSD.integer)
    assert integerLiteral("0") == Literal("0", datatype=XSD.integer)
    assert integerLiteral(3) == Literal("3", datatype=XSD.integer)
    assert integerLiteral("3") == Literal("3", datatype=XSD.integer)
    assert integerLiteral(3.0) == Literal("3", datatype=XSD.integer)
    assert integerLiteral("3.0") == Literal("3", datatype=XSD.integer)

    # Reject fractional values without truncating, plus booleans and non-finite
    for bad in (3.5, "3.5", -2.1, Decimal("1.25"), True, False, float("nan"), float("inf"), "abc"):
        with pytest.raises(ValueError):
            integerLiteral(bad)


def test_numeric_ids_and_dispense_are_integers_not_uuid_or_float():
    claim_df = pd.DataFrame(
        [
            {
                "Id": CLAIM_UUID,
                "PATIENTID": PATIENT_UUID,
                "PROVIDERID": PROVIDER_UUID,
                "DEPARTMENTID": "20",
                "PATIENTDEPARTMENTID": "10",
                "DIAGNOSIS1": "314529007",
                "CURRENTILLNESSDATE": "2024-07-31T10:54:15Z",
                "SERVICEDATE": "2024-07-31T10:54:15Z",
            }
        ]
    )
    tx_df = pd.DataFrame(
        [
            {
                "ID": TX_UUID,
                "CLAIMID": CLAIM_UUID,
                "CHARGEID": "305",
                "PATIENTID": PATIENT_UUID,
                "TYPE": "CHARGE",
                "PLACEOFSERVICE": ORG_UUID,
                "PROCEDURECODE": "410620009",
                "PROVIDERID": PROVIDER_UUID,
            }
        ]
    )
    med_df = pd.DataFrame(
        [
            {
                "START": "2024-07-31T10:54:15Z",
                "PATIENT": PATIENT_UUID,
                "PAYER": PAYER_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "310798",
                "DESCRIPTION": "Test Med",
                "BASE_COST": "12.50",
                "PAYER_COVERAGE": "10.00",
                "DISPENSES": "12",
                "TOTALCOST": "150.00",
            }
        ]
    )
    g = Graph()
    Claim(claim_df).convert(g)
    ClaimTransaction(tx_df).convert(g)
    Medication(med_df).convert(g)

    assert g.value(claimUri(CLAIM_UUID), SYN.departmentId) == Literal("20", datatype=XSD.integer)
    assert g.value(claimUri(CLAIM_UUID), SYN.patientDepartmentId) == Literal("10", datatype=XSD.integer)
    assert _require_literal(g.value(claimUri(CLAIM_UUID), SYN.id)).datatype == SYN["urn:uuid"]
    assert g.value(claimTransactionUri(TX_UUID), SYN.chargeId) == Literal("305", datatype=XSD.integer)
    assert _require_literal(g.value(claimTransactionUri(TX_UUID), SYN.id)).datatype == SYN["urn:uuid"]
    assert g.value(medicationUri(0), SYN.dispense) == Literal("12", datatype=XSD.integer)

    conforms, _, report = _validate_shacl(g)
    assert conforms, report

    # Legacy UUID datatype on departmentId must now fail SHACL
    g.remove((claimUri(CLAIM_UUID), SYN.departmentId, None))
    g.add((claimUri(CLAIM_UUID), SYN.departmentId, Literal("20", datatype=SYN["urn:uuid"])))
    conforms_bad, _, _ = _validate_shacl(g)
    assert not conforms_bad


# ---------------------------------------------------------------------------
# 8.3 Date Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("date_str", ["1990-01-01", "2024-02-29", "2024-07-31"])
def test_date_literal_and_roundtrip(date_str):
    lit = dateLiteral(date_str)
    assert lit.datatype == XSD.date
    assert str(lit) == date_str
    assert "T" not in str(lit)

    g = Graph()
    g.add((patientUri(PATIENT_UUID), SYN.birthdate, lit))
    g_rt = _roundtrip_turtle(g)
    rt_lit = _require_literal(g_rt.value(patientUri(PATIENT_UUID), SYN.birthdate))
    assert rt_lit.datatype == XSD.date
    assert str(rt_lit) == date_str
    assert rt_lit.toPython() == date.fromisoformat(date_str)


@pytest.mark.parametrize(
    "bad_date",
    ["2023-02-29", "2024-13-01", "2024-07-31T00:00:00", "2024-07-31T10:54:15Z", datetime(2024, 7, 31)],
)
def test_date_literal_rejects_invalid_and_datetime(bad_date):
    with pytest.raises(ValueError):
        dateLiteral(bad_date)


def test_shacl_rejects_invalid_calendar_date_and_midnight_datetime():
    df = pd.DataFrame(
        [
            {
                "DATE": "2024-07-31",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "337388004",
                "DESCRIPTION": "Testing strips",
                "QUANTITY": "50",
            }
        ]
    )
    for bad_date_lit in (
        Literal("2023-02-29", datatype=XSD.date),
        Literal("2024-07-31T00:00:00", datatype=XSD.dateTime),
    ):
        g = Graph()
        Supply(df).convert(g)
        g.remove((supplyUri(0), SYN.date, None))
        g.add((supplyUri(0), SYN.date, bad_date_lit))
        conforms, _, _ = _validate_shacl(g)
        assert not conforms


# ---------------------------------------------------------------------------
# 8.4 Timestamp Tests
# ---------------------------------------------------------------------------


def test_timestamp_normalization_and_roundtrip():
    t_z = dateTimeLiteral("2024-07-31T10:54:15Z")
    t_utc = dateTimeLiteral("2024-07-31T10:54:15+00:00")
    t_kst = dateTimeLiteral("2024-07-31T19:54:15+09:00")
    t_ms = dateTimeLiteral("2024-07-31T10:54:15.123Z")

    for lit in (t_z, t_utc, t_kst, t_ms):
        assert lit.datatype == XSD.dateTime
        py_dt = lit.toPython()
        assert isinstance(py_dt, datetime)
        offset = py_dt.utcoffset()
        assert py_dt.tzinfo is not None and offset is not None
        assert offset.total_seconds() == 0

    assert t_z.toPython() == t_utc.toPython() == t_kst.toPython()
    assert t_ms.toPython() == datetime(2024, 7, 31, 10, 54, 15, 123000, tzinfo=timezone.utc)

    # Round-trip preserves instant and UTC timezone
    g = Graph()
    g.add((encounterUri(ENCOUNTER_UUID), SYN.startDateTime, t_ms))
    g_rt = _roundtrip_turtle(g)
    rt_lit = _require_literal(g_rt.value(encounterUri(ENCOUNTER_UUID), SYN.startDateTime))
    assert rt_lit.datatype == XSD.dateTime
    assert rt_lit.toPython() == t_ms.toPython()


@pytest.mark.parametrize(
    "bad_ts",
    [
        "2024-07-31T10:54:15",
        "2024-07-31",
        "2024-02-30T10:54:15Z",
        datetime(2024, 7, 31, 10, 54, 15),
        date(2024, 7, 31),
    ],
)
def test_timestamp_rejects_naive_and_invalid(bad_ts):
    with pytest.raises(ValueError):
        dateTimeLiteral(bad_ts)


def test_shacl_rejects_naive_timestamp():
    df = pd.DataFrame(
        [
            {
                "DATE": "2024-07-31T10:54:15Z",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "140",
                "DESCRIPTION": "Influenza vaccine",
                "BASE_COST": "136.00",
            }
        ]
    )
    g = Graph()
    Immunization(df).convert(g)
    g.remove((immunizationUri(0), SYN.dateTime, None))
    g.add((immunizationUri(0), SYN.dateTime, Literal("2024-07-31T10:54:15", datatype=XSD.dateTime)))
    conforms, _, _ = _validate_shacl(g)
    assert not conforms


# ---------------------------------------------------------------------------
# 8.5 PayerTransition Tests
# ---------------------------------------------------------------------------


def test_payer_transition_preserves_full_timestamps_and_ordering():
    valid_df = pd.DataFrame(
        [
            {
                "PATIENT": PATIENT_UUID,
                "START_DATE": "2024-07-31T10:54:15Z",
                "END_DATE": "2024-07-31T18:30:00Z",
                "PAYER": PAYER_UUID,
            }
        ]
    )
    g = Graph()
    PayerTransition(valid_df).convert(g)
    pt = payertransitionUri(0)
    s_lit = _require_literal(g.value(pt, SYN.startYear))
    e_lit = _require_literal(g.value(pt, SYN.endYear))
    assert s_lit.datatype == XSD.dateTime
    assert e_lit.datatype == XSD.dateTime
    assert s_lit.toPython() == datetime(2024, 7, 31, 10, 54, 15, tzinfo=timezone.utc)
    assert e_lit.toPython() == datetime(2024, 7, 31, 18, 30, 0, tzinfo=timezone.utc)

    conforms, _, report = _validate_shacl(g)
    assert conforms, report

    # Same-day reversed ordering must fail SHACL
    reversed_same_day_df = pd.DataFrame(
        [
            {
                "PATIENT": PATIENT_UUID,
                "START_DATE": "2024-07-31T18:30:00Z",
                "END_DATE": "2024-07-31T10:54:15Z",
                "PAYER": PAYER_UUID,
            }
        ]
    )
    g_rev = Graph()
    PayerTransition(reversed_same_day_df).convert(g_rev)
    conforms_rev, _, _ = _validate_shacl(g_rev)
    assert not conforms_rev


# ---------------------------------------------------------------------------
# 8.6 Observation Tests
# ---------------------------------------------------------------------------


def test_observation_numeric_vs_text_and_qol():
    df = pd.DataFrame(
        [
            {
                "DATE": "2024-07-31T10:54:15Z",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "8302-2",
                "DESCRIPTION": "Body Height",
                "VALUE": "170.5",
                "TYPE": "numeric",
            },
            {
                "DATE": "2024-07-31T10:54:15Z",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "72166-2",
                "DESCRIPTION": "Tobacco smoking status",
                "VALUE": "Never smoked tobacco (finding)",
                "TYPE": "text",
            },
            {
                "DATE": "2024-07-31T10:54:15Z",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "63586-2",
                "DESCRIPTION": "Annual income text observation",
                "VALUE": "123709",
                "TYPE": "text",
            },
            {
                "DATE": "2024-07-31T10:54:15Z",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": None,
                "CODE": "QOLS",
                "DESCRIPTION": "Quality of life score",
                "VALUE": "-0.15",
                "TYPE": "numeric",
            },
        ]
    )
    g = Graph()
    Observation(df).convert(g)

    assert g.value(observationUri(0), SYN.value) == Literal("170.5", datatype=XSD.decimal)
    assert g.value(observationUri(1), SYN.value) == Literal(
        "Never smoked tobacco (finding)", datatype=RDF.PlainLiteral
    )
    assert g.value(observationUri(2), SYN.value) == Literal(
        "123709", datatype=RDF.PlainLiteral
    )
    assert g.value(observationUri(3), SYN.value) == Literal("-0.15", datatype=XSD.decimal)

    conforms, _, report = _validate_shacl(g)
    assert conforms, report

    # Inconsistent TYPE="numeric" with rdf:PlainLiteral value must fail SHACL
    g_bad1 = Graph()
    Observation(df.iloc[[0]]).convert(g_bad1)
    g_bad1.remove((observationUri(0), SYN.value, None))
    g_bad1.add((observationUri(0), SYN.value, Literal("170.5", datatype=RDF.PlainLiteral)))
    conforms_b1, _, _ = _validate_shacl(g_bad1)
    assert not conforms_b1

    # Inconsistent TYPE="text" with xsd:decimal value must fail SHACL
    g_bad2 = Graph()
    Observation(df.iloc[[2]]).convert(g_bad2)
    g_bad2.remove((observationUri(2), SYN.value, None))
    g_bad2.add((observationUri(2), SYN.value, Literal("123709", datatype=XSD.decimal)))
    conforms_b2, _, _ = _validate_shacl(g_bad2)
    assert not conforms_b2


# ---------------------------------------------------------------------------
# 8.7 SPARQL Interoperability Tests
# ---------------------------------------------------------------------------


def test_sparql_aggregations_and_temporal_comparisons(tmp_path):
    patients_csv = tmp_path / "patients.csv"
    patients_csv.write_text(
        "Id,BIRTHDATE,SSN,FIRST,LAST,RACE,ETHNICITY,GENDER,BIRTHPLACE,ADDRESS,CITY,STATE,"
        "HEALTHCARE_EXPENSES,HEALTHCARE_COVERAGE,INCOME\n"
        f"{PATIENT_UUID},1990-01-01,999-00-0001,Alice,Smith,white,nonhispanic,F,"
        "Boston,1 Main,Boston,MA,35334.10,850183.10,50000\n"
        f"11111111-1111-1111-1111-111111111112,2005-06-15,999-00-0002,Bob,Jones,white,nonhispanic,M,"
        "Boston,2 Main,Boston,MA,0.10,142.58,120000\n",
        encoding="utf-8",
    )
    payers_csv = tmp_path / "payers.csv"
    payers_csv.write_text(
        "Id,NAME,AMOUNT_COVERED,AMOUNT_UNCOVERED,REVENUE,COVERED_ENCOUNTERS,UNCOVERED_ENCOUNTERS,"
        "COVERED_MEDICATIONS,UNCOVERED_MEDICATIONS,COVERED_PROCEDURES,UNCOVERED_PROCEDURES,"
        "COVERED_IMMUNIZATIONS,UNCOVERED_IMMUNIZATIONS,UNIQUE_CUSTOMERS,QOLS_AVG,MEMBER_MONTHS\n"
        f"{PAYER_UUID},Medicare,100.50,20.25,50.00,10,0,5,0,3,0,2,0,4,0.80,24\n"
        f"55555555-5555-5555-5555-555555555552,Medicaid,200.50,10.75,75.00,20,1,8,0,6,0,4,0,6,0.90,36\n",
        encoding="utf-8",
    )
    pt_csv = tmp_path / "payer_transitions.csv"
    pt_csv.write_text(
        "PATIENT,START_DATE,END_DATE,PAYER\n"
        f"{PATIENT_UUID},2024-07-31T10:54:15Z,2025-07-31T10:54:15Z,{PAYER_UUID}\n"
        f"{PATIENT_UUID},2025-07-31T19:54:15+09:00,2026-07-31T10:54:15Z,{PAYER_UUID}\n",
        encoding="utf-8",
    )

    g = Graph()
    Patient(read_synthea_csv(patients_csv)).convert(g)
    Payer(read_synthea_csv(payers_csv)).convert(g)
    PayerTransition(read_synthea_csv(pt_csv)).convert(g)
    g = _roundtrip_turtle(g)

    # SUM of monetary values matches exact CSV Decimal sum
    res_sum = list(
        g.query(
            f"PREFIX syn: <{SYN}> SELECT (SUM(?e) AS ?totalExp) (SUM(?c) AS ?totalCov) "
            "WHERE { ?p a syn:Patient ; syn:healthcareExpense ?e ; syn:healthcareCoverage ?c }"
        )
    )
    sum_row = res_sum[0]
    assert isinstance(sum_row, tuple)
    assert _require_literal(sum_row[0]).toPython() == Decimal("35334.20")
    assert _require_literal(sum_row[1]).toPython() == Decimal("850325.68")

    # AVG of qolsAvg
    res_avg = list(
        g.query(
            f"PREFIX syn: <{SYN}> SELECT (AVG(?q) AS ?avgQ) WHERE {{ ?p a syn:Payer ; syn:qolsAvg ?q }}"
        )
    )
    avg_row = res_avg[0]
    assert isinstance(avg_row, tuple)
    assert _require_literal(avg_row[0]).toPython() == Decimal("0.85")

    # Numeric FILTER and ORDER BY
    res_inc = list(
        g.query(
            f"PREFIX syn: <{SYN}> SELECT ?inc WHERE {{ ?p a syn:Patient ; syn:income ?inc . FILTER(?inc > 40000) }} ORDER BY DESC(?inc)"
        )
    )
    assert [
        _require_literal(row[0]).toPython() for row in res_inc if isinstance(row, tuple)
    ] == [120000, 50000]

    # Date FILTER comparison
    res_date = list(
        g.query(
            f'PREFIX syn: <{SYN}> PREFIX xsd: <{XSD}> SELECT ?b WHERE {{ ?p a syn:Patient ; syn:birthdate ?b . FILTER(?b >= "2000-01-01"^^xsd:date) }}'
        )
    )
    assert [
        _require_literal(row[0]).toPython() for row in res_date if isinstance(row, tuple)
    ] == [date(2005, 6, 15)]

    # Timestamp comparison and coverage period ordering
    res_pt = list(
        g.query(
            f"PREFIX syn: <{SYN}> SELECT ?pt WHERE {{ ?pt a syn:PayerTransition ; syn:startYear ?s ; syn:endYear ?e . FILTER(?s < ?e) }} ORDER BY ?s"
        )
    )
    assert len(res_pt) == 2

    # Cross-timezone equality in SPARQL
    res_tz = list(
        g.query(
            f'PREFIX xsd: <{XSD}> SELECT (("2024-07-31T10:54:15Z"^^xsd:dateTime = "2024-07-31T19:54:15+09:00"^^xsd:dateTime) AS ?eq) WHERE {{}}'
        )
    )
    tz_row = res_tz[0]
    assert isinstance(tz_row, tuple)
    assert _require_literal(tz_row[0]).toPython() is True


# ---------------------------------------------------------------------------
# 8.8 RDF, OWL, and SHACL Consistency & Meta-Validation Tests
# ---------------------------------------------------------------------------


def test_rdf_owl_shacl_consistency_and_meta_validation():
    ont = Graph()
    ont.parse(ONTOLOGY_PATH, format="turtle")
    shapes = Graph()
    shapes.parse(SHAPES_PATH, format="turtle")

    # Build a synthetic graph containing all 18 Synthea resource types
    g = Graph()
    Allergy(pd.DataFrame([{"START": "2020-01-10", "PATIENT": PATIENT_UUID, "ENCOUNTER": ENCOUNTER_UUID, "CODE": "609328004", "SYSTEM": "SNOMED-CT", "DESCRIPTION": "Allergy"}])).convert(g)
    CarePlan(pd.DataFrame([{"Id": CAREPLAN_UUID, "START": "2020-01-10", "PATIENT": PATIENT_UUID, "ENCOUNTER": ENCOUNTER_UUID, "CODE": "735985000", "DESCRIPTION": "Plan"}])).convert(g)
    Claim(pd.DataFrame([{"Id": CLAIM_UUID, "PATIENTID": PATIENT_UUID, "PROVIDERID": PROVIDER_UUID, "DEPARTMENTID": "10", "PATIENTDEPARTMENTID": "10", "DIAGNOSIS1": "314529007", "CURRENTILLNESSDATE": "2024-07-31T10:54:15Z", "SERVICEDATE": "2024-07-31T10:54:15Z"}])).convert(g)
    ClaimTransaction(pd.DataFrame([{"ID": TX_UUID, "CLAIMID": CLAIM_UUID, "CHARGEID": "0", "PATIENTID": PATIENT_UUID, "TYPE": "CHARGE", "PLACEOFSERVICE": ORG_UUID, "PROCEDURECODE": "410620009", "PROVIDERID": PROVIDER_UUID}])).convert(g)
    Condition(pd.DataFrame([{"START": "2020-01-10", "PATIENT": PATIENT_UUID, "ENCOUNTER": ENCOUNTER_UUID, "SYSTEM": "SNOMED-CT", "CODE": "314529007", "DESCRIPTION": "Cond"}])).convert(g)
    Device(pd.DataFrame([{"START": "2024-07-31T10:54:15Z", "PATIENT": PATIENT_UUID, "ENCOUNTER": ENCOUNTER_UUID, "CODE": "337388004", "DESCRIPTION": "Dev", "UDI": "(01)123"}])).convert(g)
    Encounter(pd.DataFrame([{"Id": ENCOUNTER_UUID, "START": "2024-07-31T10:54:15Z", "PATIENT": PATIENT_UUID, "ORGANIZATION": ORG_UUID, "PROVIDER": PROVIDER_UUID, "PAYER": PAYER_UUID, "ENCOUNTERCLASS": "wellness", "CODE": "410620009", "DESCRIPTION": "Enc", "BASE_ENCOUNTER_COST": "136.80", "TOTAL_CLAIM_COST": "136.80", "PAYER_COVERAGE": "100.00"}])).convert(g)
    ImagingStudy(pd.DataFrame([{"Id": IMAGING_UUID, "DATE": "2024-07-31T10:54:15Z", "PATIENT": PATIENT_UUID, "ENCOUNTER": ENCOUNTER_UUID, "SERIES_UID": "1.2.3", "BODYSITE_CODE": "700016008", "BODYSITE_DESCRIPTION": "Mouth", "MODALITY_CODE": "DX", "MODALITY_DESCRIPTION": "DX", "INSTANCE_UID": "1.2.3.4", "SOP_CODE": "1.2.840.10008.1.2", "SOP_DESCRIPTION": "SOP", "PROCEDURE_CODE": "241046008"}])).convert(g)
    Immunization(pd.DataFrame([{"DATE": "2024-07-31T10:54:15Z", "PATIENT": PATIENT_UUID, "ENCOUNTER": ENCOUNTER_UUID, "CODE": "140", "DESCRIPTION": "Flu", "BASE_COST": "136.00"}])).convert(g)
    Medication(pd.DataFrame([{"START": "2024-07-31T10:54:15Z", "PATIENT": PATIENT_UUID, "PAYER": PAYER_UUID, "ENCOUNTER": ENCOUNTER_UUID, "CODE": "310798", "DESCRIPTION": "Med", "BASE_COST": "10.00", "PAYER_COVERAGE": "5.00", "DISPENSES": "2", "TOTALCOST": "20.00"}])).convert(g)
    Observation(pd.DataFrame([
        {"DATE": "2024-07-31T10:54:15Z", "PATIENT": PATIENT_UUID, "ENCOUNTER": ENCOUNTER_UUID, "CODE": "8302-2", "DESCRIPTION": "Height", "VALUE": "170.5", "TYPE": "numeric"},
        {"DATE": "2024-07-31T10:54:15Z", "PATIENT": PATIENT_UUID, "ENCOUNTER": ENCOUNTER_UUID, "CODE": "72166-2", "DESCRIPTION": "Smoking", "VALUE": "Never", "TYPE": "text"},
    ])).convert(g)
    Organization(pd.DataFrame([{"Id": ORG_UUID, "NAME": "Org", "ADDRESS": "1 St", "CITY": "Boston", "REVENUE": "0.0", "UTILIZATION": "10"}])).convert(g)
    Patient(pd.DataFrame([{"Id": PATIENT_UUID, "BIRTHDATE": "1990-01-01", "SSN": "999-00-0001", "FIRST": "A", "LAST": "B", "RACE": "white", "ETHNICITY": "nonhispanic", "GENDER": "F", "BIRTHPLACE": "Boston", "ADDRESS": "1 St", "CITY": "Boston", "STATE": "MA", "HEALTHCARE_EXPENSES": "100.00", "HEALTHCARE_COVERAGE": "50.00", "INCOME": "50000"}])).convert(g)
    Payer(pd.DataFrame([{"Id": PAYER_UUID, "NAME": "Medicare", "AMOUNT_COVERED": "1000.00", "AMOUNT_UNCOVERED": "100.00", "REVENUE": "500.00", "COVERED_ENCOUNTERS": "1", "UNCOVERED_ENCOUNTERS": "0", "COVERED_MEDICATIONS": "1", "UNCOVERED_MEDICATIONS": "0", "COVERED_PROCEDURES": "1", "UNCOVERED_PROCEDURES": "0", "COVERED_IMMUNIZATIONS": "1", "UNCOVERED_IMMUNIZATIONS": "0", "UNIQUE_CUSTOMERS": "1", "QOLS_AVG": "0.8512345678901234", "MEMBER_MONTHS": "12"}])).convert(g)
    PayerTransition(pd.DataFrame([{"PATIENT": PATIENT_UUID, "START_DATE": "2024-07-31T10:54:15Z", "END_DATE": "2025-07-31T10:54:15Z", "PAYER": PAYER_UUID}])).convert(g)
    Procedure(pd.DataFrame([{"START": "2024-07-31T10:54:15Z", "PATIENT": PATIENT_UUID, "ENCOUNTER": ENCOUNTER_UUID, "SYSTEM": "SNOMED-CT", "CODE": "430193006", "DESCRIPTION": "Proc", "BASE_COST": "200.00"}])).convert(g)
    Provider(pd.DataFrame([{"Id": PROVIDER_UUID, "ORGANIZATION": ORG_UUID, "NAME": "Dr", "GENDER": "F", "SPECIALITY": "GP", "ADDRESS": "1 St", "CITY": "Boston", "ENCOUNTERS": "5", "PROCEDURES": "2"}])).convert(g)
    Supply(pd.DataFrame([{"DATE": "2024-07-31", "PATIENT": PATIENT_UUID, "ENCOUNTER": ENCOUNTER_UUID, "CODE": "337388004", "DESCRIPTION": "Strips", "QUANTITY": "50"}])).convert(g)

    g_rt = _roundtrip_turtle(g)

    # Run pySHACL validation + meta-SHACL validation
    conforms, _, report = _validate_shacl(g_rt, meta_shacl=True)
    assert conforms, report

    # Verify RDF, OWL, and SHACL datatype consistency for every Phase 3 property
    expected_datatypes = {
        SYN.healthcareExpense: {XSD.decimal},
        SYN.healthcareCoverage: {XSD.decimal},
        SYN.baseEncounterCost: {XSD.decimal},
        SYN.totalClaimCost: {XSD.decimal},
        SYN.payerCoverage: {XSD.decimal},
        SYN.baseCost: {XSD.decimal},
        SYN.totalCost: {XSD.decimal},
        SYN.cost: {XSD.decimal},
        SYN.revenue: {XSD.decimal},
        SYN.amountCovered: {XSD.decimal},
        SYN.amountUncovered: {XSD.decimal},
        SYN.qolsAvg: {XSD.decimal},
        SYN.dispense: {XSD.integer},
        SYN.quantity: {XSD.integer},
        SYN.utilization: {XSD.integer},
        SYN.encounters: {XSD.integer},
        SYN.procedures: {XSD.integer},
        SYN.coveredEncounters: {XSD.integer},
        SYN.uncoveredEncounters: {XSD.integer},
        SYN.coveredMedications: {XSD.integer},
        SYN.uncoveredMedications: {XSD.integer},
        SYN.coveredProcedures: {XSD.integer},
        SYN.uncoveredProcedures: {XSD.integer},
        SYN.coveredImmunizations: {XSD.integer},
        SYN.uncoveredImmunizations: {XSD.integer},
        SYN.uniqueCustomers: {XSD.integer},
        SYN.memberMonths: {XSD.integer},
        SYN.departmentId: {XSD.integer},
        SYN.patientDepartmentId: {XSD.integer},
        SYN.chargeId: {XSD.integer},
        SYN.income: {XSD.integer},
        SYN.value: {XSD.decimal, RDF.PlainLiteral},
        SYN.birthdate: {XSD.date},
        SYN.startDate: {XSD.date},
        SYN.start: {XSD.date},
        SYN.date: {XSD.date},
        SYN.startDateTime: {XSD.dateTime},
        SYN.dateTime: {XSD.dateTime},
        SYN.currentIllnessDate: {XSD.dateTime},
        SYN.serviceDate: {XSD.dateTime},
        SYN.startYear: {XSD.dateTime},
        SYN.endYear: {XSD.dateTime},
    }

    def _owl_range_set(prop: URIRef) -> set[URIRef]:
        out: set[URIRef] = set()
        for rng in ont.objects(prop, RDFS.range):
            if isinstance(rng, URIRef):
                out.add(rng)
            elif isinstance(rng, BNode):
                union_list = ont.value(rng, OWL.unionOf)
                if union_list is not None:
                    for item in Collection(ont, union_list):
                        if isinstance(item, URIRef):
                            out.add(item)
        return out

    def _shacl_dt_set(prop: URIRef) -> set[URIRef]:
        SH_PATH = URIRef(SH + "path")
        SH_DT = URIRef(SH + "datatype")
        SH_OR = URIRef(SH + "or")
        out: set[URIRef] = set()
        for ps in shapes.subjects(SH_PATH, prop):
            for dt in shapes.objects(ps, SH_DT):
                if isinstance(dt, URIRef):
                    out.add(dt)
            for or_list in shapes.objects(ps, SH_OR):
                for item in Collection(shapes, or_list):
                    for dt in shapes.objects(item, SH_DT):
                        if isinstance(dt, URIRef):
                            out.add(dt)
        return out

    for prop, expected in expected_datatypes.items():
        actual_before = {o.datatype for _, _, o in g.triples((None, prop, None)) if isinstance(o, Literal)}
        actual_after = {o.datatype for _, _, o in g_rt.triples((None, prop, None)) if isinstance(o, Literal)}
        owl_rng = _owl_range_set(prop)
        shacl_dts = _shacl_dt_set(prop)

        assert actual_before == expected, f"RDF mismatch for {prop}: {actual_before} != {expected}"
        assert actual_after == expected, f"Turtle roundtrip mismatch for {prop}: {actual_after} != {expected}"
        assert owl_rng == expected, f"OWL range mismatch for {prop}: {owl_rng} != {expected}"
        assert shacl_dts == expected, f"SHACL datatype mismatch for {prop}: {shacl_dts} != {expected}"
