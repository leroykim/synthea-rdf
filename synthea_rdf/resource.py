import warnings
from rdflib.namespace import RDF
from alive_progress import alive_bar
from abstract import Resource
from abstract.namespace import SYN
from abstract.literal import (
    dateLiteral,
    dateTimeLiteral,
    decimalLiteral,
    dicomUidLiteral,
    dicomDcmLiteral,
    dicomSopLiteral,
    fdaUdiLiteral,
    hl7CvxLiteral,
    integerLiteral,
    loincLiteral,
    plainLiteral,
    snomedCtLiteral,
    umlsRxnormLiteral,
    urnUuidLiteral,
)
from abstract.uri import (
    allergyUri,
    carePlanUri,
    claimUri,
    claimTransactionUri,
    conditionUri,
    deviceUri,
    encounterUri,
    imagingStudyUri,
    immunizationUri,
    medicationUri,
    observationUri,
    organizationUri,
    patientUri,
    payerUri,
    payertransitionUri,
    procedureUri,
    providerUri,
    supplyUri,
)
from .csv_utils import (
    add_optional_literal,
    add_required_literal,
    get_required_id,
    normalize_code,
    normalize_decimal,
    normalize_integer,
    normalize_string,
)

# from .trust import generate_user_trust, generate_org_trust, generate_veracity


"""
Issue:
    - [ ] Confusing naming convention for the following data properties:
        - syn:start
        - syn:startDate
        - syn:startDateTime
        - syn:date
        - syn:dateTime
"""


def _code_literal_for_system(code_str, system_str):
    """Build an RDF Literal for a clinical code according to its code system.

    Known terminology systems map to their dedicated Synthea datatypes.
    Unknown or unrecognized systems fall back to ``rdf:PlainLiteral`` so that
    no incorrect terminology datatype is assigned.
    """
    normalized_system = system_str.strip().upper() if system_str else ""
    if normalized_system == "SNOMED-CT":
        return snomedCtLiteral(code_str)
    if normalized_system == "RXNORM":
        return umlsRxnormLiteral(code_str)
    if normalized_system == "LOINC":
        return loincLiteral(code_str)
    if normalized_system in {"CVX", "HL7:CVX"}:
        return hl7CvxLiteral(code_str)
    return plainLiteral(code_str)


