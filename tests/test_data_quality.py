"""Phase 2 tests for missing-value handling, medical code lexical preservation, and SHACL validation."""

from pathlib import Path
import warnings

import numpy as np
import pandas as pd
import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, XSD

from abstract.literal import (
    dateLiteral,
    dateTimeLiteral,
    dicomDcmLiteral,
    dicomSopLiteral,
    floatLiteral,
    hl7CvxLiteral,
    integerLiteral,
    loincLiteral,
    plainLiteral,
    snomedCtLiteral,
    umlsRxnormLiteral,
    urnUuidLiteral,
)
from abstract.namespace import SYN
from abstract.uri import (
    carePlanUri,
    claimUri,
    encounterUri,
    imagingStudyUri,
    immunizationUri,
    medicationUri,
    observationUri,
    patientUri,
    providerUri,
)
from synthea_rdf.csv_utils import (
    is_missing,
    normalize_code,
    normalize_float,
    normalize_integer,
    normalize_string,
    read_synthea_csv,
)
from synthea_rdf.graph import GraphBuilder
from synthea_rdf.resource import (
    CarePlan,
    Claim,
    Encounter,
    ImagingStudy,
    Immunization,
    Medication,
    Observation,
    Patient,
    Provider,
)

MODEL_PATH = Path("./synthea_ontology/synthea_ontology.ttl")
SHAPES_PATH = Path("./synthea_ontology/synthea_shapes.ttl")

PATIENT_UUID = "11111111-1111-1111-1111-111111111111"
ENCOUNTER_UUID = "22222222-2222-2222-2222-222222222222"
PROVIDER_UUID = "33333333-3333-3333-3333-333333333333"
ORG_UUID = "44444444-4444-4444-4444-444444444444"
PAYER_UUID = "55555555-5555-5555-5555-555555555555"
CLAIM_UUID = "66666666-6666-6666-6666-666666666666"
CAREPLAN_UUID = "77777777-7777-7777-7777-777777777777"
IMAGING_UUID = "88888888-8888-8888-8888-888888888888"


def _validate_shacl(data_graph: Graph):
    pyshacl = pytest.importorskip("pyshacl")
    shapes_graph = Graph()
    shapes_graph.parse(SHAPES_PATH, format="turtle")
    return pyshacl.validate(
        data_graph,
        shacl_graph=shapes_graph,
        inference="none",
        abort_on_first=False,
    )


# ---------------------------------------------------------------------------
# 4.1 Missing-Value Handling Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "missing_val",
    [None, pd.NA, np.nan, float("nan"), "", "   ", "\t\n", "nan", "NaN", "<NA>"],
)
def test_is_missing_detects_missing_values(missing_val):
    assert is_missing(missing_val) is True
    assert normalize_string(missing_val) is None
    assert normalize_code(missing_val) is None


@pytest.mark.parametrize(
    "valid_val",
    [0, 0.0, "0", False, "Unknown", "NA", "None", "160904001", "8302-2"],
)
def test_is_missing_preserves_valid_values(valid_val):
    assert is_missing(valid_val) is False


def test_literal_builders_reject_missing_values():
    for bad in (None, np.nan, pd.NA, "", "   ", "nan", "<NA>"):
        with pytest.raises(ValueError):
            snomedCtLiteral(bad)
        with pytest.raises(ValueError):
            plainLiteral(bad)
        with pytest.raises(ValueError):
            loincLiteral(bad)
        with pytest.raises(ValueError):
            urnUuidLiteral(bad)
        with pytest.raises(ValueError):
            dateLiteral(bad)
        with pytest.raises(ValueError):
            dateTimeLiteral(bad)

    # Valid zero and false values are preserved
    assert integerLiteral(0) == Literal("0", datatype=XSD.int)
    assert floatLiteral(0.0) == Literal("0.0", datatype=XSD.float)
    assert plainLiteral("0") == Literal("0", datatype=RDF.PlainLiteral)
    assert plainLiteral(False) == Literal("False", datatype=RDF.PlainLiteral)
    assert plainLiteral("Unknown") == Literal("Unknown", datatype=RDF.PlainLiteral)


