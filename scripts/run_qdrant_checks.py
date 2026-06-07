from vector_db.qdrant_setup import (
    DEFAULT_COLLECTION,
    count_points,
    delete_point,
    get_client,
    insert_sample_points,
    recreate_collection,
    search_points,
    wait_for_qdrant,
)


def main() -> None:
    wait_for_qdrant()
    client = get_client()

    recreate_collection(client, DEFAULT_COLLECTION)
    print("Connection check: ok")

    insert_sample_points(client, DEFAULT_COLLECTION)
    print(f"Insert check: ok ({count_points(client, DEFAULT_COLLECTION)} points)")

    results = search_points(client, [1.0, 0.0, 0.0, 0.0], DEFAULT_COLLECTION, limit=2)
    titles = [result.payload["title"] for result in results]
    print(f"Search check: ok ({titles})")

    delete_point(client, 2, DEFAULT_COLLECTION)
    print(f"Delete check: ok ({count_points(client, DEFAULT_COLLECTION)} points left)")


if __name__ == "__main__":
    main()