class Allergy(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        """Convert Allergy rows to RDF triples.

        Preserves ``CODE`` with a datatype determined by ``SYSTEM``
        (``SNOMED-CT``, ``RxNorm``, or ``rdf:PlainLiteral`` for ``Unknown`` /
        unrecognized systems).
        """
        rows = self.__resource_df.shape[0]
        columns = set(self.__resource_df.columns)
        if "CODE" not in columns:
            warnings.warn(
                "Required column 'CODE' is missing from Allergy dataset.",
                UserWarning,
                stacklevel=2,
            )
        if "SYSTEM" not in columns:
            warnings.warn(
                "Required column 'SYSTEM' is missing from Allergy dataset.",
                UserWarning,
                stacklevel=2,
            )

        with alive_bar(rows, force_tty=True, title="Allergy Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                allergy = allergyUri(index)
                patient_id = get_required_id(
                    row["PATIENT"],
                    resource_name="Allergy",
                    field_name="PATIENT",
                    row_index=index,
                )
                encounter_id = get_required_id(
                    row["ENCOUNTER"],
                    resource_name="Allergy",
                    field_name="ENCOUNTER",
                    row_index=index,
                )

                # Data Properties
                graph.add((allergy, RDF.type, SYN.Allergy))
                add_required_literal(
                    graph,
                    allergy,
                    SYN.startDate,
                    row["START"],
                    dateLiteral,
                    resource_name="Allergy",
                    field_name="START",
                    row_index=index,
                )
                if patient_id is not None:
                    graph.add((allergy, SYN.patientId, urnUuidLiteral(patient_id)))
                if encounter_id is not None:
                    graph.add((allergy, SYN.encounterId, urnUuidLiteral(encounter_id)))

                system_val = (
                    normalize_string(row["SYSTEM"]) if "SYSTEM" in columns else None
                )
                if system_val is not None:
                    graph.add((allergy, SYN.system, plainLiteral(system_val)))
                elif "SYSTEM" in columns:
                    warnings.warn(
                        f"Missing required SYSTEM value for Allergy row {index}.",
                        UserWarning,
                        stacklevel=2,
                    )

                code_val = normalize_code(row["CODE"]) if "CODE" in columns else None
                if code_val is not None:
                    graph.add(
                        (
                            allergy,
                            SYN.code,
                            _code_literal_for_system(code_val, system_val),
                        )
                    )
                elif "CODE" in columns:
                    warnings.warn(
                        f"Missing required CODE value for Allergy row {index}.",
                        UserWarning,
                        stacklevel=2,
                    )

                add_required_literal(
                    graph,
                    allergy,
                    SYN.description,
                    row["DESCRIPTION"],
                    plainLiteral,
                    resource_name="Allergy",
                    field_name="DESCRIPTION",
                    row_index=index,
                )

                # Object Properties
                if patient_id is not None:
                    patient = patientUri(patient_id)
                    graph.add((allergy, SYN.isAbout, patient))
                    graph.add((patient, SYN.hasAllergy, allergy))
                if encounter_id is not None:
                    encounter = encounterUri(encounter_id)
                    graph.add((allergy, SYN.isDiagnosedDuring, encounter))
                    graph.add((encounter, SYN.hasDiagnosed, allergy))

                bar()


class CarePlan(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        rows = self.__resource_df.shape[0]
        columns = set(self.__resource_df.columns)
        with alive_bar(rows, force_tty=True, title="CarePlan Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                careplan_id = get_required_id(
                    row["Id"],
                    resource_name="CarePlan",
                    field_name="Id",
                    row_index=index,
                    raise_on_missing=True,
                )
                careplan = carePlanUri(careplan_id)
                patient_id = get_required_id(
                    row["PATIENT"],
                    resource_name="CarePlan",
                    field_name="PATIENT",
                    row_index=index,
                )
                encounter_id = get_required_id(
                    row["ENCOUNTER"],
                    resource_name="CarePlan",
                    field_name="ENCOUNTER",
                    row_index=index,
                )

                # Data Properties
                graph.add((careplan, RDF.type, SYN.CarePlan))
                add_required_literal(
                    graph,
                    careplan,
                    SYN.start,
                    row["START"],
                    dateLiteral,
                    resource_name="CarePlan",
                    field_name="START",
                    row_index=index,
                )
                if patient_id is not None:
                    graph.add((careplan, SYN.patientId, urnUuidLiteral(patient_id)))
                if encounter_id is not None:
                    graph.add((careplan, SYN.encounterId, urnUuidLiteral(encounter_id)))
                add_required_literal(
                    graph,
                    careplan,
                    SYN.code,
                    row["CODE"],
                    snomedCtLiteral,
                    resource_name="CarePlan",
                    field_name="CODE",
                    row_index=index,
                    normalizer=normalize_code,
                )
                add_required_literal(
                    graph,
                    careplan,
                    SYN.description,
                    row["DESCRIPTION"],
                    plainLiteral,
                    resource_name="CarePlan",
                    field_name="DESCRIPTION",
                    row_index=index,
                )
                if "REASONCODE" in columns:
                    add_optional_literal(
                        graph,
                        careplan,
                        SYN.reasonCode,
                        row["REASONCODE"],
                        snomedCtLiteral,
                        normalizer=normalize_code,
                    )
                if "REASONDESCRIPTION" in columns:
                    add_optional_literal(
                        graph,
                        careplan,
                        SYN.reasonDescription,
                        row["REASONDESCRIPTION"],
                        plainLiteral,
                    )

                # Object Properties
                if patient_id is not None:
                    patient = patientUri(patient_id)
                    graph.add((careplan, SYN.isAbout, patient))
                    graph.add((patient, SYN.hasCarePlan, careplan))
                if encounter_id is not None:
                    encounter = encounterUri(encounter_id)
                    graph.add((careplan, SYN.isOrderedDuring, encounter))
                    graph.add((encounter, SYN.hasOrdered, careplan))

                bar()


class Claim(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        """
        Object properties covered by other resource conversion:
            - [x] syn:Claim syn:hasTransaction syn:ClaimTransaction
        """
        rows = self.__resource_df.shape[0]
        columns = set(self.__resource_df.columns)
        diagnosis_fields = [
            (f"DIAGNOSIS{i}", getattr(SYN, f"diagnosis{i}")) for i in range(1, 9)
        ]
        with alive_bar(rows, force_tty=True, title="Claim Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                claim_id = get_required_id(
                    row["Id"],
                    resource_name="Claim",
                    field_name="Id",
                    row_index=index,
                    raise_on_missing=True,
                )
                claim = claimUri(claim_id)
                patient_id = get_required_id(
                    row["PATIENTID"],
                    resource_name="Claim",
                    field_name="PATIENTID",
                    row_index=index,
                )
                provider_id = get_required_id(
                    row["PROVIDERID"],
                    resource_name="Claim",
                    field_name="PROVIDERID",
                    row_index=index,
                )

                # Data Properties
                graph.add((claim, RDF.type, SYN.Claim))
                graph.add((claim, SYN.id, urnUuidLiteral(claim_id)))
                if patient_id is not None:
                    graph.add((claim, SYN.patientId, urnUuidLiteral(patient_id)))
                if provider_id is not None:
                    graph.add((claim, SYN.providerId, urnUuidLiteral(provider_id)))
                add_required_literal(
                    graph,
                    claim,
                    SYN.departmentId,
                    row["DEPARTMENTID"],
                    integerLiteral,
                    resource_name="Claim",
                    field_name="DEPARTMENTID",
                    row_index=index,
                    normalizer=normalize_integer,
                )
                add_required_literal(
                    graph,
                    claim,
                    SYN.patientDepartmentId,
                    row["PATIENTDEPARTMENTID"],
                    integerLiteral,
                    resource_name="Claim",
                    field_name="PATIENTDEPARTMENTID",
                    row_index=index,
                    normalizer=normalize_integer,
                )
                for csv_col, predicate in diagnosis_fields:
                    if csv_col in columns:
                        add_optional_literal(
                            graph,
                            claim,
                            predicate,
                            row[csv_col],
                            snomedCtLiteral,
                            normalizer=normalize_code,
                        )
                add_required_literal(
                    graph,
                    claim,
                    SYN.currentIllnessDate,
                    row["CURRENTILLNESSDATE"],
                    dateTimeLiteral,
                    resource_name="Claim",
                    field_name="CURRENTILLNESSDATE",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    claim,
                    SYN.serviceDate,
                    row["SERVICEDATE"],
                    dateTimeLiteral,
                    resource_name="Claim",
                    field_name="SERVICEDATE",
                    row_index=index,
                )

                # Object Properties
                if patient_id is not None:
                    patient = patientUri(patient_id)
                    graph.add((claim, SYN.isAssociatedWith, patient))
                    graph.add((patient, SYN.hasClaim, claim))
                if provider_id is not None:
                    provider = providerUri(provider_id)
                    graph.add((claim, SYN.isFiledBy, provider))
                    graph.add((provider, SYN.hasFiled, claim))

                bar()


class ClaimTransaction(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        rows = self.__resource_df.shape[0]
        with alive_bar(
            rows, force_tty=True, title="ClaimTransaction Conversion"
        ) as bar:
            for index, row in self.__resource_df.iterrows():
                tx_id = get_required_id(
                    row["ID"],
                    resource_name="ClaimTransaction",
                    field_name="ID",
                    row_index=index,
                    raise_on_missing=True,
                )
                claimtransaction = claimTransactionUri(tx_id)
                claim_id = get_required_id(
                    row["CLAIMID"],
                    resource_name="ClaimTransaction",
                    field_name="CLAIMID",
                    row_index=index,
                )
                patient_id = get_required_id(
                    row["PATIENTID"],
                    resource_name="ClaimTransaction",
                    field_name="PATIENTID",
                    row_index=index,
                )
                provider_id = get_required_id(
                    row["PROVIDERID"],
                    resource_name="ClaimTransaction",
                    field_name="PROVIDERID",
                    row_index=index,
                )
                org_id = get_required_id(
                    row["PLACEOFSERVICE"],
                    resource_name="ClaimTransaction",
                    field_name="PLACEOFSERVICE",
                    row_index=index,
                )

                # Data Properties
                graph.add((claimtransaction, RDF.type, SYN.ClaimTransaction))
                graph.add((claimtransaction, SYN.id, urnUuidLiteral(tx_id)))
                if claim_id is not None:
                    graph.add(
                        (claimtransaction, SYN.claimId, urnUuidLiteral(claim_id))
                    )
                add_required_literal(
                    graph,
                    claimtransaction,
                    SYN.chargeId,
                    row["CHARGEID"],
                    integerLiteral,
                    resource_name="ClaimTransaction",
                    field_name="CHARGEID",
                    row_index=index,
                    normalizer=normalize_integer,
                )
                if patient_id is not None:
                    graph.add(
                        (claimtransaction, SYN.patientId, urnUuidLiteral(patient_id))
                    )
                add_required_literal(
                    graph,
                    claimtransaction,
                    SYN.type,
                    row["TYPE"],
                    plainLiteral,
                    resource_name="ClaimTransaction",
                    field_name="TYPE",
                    row_index=index,
                )
                if org_id is not None:
                    graph.add(
                        (
                            claimtransaction,
                            SYN.placeOfService,
                            urnUuidLiteral(org_id),
                        )
                    )
                add_required_literal(
                    graph,
                    claimtransaction,
                    SYN.procedureCode,
                    row["PROCEDURECODE"],
                    snomedCtLiteral,
                    resource_name="ClaimTransaction",
                    field_name="PROCEDURECODE",
                    row_index=index,
                    normalizer=normalize_code,
                )
                if provider_id is not None:
                    graph.add(
                        (claimtransaction, SYN.providerId, urnUuidLiteral(provider_id))
                    )

                # Object Properties
                if claim_id is not None:
                    claim = claimUri(claim_id)
                    graph.add((claimtransaction, SYN.isTransactionFor, claim))
                    graph.add((claim, SYN.hasTransaction, claimtransaction))
                if patient_id is not None:
                    patient = patientUri(patient_id)
                    graph.add((claimtransaction, SYN.isAssociatedWith, patient))
                    graph.add((patient, SYN.hasClaimTransaction, claimtransaction))
                if provider_id is not None:
                    provider = providerUri(provider_id)
                    graph.add((claimtransaction, SYN.isAssociatedWith, provider))
                    graph.add((provider, SYN.hasClaimTransaction, claimtransaction))
                if org_id is not None:
                    organization = organizationUri(org_id)
                    graph.add((claimtransaction, SYN.hasPlaceOfService, organization))
                    graph.add((organization, SYN.hasClaimTransaction, claimtransaction))

                bar()


class Condition(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        rows = self.__resource_df.shape[0]
        columns = set(self.__resource_df.columns)
        if "SYSTEM" not in columns:
            warnings.warn(
                "Required column 'SYSTEM' is missing from Condition dataset.",
                UserWarning,
                stacklevel=2,
            )

        with alive_bar(rows, force_tty=True, title="Condition Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                condition = conditionUri(index)
                patient_id = get_required_id(
                    row["PATIENT"],
                    resource_name="Condition",
                    field_name="PATIENT",
                    row_index=index,
                )
                encounter_id = get_required_id(
                    row["ENCOUNTER"],
                    resource_name="Condition",
                    field_name="ENCOUNTER",
                    row_index=index,
                )

                # Data Properties
                graph.add((condition, RDF.type, SYN.Condition))
                add_required_literal(
                    graph,
                    condition,
                    SYN.startDate,
                    row["START"],
                    dateLiteral,
                    resource_name="Condition",
                    field_name="START",
                    row_index=index,
                )
                if patient_id is not None:
                    graph.add((condition, SYN.patientId, urnUuidLiteral(patient_id)))
                if encounter_id is not None:
                    graph.add(
                        (condition, SYN.encounterId, urnUuidLiteral(encounter_id))
                    )

                system_val = (
                    normalize_string(row["SYSTEM"]) if "SYSTEM" in columns else None
                )
                if system_val is not None:
                    graph.add((condition, SYN.system, plainLiteral(system_val)))
                elif "SYSTEM" in columns:
                    warnings.warn(
                        f"Missing required SYSTEM value for Condition row {index}.",
                        UserWarning,
                        stacklevel=2,
                    )

                code_val = normalize_code(row["CODE"])
                if code_val is not None:
                    graph.add(
                        (
                            condition,
                            SYN.code,
                            _code_literal_for_system(code_val, system_val),
                        )
                    )
                else:
                    warnings.warn(
                        f"Missing required CODE value for Condition row {index}.",
                        UserWarning,
                        stacklevel=2,
                    )

                add_required_literal(
                    graph,
                    condition,
                    SYN.description,
                    row["DESCRIPTION"],
                    plainLiteral,
                    resource_name="Condition",
                    field_name="DESCRIPTION",
                    row_index=index,
                )

                # Object Properties
                if patient_id is not None:
                    patient = patientUri(patient_id)
                    graph.add((condition, SYN.isAbout, patient))
                    graph.add((patient, SYN.hasHistoryOf, condition))
                if encounter_id is not None:
                    encounter = encounterUri(encounter_id)
                    graph.add((condition, SYN.isDiagnosedDuring, encounter))
                    graph.add((encounter, SYN.hasDiagnosed, condition))

                bar()


class Device(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        rows = self.__resource_df.shape[0]
        with alive_bar(rows, force_tty=True, title="Device Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                device = deviceUri(index)
                patient_id = get_required_id(
                    row["PATIENT"],
                    resource_name="Device",
                    field_name="PATIENT",
                    row_index=index,
                )
                encounter_id = get_required_id(
                    row["ENCOUNTER"],
                    resource_name="Device",
                    field_name="ENCOUNTER",
                    row_index=index,
                )

                # Data Properties
                graph.add((device, RDF.type, SYN.Device))
                add_required_literal(
                    graph,
                    device,
                    SYN.startDateTime,
                    row["START"],
                    dateTimeLiteral,
                    resource_name="Device",
                    field_name="START",
                    row_index=index,
                )
                if patient_id is not None:
                    graph.add((device, SYN.patientId, urnUuidLiteral(patient_id)))
                if encounter_id is not None:
                    graph.add((device, SYN.encounterId, urnUuidLiteral(encounter_id)))
                add_required_literal(
                    graph,
                    device,
                    SYN.code,
                    row["CODE"],
                    snomedCtLiteral,
                    resource_name="Device",
                    field_name="CODE",
                    row_index=index,
                    normalizer=normalize_code,
                )
                add_required_literal(
                    graph,
                    device,
                    SYN.description,
                    row["DESCRIPTION"],
                    plainLiteral,
                    resource_name="Device",
                    field_name="DESCRIPTION",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    device,
                    SYN.udi,
                    row["UDI"],
                    fdaUdiLiteral,
                    resource_name="Device",
                    field_name="UDI",
                    row_index=index,
                )

                # Object Properties
                if patient_id is not None:
                    patient = patientUri(patient_id)
                    graph.add((device, SYN.hasMeasured, patient))
                    graph.add((patient, SYN.isMeasuredBy, device))
                if encounter_id is not None:
                    encounter = encounterUri(encounter_id)
                    graph.add((device, SYN.isOrderedDuring, encounter))
                    graph.add((encounter, SYN.hasOrdered, device))

                bar()


class Encounter(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        rows = self.__resource_df.shape[0]
        columns = set(self.__resource_df.columns)
        # veracity = generate_veracity(rows)
        with alive_bar(rows, force_tty=True, title="Encounter Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                encounter_id = get_required_id(
                    row["Id"],
                    resource_name="Encounter",
                    field_name="Id",
                    row_index=index,
                    raise_on_missing=True,
                )
                encounter = encounterUri(encounter_id)
                org_id = get_required_id(
                    row["ORGANIZATION"],
                    resource_name="Encounter",
                    field_name="ORGANIZATION",
                    row_index=index,
                )
                patient_id = get_required_id(
                    row["PATIENT"],
                    resource_name="Encounter",
                    field_name="PATIENT",
                    row_index=index,
                )
                provider_id = get_required_id(
                    row["PROVIDER"],
                    resource_name="Encounter",
                    field_name="PROVIDER",
                    row_index=index,
                )
                payer_id = get_required_id(
                    row["PAYER"],
                    resource_name="Encounter",
                    field_name="PAYER",
                    row_index=index,
                )

                # Data Properties
                graph.add((encounter, RDF.type, SYN.Encounter))
                graph.add((encounter, SYN.id, urnUuidLiteral(encounter_id)))
                add_required_literal(
                    graph,
                    encounter,
                    SYN.startDateTime,
                    row["START"],
                    dateTimeLiteral,
                    resource_name="Encounter",
                    field_name="START",
                    row_index=index,
                )
                if patient_id is not None:
                    graph.add((encounter, SYN.patientId, urnUuidLiteral(patient_id)))
                if org_id is not None:
                    graph.add((encounter, SYN.organizationId, urnUuidLiteral(org_id)))
                if provider_id is not None:
                    graph.add((encounter, SYN.providerId, urnUuidLiteral(provider_id)))
                if payer_id is not None:
                    graph.add((encounter, SYN.payerId, urnUuidLiteral(payer_id)))
                add_required_literal(
                    graph,
                    encounter,
                    SYN.encounterClass,
                    row["ENCOUNTERCLASS"],
                    plainLiteral,
                    resource_name="Encounter",
                    field_name="ENCOUNTERCLASS",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    encounter,
                    SYN.code,
                    row["CODE"],
                    snomedCtLiteral,
                    resource_name="Encounter",
                    field_name="CODE",
                    row_index=index,
                    normalizer=normalize_code,
                )
                add_required_literal(
                    graph,
                    encounter,
                    SYN.description,
                    row["DESCRIPTION"],
                    plainLiteral,
                    resource_name="Encounter",
                    field_name="DESCRIPTION",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    encounter,
                    SYN.baseEncounterCost,
                    row["BASE_ENCOUNTER_COST"],
                    decimalLiteral,
                    resource_name="Encounter",
                    field_name="BASE_ENCOUNTER_COST",
                    row_index=index,
                    normalizer=normalize_decimal,
                )
                add_required_literal(
                    graph,
                    encounter,
                    SYN.totalClaimCost,
                    row["TOTAL_CLAIM_COST"],
                    decimalLiteral,
                    resource_name="Encounter",
                    field_name="TOTAL_CLAIM_COST",
                    row_index=index,
                    normalizer=normalize_decimal,
                )
                add_required_literal(
                    graph,
                    encounter,
                    SYN.payerCoverage,
                    row["PAYER_COVERAGE"],
                    decimalLiteral,
                    resource_name="Encounter",
                    field_name="PAYER_COVERAGE",
                    row_index=index,
                    normalizer=normalize_decimal,
                )

                # Object Properties
                if patient_id is not None:
                    graph.add((encounter, SYN.hasPatient, patientUri(patient_id)))
                if org_id is not None:
                    graph.add((encounter, SYN.isPerformedAt, organizationUri(org_id)))
                if provider_id is not None:
                    provider = providerUri(provider_id)
                    graph.add((encounter, SYN.isPerformedBy, provider))
                    graph.add((provider, SYN.hasPerformed, encounter))
                if payer_id is not None:
                    graph.add((encounter, SYN.isCoveredBy, payerUri(payer_id)))

                if "REASONCODE" in columns:
                    add_optional_literal(
                        graph,
                        encounter,
                        SYN.reasonCode,
                        row["REASONCODE"],
                        snomedCtLiteral,
                        normalizer=normalize_code,
                    )
                if "REASONDESCRIPTION" in columns:
                    add_optional_literal(
                        graph,
                        encounter,
                        SYN.reasonDescription,
                        row["REASONDESCRIPTION"],
                        plainLiteral,
                    )

                bar()


class ImagingStudy(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        """
        Issue:
            - [ ] There are no ImagingStudy data in the dataset (10 patients)
                  so I should test this conversion with a larger dataset.
        """
        rows = self.__resource_df.shape[0]
        with alive_bar(rows, force_tty=True, title="ImagingStudy Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                imagingstudy = imagingStudyUri(index)
                patient_id = get_required_id(
                    row["PATIENT"],
                    resource_name="ImagingStudy",
                    field_name="PATIENT",
                    row_index=index,
                )
                encounter_id = get_required_id(
                    row["ENCOUNTER"],
                    resource_name="ImagingStudy",
                    field_name="ENCOUNTER",
                    row_index=index,
                )

                # Data Properties
                graph.add((imagingstudy, RDF.type, SYN.ImagingStudy))
                add_required_literal(
                    graph,
                    imagingstudy,
                    SYN.id,
                    row["Id"],
                    urnUuidLiteral,
                    resource_name="ImagingStudy",
                    field_name="Id",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    imagingstudy,
                    SYN.dateTime,
                    row["DATE"],
                    dateTimeLiteral,
                    resource_name="ImagingStudy",
                    field_name="DATE",
                    row_index=index,
                )
                if patient_id is not None:
                    graph.add(
                        (imagingstudy, SYN.patientId, urnUuidLiteral(patient_id))
                    )
                if encounter_id is not None:
                    graph.add(
                        (imagingstudy, SYN.encounterId, urnUuidLiteral(encounter_id))
                    )
                add_required_literal(
                    graph,
                    imagingstudy,
                    SYN.seriesUid,
                    row["SERIES_UID"],
                    dicomUidLiteral,
                    resource_name="ImagingStudy",
                    field_name="SERIES_UID",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    imagingstudy,
                    SYN.bodySiteCode,
                    row["BODYSITE_CODE"],
                    snomedCtLiteral,
                    resource_name="ImagingStudy",
                    field_name="BODYSITE_CODE",
                    row_index=index,
                    normalizer=normalize_code,
                )
                add_required_literal(
                    graph,
                    imagingstudy,
                    SYN.bodySiteDescription,
                    row["BODYSITE_DESCRIPTION"],
                    plainLiteral,
                    resource_name="ImagingStudy",
                    field_name="BODYSITE_DESCRIPTION",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    imagingstudy,
                    SYN.modalityCode,
                    row["MODALITY_CODE"],
                    dicomDcmLiteral,
                    resource_name="ImagingStudy",
                    field_name="MODALITY_CODE",
                    row_index=index,
                    normalizer=normalize_code,
                )
                add_required_literal(
                    graph,
                    imagingstudy,
                    SYN.modalityDescription,
                    row["MODALITY_DESCRIPTION"],
                    plainLiteral,
                    resource_name="ImagingStudy",
                    field_name="MODALITY_DESCRIPTION",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    imagingstudy,
                    SYN.instanceUid,
                    row["INSTANCE_UID"],
                    dicomUidLiteral,
                    resource_name="ImagingStudy",
                    field_name="INSTANCE_UID",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    imagingstudy,
                    SYN.sopCode,
                    row["SOP_CODE"],
                    dicomSopLiteral,
                    resource_name="ImagingStudy",
                    field_name="SOP_CODE",
                    row_index=index,
                    normalizer=normalize_code,
                )
                add_required_literal(
                    graph,
                    imagingstudy,
                    SYN.sopDescription,
                    row["SOP_DESCRIPTION"],
                    plainLiteral,
                    resource_name="ImagingStudy",
                    field_name="SOP_DESCRIPTION",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    imagingstudy,
                    SYN.procedureCode,
                    row["PROCEDURE_CODE"],
                    snomedCtLiteral,
                    resource_name="ImagingStudy",
                    field_name="PROCEDURE_CODE",
                    row_index=index,
                    normalizer=normalize_code,
                )

                # Object Properties
                if patient_id is not None:
                    patient = patientUri(patient_id)
                    graph.add((imagingstudy, SYN.isAbout, patient))
                    graph.add((patient, SYN.hasHistoryOf, imagingstudy))
                if encounter_id is not None:
                    encounter = encounterUri(encounter_id)
                    graph.add((imagingstudy, SYN.isOrderedDuring, encounter))
                    graph.add((encounter, SYN.hasOrdered, imagingstudy))

                bar()


class Immunization(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        rows = self.__resource_df.shape[0]
        with alive_bar(rows, force_tty=True, title="Immunization Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                immunization = immunizationUri(index)
                patient_id = get_required_id(
                    row["PATIENT"],
                    resource_name="Immunization",
                    field_name="PATIENT",
                    row_index=index,
                )
                encounter_id = get_required_id(
                    row["ENCOUNTER"],
                    resource_name="Immunization",
                    field_name="ENCOUNTER",
                    row_index=index,
                )

                # Data Properties
                graph.add((immunization, RDF.type, SYN.Immunization))
                add_required_literal(
                    graph,
                    immunization,
                    SYN.dateTime,
                    row["DATE"],
                    dateTimeLiteral,
                    resource_name="Immunization",
                    field_name="DATE",
                    row_index=index,
                )
                if patient_id is not None:
                    graph.add(
                        (immunization, SYN.patientId, urnUuidLiteral(patient_id))
                    )
                if encounter_id is not None:
                    graph.add(
                        (immunization, SYN.encounterId, urnUuidLiteral(encounter_id))
                    )
                add_required_literal(
                    graph,
                    immunization,
                    SYN.code,
                    row["CODE"],
                    hl7CvxLiteral,
                    resource_name="Immunization",
                    field_name="CODE",
                    row_index=index,
                    normalizer=normalize_code,
                )
                add_required_literal(
                    graph,
                    immunization,
                    SYN.description,
                    row["DESCRIPTION"],
                    plainLiteral,
                    resource_name="Immunization",
                    field_name="DESCRIPTION",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    immunization,
                    SYN.cost,
                    row["BASE_COST"],
                    decimalLiteral,
                    resource_name="Immunization",
                    field_name="BASE_COST",
                    row_index=index,
                    normalizer=normalize_decimal,
                )

                # Object Properties
                if patient_id is not None:
                    patient = patientUri(patient_id)
                    graph.add((immunization, SYN.isPrescribedFor, patient))
                    graph.add((patient, SYN.hasHistoryOf, immunization))
                if encounter_id is not None:
                    encounter = encounterUri(encounter_id)
                    graph.add((immunization, SYN.isPrescribedDuring, encounter))
                    graph.add((encounter, SYN.hasPrescribed, immunization))

                bar()


class Medication(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        rows = self.__resource_df.shape[0]
        with alive_bar(rows, force_tty=True, title="Medication Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                medication = medicationUri(index)
                patient_id = get_required_id(
                    row["PATIENT"],
                    resource_name="Medication",
                    field_name="PATIENT",
                    row_index=index,
                )
                encounter_id = get_required_id(
                    row["ENCOUNTER"],
                    resource_name="Medication",
                    field_name="ENCOUNTER",
                    row_index=index,
                )
                payer_id = get_required_id(
                    row["PAYER"],
                    resource_name="Medication",
                    field_name="PAYER",
                    row_index=index,
                )

                # Data Properties
                graph.add((medication, RDF.type, SYN.Medication))
                add_required_literal(
                    graph,
                    medication,
                    SYN.startDateTime,
                    row["START"],
                    dateTimeLiteral,
                    resource_name="Medication",
                    field_name="START",
                    row_index=index,
                )
                if patient_id is not None:
                    graph.add((medication, SYN.patientId, urnUuidLiteral(patient_id)))
                if payer_id is not None:
                    graph.add((medication, SYN.payerId, urnUuidLiteral(payer_id)))
                if encounter_id is not None:
                    graph.add(
                        (medication, SYN.encounterId, urnUuidLiteral(encounter_id))
                    )
                add_required_literal(
                    graph,
                    medication,
                    SYN.code,
                    row["CODE"],
                    umlsRxnormLiteral,
                    resource_name="Medication",
                    field_name="CODE",
                    row_index=index,
                    normalizer=normalize_code,
                )
                add_required_literal(
                    graph,
                    medication,
                    SYN.description,
                    row["DESCRIPTION"],
                    plainLiteral,
                    resource_name="Medication",
                    field_name="DESCRIPTION",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    medication,
                    SYN.baseCost,
                    row["BASE_COST"],
                    decimalLiteral,
                    resource_name="Medication",
                    field_name="BASE_COST",
                    row_index=index,
                    normalizer=normalize_decimal,
                )
                add_required_literal(
                    graph,
                    medication,
                    SYN.payerCoverage,
                    row["PAYER_COVERAGE"],
                    decimalLiteral,
                    resource_name="Medication",
                    field_name="PAYER_COVERAGE",
                    row_index=index,
                    normalizer=normalize_decimal,
                )
                add_required_literal(
                    graph,
                    medication,
                    SYN.dispense,
                    row["DISPENSES"],
                    integerLiteral,
                    resource_name="Medication",
                    field_name="DISPENSES",
                    row_index=index,
                    normalizer=normalize_integer,
                )
                add_required_literal(
                    graph,
                    medication,
                    SYN.totalCost,
                    row["TOTALCOST"],
                    decimalLiteral,
                    resource_name="Medication",
                    field_name="TOTALCOST",
                    row_index=index,
                    normalizer=normalize_decimal,
                )

                # Object Properties
                if patient_id is not None:
                    patient = patientUri(patient_id)
                    graph.add((medication, SYN.isPrescribedFor, patient))
                    graph.add((patient, SYN.hasHistoryOf, medication))
                if encounter_id is not None:
                    encounter = encounterUri(encounter_id)
                    graph.add((medication, SYN.isPrescribedDuring, encounter))
                    graph.add((encounter, SYN.hasPrescribed, medication))
                if payer_id is not None:
                    payer = payerUri(payer_id)
                    graph.add((payer, SYN.hasCovered, medication))
                    graph.add((medication, SYN.isCoveredBy, payer))

                bar()


class Observation(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        rows = self.__resource_df.shape[0]
        columns = set(self.__resource_df.columns)
        # veracity = generate_veracity(rows)
        with alive_bar(rows, force_tty=True, title="Obvervation Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                observation = observationUri(index)
                patient_id = get_required_id(
                    row["PATIENT"],
                    resource_name="Observation",
                    field_name="PATIENT",
                    row_index=index,
                )
                encounter_id = (
                    normalize_string(row["ENCOUNTER"])
                    if "ENCOUNTER" in columns
                    else None
                )

                # Data Properties
                graph.add((observation, RDF.type, SYN.Observation))
                add_required_literal(
                    graph,
                    observation,
                    SYN.dateTime,
                    row["DATE"],
                    dateTimeLiteral,
                    resource_name="Observation",
                    field_name="DATE",
                    row_index=index,
                )
                if patient_id is not None:
                    graph.add((observation, SYN.patientId, urnUuidLiteral(patient_id)))
                if encounter_id is not None:
                    graph.add(
                        (observation, SYN.encounterId, urnUuidLiteral(encounter_id))
                    )
                add_required_literal(
                    graph,
                    observation,
                    SYN.code,
                    row["CODE"],
                    loincLiteral,
                    resource_name="Observation",
                    field_name="CODE",
                    row_index=index,
                    normalizer=normalize_code,
                )
                add_required_literal(
                    graph,
                    observation,
                    SYN.description,
                    row["DESCRIPTION"],
                    plainLiteral,
                    resource_name="Observation",
                    field_name="DESCRIPTION",
                    row_index=index,
                )
                obs_type = normalize_string(row["TYPE"])
                is_numeric_obs = (
                    obs_type is not None and obs_type.lower() == "numeric"
                )
                add_required_literal(
                    graph,
                    observation,
                    SYN.value,
                    row["VALUE"],
                    decimalLiteral if is_numeric_obs else plainLiteral,
                    resource_name="Observation",
                    field_name="VALUE",
                    row_index=index,
                    normalizer=normalize_decimal if is_numeric_obs else normalize_string,
                )
                add_required_literal(
                    graph,
                    observation,
                    SYN.type,
                    row["TYPE"],
                    plainLiteral,
                    resource_name="Observation",
                    field_name="TYPE",
                    row_index=index,
                )

                # Object Properties
                if encounter_id is not None:
                    graph.add(
                        (
                            observation,
                            SYN.isOrderedDuring,
                            encounterUri(encounter_id),
                        )
                    )
                if patient_id is not None:
                    graph.add((observation, SYN.isAbout, patientUri(patient_id)))

                bar()


class Organization(Resource):
    # This class use TRUST_IRI for now.
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        """
        Object properties covered by other resource conversion:
            - [x] syn:Organization syn:hasClaimTransaction syn:ClaimTransaction
            - [ ] syn:Organization syn:isResponsibleFor syn:Encounter
            - [x] syn:Organization syn:hasEmployed syn:Provider
        """
        rows = self.__resource_df.shape[0]
        # reputation = generate_org_trust(rows)
        with alive_bar(rows, force_tty=True, title="Organization Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                org_id = get_required_id(
                    row["Id"],
                    resource_name="Organization",
                    field_name="Id",
                    row_index=index,
                    raise_on_missing=True,
                )
                organization = organizationUri(org_id)

                # Data Properties
                graph.add((organization, RDF.type, SYN.Organization))
                graph.add((organization, SYN.id, urnUuidLiteral(org_id)))
                add_required_literal(
                    graph,
                    organization,
                    SYN.name,
                    row["NAME"],
                    plainLiteral,
                    resource_name="Organization",
                    field_name="NAME",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    organization,
                    SYN.address,
                    row["ADDRESS"],
                    plainLiteral,
                    resource_name="Organization",
                    field_name="ADDRESS",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    organization,
                    SYN.city,
                    row["CITY"],
                    plainLiteral,
                    resource_name="Organization",
                    field_name="CITY",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    organization,
                    SYN.revenue,
                    row["REVENUE"],
                    decimalLiteral,
                    resource_name="Organization",
                    field_name="REVENUE",
                    row_index=index,
                    normalizer=normalize_decimal,
                )
                add_required_literal(
                    graph,
                    organization,
                    SYN.utilization,
                    row["UTILIZATION"],
                    integerLiteral,
                    resource_name="Organization",
                    field_name="UTILIZATION",
                    row_index=index,
                    normalizer=normalize_integer,
                )

                bar()


class Patient(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        rows = self.__resource_df.shape[0]
        # user_trust = generate_user_trust(rows)
        with alive_bar(rows, force_tty=True, title="Patient Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                patient_id = get_required_id(
                    row["Id"],
                    resource_name="Patient",
                    field_name="Id",
                    row_index=index,
                    raise_on_missing=True,
                )
                patient = patientUri(patient_id)

                # Data Properties
                graph.add((patient, RDF.type, SYN.Patient))  # type
                graph.add((patient, SYN.id, urnUuidLiteral(patient_id)))  # id
                add_required_literal(
                    graph,
                    patient,
                    SYN.birthdate,
                    row["BIRTHDATE"],
                    dateLiteral,
                    resource_name="Patient",
                    field_name="BIRTHDATE",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    patient,
                    SYN.ssn,
                    row["SSN"],
                    plainLiteral,
                    resource_name="Patient",
                    field_name="SSN",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    patient,
                    SYN.first,
                    row["FIRST"],
                    plainLiteral,
                    resource_name="Patient",
                    field_name="FIRST",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    patient,
                    SYN.last,
                    row["LAST"],
                    plainLiteral,
                    resource_name="Patient",
                    field_name="LAST",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    patient,
                    SYN.race,
                    row["RACE"],
                    plainLiteral,
                    resource_name="Patient",
                    field_name="RACE",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    patient,
                    SYN.ethnicity,
                    row["ETHNICITY"],
                    plainLiteral,
                    resource_name="Patient",
                    field_name="ETHNICITY",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    patient,
                    SYN.gender,
                    row["GENDER"],
                    plainLiteral,
                    resource_name="Patient",
                    field_name="GENDER",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    patient,
                    SYN.birthplace,
                    row["BIRTHPLACE"],
                    plainLiteral,
                    resource_name="Patient",
                    field_name="BIRTHPLACE",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    patient,
                    SYN.address,
                    row["ADDRESS"],
                    plainLiteral,
                    resource_name="Patient",
                    field_name="ADDRESS",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    patient,
                    SYN.city,
                    row["CITY"],
                    plainLiteral,
                    resource_name="Patient",
                    field_name="CITY",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    patient,
                    SYN.state,
                    row["STATE"],
                    plainLiteral,
                    resource_name="Patient",
                    field_name="STATE",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    patient,
                    SYN.healthcareExpense,
                    row["HEALTHCARE_EXPENSES"],
                    decimalLiteral,
                    resource_name="Patient",
                    field_name="HEALTHCARE_EXPENSES",
                    row_index=index,
                    normalizer=normalize_decimal,
                )
                add_required_literal(
                    graph,
                    patient,
                    SYN.healthcareCoverage,
                    row["HEALTHCARE_COVERAGE"],
                    decimalLiteral,
                    resource_name="Patient",
                    field_name="HEALTHCARE_COVERAGE",
                    row_index=index,
                    normalizer=normalize_decimal,
                )
                add_required_literal(
                    graph,
                    patient,
                    SYN.income,
                    row["INCOME"],
                    integerLiteral,
                    resource_name="Patient",
                    field_name="INCOME",
                    row_index=index,
                    normalizer=normalize_integer,
                )

                bar()


class Payer(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        """
        Object properties covered by other resource conversion:
            - [ ] syn:Payer syn:hasCovered syn:Encounter
            - [x] syn:Payer syn:hasCovered syn:Medication
            - [x] syn:Payer syn:hasPayerTransitionHistory syn:PayerTransition
        """
        rows = self.__resource_df.shape[0]
        # user_trust = generate_user_trust(rows)
        with alive_bar(rows, force_tty=True, title="Payer Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                payer_id = get_required_id(
                    row["Id"],
                    resource_name="Payer",
                    field_name="Id",
                    row_index=index,
                    raise_on_missing=True,
                )
                payer = payerUri(payer_id)

                # Data Properties
                graph.add((payer, RDF.type, SYN.Payer))  # type
                graph.add((payer, SYN.id, urnUuidLiteral(payer_id)))  # id
                add_required_literal(
                    graph,
                    payer,
                    SYN.name,
                    row["NAME"],
                    plainLiteral,
                    resource_name="Payer",
                    field_name="NAME",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    payer,
                    SYN.amountCovered,
                    row["AMOUNT_COVERED"],
                    decimalLiteral,
                    resource_name="Payer",
                    field_name="AMOUNT_COVERED",
                    row_index=index,
                    normalizer=normalize_decimal,
                )
                add_required_literal(
                    graph,
                    payer,
                    SYN.amountUncovered,
                    row["AMOUNT_UNCOVERED"],
                    decimalLiteral,
                    resource_name="Payer",
                    field_name="AMOUNT_UNCOVERED",
                    row_index=index,
                    normalizer=normalize_decimal,
                )
                add_required_literal(
                    graph,
                    payer,
                    SYN.revenue,
                    row["REVENUE"],
                    decimalLiteral,
                    resource_name="Payer",
                    field_name="REVENUE",
                    row_index=index,
                    normalizer=normalize_decimal,
                )
                add_required_literal(
                    graph,
                    payer,
                    SYN.coveredEncounters,
                    row["COVERED_ENCOUNTERS"],
                    integerLiteral,
                    resource_name="Payer",
                    field_name="COVERED_ENCOUNTERS",
                    row_index=index,
                    normalizer=normalize_integer,
                )
                add_required_literal(
                    graph,
                    payer,
                    SYN.uncoveredEncounters,
                    row["UNCOVERED_ENCOUNTERS"],
                    integerLiteral,
                    resource_name="Payer",
                    field_name="UNCOVERED_ENCOUNTERS",
                    row_index=index,
                    normalizer=normalize_integer,
                )
                add_required_literal(
                    graph,
                    payer,
                    SYN.coveredMedications,
                    row["COVERED_MEDICATIONS"],
                    integerLiteral,
                    resource_name="Payer",
                    field_name="COVERED_MEDICATIONS",
                    row_index=index,
                    normalizer=normalize_integer,
                )
                add_required_literal(
                    graph,
                    payer,
                    SYN.uncoveredMedications,
                    row["UNCOVERED_MEDICATIONS"],
                    integerLiteral,
                    resource_name="Payer",
                    field_name="UNCOVERED_MEDICATIONS",
                    row_index=index,
                    normalizer=normalize_integer,
                )
                add_required_literal(
                    graph,
                    payer,
                    SYN.coveredProcedures,
                    row["COVERED_PROCEDURES"],
                    integerLiteral,
                    resource_name="Payer",
                    field_name="COVERED_PROCEDURES",
                    row_index=index,
                    normalizer=normalize_integer,
                )
                add_required_literal(
                    graph,
                    payer,
                    SYN.uncoveredProcedures,
                    row["UNCOVERED_PROCEDURES"],
                    integerLiteral,
                    resource_name="Payer",
                    field_name="UNCOVERED_PROCEDURES",
                    row_index=index,
                    normalizer=normalize_integer,
                )
                add_required_literal(
                    graph,
                    payer,
                    SYN.coveredImmunizations,
                    row["COVERED_IMMUNIZATIONS"],
                    integerLiteral,
                    resource_name="Payer",
                    field_name="COVERED_IMMUNIZATIONS",
                    row_index=index,
                    normalizer=normalize_integer,
                )
                add_required_literal(
                    graph,
                    payer,
                    SYN.uncoveredImmunizations,
                    row["UNCOVERED_IMMUNIZATIONS"],
                    integerLiteral,
                    resource_name="Payer",
                    field_name="UNCOVERED_IMMUNIZATIONS",
                    row_index=index,
                    normalizer=normalize_integer,
                )
                add_required_literal(
                    graph,
                    payer,
                    SYN.uniqueCustomers,
                    row["UNIQUE_CUSTOMERS"],
                    integerLiteral,
                    resource_name="Payer",
                    field_name="UNIQUE_CUSTOMERS",
                    row_index=index,
                    normalizer=normalize_integer,
                )
                add_required_literal(
                    graph,
                    payer,
                    SYN.qolsAvg,
                    row["QOLS_AVG"],
                    decimalLiteral,
                    resource_name="Payer",
                    field_name="QOLS_AVG",
                    row_index=index,
                    normalizer=normalize_decimal,
                )
                add_required_literal(
                    graph,
                    payer,
                    SYN.memberMonths,
                    row["MEMBER_MONTHS"],
                    integerLiteral,
                    resource_name="Payer",
                    field_name="MEMBER_MONTHS",
                    row_index=index,
                    normalizer=normalize_integer,
                )

                bar()


class PayerTransition(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        rows = self.__resource_df.shape[0]
        with alive_bar(
            rows, force_tty=True, title="Payer Transition Conversion"
        ) as bar:
            for index, row in self.__resource_df.iterrows():
                payertransition = payertransitionUri(index)
                patient_id = get_required_id(
                    row["PATIENT"],
                    resource_name="PayerTransition",
                    field_name="PATIENT",
                    row_index=index,
                )
                payer_id = get_required_id(
                    row["PAYER"],
                    resource_name="PayerTransition",
                    field_name="PAYER",
                    row_index=index,
                )

                # Data Properties
                graph.add((payertransition, RDF.type, SYN.PayerTransition))  # type
                if patient_id is not None:
                    graph.add(
                        (payertransition, SYN.patientId, urnUuidLiteral(patient_id))
                    )
                add_required_literal(
                    graph,
                    payertransition,
                    SYN.startYear,
                    row["START_DATE"],
                    dateTimeLiteral,
                    resource_name="PayerTransition",
                    field_name="START_DATE",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    payertransition,
                    SYN.endYear,
                    row["END_DATE"],
                    dateTimeLiteral,
                    resource_name="PayerTransition",
                    field_name="END_DATE",
                    row_index=index,
                )
                if payer_id is not None:
                    graph.add(
                        (payertransition, SYN.payerId, urnUuidLiteral(payer_id))
                    )

                # Object Properties
                if patient_id is not None:
                    patient = patientUri(patient_id)
                    graph.add((payertransition, SYN.hasPatientRecord, patient))
                    graph.add(
                        (patient, SYN.hasPayerTransitionHistory, payertransition)
                    )
                if payer_id is not None:
                    payer = payerUri(payer_id)
                    graph.add((payertransition, SYN.hasPayerRecord, payer))
                    graph.add((payer, SYN.hasPayerTransitionHistory, payertransition))

                bar()


class Procedure(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        rows = self.__resource_df.shape[0]
        columns = set(self.__resource_df.columns)
        if "SYSTEM" not in columns:
            warnings.warn(
                "Required column 'SYSTEM' is missing from Procedure dataset.",
                UserWarning,
                stacklevel=2,
            )

        with alive_bar(rows, force_tty=True, title="Procedure Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                procedure = procedureUri(index)
                patient_id = get_required_id(
                    row["PATIENT"],
                    resource_name="Procedure",
                    field_name="PATIENT",
                    row_index=index,
                )
                encounter_id = get_required_id(
                    row["ENCOUNTER"],
                    resource_name="Procedure",
                    field_name="ENCOUNTER",
                    row_index=index,
                )

                # Data Properties
                graph.add((procedure, RDF.type, SYN.Procedure))  # type
                add_required_literal(
                    graph,
                    procedure,
                    SYN.startDateTime,
                    row["START"],
                    dateTimeLiteral,
                    resource_name="Procedure",
                    field_name="START",
                    row_index=index,
                )
                if patient_id is not None:
                    graph.add((procedure, SYN.patientId, urnUuidLiteral(patient_id)))
                if encounter_id is not None:
                    graph.add(
                        (procedure, SYN.encounterId, urnUuidLiteral(encounter_id))
                    )

                system_val = (
                    normalize_string(row["SYSTEM"]) if "SYSTEM" in columns else None
                )
                if system_val is not None:
                    graph.add((procedure, SYN.system, plainLiteral(system_val)))
                elif "SYSTEM" in columns:
                    warnings.warn(
                        f"Missing required SYSTEM value for Procedure row {index}.",
                        UserWarning,
                        stacklevel=2,
                    )

                code_val = normalize_code(row["CODE"])
                if code_val is not None:
                    graph.add(
                        (
                            procedure,
                            SYN.code,
                            _code_literal_for_system(code_val, system_val),
                        )
                    )
                else:
                    warnings.warn(
                        f"Missing required CODE value for Procedure row {index}.",
                        UserWarning,
                        stacklevel=2,
                    )

                add_required_literal(
                    graph,
                    procedure,
                    SYN.description,
                    row["DESCRIPTION"],
                    plainLiteral,
                    resource_name="Procedure",
                    field_name="DESCRIPTION",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    procedure,
                    SYN.baseCost,
                    row["BASE_COST"],
                    decimalLiteral,
                    resource_name="Procedure",
                    field_name="BASE_COST",
                    row_index=index,
                    normalizer=normalize_decimal,
                )

                # Object Properties
                if patient_id is not None:
                    patient = patientUri(patient_id)
                    graph.add((procedure, SYN.isOrderedFor, patient))
                    graph.add((patient, SYN.hasHistoryOf, procedure))
                if encounter_id is not None:
                    encounter = encounterUri(encounter_id)
                    graph.add((procedure, SYN.isOrderedDuring, encounter))
                    graph.add((encounter, SYN.hasOrdered, procedure))

                bar()


class Provider(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        rows = self.__resource_df.shape[0]
        columns = set(self.__resource_df.columns)
        has_utilization = "UTILIZATION" in columns
        has_encounters = "ENCOUNTERS" in columns
        has_procedures = "PROCEDURES" in columns
        if not has_utilization and not (has_encounters and has_procedures):
            warnings.warn(
                "Provider dataset is missing required activity count columns "
                "(expected ENCOUNTERS and PROCEDURES, or legacy UTILIZATION).",
                UserWarning,
                stacklevel=2,
            )

        # user_trust = generate_user_trust(rows)
        with alive_bar(rows, force_tty=True, title="Provider Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                provider_id = get_required_id(
                    row["Id"],
                    resource_name="Provider",
                    field_name="Id",
                    row_index=index,
                    raise_on_missing=True,
                )
                provider = providerUri(provider_id)
                org_id = get_required_id(
                    row["ORGANIZATION"],
                    resource_name="Provider",
                    field_name="ORGANIZATION",
                    row_index=index,
                )

                # Data Properties
                graph.add((provider, RDF.type, SYN.Provider))
                graph.add((provider, SYN.id, urnUuidLiteral(provider_id)))
                if org_id is not None:
                    graph.add((provider, SYN.organizationId, urnUuidLiteral(org_id)))
                add_required_literal(
                    graph,
                    provider,
                    SYN.name,
                    row["NAME"],
                    plainLiteral,
                    resource_name="Provider",
                    field_name="NAME",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    provider,
                    SYN.gender,
                    row["GENDER"],
                    plainLiteral,
                    resource_name="Provider",
                    field_name="GENDER",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    provider,
                    SYN.speciality,
                    row["SPECIALITY"],
                    plainLiteral,
                    resource_name="Provider",
                    field_name="SPECIALITY",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    provider,
                    SYN.address,
                    row["ADDRESS"],
                    plainLiteral,
                    resource_name="Provider",
                    field_name="ADDRESS",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    provider,
                    SYN.city,
                    row["CITY"],
                    plainLiteral,
                    resource_name="Provider",
                    field_name="CITY",
                    row_index=index,
                )
                if has_utilization:
                    add_required_literal(
                        graph,
                        provider,
                        SYN.utilization,
                        row["UTILIZATION"],
                        integerLiteral,
                        resource_name="Provider",
                        field_name="UTILIZATION",
                        row_index=index,
                        normalizer=normalize_integer,
                    )
                if has_encounters:
                    add_required_literal(
                        graph,
                        provider,
                        SYN.encounters,
                        row["ENCOUNTERS"],
                        integerLiteral,
                        resource_name="Provider",
                        field_name="ENCOUNTERS",
                        row_index=index,
                        normalizer=normalize_integer,
                    )
                if has_procedures:
                    add_required_literal(
                        graph,
                        provider,
                        SYN.procedures,
                        row["PROCEDURES"],
                        integerLiteral,
                        resource_name="Provider",
                        field_name="PROCEDURES",
                        row_index=index,
                        normalizer=normalize_integer,
                    )

                # Object Properties
                if org_id is not None:
                    organization = organizationUri(org_id)
                    graph.add((provider, SYN.isAffiliatedWith, organization))
                    graph.add((organization, SYN.hasEmployed, provider))

                bar()


class Supply(Resource):
    def __init__(self, df):
        self.__resource_df = df

    @property
    def resource_df(self):
        return self.__resource_df

    @resource_df.setter
    def resource_df(self, value):
        self.__resource_df = value

    def convert(self, graph):
        rows = self.__resource_df.shape[0]
        with alive_bar(rows, force_tty=True, title="Supply Conversion") as bar:
            for index, row in self.__resource_df.iterrows():
                supply = supplyUri(index)
                patient_id = get_required_id(
                    row["PATIENT"],
                    resource_name="Supply",
                    field_name="PATIENT",
                    row_index=index,
                )
                encounter_id = get_required_id(
                    row["ENCOUNTER"],
                    resource_name="Supply",
                    field_name="ENCOUNTER",
                    row_index=index,
                )

                # Data Properties
                graph.add((supply, RDF.type, SYN.Supply))  # type
                add_required_literal(
                    graph,
                    supply,
                    SYN.date,
                    row["DATE"],
                    dateLiteral,
                    resource_name="Supply",
                    field_name="DATE",
                    row_index=index,
                )
                if patient_id is not None:
                    graph.add((supply, SYN.patientId, urnUuidLiteral(patient_id)))
                if encounter_id is not None:
                    graph.add((supply, SYN.encounterId, urnUuidLiteral(encounter_id)))
                add_required_literal(
                    graph,
                    supply,
                    SYN.code,
                    row["CODE"],
                    snomedCtLiteral,
                    resource_name="Supply",
                    field_name="CODE",
                    row_index=index,
                    normalizer=normalize_code,
                )
                add_required_literal(
                    graph,
                    supply,
                    SYN.description,
                    row["DESCRIPTION"],
                    plainLiteral,
                    resource_name="Supply",
                    field_name="DESCRIPTION",
                    row_index=index,
                )
                add_required_literal(
                    graph,
                    supply,
                    SYN.quantity,
                    row["QUANTITY"],
                    integerLiteral,
                    resource_name="Supply",
                    field_name="QUANTITY",
                    row_index=index,
                    normalizer=normalize_integer,
                )

                # Object Properties
                if patient_id is not None:
                    patient = patientUri(patient_id)
                    graph.add((supply, SYN.isOrderedFor, patient))
                    graph.add((patient, SYN.hasHistoryOf, supply))
                if encounter_id is not None:
                    encounter = encounterUri(encounter_id)
                    graph.add((supply, SYN.isOrderedDuring, encounter))
                    graph.add((encounter, SYN.hasOrdered, supply))

                bar()
