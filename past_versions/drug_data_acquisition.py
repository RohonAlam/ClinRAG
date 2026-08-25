# drug_data_acquisition.py

import json
import re
from pathlib import Path

import requests


# ============================================================
# Configuration
# ============================================================

OPENFDA_URL = (
    "https://api.fda.gov/drug/label.json"
)

BASE_DIR = Path(__file__).resolve().parent

DRUG_DATA_DIR = (
    BASE_DIR / "drug_data"
)

DRUG_DATA_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ============================================================
# Utility
# ============================================================

def safe_filename(text):
    """
    Convert a drug name into a safe directory name.
    """

    text = text.strip().lower()

    text = re.sub(
        r"[^a-z0-9._-]+",
        "_",
        text
    )

    return text


# ============================================================
# Local storage
# ============================================================

def get_drug_directory(
    rxcui,
    drug_name
):
    """
    Return the permanent directory for a drug.
    """

    directory_name = (
        f"{rxcui}_"
        f"{safe_filename(drug_name)}"
    )

    return DRUG_DATA_DIR / directory_name


def drug_exists_locally(
    rxcui,
    drug_name
):
    """
    Check whether the required drug data
    already exists locally.
    """

    directory = get_drug_directory(
        rxcui,
        drug_name
    )

    metadata_file = (
        directory / "metadata.json"
    )

    label_file = (
        directory / "label.json"
    )

    return (
        metadata_file.exists()
        and label_file.exists()
    )


# ============================================================
# JSON helpers
# ============================================================

def save_json(
    path,
    data
):
    """
    Save JSON with readable formatting.
    """

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            data,
            file,
            indent=2,
            ensure_ascii=False
        )


