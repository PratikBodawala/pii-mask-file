#!/usr/bin/env python3

import json
import hashlib
import sys
from pathlib import Path

import ollama
import pandas as pd

# ----------------------------------------------------
# Configuration
# ----------------------------------------------------

REVIEW_FILE = "column_review.json"
HASH_MAPPING_FILE = "hash_mapping.json"

# ----------------------------------------------------
# Hash storage
# ----------------------------------------------------

HASH_MAPPING = {}


# ----------------------------------------------------
# Helpers
# ----------------------------------------------------

def stable_hash(value):
    value = str(value).strip()

    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()[:16]


def mask_value(value, pii_type):
    if pd.isna(value):
        return value

    value = str(value)

    key = f"{pii_type}:{value}"

    if key not in HASH_MAPPING:
        HASH_MAPPING[key] = (
            f"{pii_type}_{stable_hash(value)}"
        )

    return HASH_MAPPING[key]


# ----------------------------------------------------
# Ollama
# ----------------------------------------------------

def ask_ollama(prompt):
    response = ollama.generate(prompt=prompt,
        model="gpt-oss:20b",
)

    return response.response


# ----------------------------------------------------
# Column Classification
# ----------------------------------------------------

def classify_column(column_name, samples):

    sample_text = "\n".join(
        [str(x) for x in samples]
    )

    prompt = f"""
You are a data privacy expert.

Determine whether this column contains PII.

PII examples:
- Person name
- Email
- Phone
- Aadhaar
- PAN
- Passport
- Address
- Bank account
- Credit card
- Employee ID
- Customer ID

Column Name:
{column_name}

Sample Values:
{sample_text}

Return ONLY JSON:

{{
    "column":"{column_name}",
    "type":"PERSON_NAME|EMAIL|PHONE|AADHAAR|PAN|ADDRESS|ACCOUNT|NON_PII",
    "confidence":95,
    "action":"MASK"
}}
"""

    try:
        result = ask_ollama(prompt)

        start = result.find("{")
        end = result.rfind("}")

        if start >= 0 and end >= 0:
            return json.loads(
                result[start:end + 1]
            )

    except Exception as e:
        print(
            f"Failed classification for "
            f"{column_name}: {e}"
        )

    return {
        "column": column_name,
        "type": "UNKNOWN",
        "confidence": 0,
        "action": "KEEP",
    }


# ----------------------------------------------------
# Discover columns
# ----------------------------------------------------

def discover_columns(df):

    results = {}

    print("\nAnalyzing columns...\n")

    for column in df.columns:

        samples = (
            df[column]
            .dropna()
            .astype(str)
            .head(10)
            .tolist()
        )

        info = classify_column(
            column,
            samples,
        )

        results[column] = info

        print(
            f"{column:<30} "
            f"{info['type']:<20} "
            f"{info['confidence']}%"
        )

    return results


# ----------------------------------------------------
# Review Workflow
# ----------------------------------------------------

def create_review_file(classification):

    review = {}

    for col, info in classification.items():

        review[col] = {
            "detected_type":
                info["type"],
            "confidence":
                info["confidence"],
            "mask":
                info["action"] == "MASK"
        }

    with open(REVIEW_FILE, "w") as f:
        json.dump(
            review,
            f,
            indent=2,
        )

    print(
        f"\nReview file generated: "
        f"{REVIEW_FILE}"
    )


def load_review_file():

    with open(REVIEW_FILE) as f:
        return json.load(f)


# ----------------------------------------------------
# Masking
# ----------------------------------------------------

def apply_masking(df, review):

    for column, config in review.items():

        if config.get("mask"):

            pii_type = (
                config.get(
                    "detected_type",
                    "PII",
                )
            )

            print(
                f"Masking column: "
                f"{column}"
            )

            df[column] = df[column].apply(
                lambda x:
                mask_value(
                    x,
                    pii_type,
                )
            )

    return df


# ----------------------------------------------------
# CSV
# ----------------------------------------------------

def process_csv(file_path):

    df = pd.read_csv(
        file_path,
        dtype=str,
        keep_default_na=False,
    )

    classification = discover_columns(df)

    create_review_file(
        classification
    )

    input(
        "\nEdit column_review.json "
        "and press ENTER..."
    )

    review = load_review_file()

    df = apply_masking(
        df,
        review,
    )

    output_file = (
        Path(file_path)
        .with_name(
            Path(file_path).stem
            + "_masked.csv"
        )
    )

    df.to_csv(
        output_file,
        index=False,
    )

    return output_file


# ----------------------------------------------------
# XLSX
# ----------------------------------------------------

def process_xlsx(file_path):

    workbook = pd.ExcelFile(
        file_path
    )

    all_reviews = {}

    for sheet in workbook.sheet_names:

        df = pd.read_excel(
            file_path,
            sheet_name=sheet,
            dtype=str,
        )

        print(
            f"\nSheet: {sheet}"
        )

        all_reviews[sheet] = (
            discover_columns(df)
        )

    with open(
            REVIEW_FILE,
            "w",
    ) as f:
        json.dump(
            all_reviews,
            f,
            indent=2,
        )

    print(
        f"\nReview file generated: "
        f"{REVIEW_FILE}"
    )

    input(
        "\nEdit column_review.json "
        "and press ENTER..."
    )

    with open(REVIEW_FILE) as f:
        review = json.load(f)

    output_file = (
        Path(file_path)
        .with_name(
            Path(file_path).stem
            + "_masked.xlsx"
        )
    )

    with pd.ExcelWriter(
            output_file,
            engine="openpyxl",
    ) as writer:

        for sheet in workbook.sheet_names:

            df = pd.read_excel(
                file_path,
                sheet_name=sheet,
                dtype=str,
            )

            sheet_review = review[
                sheet
            ]

            normalized = {}

            for col, cfg in (
                    sheet_review.items()
            ):

                if "mask" in cfg:
                    normalized[col] = cfg
                else:
                    normalized[col] = {
                        "mask": False,
                        "detected_type":
                            "UNKNOWN",
                    }

            df = apply_masking(
                df,
                normalized,
            )

            df.to_excel(
                writer,
                sheet_name=sheet,
                index=False,
            )

    return output_file


# ----------------------------------------------------
# Main
# ----------------------------------------------------

def save_mapping():

    with open(
            HASH_MAPPING_FILE,
            "w",
    ) as f:
        json.dump(
            HASH_MAPPING,
            f,
            indent=2,
        )


def main():

    if len(sys.argv) != 2:

        print(
            "Usage:\n"
            "python pii_masker.py "
            "<file.csv|file.xlsx>"
        )

        sys.exit(1)

    file_path = sys.argv[1]

    suffix = (
        Path(file_path)
        .suffix
        .lower()
    )

    if suffix == ".csv":

        output = process_csv(
            file_path
        )

    elif suffix == ".xlsx":

        output = process_xlsx(
            file_path
        )

    else:

        raise ValueError(
            "Supported formats: "
            ".csv .xlsx"
        )

    save_mapping()

    print(
        f"\nMasked file: {output}"
    )

    print(
        f"Hash mapping: "
        f"{HASH_MAPPING_FILE}"
    )


if __name__ == "__main__":
    main()