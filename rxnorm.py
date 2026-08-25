# rxnorm.py

import requests


BASE_URL = "https://rxnav.nlm.nih.gov/REST"


def find_rxcui(drug_name, search=2):
    """Find RxCUIs for a drug name."""

    url = f"{BASE_URL}/rxcui.json"

    params = {
        "name": drug_name,
        "search": search,
        "allsrc": 0,
    }

    response = requests.get(
        url,
        params=params,
        timeout=10,
    )

    response.raise_for_status()

    data = response.json()

    return (
        data
        .get("idGroup", {})
        .get("rxnormId", [])
    )


def get_rxcui_properties(rxcui):
    """Get properties of an RxNorm concept."""

    url = (
        f"{BASE_URL}/rxcui/"
        f"{rxcui}/properties.json"
    )

    response = requests.get(
        url,
        timeout=10,
    )

    response.raise_for_status()

    return response.json()


def get_all_related(rxcui):
    """Get all concepts related to an RxCUI."""

    url = (
        f"{BASE_URL}/rxcui/"
        f"{rxcui}/allrelated.json"
    )

    response = requests.get(
        url,
        timeout=10,
    )

    response.raise_for_status()

    return response.json()


def get_related_by_tty(rxcui, target_tty):
    """
    Get related RxNorm concepts having
    the requested TTY.
    """

    data = get_all_related(rxcui)

    concept_groups = (
        data
        .get("allRelatedGroup", {})
        .get("conceptGroup", [])
    )

    results = []

    for group in concept_groups:

        if group.get("tty") != target_tty:
            continue

        concepts = group.get(
            "conceptProperties",
            [],
        )

        for concept in concepts:

            results.append({
                "rxcui": concept["rxcui"],
                "name": concept["name"],
                "tty": concept["tty"],
            })

    return results


def normalize_drug(drug_name):
    """
    Normalize a medicine name using RxNorm.

    Returns:
        - original input
        - RxNorm concept
        - canonical ingredient
        - RxCUI
        - status
    """

    # ---------------------------------------------------------
    # STEP 1: Find RxCUI
    # ---------------------------------------------------------

    rxcuis = find_rxcui(
        drug_name,
        search=2,
    )

    if not rxcuis:

        return {
            "original": drug_name,
            "status": "not_found",
            "concept": None,
            "ingredient": None,
        }

    # For now, use the first RxCUI.
    # Candidate selection can be improved later.
    rxcui = rxcuis[0]

    # ---------------------------------------------------------
    # STEP 2: Get RxNorm concept properties
    # ---------------------------------------------------------

    properties = get_rxcui_properties(
        rxcui
    )

    props = properties.get(
        "properties",
        {},
    )

    tty = props.get("tty")
    name = props.get("name")

    # ---------------------------------------------------------
    # STEP 3: Store the RxNorm concept
    # ---------------------------------------------------------

    result = {
        "original": drug_name,

        "concept": {
            "rxcui": rxcui,
            "name": name,
            "tty": tty,
        },

        "ingredient": None,

        "status": "found",
    }

    # ---------------------------------------------------------
    # STEP 4: Already an ingredient
    # ---------------------------------------------------------

    if tty == "IN":

        result["ingredient"] = {
            "rxcui": rxcui,
            "name": name,
            "tty": "IN",
        }

        return result

    # ---------------------------------------------------------
    # STEP 5: Find ingredient
    # ---------------------------------------------------------

    ingredients = get_related_by_tty(
        rxcui,
        "IN",
    )

    if ingredients:

        # Keep the first ingredient for now.
        # This can later be improved for
        # combination medicines.
        result["ingredient"] = ingredients[0]

    else:

        result["status"] = "ingredient_not_found"

    return result