def load_json(path):
    """
    Load a JSON file.
    """

    with open(
        path,
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


# ============================================================
# OpenFDA
# ============================================================

def search_openfda(
    drug_name=None,
    rxcui=None
):
    """
    Search OpenFDA drug labels.

    Search priority:

    1. RxCUI
    2. Generic name
    3. Substance name
    4. Brand name
    """

    searches = []

    if rxcui:

        searches.append(
            f'openfda.rxcui:"{rxcui}"'
        )

    if drug_name:

        searches.extend([
            f'openfda.generic_name:"{drug_name}"',
            f'openfda.substance_name:"{drug_name}"',
            f'openfda.brand_name:"{drug_name}"'
        ])

    for search_query in searches:

        try:

            response = requests.get(
                OPENFDA_URL,
                params={
                    "search": search_query,
                    "limit": 10
                },
                timeout=20
            )

            if response.status_code == 404:
                continue

            response.raise_for_status()

            data = response.json()

            results = data.get(
                "results",
                []
            )

            if results:
                return results

        except requests.RequestException as error:

            print(
                f"OpenFDA request failed: "
                f"{error}"
            )

    return []


# ============================================================
# Label sections
# ============================================================

LABEL_FIELDS = {

    "boxed_warning": [
        "boxed_warning"
    ],

    "indications_and_usage": [
        "indications_and_usage"
    ],

    "contraindications": [
        "contraindications"
    ],

    "warnings": [
        "warnings"
    ],

    "warnings_and_cautions": [
        "warnings_and_cautions"
    ],

    "adverse_reactions": [
        "adverse_reactions"
    ],

    "drug_interactions": [
        "drug_interactions"
    ],

    "dosage_and_administration": [
        "dosage_and_administration"
    ],

    "clinical_pharmacology": [
        "clinical_pharmacology"
    ],

    "use_in_specific_populations": [
        "use_in_specific_populations"
    ],

    "pregnancy": [
        "pregnancy"
    ],

    "pediatric_use": [
        "pediatric_use"
    ],

    "geriatric_use": [
        "geriatric_use"
    ],

    "overdosage": [
        "overdosage"
    ],

    "description": [
        "description"
    ],

    "mechanism_of_action": [
        "mechanism_of_action"
    ]
}


def extract_sections(label):
    """
    Extract useful clinical sections
    from an OpenFDA label.
    """

    sections = {}

    for section_name, fields in LABEL_FIELDS.items():

        values = []

        for field in fields:

            field_values = label.get(
                field,
                []
            )

            if isinstance(
                field_values,
                str
            ):

                field_values = [
                    field_values
                ]

            if isinstance(
                field_values,
                list
            ):

                values.extend(
                    field_values
                )

        if values:

            sections[section_name] = values

    return sections


# ============================================================
# OpenFDA metadata
# ============================================================

def extract_openfda_metadata(label):

    openfda = label.get(
        "openfda",
        {}
    )

    return {

        "application_number": label.get(
            "application_number",
            []
        ),

        "brand_name": openfda.get(
            "brand_name",
            []
        ),

        "generic_name": openfda.get(
            "generic_name",
            []
        ),

        "substance_name": openfda.get(
            "substance_name",
            []
        ),

        "product_type": openfda.get(
            "product_type",
            []
        ),

        "route": openfda.get(
            "route",
            []
        ),

        "dosage_form": openfda.get(
            "dosage_form",
            []
        ),

        "pharm_class": openfda.get(
            "pharm_class",
            []
        ),

        "rxcui": openfda.get(
            "rxcui",
            []
        ),

        "manufacturer": openfda.get(
            "manufacturer_name",
            []
        ),

        "product_ndc": openfda.get(
            "product_ndc",
            []
        )
    }


# ============================================================
# Save drug data
# ============================================================

def save_drug_data(
    rxcui,
    drug_name,
    label
):
    """
    Save one OpenFDA label permanently.
    """

    directory = get_drug_directory(
        rxcui,
        drug_name
    )

    directory.mkdir(
        parents=True,
        exist_ok=True
    )

    # --------------------------------------------------------
    # Metadata
    # --------------------------------------------------------

    metadata = {

        "rxcui": rxcui,

        "requested_name": drug_name,

        "source": "OpenFDA",

        "source_url": OPENFDA_URL,

        "openfda": extract_openfda_metadata(
            label
        )
    }

    # --------------------------------------------------------
    # Clinical sections
    # --------------------------------------------------------

    sections = extract_sections(
        label
    )

    # --------------------------------------------------------
    # Save metadata
    # --------------------------------------------------------

    save_json(
        directory / "metadata.json",
        metadata
    )

    # --------------------------------------------------------
    # Save extracted label
    # --------------------------------------------------------

    save_json(
        directory / "label.json",
        {
            "rxcui": rxcui,
            "drug_name": drug_name,
            "source": "OpenFDA",
            "sections": sections
        }
    )

    # --------------------------------------------------------
    # Preserve original FDA label
    # --------------------------------------------------------

    save_json(
        directory / "raw_label.json",
        label
    )

    return directory


# ============================================================
# Fetch one drug
# ============================================================

def fetch_drug_data(
    rxcui,
    drug_name
):
    """
    Fetch and permanently store drug data.

    If the drug already exists locally,
    no OpenFDA request is made.
    """

    print(
        f"\nDrug: {drug_name}"
    )

    print(
        f"RxCUI: {rxcui}"
    )

    # --------------------------------------------------------
    # Check local cache
    # --------------------------------------------------------

    if drug_exists_locally(
        rxcui,
        drug_name
    ):

        directory = get_drug_directory(
            rxcui,
            drug_name
        )

        print(
            "Status: Already available locally"
        )

        return {
            "status": "cached",
            "directory": str(directory)
        }

    # --------------------------------------------------------
    # Fetch from OpenFDA
    # --------------------------------------------------------

    print(
        "Status: Fetching from OpenFDA..."
    )

    results = search_openfda(
        drug_name=drug_name,
        rxcui=rxcui
    )

    if not results:

        print(
            "Status: No OpenFDA label found"
        )

        return {
            "status": "not_found",
            "directory": None
        }

    # --------------------------------------------------------
    # Use first matching label for now
    # --------------------------------------------------------

    label = results[0]

    directory = save_drug_data(
        rxcui,
        drug_name,
        label
    )

    print(
        "Status: Downloaded and saved"
    )

    print(
        f"Saved to: {directory}"
    )

    return {
        "status": "downloaded",
        "directory": str(directory)
    }


# ============================================================
# Main integration function
# ============================================================

def fetch_from_extracted_medications(
    medications
):
    """
    Accept medication-normalization output
    and dynamically acquire missing OpenFDA data.

    Expected input:

    [
        {
            "original": "paracmol",
            "llm_candidate": "paracetamol",
            "normalized": "acetaminophen",
            "confidence": 0.95,
            "status": "corrected",
            "rxcui": "161"
        }
    ]

    The function uses:

        normalized
        rxcui

    for OpenFDA acquisition.
    """

    results = []

    processed_rxcuis = set()

    for medication in medications:

        # ----------------------------------------------------
        # Get canonical RxNorm information
        # ----------------------------------------------------

        rxcui = medication.get(
            "rxcui"
        )

        drug_name = medication.get(
            "normalized"
        )

        # ----------------------------------------------------
        # Skip invalid normalization
        # ----------------------------------------------------

        if not rxcui or not drug_name:

            print(
                f"\nSkipping "
                f"{medication.get('original')}: "
                f"no validated RxNorm drug"
            )

            continue

        # ----------------------------------------------------
        # Avoid duplicate RxCUIs
        # ----------------------------------------------------

        if rxcui in processed_rxcuis:

            continue

        processed_rxcuis.add(
            rxcui
        )

        # ----------------------------------------------------
        # Fetch / load drug data
        # ----------------------------------------------------

        result = fetch_drug_data(
            rxcui,
            drug_name
        )

        results.append({

            "original": medication.get(
                "original"
            ),

            "llm_candidate": medication.get(
                "llm_candidate"
            ),

            "rxcui": rxcui,

            "drug_name": drug_name,

            "status": result[
                "status"
            ],

            "directory": result[
                "directory"
            ]
        })

    return results