def test_claim_omits_missing_optional_diagnoses_from_csv(tmp_path):
    csv_file = tmp_path / "claims.csv"
    csv_file.write_text(
        "Id,PATIENTID,PROVIDERID,DEPARTMENTID,PATIENTDEPARTMENTID,"
        "DIAGNOSIS1,DIAGNOSIS2,DIAGNOSIS3,DIAGNOSIS4,DIAGNOSIS5,DIAGNOSIS6,DIAGNOSIS7,DIAGNOSIS8,"
        "CURRENTILLNESSDATE,SERVICEDATE\n"
        f"{CLAIM_UUID},{PATIENT_UUID},{PROVIDER_UUID},10,10,"
        "314529007,160904001,,,,,,,"
        "2024-07-31T10:54:15Z,2024-07-31T10:54:15Z\n"
        f"66666666-6666-6666-6666-666666666667,{PATIENT_UUID},{PROVIDER_UUID},10,10,"
        "314529007,   ,,,,,,,"
        "2024-07-31T10:54:15Z,2024-07-31T10:54:15Z\n",
        encoding="utf-8",
    )

    df = read_synthea_csv(csv_file)
    graph = Graph()
    Claim(df).convert(graph)

    c0 = claimUri(CLAIM_UUID)
    assert graph.value(c0, SYN.diagnosis1) == Literal(
        "314529007", datatype=SYN["snomed:SNOMED-CT"]
    )
    assert graph.value(c0, SYN.diagnosis2) == Literal(
        "160904001", datatype=SYN["snomed:SNOMED-CT"]
    )
    for i in range(3, 9):
        assert graph.value(c0, getattr(SYN, f"diagnosis{i}")) is None

    # Whitespace-only diagnosis2 in row 1 is also omitted
    c1 = claimUri("66666666-6666-6666-6666-666666666667")
    assert graph.value(c1, SYN.diagnosis1) == Literal(
        "314529007", datatype=SYN["snomed:SNOMED-CT"]
    )
    assert graph.value(c1, SYN.diagnosis2) is None

    conforms, _, report = _validate_shacl(graph)
    assert conforms, report


def test_careplan_and_encounter_omit_missing_reason_fields():
    careplan_df = pd.DataFrame(
        [
            {
                "Id": CAREPLAN_UUID,
                "START": "2024-07-31",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "735985000",
                "DESCRIPTION": "Diabetes self management plan",
                "REASONCODE": pd.NA,
                "REASONDESCRIPTION": None,
            },
            {
                "Id": "77777777-7777-7777-7777-777777777778",
                "START": "2024-08-01",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "735985000",
                "DESCRIPTION": "Diabetes self management plan",
                "REASONCODE": np.nan,
                "REASONDESCRIPTION": "   ",
            },
        ]
    )
    encounter_df = pd.DataFrame(
        [
            {
                "Id": ENCOUNTER_UUID,
                "START": "2024-07-31T10:54:15Z",
                "PATIENT": PATIENT_UUID,
                "ORGANIZATION": ORG_UUID,
                "PROVIDER": PROVIDER_UUID,
                "PAYER": PAYER_UUID,
                "ENCOUNTERCLASS": "wellness",
                "CODE": "410620009",
                "DESCRIPTION": "Well child visit (procedure)",
                "BASE_ENCOUNTER_COST": 0.0,
                "TOTAL_CLAIM_COST": 0.0,
                "PAYER_COVERAGE": 0.0,
                "REASONCODE": "",
                "REASONDESCRIPTION": pd.NA,
            }
        ]
    )

    graph = Graph()
    CarePlan(careplan_df).convert(graph)
    Encounter(encounter_df).convert(graph)

    for cp_id in (CAREPLAN_UUID, "77777777-7777-7777-7777-777777777778"):
        assert graph.value(carePlanUri(cp_id), SYN.reasonCode) is None
        assert graph.value(carePlanUri(cp_id), SYN.reasonDescription) is None

    enc = encounterUri(ENCOUNTER_UUID)
    assert graph.value(enc, SYN.reasonCode) is None
    assert graph.value(enc, SYN.reasonDescription) is None
    # Valid 0.0 costs preserved
    assert graph.value(enc, SYN.baseEncounterCost) == Literal("0.0", datatype=XSD.float)
    assert graph.value(enc, SYN.totalClaimCost) == Literal("0.0", datatype=XSD.float)
    assert graph.value(enc, SYN.payerCoverage) == Literal("0.0", datatype=XSD.float)

    conforms, _, report = _validate_shacl(graph)
    assert conforms, report


