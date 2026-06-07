import os

from vector_db.qdrant_setup import (
    DATASET_COLLECTION,
    DEFAULT_IMPORT_MODE,
    ensure_dataset_imported,
    get_client,
    wait_for_qdrant,
)


def main() -> None:
    wait_for_qdrant()
    client = get_client()
    import_mode = os.getenv("QDRANT_IMPORT_MODE", DEFAULT_IMPORT_MODE)

    inserted, imported = ensure_dataset_imported(
        client=client,
        collection_name=DATASET_COLLECTION,
        csv_paths=[
            "netflix_movies_detailed_up_to_2025.csv",
            "netflix_tv_shows_detailed_up_to_2025.csv",
        ],
        import_mode=import_mode,
    )
    status = "imported" if imported else "skipped"
    print(f"Dataset import: ok ({status}, {inserted} stored)")


if __name__ == "__main__":
    main()
