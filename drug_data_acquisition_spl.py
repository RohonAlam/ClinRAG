# drug_data_acquisition_spl.py

import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET

import requests


# ============================================================
# Configuration
# ============================================================

OPENFDA_URL = (
    "https://api.fda.gov/drug/label.json"
)

DAILYMED_SPL_URL = (
    "https://dailymed.nlm.nih.gov/"
    "dailymed/services/v2/spls"
)

BASE_DIR = Path(__file__).resolve().parent

STRUCTURED_DATA_DIR = (
    BASE_DIR / "structured_spl_drug_data"
)

STRUCTURED_DATA_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ============================================================
# Utility
# ============================================================

def safe_filename(text):
    """
    Convert text into a safe filename.

    Example:

        "Warnings and Precautions"
            ->
        "warnings_and_precautions"
    """

    if not text:
        return "unknown"

    text = text.strip().lower()

    text = re.sub(
        r"[^a-z0-9]+",
        "_",
        text
    )

    text = re.sub(
        r"_+",
        "_",
        text
    )

    return text.strip("_")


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
    Load JSON.
    """

    with open(
        path,
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


# ============================================================
# Directory
# ============================================================

def get_drug_directory(
    rxcui,
    drug_name
):
    """
    Return the directory for one drug.
    """

    directory_name = (
        f"{rxcui}_"
        f"{safe_filename(drug_name)}"
    )

    return (
        STRUCTURED_DATA_DIR
        / directory_name
    )


# ============================================================
# OpenFDA lookup
# ============================================================

def search_openfda(
    drug_name=None,
    rxcui=None
):
    """
    Find an OpenFDA label.

    RxCUI is preferred because it is the canonical
    identifier coming from our RxNorm correction stage.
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
# Extract SPL identifiers
# ============================================================

def extract_spl_identifiers(
    label
):
    """
    Extract SPL identifiers from an OpenFDA label.

    We primarily need spl_set_id because DailyMed's
    /spls/{SETID}.xml endpoint accepts the SPL SET ID.
    """

    openfda = label.get(
        "openfda",
        {}
    )

    spl_set_ids = openfda.get(
        "spl_set_id",
        []
    )

    spl_ids = openfda.get(
        "spl_id",
        []
    )

    return {
        "spl_set_id": (
            spl_set_ids[0]
            if spl_set_ids
            else None
        ),

        "spl_id": (
            spl_ids[0]
            if spl_ids
            else None
        )
    }


# ============================================================
# Download SPL XML
# ============================================================

def download_spl_xml(
    set_id
):
    """
    Download the original SPL XML from DailyMed.

    DailyMed officially provides:

        /services/v2/spls/{SETID}.xml
    """

    if not set_id:

        return None

    url = (
        f"{DAILYMED_SPL_URL}/"
        f"{set_id}.xml"
    )

    print(
        f"Downloading SPL XML:"
    )

    print(
        url
    )

    try:

        response = requests.get(
            url,
            timeout=30
        )

        response.raise_for_status()

        return response.content

    except requests.RequestException as error:

        print(
            f"DailyMed SPL request failed: "
            f"{error}"
        )

        return None


# ============================================================
# XML helpers
# ============================================================

def local_name(tag):
    """
    Remove XML namespace.

    Example:

        {urn:hl7-org:v3}section
            ->
        section
    """

    if "}" in tag:

        return tag.split(
            "}",
            1
        )[1]

    return tag


def clean_text(text):
    """
    Normalize whitespace while preserving
    the actual textual content.
    """

    if not text:

        return ""

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


def element_text(
    element
):
    """
    Extract all text contained by an XML element.
    """

    parts = []

    for text in element.itertext():

        cleaned = clean_text(
            text
        )

        if cleaned:

            parts.append(
                cleaned
            )

    return clean_text(
        " ".join(parts)
    )


# ============================================================
# Paragraph extraction
# ============================================================