def test_missing_required_references_do_not_generate_placeholder_iris():
    # Missing foreign key ENCOUNTER in CarePlan -> warns, omits triple, no syn:encounter_None, fails SHACL
    careplan_df = pd.DataFrame(
        [
            {
                "Id": CAREPLAN_UUID,
                "START": "2024-07-31",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": None,
                "CODE": "735985000",
                "DESCRIPTION": "Diabetes self management plan",
                "REASONCODE": None,
                "REASONDESCRIPTION": None,
            }
        ]
    )
    graph = Graph()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        CarePlan(careplan_df).convert(graph)

    assert any("Missing required ENCOUNTER" in str(w.message) for w in caught)
    all_iris = {str(t) for triple in graph for t in triple if isinstance(t, URIRef)}
    assert not any(
        iri.endswith(("_None", "_nan", "_<NA>", "_")) for iri in all_iris
    )
    assert graph.value(carePlanUri(CAREPLAN_UUID), SYN.encounterId) is None
    assert graph.value(carePlanUri(CAREPLAN_UUID), SYN.isOrderedDuring) is None

    conforms, _, _ = _validate_shacl(graph)
    assert not conforms

    # Missing primary subject Id raises ValueError explicitly
    missing_id_df = pd.DataFrame(
        [
            {
                "Id": np.nan,
                "START": "2024-07-31",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "735985000",
                "DESCRIPTION": "Plan",
                "REASONCODE": None,
                "REASONDESCRIPTION": None,
            }
        ]
    )
    with pytest.raises(ValueError, match="Missing required Id"):
        CarePlan(missing_id_df).convert(Graph())


# ---------------------------------------------------------------------------
# 4.2 Medical Code Lexical Preservation Tests (via actual CSV parsing)
# ---------------------------------------------------------------------------


