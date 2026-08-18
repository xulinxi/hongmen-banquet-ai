"""Validate and materialize the curated knowledge base.

The JSON snapshot keeps local startup instant. With ``--with-dlt``, the same
records are also loaded by dlt into DuckDB, demonstrating an automated,
replace-safe ingestion pipeline.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw" / "hongmen_facts.json"
OUTPUT_PATH = ROOT / "data" / "hongmen.json"
ROLES = {"Liu Bang", "Xiang Yu", "Zhang Liang", "Fan Zeng"}
REQUIRED = {
    "id", "act", "title", "title_zh", "type", "visibility",
    "spoiler_level", "allowed_roles", "keywords", "text", "text_zh", "source",
}


def load_and_validate() -> list[dict]:
    payload = json.loads(RAW_PATH.read_text(encoding="utf-8"))
    documents = payload["documents"]
    ids: set[str] = set()
    for index, document in enumerate(documents):
        missing = REQUIRED - document.keys()
        if missing:
            raise ValueError(f"Document {index} missing fields: {sorted(missing)}")
        if document["id"] in ids:
            raise ValueError(f"Duplicate document id: {document['id']}")
        if document["act"] not in (1, 2, 3):
            raise ValueError(f"Invalid act for {document['id']}")
        if not set(document["allowed_roles"]).issubset(ROLES):
            raise ValueError(f"Invalid role in {document['id']}")
        if not document["allowed_roles"]:
            raise ValueError(f"No allowed roles for {document['id']}")
        ids.add(document["id"])
    return documents


def write_snapshot(documents: list[dict]) -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(
        json.dumps(documents, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def load_with_dlt(documents: list[dict]) -> None:
    try:
        import dlt
    except ImportError as exc:
        raise SystemExit("Install requirements.txt before using --with-dlt") from exc

    pipeline = dlt.pipeline(
        pipeline_name="hongmen_knowledge",
        destination=dlt.destinations.duckdb(str(ROOT / "data" / "hongmen.duckdb")),
        dataset_name="narrative",
    )
    pipeline.run(documents, table_name="documents", write_disposition="replace", primary_key="id")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-dlt", action="store_true", help="also load a DuckDB table through dlt")
    args = parser.parse_args()
    documents = load_and_validate()
    write_snapshot(documents)
    if args.with_dlt:
        load_with_dlt(documents)
    print(f"Ingested {len(documents)} documents -> {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