def extract_paragraphs(
    text_element
):
    """
    Extract paragraph-like units from an SPL <text> element.

    We first look for explicit <paragraph> elements.

    If none exist, we fall back to direct text blocks
    and nested text elements.

    This is intentionally conservative.
    We do not invent paragraph boundaries.
    """

    paragraphs = []

    # --------------------------------------------------------
    # Explicit paragraph elements
    # --------------------------------------------------------

    for element in text_element.iter():

        if local_name(
            element.tag
        ) != "paragraph":

            continue

        text = element_text(
            element
        )

        if not text:
            continue

        paragraphs.append(
            text
        )

    if paragraphs:

        return paragraphs

    # --------------------------------------------------------
    # Fallback: direct child elements
    # --------------------------------------------------------

    for child in list(
        text_element
    ):

        child_name = local_name(
            child.tag
        )

        if child_name in {
            "table",
            "list",
            "caption",
        }:

            continue

        text = element_text(
            child
        )

        if text:

            paragraphs.append(
                text
            )

    if paragraphs:

        return paragraphs

    # --------------------------------------------------------
    # Last fallback: entire text
    # --------------------------------------------------------

    text = element_text(
        text_element
    )

    if text:

        return [
            text
        ]

    return []


# ============================================================
# Section title
# ============================================================

def get_section_title(
    section
):
    """
    Find the title of an SPL section.

    Usually the section contains:

        <title>Warnings</title>
    """

    for child in list(
        section
    ):

        if local_name(
            child.tag
        ) == "title":

            text = element_text(
                child
            )

            if text:

                return text

    # --------------------------------------------------------
    # Search nested title if necessary
    # --------------------------------------------------------

    for element in section.iter():

        if local_name(
            element.tag
        ) != "title":

            continue

        text = element_text(
            element
        )

        if text:

            return text

    return "unknown_section"


# ============================================================
# Find section text
# ============================================================

def get_section_text_element(
    section
):
    """
    Find the <text> element belonging to a section.
    """

    for child in list(
        section
    ):

        if local_name(
            child.tag
        ) == "text":

            return child

    return None


# ============================================================
# Canonical heading
# ============================================================

def canonical_heading(
    title
):
    """
    Convert an SPL title into a stable heading name.

    This is intentionally based on the title text.

    Examples:

        "Warnings"
            ->
        "warnings"

        "Indications and Usage"
            ->
        "indications_and_usage"

        "Dosage and Administration"
            ->
        "dosage_and_administration"
    """

    return safe_filename(
        title
    )


# ============================================================
# Extract top-level sections
# ============================================================

def extract_spl_sections(
    xml_bytes
):
    """
    Parse the SPL XML and extract top-level sections.

    Returns:

        [
            {
                "heading": "warnings",
                "title": "Warnings",
                "paragraphs": [...]
            }
        ]
    """

    root = ET.fromstring(
        xml_bytes
    )

    sections = []

    # --------------------------------------------------------
    # Find every section
    # --------------------------------------------------------

    for section in root.iter():

        if local_name(
            section.tag
        ) != "section":

            continue

        title = get_section_title(
            section
        )

        text_element = (
            get_section_text_element(
                section
            )
        )

        if text_element is None:

            continue

        paragraphs = (
            extract_paragraphs(
                text_element
            )
        )

        if not paragraphs:

            continue

        heading = canonical_heading(
            title
        )

        sections.append({

            "heading": heading,

            "title": title,

            "paragraphs": paragraphs
        })

    return sections


# ============================================================
# Remove duplicate sections
# ============================================================

def merge_duplicate_headings(
    sections
):
    """
    Some SPL documents may contain repeated headings.

    Merge their paragraphs while preserving order.
    """

    merged = {}

    order = []

    for section in sections:

        heading = section[
            "heading"
        ]

        if heading not in merged:

            merged[heading] = {

                "heading": heading,

                "title": section[
                    "title"
                ],

                "paragraphs": []
            }

            order.append(
                heading
            )

        merged[
            heading
        ][
            "paragraphs"
        ].extend(
            section[
                "paragraphs"
            ]
        )

    return [
        merged[heading]
        for heading in order
    ]


# ============================================================
# Save SPL sections
# ============================================================