def test_medical_code_lexical_preservation_via_csv_parsing(tmp_path):
    # Claims: SNOMED-CT codes mixed with missing values in same column
    claims_csv = tmp_path / "claims.csv"
    claims_csv.write_text(
        "Id,PATIENTID,PROVIDERID,DEPARTMENTID,PATIENTDEPARTMENTID,"
        "DIAGNOSIS1,DIAGNOSIS2,DIAGNOSIS3,DIAGNOSIS4,DIAGNOSIS5,DIAGNOSIS6,DIAGNOSIS7,DIAGNOSIS8,"
        "CURRENTILLNESSDATE,SERVICEDATE\n"
        f"{CLAIM_UUID},{PATIENT_UUID},{PROVIDER_UUID},10,10,"
        "314529007,160904001,,,,,,,"
        "2024-07-31T10:54:15Z,2024-07-31T10:54:15Z\n"
        f"66666666-6666-6666-6666-666666666667,{PATIENT_UUID},{PROVIDER_UUID},10,10,"
        "160904001,,,,,,,,"
        "2024-07-31T10:54:15Z,2024-07-31T10:54:15Z\n",
        encoding="utf-8",
    )

    # Medications: leading-zero RxNorm code mixed with standard numeric code
    meds_csv = tmp_path / "medications.csv"
    meds_csv.write_text(
        "START,PATIENT,PAYER,ENCOUNTER,CODE,DESCRIPTION,BASE_COST,PAYER_COVERAGE,DISPENSES,TOTALCOST\n"
        f"2024-07-31T10:54:15Z,{PATIENT_UUID},{PAYER_UUID},{ENCOUNTER_UUID},001234,Test Med,12.50,10.00,1,12.50\n",
        encoding="utf-8",
    )

    # Immunizations: leading-zero CVX code ("08")
    imm_csv = tmp_path / "immunizations.csv"
    imm_csv.write_text(
        "DATE,PATIENT,ENCOUNTER,CODE,DESCRIPTION,BASE_COST\n"
        f"2024-07-31T10:54:15Z,{PATIENT_UUID},{ENCOUNTER_UUID},08,Hep B,136.00\n",
        encoding="utf-8",
    )

    # Observations: LOINC with hyphen (8302-2) and Synthea QoL codes (QALY, DALY, QOLS) without encounter
    obs_csv = tmp_path / "observations.csv"
    obs_csv.write_text(
        "DATE,PATIENT,ENCOUNTER,CODE,DESCRIPTION,VALUE,TYPE\n"
        f"2024-07-31T10:54:15Z,{PATIENT_UUID},{ENCOUNTER_UUID},8302-2,Body Height,170.5,numeric\n"
        f"2024-07-31T10:54:15Z,{PATIENT_UUID},,QALY,Quality adjusted life years,45.2,numeric\n"
        f"2024-07-31T10:54:15Z,{PATIENT_UUID},,DALY,Disability adjusted life years,1.5,numeric\n"
        f"2024-07-31T10:54:15Z,{PATIENT_UUID},,QOLS,Quality of life score,0.95,numeric\n",
        encoding="utf-8",
    )

    # ImagingStudy: DICOM multi-dot OID (1.2.840.10008.1.2) and modality DX
    img_csv = tmp_path / "imaging_studies.csv"
    img_csv.write_text(
        "Id,DATE,PATIENT,ENCOUNTER,SERIES_UID,BODYSITE_CODE,BODYSITE_DESCRIPTION,"
        "MODALITY_CODE,MODALITY_DESCRIPTION,INSTANCE_UID,SOP_CODE,SOP_DESCRIPTION,PROCEDURE_CODE\n"
        f"{IMAGING_UUID},2024-07-31T10:54:15Z,{PATIENT_UUID},{ENCOUNTER_UUID},"
        "1.2.840.99999999.1.1,700016008,Structure of region of internal part of mouth,"
        "DX,Digital Radiography,1.2.840.99999999.1.1.1,1.2.840.10008.1.2,Implicit VR Little Endian,241046008\n",
        encoding="utf-8",
    )

    graph = Graph()
    claims_df = read_synthea_csv(claims_csv)
    meds_df = read_synthea_csv(meds_csv)
    imm_df = read_synthea_csv(imm_csv)
    obs_df = read_synthea_csv(obs_csv)
    img_df = read_synthea_csv(img_csv)

    # Verify genuinely numeric columns remain numeric
    assert pd.api.types.is_numeric_dtype(meds_df["BASE_COST"])
    assert pd.api.types.is_numeric_dtype(imm_df["BASE_COST"])

    Claim(claims_df).convert(graph)
    Medication(meds_df).convert(graph)
    Immunization(imm_df).convert(graph)
    Observation(obs_df).convert(graph)
    ImagingStudy(img_df).convert(graph)

    assert graph.value(claimUri(CLAIM_UUID), SYN.diagnosis1) == Literal(
        "314529007", datatype=SYN["snomed:SNOMED-CT"]
    )
    assert graph.value(claimUri(CLAIM_UUID), SYN.diagnosis2) == Literal(
        "160904001", datatype=SYN["snomed:SNOMED-CT"]
    )
    assert graph.value(medicationUri(0), SYN.code) == Literal(
        "001234", datatype=SYN["umls:RxNorm"]
    )
    assert graph.value(immunizationUri(0), SYN.code) == Literal(
        "08", datatype=SYN["hl7:CVX"]
    )
    assert graph.value(observationUri(0), SYN.code) == Literal(
        "8302-2", datatype=SYN["loinc:LOINC"]
    )
    assert graph.value(observationUri(1), SYN.code) == Literal(
        "QALY", datatype=SYN["loinc:LOINC"]
    )
    assert graph.value(observationUri(2), SYN.code) == Literal(
        "DALY", datatype=SYN["loinc:LOINC"]
    )
    assert graph.value(observationUri(3), SYN.code) == Literal(
        "QOLS", datatype=SYN["loinc:LOINC"]
    )
    assert graph.value(imagingStudyUri(0), SYN.sopCode) == Literal(
        "1.2.840.10008.1.2", datatype=SYN["dicom:DICOM-SOP"]
    )

    # Verify Observation encounter exception still omits encounter for QALY/DALY/QOLS
    for idx in (1, 2, 3):
        assert graph.value(observationUri(idx), SYN.encounterId) is None
        assert graph.value(observationUri(idx), SYN.isOrderedDuring) is None

    conforms, _, report = _validate_shacl(graph)
    assert conforms, report


