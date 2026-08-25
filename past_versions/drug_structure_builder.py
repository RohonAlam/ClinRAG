# ## `drug_structure_builder.py`


# # drug_structure_builder.py

# import json
# from pathlib import Path


# # ============================================================
# # Configuration
# # ============================================================

# BASE_DIR = Path(__file__).resolve().parent

# DRUG_DATA_DIR = (
#     BASE_DIR / "drug_data"
# )

# STRUCTURED_DATA_DIR = (
#     BASE_DIR / "structured_drug_data"
# )

# STRUCTURED_DATA_DIR.mkdir(
#     parents=True,
#     exist_ok=True
# )


# # ============================================================
# # Utility functions
# # ============================================================

# def load_json(path):
#     """Load a JSON file."""

#     with open(
#         path,
#         "r",
#         encoding="utf-8"
#     ) as file:

#         return json.load(file)


# def save_json(path, data):
#     """Save JSON with readable formatting."""

#     path.parent.mkdir(
#         parents=True,
#         exist_ok=True
#     )

#     with open(
#         path,
#         "w",
#         encoding="utf-8"
#     ) as file:

#         json.dump(
#             data,
#             file,
#             indent=2,
#             ensure_ascii=False
#         )


# # ============================================================
# # Build structure for one drug
# # ============================================================

# def build_drug_structure(drug_directory):
#     """
#     Read raw_label.json for one drug and create
#     a structured representation.

#     Input:

#         drug_data/
#         └── 5640_ibuprofen/
#             ├── raw_label.json
#             ├── label.json
#             └── metadata.json

#     Output:

#         structured_drug_data/
#         └── 5640_ibuprofen.json
#     """

#     drug_directory = Path(
#         drug_directory
#     )

#     raw_label_path = (
#         drug_directory / "raw_label.json"
#     )

#     if not raw_label_path.exists():

#         raise FileNotFoundError(
#             f"raw_label.json not found: "
#             f"{raw_label_path}"
#         )

#     # --------------------------------------------------------
#     # Read raw FDA label
#     # --------------------------------------------------------

#     raw_label = load_json(
#         raw_label_path
#     )

#     # --------------------------------------------------------
#     # Basic drug information
#     # --------------------------------------------------------

#     openfda = raw_label.get(
#         "openfda",
#         {}
#     )

#     rxcuis = openfda.get(
#         "rxcui",
#         []
#     )

#     # Prefer directory / external RxCUI if
#     # OpenFDA doesn't provide one.
#     rxcui = (
#         rxcuis[0]
#         if rxcuis
#         else None
#     )

#     generic_names = openfda.get(
#         "generic_name",
#         []
#     )

#     drug_name = (
#         generic_names[0].lower()
#         if generic_names
#         else drug_directory.name
#     )

#     # --------------------------------------------------------
#     # Extract all available headings
#     # --------------------------------------------------------

#     sections = {}

#     for heading, value in raw_label.items():

#         # Ignore administrative / metadata fields.
#         if heading in {
#             "openfda",
#             "set_id",
#             "id",
#             "effective_time",
#             "version",
#         }:
#             continue

#         # Only keep fields that contain actual content.
#         if value is None:
#             continue

#         if isinstance(
#             value,
#             list
#         ):

#             if not value:
#                 continue

#             sections[heading] = value

#         elif isinstance(
#             value,
#             str
#         ):

#             if value.strip():

#                 sections[heading] = [
#                     value
#                 ]

#     # --------------------------------------------------------
#     # Create structured representation
#     # --------------------------------------------------------

#     structured_data = {

#         "rxcui": rxcui,

#         "drug_name": drug_name,

#         "source": "OpenFDA",

#         "available_sections": list(
#             sections.keys()
#         ),

#         "sections": sections,
#     }

#     # --------------------------------------------------------
#     # Output path
#     # --------------------------------------------------------

#     output_path = (
#         STRUCTURED_DATA_DIR
#         / f"{drug_directory.name}.json"
#     )

#     save_json(
#         output_path,
#         structured_data
#     )

#     return structured_data


# # ============================================================
# # Build all drug structures
# # ============================================================

# def build_all_drug_structures():
#     """
#     Process every drug directory inside
#     drug_data/.
#     """

#     results = []

#     if not DRUG_DATA_DIR.exists():

#         print(
#             f"Drug data directory not found: "
#             f"{DRUG_DATA_DIR}"
#         )

#         return results

#     for drug_directory in sorted(
#         DRUG_DATA_DIR.iterdir()
#     ):

#         if not drug_directory.is_dir():
#             continue

#         try:

#             structured_data = (
#                 build_drug_structure(
#                     drug_directory
#                 )
#             )

#             results.append(
#                 structured_data
#             )

#             print(
#                 f"Structured: "
#                 f"{drug_directory.name}"
#             )

#         except Exception as error:

#             print(
#                 f"Failed: "
#                 f"{drug_directory.name}"
#             )

#             print(
#                 f"Error: {error}"
#             )

#     return results


# # ============================================================
# # Run directly
# # ============================================================

# if __name__ == "__main__":

#     results = (
#         build_all_drug_structures()
#     )

#     print(
#         f"\nProcessed {len(results)} drug(s)."
#     )


# drug_structure_builder.py

import json
from pathlib import Path


# ============================================================
# Configuration
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

DRUG_DATA_DIR = (
    BASE_DIR / "drug_data"
)

STRUCTURED_DATA_DIR = (
    BASE_DIR / "structured_drug_data"
)