def save_spl_sections(
    directory,
    rxcui,
    drug_name,
    set_id,
    sections
):
    """
    Save every SPL section as its own JSON file.
    """

    saved_files = []

    for section in sections:

        heading = section[
            "heading"
        ]

        title = section[
            "title"
        ]

        paragraphs = section[
            "paragraphs"
        ]

        output = {

            "rxcui": rxcui,

            "drug_name": drug_name,

            "source": "FDA_SPL",

            "set_id": set_id,

            "heading": heading,

            "title": title,

            "paragraphs": []
        }

        for index, text in enumerate(
            paragraphs,
            start=1
        ):

            output[
                "paragraphs"
            ].append({

                "id": (
                    f"{heading}_"
                    f"{index:03d}"
                ),

                "text": text
            })

        output_path = (
            directory
            / f"{heading}.json"
        )

        save_json(
            output_path,
            output
        )

        saved_files.append(
            output_path.name
        )

    return saved_files


# ============================================================
# Save metadata
# ============================================================

def save_metadata(
    directory,
    rxcui,
    drug_name,
    set_id,
    spl_id,
    openfda_label,
    sections
):
    """
    Save metadata describing the acquired SPL.
    """

    openfda = (
        openfda_label.get(
            "openfda",
            {}
        )
    )

    metadata = {

        "rxcui": rxcui,

        "drug_name": drug_name,

        "source": "FDA_SPL",

        "source_url": (
            f"{DAILYMED_SPL_URL}/"
            f"{set_id}.xml"
        ),

        "set_id": set_id,

        "spl_id": spl_id,

        "available_sections": [
            section[
                "heading"
            ]
            for section in sections
        ],

        "section_titles": {
            section[
                "heading"
            ]: section[
                "title"
            ]

            for section in sections
        },

        "openfda": {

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

            "manufacturer_name": openfda.get(
                "manufacturer_name",
                []
            ),

            "route": openfda.get(
                "route",
                []
            ),

            "product_type": openfda.get(
                "product_type",
                []
            ),

            "product_ndc": openfda.get(
                "product_ndc",
                []
            ),

            "rxcui": openfda.get(
                "rxcui",
                []
            )
        }
    }

    save_json(
        directory / "_metadata.json",
        metadata
    )


# ============================================================
# Save original XML
# ============================================================

def save_raw_spl(
    directory,
    xml_bytes
):
    """
    Preserve the original SPL XML.
    """

    path = (
        directory
        / "raw_spl.xml"
    )

    with open(
        path,
        "wb"
    ) as file:

        file.write(
            xml_bytes
        )

    return path


# ============================================================
# Fetch one drug
# ============================================================