def test_csv_loader_preserves_legitimate_na_none_unknown_strings(tmp_path):
    obs_csv = tmp_path / "observations.csv"
    obs_csv.write_text(
        "DATE,PATIENT,ENCOUNTER,CODE,DESCRIPTION,VALUE,TYPE\n"
        f"2024-07-31T10:54:15Z,{PATIENT_UUID},{ENCOUNTER_UUID},8302-2,Alcohol use,None,text\n"
        f"2024-07-31T10:54:15Z,{PATIENT_UUID},{ENCOUNTER_UUID},8302-2,Status,NA,text\n"
        f"2024-07-31T10:54:15Z,{PATIENT_UUID},{ENCOUNTER_UUID},8302-2,History,Unknown,text\n",
        encoding="utf-8",
    )
    df = read_synthea_csv(obs_csv)
    graph = Graph()
    Observation(df).convert(graph)

    assert graph.value(observationUri(0), SYN.value) == Literal(
        "None", datatype=RDF.PlainLiteral
    )
    assert graph.value(observationUri(1), SYN.value) == Literal(
        "NA", datatype=RDF.PlainLiteral
    )
    assert graph.value(observationUri(2), SYN.value) == Literal(
        "Unknown", datatype=RDF.PlainLiteral
    )


# ---------------------------------------------------------------------------
# 4.3 Regression Tests (zeros, chunked vs non-chunked)
# ---------------------------------------------------------------------------


def test_chunked_and_non_chunked_conversion_produce_identical_rdf(tmp_path):
    csv_dir = tmp_path / "csv"
    csv_dir.mkdir()
    (csv_dir / "claims.csv").write_text(
        "Id,PATIENTID,PROVIDERID,DEPARTMENTID,PATIENTDEPARTMENTID,"
        "DIAGNOSIS1,DIAGNOSIS2,DIAGNOSIS3,DIAGNOSIS4,DIAGNOSIS5,DIAGNOSIS6,DIAGNOSIS7,DIAGNOSIS8,"
        "CURRENTILLNESSDATE,SERVICEDATE\n"
        f"66666666-6666-6666-6666-666666666661,{PATIENT_UUID},{PROVIDER_UUID},10,10,"
        "314529007,160904001,,,,,,,2024-07-31T10:54:15Z,2024-07-31T10:54:15Z\n"
        f"66666666-6666-6666-6666-666666666662,{PATIENT_UUID},{PROVIDER_UUID},10,10,"
        "314529007,,,,,,,,2024-07-31T10:54:15Z,2024-07-31T10:54:15Z\n"
        f"66666666-6666-6666-6666-666666666663,{PATIENT_UUID},{PROVIDER_UUID},10,10,"
        "160904001,73595000,66383009,,,,,,2024-07-31T10:54:15Z,2024-07-31T10:54:15Z\n",
        encoding="utf-8",
    )

    out_single = tmp_path / "out_single"
    out_chunked = tmp_path / "out_chunked"

    GraphBuilder(csv_dir=csv_dir, model_path=MODEL_PATH, destination_dir=out_single).build(
        chunk_size=500000
    )
    GraphBuilder(csv_dir=csv_dir, model_path=MODEL_PATH, destination_dir=out_chunked).build(
        chunk_size=2
    )

    g_single = Graph()
    g_single.parse(out_single / "claim.ttl", format="turtle")

    g_chunked = Graph()
    chunk_files = sorted(out_chunked.glob("claim_*.ttl"))
    assert len(chunk_files) == 2
    for f in chunk_files:
        g_chunked.parse(f, format="turtle")

    # Compare all non-BNode triples (excluding ontology blank-node IDs)
    from rdflib import BNode

    single_data = {
        t for t in g_single if not any(isinstance(node, BNode) for node in t)
    }
    chunked_data = {
        t for t in g_chunked if not any(isinstance(node, BNode) for node in t)
    }
    assert single_data == chunked_data


# ---------------------------------------------------------------------------
# 4.4 SHACL Validation Tests
# ---------------------------------------------------------------------------


