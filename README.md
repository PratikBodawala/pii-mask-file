# mask-pii-data

Mask sensitive fields in CSV or XLSX files using AI-assisted column detection and deterministic hashing.

The script inspects column names and sample values with an Ollama model, generates a review file for manual control, and then applies masking only to columns you approve.

## Features

- Detects likely PII columns with confidence scores.
- Supports `.csv` and `.xlsx` input files.
- Uses deterministic SHA-256 based masking (`same input -> same masked token`).
- Preserves non-PII columns unchanged.
- Exports a reusable value-to-token mapping in `hash_mapping.json`.

## How it works

1. Load input file.
2. Classify each column via Ollama (`gpt-oss:20b`).
3. Write editable decisions to `column_review.json`.
4. Pause for your manual review.
5. Mask approved columns and write `<input>_masked.csv` or `<input>_masked.xlsx`.
6. Save mapping in `hash_mapping.json`.

## Prerequisites

- Python 3.13+
- Ollama installed and running
- Ollama model: `gpt-oss:20b`

Install the model (if not already available):

```bash
ollama pull gpt-oss:20b
```

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

> Note: `requirements.txt` currently pins `pandas==3.0.3`. If install fails in your environment, use the unpinned dependency from `pyproject.toml` or adjust pandas to an available version.

## Usage

Run on a CSV file:

```bash
python mask_data.py sample.csv
```

Run on an XLSX file:

```bash
python mask_data.py your_file.xlsx
```

During execution:

- The script prints detected types and confidence per column.
- It creates `column_review.json`.
- It waits for you to edit the file and press Enter.
- It writes masked output and `hash_mapping.json`.

## Review file format

`column_review.json` includes per-column decisions:

```json
{
  "email": {
    "detected_type": "EMAIL",
    "confidence": 98,
    "mask": true
  },
  "city": {
    "detected_type": "NON_PII",
    "confidence": 96,
    "mask": false
  }
}
```

Set `"mask": true` only for columns you want to obfuscate.

## Output artifacts

- `*_masked.csv` or `*_masked.xlsx`: masked dataset
- `column_review.json`: editable review decisions
- `hash_mapping.json`: deterministic mapping of original values to masked tokens

Masked token format:

```text
<PII_TYPE>_<16-char-sha256-prefix>
```

Example: `EMAIL_a1b2c3d4e5f6a7b8`

## Sample files in this repo

- `sample.csv`: sample input with PII-like values
- `sample_masked.csv`: sample masked output
- `column_review.json`: example review file
- `hash_mapping.json`: example mapping file

## Limitations and notes

- Detection quality depends on the Ollama model and sample data quality.
- Empty values are preserved.
- Hashing is one-way masking (not reversible unless you keep `hash_mapping.json`).
- The script is interactive; it is not fully non-interactive by default.

## Development

Project metadata is in `pyproject.toml` and runtime dependencies are in `requirements.txt`.

