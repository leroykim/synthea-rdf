"""Tests for Phase 1 required CSV column preservation, OWL, and SHACL validation."""

from pathlib import Path
import warnings

import pandas as pd
import pytest
from rdflib import Graph, Literal
from rdflib.namespace import RDF, XSD

from abstract.namespace import SYN
from abstract.uri import allergyUri, conditionUri, procedureUri, providerUri
from synthea_rdf.resource import Allergy, Condition, Procedure, Provider

ONTOLOGY_PATH = Path("./synthea_ontology/synthea_ontology.ttl")
SHAPES_PATH = Path("./synthea_ontology/synthea_shapes.ttl")

PATIENT_UUID = "11111111-1111-1111-1111-111111111111"
ENCOUNTER_UUID = "22222222-2222-2222-2222-222222222222"
PROVIDER_UUID = "33333333-3333-3333-3333-333333333333"
ORG_UUID = "44444444-4444-4444-4444-444444444444"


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


def _sample_allergy_df(rows):
    return pd.DataFrame(rows)


def _sample_condition_df(rows):
    return pd.DataFrame(rows)


def _sample_procedure_df(rows):
    return pd.DataFrame(rows)


def _sample_provider_df(rows):
    return pd.DataFrame(rows)


def test_ontology_and_shapes_parse_cleanly():
    ont = Graph()
    ont.parse(ONTOLOGY_PATH, format="turtle")
    assert len(ont) > 0

    shapes = Graph()
    shapes.parse(SHAPES_PATH, format="turtle")
    assert len(shapes) > 0


def test_allergy_code_datatypes_for_snomed_rxnorm_unknown():
    df = _sample_allergy_df(
        [
            {
                "START": "2020-01-10",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "609328004",
                "SYSTEM": "SNOMED-CT",
                "DESCRIPTION": "Allergic disposition (finding)",
            },
            {
                "START": "2020-01-11",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "007980",
                "SYSTEM": "RxNorm",
                "DESCRIPTION": "Penicillin G",
            },
            {
                "START": "2020-01-12",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "111088007",
                "SYSTEM": "Unknown",
                "DESCRIPTION": "Latex (substance)",
            },
        ]
    )
    graph = Graph()
    Allergy(df).convert(graph)

    snomed_code = graph.value(allergyUri(0), SYN.code)
    assert snomed_code == Literal("609328004", datatype=SYN["snomed:SNOMED-CT"])

    rxnorm_code = graph.value(allergyUri(1), SYN.code)
    assert rxnorm_code == Literal("007980", datatype=SYN["umls:RxNorm"])

    unknown_code = graph.value(allergyUri(2), SYN.code)
    assert unknown_code == Literal("111088007", datatype=RDF.PlainLiteral)
    assert graph.value(allergyUri(2), SYN.system) == Literal(
        "Unknown", datatype=RDF.PlainLiteral
    )

    conforms, _, report_text = _validate_shacl(graph)
    assert conforms, report_text


def test_condition_system_and_non_snomed_code():
    df = _sample_condition_df(
        [
            {
                "START": "2024-07-31",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "SYSTEM": "SNOMED-CT",
                "CODE": "314529007",
                "DESCRIPTION": "Medication review due (situation)",
            },
            {
                "START": "2024-08-01",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "SYSTEM": "ICD-10-CM",
                "CODE": "E11.9",
                "DESCRIPTION": "Type 2 diabetes mellitus without complications",
            },
        ]
    )
    graph = Graph()
    Condition(df).convert(graph)

    assert graph.value(conditionUri(0), SYN.system) == Literal(
        "SNOMED-CT", datatype=RDF.PlainLiteral
    )
    assert graph.value(conditionUri(0), SYN.code) == Literal(
        "314529007", datatype=SYN["snomed:SNOMED-CT"]
    )

    assert graph.value(conditionUri(1), SYN.system) == Literal(
        "ICD-10-CM", datatype=RDF.PlainLiteral
    )
    assert graph.value(conditionUri(1), SYN.code) == Literal(
        "E11.9", datatype=RDF.PlainLiteral
    )

    conforms, _, report_text = _validate_shacl(graph)
    assert conforms, report_text


