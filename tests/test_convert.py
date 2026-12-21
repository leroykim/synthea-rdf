import os
from pathlib import Path
import pandas as pd
import pytest
from synthea_rdf.graph import GraphBuilder

MODEL_PATH = Path("./synthea_ontology/synthea_ontology.ttl")
CSV_DIR = Path(
    os.environ.get("SYNTHEA_CSV_DIR", "./csv/synthea_sample_data_csv_latest")
)
DEST_PATH_ENV = os.environ.get("SYNTHEA_TEST_DEST_DIR")
MAX_ROWS = int(os.environ.get("SYNTHEA_TEST_MAX_ROWS", "1000"))
CSV_DTYPES = {
    "allergies.csv": {"CODE": str, "SYSTEM": str},
    "conditions.csv": {"CODE": str, "SYSTEM": str},
    "procedures.csv": {"CODE": str, "SYSTEM": str},
}


@pytest.fixture
def dest_path(tmp_path):
    if DEST_PATH_ENV:
        path = Path(DEST_PATH_ENV)
        path.mkdir(parents=True, exist_ok=True)
        return path
    return tmp_path


@pytest.fixture
def builder(dest_path):
    return GraphBuilder(
        csv_dir=CSV_DIR,
        model_path=MODEL_PATH,
        destination_dir=dest_path,
    )


def _load_csv(filename: str) -> pd.DataFrame:
    csv_path = CSV_DIR / filename
    if not csv_path.exists():
        pytest.skip(f"Synthea CSV file not found: {csv_path}")
    nrows = MAX_ROWS if MAX_ROWS > 0 else None
    return pd.read_csv(csv_path, nrows=nrows, dtype=CSV_DTYPES.get(filename))


def _assert_ttl_created(output_file: Path):
    assert output_file.exists(), f"Expected output file was not created: {output_file}"
    assert output_file.stat().st_size > 0, f"Output file is empty: {output_file}"


def test_convert_allergy(builder, dest_path):
    df = _load_csv("allergies.csv")
    output_file = dest_path / "allergy.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertAllergy(df)
    _assert_ttl_created(output_file)


def test_convert_careplan(builder, dest_path):
    df = _load_csv("careplans.csv")
    output_file = dest_path / "careplan.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertCarePlan(df)
    _assert_ttl_created(output_file)


def test_convert_claim(builder, dest_path):
    df = _load_csv("claims.csv")
    output_file = dest_path / "claim.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertClaim(df)
    _assert_ttl_created(output_file)


def test_convert_claimTransaction(builder, dest_path):
    df = _load_csv("claims_transactions.csv")
    output_file = dest_path / "claim_transaction.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertClaimTransaction(df)
    _assert_ttl_created(output_file)


def test_convert_condition(builder, dest_path):
    df = _load_csv("conditions.csv")
    output_file = dest_path / "condition.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertCondition(df)
    _assert_ttl_created(output_file)


def test_convert_device(builder, dest_path):
    df = _load_csv("devices.csv")
    output_file = dest_path / "device.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertDevice(df)
    _assert_ttl_created(output_file)


def test_convert_encounter(builder, dest_path):
    df = _load_csv("encounters.csv")
    output_file = dest_path / "encounter.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertEncounter(df)
    _assert_ttl_created(output_file)


def test_convert_imagingStudy(builder, dest_path):
    df = _load_csv("imaging_studies.csv")
    output_file = dest_path / "imaging_study.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertImagingStudy(df)
    _assert_ttl_created(output_file)


def test_convert_immunization(builder, dest_path):
    df = _load_csv("immunizations.csv")
    output_file = dest_path / "immunization.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertImmunization(df)
    _assert_ttl_created(output_file)


def test_convert_medication(builder, dest_path):
    df = _load_csv("medications.csv")
    output_file = dest_path / "medication.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertMedication(df)
    _assert_ttl_created(output_file)


def test_convert_observation(builder, dest_path):
    df = _load_csv("observations.csv")
    output_file = dest_path / "observation.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertObservation(df)
    _assert_ttl_created(output_file)


def test_convert_organization(builder, dest_path):
    df = _load_csv("organizations.csv")
    output_file = dest_path / "organization.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertOrganization(df)
    _assert_ttl_created(output_file)


def test_convert_patient(builder, dest_path):
    df = _load_csv("patients.csv")
    output_file = dest_path / "patient.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertPatient(df)
    _assert_ttl_created(output_file)


def test_convert_payer(builder, dest_path):
    df = _load_csv("payers.csv")
    output_file = dest_path / "payer.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertPayer(df)
    _assert_ttl_created(output_file)


def test_convert_payerTransition(builder, dest_path):
    df = _load_csv("payer_transitions.csv")
    output_file = dest_path / "payer_transition.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertPayerTransition(df)
    _assert_ttl_created(output_file)


def test_convert_procedure(builder, dest_path):
    df = _load_csv("procedures.csv")
    output_file = dest_path / "procedure.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertProcedure(df)
    _assert_ttl_created(output_file)


def test_convert_provider(builder, dest_path):
    df = _load_csv("providers.csv")
    output_file = dest_path / "provider.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertProvider(df)
    _assert_ttl_created(output_file)


def test_convert_supply(builder, dest_path):
    df = _load_csv("supplies.csv")
    output_file = dest_path / "supply.ttl"
    output_file.unlink(missing_ok=True)
    builder.convertSupply(df)
    _assert_ttl_created(output_file)


def test_convert_all(builder, dest_path, tmp_path):
    if not CSV_DIR.exists():
        pytest.skip(f"Synthea CSV directory not found: {CSV_DIR}")

    existing_csvs = [
        filename
        for filename in builder.RESOURCE_DICT
        if (CSV_DIR / filename).exists()
    ]
    if not existing_csvs:
        pytest.skip(f"No Synthea CSV files found in: {CSV_DIR}")

    if MAX_ROWS > 0:
        sliced_csv_dir = tmp_path / "csv"
        sliced_csv_dir.mkdir()
        for filename in existing_csvs:
            pd.read_csv(
                CSV_DIR / filename,
                nrows=MAX_ROWS,
                dtype=CSV_DTYPES.get(filename),
            ).to_csv(sliced_csv_dir / filename, index=False)
        target_builder = GraphBuilder(
            csv_dir=sliced_csv_dir,
            model_path=MODEL_PATH,
            destination_dir=dest_path,
        )
    else:
        target_builder = builder

    graph = target_builder.build()
    assert graph == target_builder.graph
    ttl_files = list(dest_path.glob("*.ttl"))
    assert len(ttl_files) >= len(existing_csvs)