def fetch_drug_data_spl(
    rxcui,
    drug_name
):
    """
    Acquire one drug using:

        RxCUI
          ↓
        OpenFDA
          ↓
        spl_set_id
          ↓
        DailyMed SPL XML
          ↓
        paragraph-aware JSON
    """

    print(
        f"\nDrug: {drug_name}"
    )

    print(
        f"RxCUI: {rxcui}"
    )

    # --------------------------------------------------------
    # Search OpenFDA
    # --------------------------------------------------------

    results = search_openfda(
        drug_name=drug_name,
        rxcui=rxcui
    )

    if not results:

        print(
            "OpenFDA: no label found"
        )

        return {
            "status": "openfda_not_found",
            "directory": None
        }

    # --------------------------------------------------------
    # Select first matching label
    # --------------------------------------------------------

    label = results[0]

    identifiers = (
        extract_spl_identifiers(
            label
        )
    )

    set_id = identifiers[
        "spl_set_id"
    ]

    spl_id = identifiers[
        "spl_id"
    ]

    if not set_id:

        print(
            "OpenFDA label does not contain "
            "spl_set_id"
        )

        return {
            "status": "spl_set_id_not_found",
            "directory": None
        }

    print(
        f"SPL SET ID: {set_id}"
    )

    # --------------------------------------------------------
    # Drug directory
    # --------------------------------------------------------

    directory = get_drug_directory(
        rxcui,
        drug_name
    )

    directory.mkdir(
        parents=True,
        exist_ok=True
    )

    # --------------------------------------------------------
    # Download original SPL
    # --------------------------------------------------------

    xml_bytes = download_spl_xml(
        set_id
    )

    if not xml_bytes:

        return {
            "status": "spl_download_failed",
            "directory": None
        }

    # --------------------------------------------------------
    # Preserve XML
    # --------------------------------------------------------

    save_raw_spl(
        directory,
        xml_bytes
    )

    # --------------------------------------------------------
    # Parse XML
    # --------------------------------------------------------

    try:

        sections = (
            extract_spl_sections(
                xml_bytes
            )
        )

    except ET.ParseError as error:

        print(
            f"SPL XML parsing failed: "
            f"{error}"
        )

        return {
            "status": "xml_parse_failed",
            "directory": str(directory)
        }

    # --------------------------------------------------------
    # Merge repeated headings
    # --------------------------------------------------------

    sections = (
        merge_duplicate_headings(
            sections
        )
    )

    if not sections:

        print(
            "No structured sections found "
            "in SPL."
        )

        return {
            "status": "no_sections",
            "directory": str(directory)
        }

    # --------------------------------------------------------
    # Save individual section files
    # --------------------------------------------------------

    saved_files = (
        save_spl_sections(
            directory=directory,
            rxcui=rxcui,
            drug_name=drug_name,
            set_id=set_id,
            sections=sections
        )
    )

    # --------------------------------------------------------
    # Save metadata
    # --------------------------------------------------------

    save_metadata(
        directory=directory,
        rxcui=rxcui,
        drug_name=drug_name,
        set_id=set_id,
        spl_id=spl_id,
        openfda_label=label,
        sections=sections
    )

    # --------------------------------------------------------
    # Result
    # --------------------------------------------------------

    print(
        f"Status: downloaded"
    )

    print(
        f"Sections: {len(saved_files)}"
    )

    print(
        f"Saved to: {directory}"
    )

    return {

        "status": "downloaded",

        "directory": str(
            directory
        ),

        "set_id": set_id,

        "sections": saved_files
    }


# ============================================================
# Main integration function
# ============================================================

def fetch_from_corrected_drugs(
    corrected_drugs
):
    """
    Accept the direct output from
    MedicineNameCorrector.

    Example:

    [
        {
            "original": "ibuprofen",
            "llm_candidate": "ibuprofen",
            "normalized": "ibuprofen",
            "confidence": 1.0,
            "status": "exact",
            "rxcui": "5640"
        },

        {
            "original": "paracmol",
            "llm_candidate": "paracetamol",
            "normalized": "acetaminophen",
            "confidence": 0.95,
            "status": "corrected",
            "rxcui": "161"
        }
    ]
    """

    results = []

    processed_rxcuis = set()

    for medication in corrected_drugs:

        rxcui = medication.get(
            "rxcui"
        )

        drug_name = medication.get(
            "normalized"
        )

        # ----------------------------------------------------
        # Skip invalid drugs
        # ----------------------------------------------------

        if not rxcui or not drug_name:

            print(
                f"\nSkipping "
                f"{medication.get('original')}: "
                f"no validated RxCUI"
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
        # Fetch SPL
        # ----------------------------------------------------

        result = fetch_drug_data_spl(
            rxcui=rxcui,
            drug_name=drug_name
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

            "directory": result.get(
                "directory"
            ),

            "set_id": result.get(
                "set_id"
            ),

            "sections": result.get(
                "sections",
                []
            )
        })

    return results


# # ============================================================
# # Test
# # ============================================================

# if __name__ == "__main__":

#     corrected_drugs = [

#         {
#             "original": "ibuprofen",

#             "llm_candidate": "ibuprofen",

#             "normalized": "ibuprofen",

#             "confidence": 1.0,

#             "status": "exact",

#             "rxcui": "5640"
#         },

#         {
#             "original": "paracmol",

#             "llm_candidate": "paracetamol",

#             "normalized": "acetaminophen",

#             "confidence": 0.95,

#             "status": "corrected",

#             "rxcui": "161"
#         }
#     ]

#     results = (
#         fetch_from_corrected_drugs(
#             corrected_drugs
#         )
#     )

#     print(
#         "\nRESULT:"
#     )

#     print(
#         json.dumps(
#             results,
#             indent=2,
#             ensure_ascii=False
#         )
#     )