def test_procedure_system_and_non_snomed_code():
    df = _sample_procedure_df(
        [
            {
                "START": "2024-07-31T10:54:15Z",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "SYSTEM": "SNOMED-CT",
                "CODE": "430193006",
                "DESCRIPTION": "Medication reconciliation (procedure)",
                "BASE_COST": 862.80,
            },
            {
                "START": "2024-08-01T10:54:15Z",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "SYSTEM": "CPT",
                "CODE": "00100",
                "DESCRIPTION": "Anesthesia procedure",
                "BASE_COST": 120.00,
            },
        ]
    )
    graph = Graph()
    Procedure(df).convert(graph)

    assert graph.value(procedureUri(0), SYN.system) == Literal(
        "SNOMED-CT", datatype=RDF.PlainLiteral
    )
    assert graph.value(procedureUri(0), SYN.code) == Literal(
        "430193006", datatype=SYN["snomed:SNOMED-CT"]
    )

    assert graph.value(procedureUri(1), SYN.system) == Literal(
        "CPT", datatype=RDF.PlainLiteral
    )
    assert graph.value(procedureUri(1), SYN.code) == Literal(
        "00100", datatype=RDF.PlainLiteral
    )

    conforms, _, report_text = _validate_shacl(graph)
    assert conforms, report_text


def test_provider_encounters_and_procedures_including_zero():
    df = _sample_provider_df(
        [
            {
                "Id": PROVIDER_UUID,
                "ORGANIZATION": ORG_UUID,
                "NAME": "Jane Doe",
                "GENDER": "F",
                "SPECIALITY": "GENERAL PRACTICE",
                "ADDRESS": "123 Main St",
                "CITY": "Boston",
                "ENCOUNTERS": 0,
                "PROCEDURES": 0,
            },
            {
                "Id": "55555555-5555-5555-5555-555555555555",
                "ORGANIZATION": ORG_UUID,
                "NAME": "John Smith",
                "GENDER": "M",
                "SPECIALITY": "SURGERY",
                "ADDRESS": "456 Oak Ave",
                "CITY": "Cambridge",
                "ENCOUNTERS": 308,
                "PROCEDURES": 12,
            },
        ]
    )
    graph = Graph()
    Provider(df).convert(graph)

    p0 = providerUri(PROVIDER_UUID)
    assert graph.value(p0, SYN.encounters) == Literal("0", datatype=XSD.integer)
    assert graph.value(p0, SYN.procedures) == Literal("0", datatype=XSD.integer)
    assert graph.value(p0, SYN.utilization) is None

    p1 = providerUri("55555555-5555-5555-5555-555555555555")
    assert graph.value(p1, SYN.encounters) == Literal("308", datatype=XSD.integer)
    assert graph.value(p1, SYN.procedures) == Literal("12", datatype=XSD.integer)
    assert graph.value(p1, SYN.utilization) is None

    conforms, _, report_text = _validate_shacl(graph)
    assert conforms, report_text


def test_provider_legacy_utilization_backward_compatibility():
    df = _sample_provider_df(
        [
            {
                "Id": PROVIDER_UUID,
                "ORGANIZATION": ORG_UUID,
                "NAME": "Legacy Doctor",
                "GENDER": "M",
                "SPECIALITY": "INTERNAL MEDICINE",
                "ADDRESS": "789 Pine Rd",
                "CITY": "Worcester",
                "UTILIZATION": 42,
            }
        ]
    )
    graph = Graph()
    Provider(df).convert(graph)

    p = providerUri(PROVIDER_UUID)
    assert graph.value(p, SYN.utilization) == Literal("42", datatype=XSD.integer)
    assert graph.value(p, SYN.encounters) is None
    assert graph.value(p, SYN.procedures) is None

    conforms, _, report_text = _validate_shacl(graph)
    assert conforms, report_text


def test_code_float_artifact_not_introduced_when_nan_present():
    df = _sample_allergy_df(
        [
            {
                "START": "2020-01-10",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": 609328004.0,
                "SYSTEM": "Unknown",
                "DESCRIPTION": "Allergic disposition (finding)",
            },
            {
                "START": "2020-01-11",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": float("nan"),
                "SYSTEM": "Unknown",
                "DESCRIPTION": "Missing code row",
            },
        ]
    )
    graph = Graph()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        Allergy(df).convert(graph)

    assert any("Missing required CODE" in str(w.message) for w in caught)
    assert graph.value(allergyUri(0), SYN.code) == Literal(
        "609328004", datatype=RDF.PlainLiteral
    )
    assert graph.value(allergyUri(1), SYN.code) is None

    conforms, _, _ = _validate_shacl(graph)
    assert not conforms