STRUCTURED_DATA_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ============================================================
# Utility functions
# ============================================================

def load_json(path):
    """Load a JSON file."""

    with open(
        path,
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def save_json(path, data):
    """Save JSON with readable formatting."""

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


def safe_filename(name):
    """
    Convert a section name into a safe filename.

    Example:

        "indications_and_usage"
            ->
        "indications_and_usage.json"
    """

    name = str(name).strip()

    # Replace characters that can cause
    # problems in Windows filenames.

    invalid_chars = '<>:"/\\|?*'

    for char in invalid_chars:
        name = name.replace(
            char,
            "_"
        )

    return name


# ============================================================
# Build structure for one drug
# ============================================================

def build_drug_structure(drug_directory):
    """
    Read raw_label.json for one drug and create
    one JSON file per available clinical section.

    Input:

        drug_data/
        └── 5640_ibuprofen/
            ├── raw_label.json
            ├── label.json
            └── metadata.json

    Output:

        structured_drug_data/
        └── 5640_ibuprofen/
            ├── _metadata.json
            ├── indications_and_usage.json
            ├── warnings.json
            ├── dosage_and_administration.json
            └── ...
    """

    drug_directory = Path(
        drug_directory
    )

    raw_label_path = (
        drug_directory / "raw_label.json"
    )

    if not raw_label_path.exists():

        raise FileNotFoundError(
            f"raw_label.json not found: "
            f"{raw_label_path}"
        )

    # --------------------------------------------------------
    # Read raw FDA label
    # --------------------------------------------------------

    raw_label = load_json(
        raw_label_path
    )

    # --------------------------------------------------------
    # Basic drug information
    # --------------------------------------------------------

    openfda = raw_label.get(
        "openfda",
        {}
    )

    rxcuis = openfda.get(
        "rxcui",
        []
    )

    rxcui = (
        rxcuis[0]
        if rxcuis
        else None
    )

    generic_names = openfda.get(
        "generic_name",
        []
    )

    if generic_names:

        drug_name = (
            generic_names[0]
            .strip()
            .lower()
        )

    else:

        drug_name = (
            drug_directory.name
        )

    # --------------------------------------------------------
    # Create output directory
    # --------------------------------------------------------

    output_directory = (
        STRUCTURED_DATA_DIR
        / drug_directory.name
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    # --------------------------------------------------------
    # Metadata
    # --------------------------------------------------------

    metadata = {

        "rxcui": rxcui,

        "drug_name": drug_name,

        "source": "OpenFDA",

        "source_directory": (
            drug_directory.name
        ),

        "available_sections": [],
    }

    # --------------------------------------------------------
    # Fields that are OpenFDA administrative metadata
    # and should NOT become clinical section files.
    # --------------------------------------------------------

    ignored_fields = {

        "openfda",

        "set_id",

        "id",

        "effective_time",

        "version",
    }

    # --------------------------------------------------------
    # Extract sections
    # --------------------------------------------------------

    section_count = 0

    for heading, value in raw_label.items():

        # ----------------------------------------------------
        # Ignore administrative metadata
        # ----------------------------------------------------

        if heading in ignored_fields:

            continue

        # ----------------------------------------------------
        # Ignore empty fields
        # ----------------------------------------------------

        if value is None:

            continue

        if isinstance(
            value,
            list
        ):

            if not value:

                continue

            section_values = value

        elif isinstance(
            value,
            str
        ):

            if not value.strip():

                continue

            section_values = [
                value
            ]

        else:

            # Skip objects/dictionaries that are not
            # intended to be clinical section text.
            continue

        # ----------------------------------------------------
        # Filename
        # ----------------------------------------------------

        filename = (
            safe_filename(heading)
            + ".json"
        )

        output_path = (
            output_directory
            / filename
        )

        # ----------------------------------------------------
        # Section document
        # ----------------------------------------------------

        section_data = {

            "rxcui": rxcui,

            "drug_name": drug_name,

            "source": "OpenFDA",

            "heading": heading,

            "text": section_values,
        }

        save_json(
            output_path,
            section_data
        )

        metadata[
            "available_sections"
        ].append(
            heading
        )

        section_count += 1

    # --------------------------------------------------------
    # Save metadata for the drug
    # --------------------------------------------------------

    metadata_path = (
        output_directory
        / "_metadata.json"
    )

    save_json(
        metadata_path,
        metadata
    )

    return metadata


# ============================================================
# Build all drug structures
# ============================================================

def build_all_drug_structures():
    """
    Process every drug directory inside
    drug_data/.
    """

    results = []

    if not DRUG_DATA_DIR.exists():

        print(
            f"Drug data directory not found: "
            f"{DRUG_DATA_DIR}"
        )

        return results

    for drug_directory in sorted(
        DRUG_DATA_DIR.iterdir()
    ):

        if not drug_directory.is_dir():

            continue

        try:

            metadata = (
                build_drug_structure(
                    drug_directory
                )
            )

            results.append(
                metadata
            )

            print(
                f"Structured: "
                f"{drug_directory.name}"
            )

            print(
                "Sections:",
                len(
                    metadata[
                        "available_sections"
                    ]
                )
            )

        except Exception as error:

            print(
                f"Failed: "
                f"{drug_directory.name}"
            )

            print(
                f"Error: {error}"
            )

    return results


# ============================================================
# Run directly
# ============================================================

if __name__ == "__main__":

    results = (
        build_all_drug_structures()
    )

    print(
        f"\nProcessed "
        f"{len(results)} drug(s)."
    )