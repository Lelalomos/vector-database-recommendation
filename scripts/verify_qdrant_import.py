from __future__ import annotations

from qdrant_client.http import models

from vector_db.qdrant_setup import (
    DATASET_COLLECTION,
    count_dataset_rows,
    count_points,
    get_client,
    wait_for_qdrant,
)


def verify_dataset_counts(expected_count: int, actual_count: int) -> None:
    if expected_count != actual_count:
        raise ValueError(
            f"Qdrant import verification failed: expected={expected_count} actual={actual_count}."
        )


def verify_show_id_exists(client, collection_name: str, show_id: str) -> None:
    records, _ = client.scroll(
        collection_name=collection_name,
        scroll_filter=models.Filter(
            must=[models.FieldCondition(key="show_id", match=models.MatchValue(value=str(show_id)))]
        ),
        limit=1,
        with_payload=True,
        with_vectors=False,
    )
    if not records:
        raise ValueError(f"Qdrant import verification failed: missing show_id {show_id}.")


def main() -> None:
    wait_for_qdrant()
    client = get_client()
    expected_count = count_dataset_rows(
        "netflix_movies_detailed_up_to_2025.csv",
        "netflix_tv_shows_detailed_up_to_2025.csv",
    )
    actual_count = count_points(client, DATASET_COLLECTION)
    verify_dataset_counts(expected_count, actual_count)
    verify_show_id_exists(client, DATASET_COLLECTION, "32415")

    print(f"{DATASET_COLLECTION} verify: ok ({actual_count} points)")
    print("qdrant import verify: ok (sample show_id 32415 present)")


if __name__ == "__main__":
    main()