@pytest.mark.parametrize("missing_field", ["allergy_code", "condition_system", "procedure_system", "provider_procedures"])
def test_shacl_detects_missing_required_properties(missing_field):
    graph = Graph()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        if missing_field == "allergy_code":
            Allergy(
                _sample_allergy_df(
                    [
                        {
                            "START": "2020-01-10",
                            "PATIENT": PATIENT_UUID,
                            "ENCOUNTER": ENCOUNTER_UUID,
                            "CODE": "",
                            "SYSTEM": "Unknown",
                            "DESCRIPTION": "Allergy",
                        }
                    ]
                )
            ).convert(graph)
        elif missing_field == "condition_system":
            Condition(
                _sample_condition_df(
                    [
                        {
                            "START": "2024-07-31",
                            "PATIENT": PATIENT_UUID,
                            "ENCOUNTER": ENCOUNTER_UUID,
                            "SYSTEM": None,
                            "CODE": "314529007",
                            "DESCRIPTION": "Condition",
                        }
                    ]
                )
            ).convert(graph)
        elif missing_field == "procedure_system":
            Procedure(
                _sample_procedure_df(
                    [
                        {
                            "START": "2024-07-31T10:54:15Z",
                            "PATIENT": PATIENT_UUID,
                            "ENCOUNTER": ENCOUNTER_UUID,
                            "SYSTEM": "nan",
                            "CODE": "430193006",
                            "DESCRIPTION": "Procedure",
                            "BASE_COST": 100.0,
                        }
                    ]
                )
            ).convert(graph)
        elif missing_field == "provider_procedures":
            Provider(
                _sample_provider_df(
                    [
                        {
                            "Id": PROVIDER_UUID,
                            "ORGANIZATION": ORG_UUID,
                            "NAME": "Incomplete Provider",
                            "GENDER": "F",
                            "SPECIALITY": "GENERAL PRACTICE",
                            "ADDRESS": "123 Main St",
                            "CITY": "Boston",
                            "ENCOUNTERS": 10,
                            "PROCEDURES": None,
                        }
                    ]
                )
            ).convert(graph)

    assert len(caught) >= 1
    conforms, _, _ = _validate_shacl(graph)
    assert not conforms


@pytest.mark.parametrize("encounters,procedures", [(-1, 0), (5, -2)])
def test_shacl_rejects_negative_provider_counts(encounters, procedures):
    df = _sample_provider_df(
        [
            {
                "Id": PROVIDER_UUID,
                "ORGANIZATION": ORG_UUID,
                "NAME": "Negative Count Provider",
                "GENDER": "F",
                "SPECIALITY": "GENERAL PRACTICE",
                "ADDRESS": "123 Main St",
                "CITY": "Boston",
                "ENCOUNTERS": encounters,
                "PROCEDURES": procedures,
            }
        ]
    )
    graph = Graph()
    Provider(df).convert(graph)

    conforms, _, _ = _validate_shacl(graph)
    assert not conforms


def test_shacl_rejects_wrong_terminology_datatype_for_unknown_allergy():
    df = _sample_allergy_df(
        [
            {
                "START": "2020-01-12",
                "PATIENT": PATIENT_UUID,
                "ENCOUNTER": ENCOUNTER_UUID,
                "CODE": "111088007",
                "SYSTEM": "Unknown",
                "DESCRIPTION": "Latex (substance)",
            }
        ]
    )
    graph = Graph()
    Allergy(df).convert(graph)

    # Manually replace syn:code with an incorrect SNOMED-CT datatype while system is Unknown
    subject = allergyUri(0)
    graph.remove((subject, SYN.code, None))
    graph.add((subject, SYN.code, Literal("111088007", datatype=SYN["snomed:SNOMED-CT"])))

    conforms, _, _ = _validate_shacl(graph)
    assert not conforms