def _base_claim_graph() -> Graph:
    df = pd.DataFrame(
        [
            {
                "Id": CLAIM_UUID,
                "PATIENTID": PATIENT_UUID,
                "PROVIDERID": PROVIDER_UUID,
                "DEPARTMENTID": "10",
                "PATIENTDEPARTMENTID": "10",
                "DIAGNOSIS1": "314529007",
                "DIAGNOSIS2": None,
                "DIAGNOSIS3": None,
                "DIAGNOSIS4": None,
                "DIAGNOSIS5": None,
                "DIAGNOSIS6": None,
                "DIAGNOSIS7": None,
                "DIAGNOSIS8": None,
                "CURRENTILLNESSDATE": "2024-07-31T10:54:15Z",
                "SERVICEDATE": "2024-07-31T10:54:15Z",
            }
        ]
    )
    g = Graph()
    Claim(df).convert(g)
    return g


def test_shacl_accepts_absent_optional_property():
    g = _base_claim_graph()
    conforms, _, report = _validate_shacl(g)
    assert conforms, report


@pytest.mark.parametrize(
    "bad_literal",
    [
        Literal("nan", datatype=SYN["snomed:SNOMED-CT"]),
        Literal("<NA>", datatype=SYN["snomed:SNOMED-CT"]),
        Literal("None", datatype=SYN["snomed:SNOMED-CT"]),
        Literal("", datatype=SYN["snomed:SNOMED-CT"]),
        Literal("   ", datatype=SYN["snomed:SNOMED-CT"]),
        Literal("160904001.0", datatype=SYN["snomed:SNOMED-CT"]),
    ],
)
def test_shacl_rejects_invalid_optional_diagnosis_code(bad_literal):
    g = _base_claim_graph()
    g.add((claimUri(CLAIM_UUID), SYN.diagnosis2, bad_literal))
    conforms, _, _ = _validate_shacl(g)
    assert not conforms


@pytest.mark.parametrize(
    "bad_reason_desc",
    [
        Literal("nan", datatype=RDF.PlainLiteral),
        Literal("<NA>", datatype=RDF.PlainLiteral),
        Literal("None", datatype=RDF.PlainLiteral),
        Literal("", datatype=RDF.PlainLiteral),
        Literal("   ", datatype=RDF.PlainLiteral),
    ],
)
def test_shacl_rejects_invalid_optional_reason_description(bad_reason_desc):
    df = pd.DataFrame(
        [
            {
                "Id": CAREPLAN_UUID,
                "START": "2024-07-31",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "735985000",
                "DESCRIPTION": "Diabetes self management plan",
                "REASONCODE": None,
                "REASONDESCRIPTION": None,
            }
        ]
    )
    g = Graph()
    CarePlan(df).convert(g)
    g.add((carePlanUri(CAREPLAN_UUID), SYN.reasonDescription, bad_reason_desc))
    conforms, _, _ = _validate_shacl(g)
    assert not conforms


def test_shacl_rejects_float_artifact_on_immunization_and_observation_codes():
    imm_df = pd.DataFrame(
        [
            {
                "DATE": "2024-07-31T10:54:15Z",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "08",
                "DESCRIPTION": "Hep B",
                "BASE_COST": 136.0,
            }
        ]
    )
    g_imm = Graph()
    Immunization(imm_df).convert(g_imm)
    g_imm.remove((immunizationUri(0), SYN.code, None))
    g_imm.add((immunizationUri(0), SYN.code, Literal("8.0", datatype=SYN["hl7:CVX"])))
    conforms, _, _ = _validate_shacl(g_imm)
    assert not conforms

    obs_df = pd.DataFrame(
        [
            {
                "DATE": "2024-07-31T10:54:15Z",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "8302-2",
                "DESCRIPTION": "Body Height",
                "VALUE": "170.5",
                "TYPE": "numeric",
            }
        ]
    )
    g_obs = Graph()
    Observation(obs_df).convert(g_obs)
    g_obs.remove((observationUri(0), SYN.code, None))
    g_obs.add((observationUri(0), SYN.code, Literal("8302.0", datatype=SYN["loinc:LOINC"])))
    conforms, _, _ = _validate_shacl(g_obs)
    assert not conforms
