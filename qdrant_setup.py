import os
import time
import json
from functools import reduce
from math import gcd
from pathlib import Path

import pandas as pd
import requests
from qdrant_client import QdrantClient
from qdrant_client.http import models
from sklearn.feature_extraction.text import HashingVectorizer


DEFAULT_COLLECTION = os.getenv("QDRANT_COLLECTION", "netflix_content_test")
DATASET_COLLECTION = os.getenv("QDRANT_DATASET_COLLECTION", "netflix_content_dataset")
DEFAULT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
DEFAULT_IMPORT_MODE = os.getenv("QDRANT_IMPORT_MODE", "missing").lower()
DEFAULT_API_KEY = os.getenv("QDRANT_API_KEY")
VECTOR_SIZE = 4
DATASET_VECTOR_SIZE = 256
DATASET_COLUMNS = ["show_id", "director", "cast", "genres", "description"]
WEIGHT_FIELDS = DATASET_COLUMNS[1:]
ROOT_DIR = Path(__file__).resolve().parent.parent
WEIGHTS_CONFIG_PATH = Path(os.getenv("QDRANT_FIELD_WEIGHTS_PATH", ROOT_DIR / "vector_db/field_weights.json"))


def get_client(url: str | None = None) -> QdrantClient:
    return QdrantClient(url=url or DEFAULT_URL, api_key=DEFAULT_API_KEY)


def wait_for_qdrant(url: str | None = None, timeout_seconds: int = 30) -> None:
    health_url = f"{(url or DEFAULT_URL).rstrip('/')}/healthz"
    deadline = time.time() + timeout_seconds
    last_error = None

    while time.time() < deadline:
        try:
            response = requests.get(health_url, timeout=2)
            if response.status_code == 200:
                return
        except requests.RequestException as exc:
            last_error = exc
        time.sleep(1)

    raise RuntimeError(f"Qdrant did not become ready: {last_error}")


def recreate_collection(client: QdrantClient, collection_name: str = DEFAULT_COLLECTION) -> None:
    if client.collection_exists(collection_name):
        client.delete_collection(collection_name)

    client.create_collection(
        collection_name=collection_name,
        vectors_config=models.VectorParams(size=VECTOR_SIZE, distance=models.Distance.COSINE),
    )


def insert_sample_points(client: QdrantClient, collection_name: str = DEFAULT_COLLECTION) -> None:
    points = [
        models.PointStruct(
            id=1,
            vector=[0.99, 0.01, 0.0, 0.0],
            payload={"title": "Action Movie", "type": "Movie", "genre": "Action"},
        ),
        models.PointStruct(
            id=2,
            vector=[0.97, 0.02, 0.01, 0.0],
            payload={"title": "Action Show", "type": "TV Show", "genre": "Action"},
        ),
        models.PointStruct(
            id=3,
            vector=[0.0, 0.0, 0.99, 0.01],
            payload={"title": "Romance Movie", "type": "Movie", "genre": "Romance"},
        ),
    ]
    client.upsert(collection_name=collection_name, points=points, wait=True)


def search_points(
    client: QdrantClient,
    query_vector: list[float],
    collection_name: str = DEFAULT_COLLECTION,
    limit: int = 2,
):
    return client.search(
        collection_name=collection_name,
        query_vector=query_vector,
        limit=limit,
        with_payload=True,
    )


def delete_point(client: QdrantClient, point_id: int, collection_name: str = DEFAULT_COLLECTION) -> None:
    client.delete(
        collection_name=collection_name,
        points_selector=models.PointIdsList(points=[point_id]),
        wait=True,
    )


def count_points(client: QdrantClient, collection_name: str = DEFAULT_COLLECTION) -> int:
    return client.count(collection_name=collection_name, exact=True).count


def create_collection(
    client: QdrantClient,
    collection_name: str,
    vector_size: int,
    recreate: bool = False,
) -> None:
    if recreate and client.collection_exists(collection_name):
        client.delete_collection(collection_name)

    if not client.collection_exists(collection_name):
        client.create_collection(
            collection_name=collection_name,
            vectors_config=models.VectorParams(size=vector_size, distance=models.Distance.COSINE),
        )


def load_field_weights(config_path: Path | str = WEIGHTS_CONFIG_PATH) -> dict[str, int]:
    path = Path(config_path)
    with path.open(encoding="utf-8") as file_handle:
        weights = json.load(file_handle)

    if set(weights) != set(WEIGHT_FIELDS):
        raise ValueError(
            f"Field weights config must contain exactly these keys: {', '.join(WEIGHT_FIELDS)}."
        )

    if any(not isinstance(value, int) for value in weights.values()):
        raise ValueError("Field weights config values must be integers.")

    if any(value < 0 for value in weights.values()):
        raise ValueError("Field weights config values must be zero or greater.")

    if sum(weights.values()) != 100:
        raise ValueError("Field weights config values must sum to 100.")

    if all(value == 0 for value in weights.values()):
        raise ValueError("Field weights config must assign a positive weight to at least one field.")

    return weights


def get_repeat_counts(weights: dict[str, int]) -> dict[str, int]:
    positive_values = [value for value in weights.values() if value > 0]
    divisor = reduce(gcd, positive_values)
    return {
        field: (value // divisor if value > 0 else 0)
        for field, value in weights.items()
    }


def build_weighted_text(payload: dict | pd.Series, weights: dict[str, int]) -> str:
    repeat_counts = get_repeat_counts(weights)
    parts: list[str] = []
    for field in WEIGHT_FIELDS:
        value = str(payload.get(field, "")).strip()
        if not value:
            continue
        parts.extend([value] * repeat_counts[field])
    return " ".join(parts)


def combine_text_fields(row: pd.Series, weights: dict[str, int] | None = None) -> str:
    return build_weighted_text(row, weights or load_field_weights())


def load_dataset_rows(*csv_paths: str) -> pd.DataFrame:
    frames = []
    for path in csv_paths:
        df = pd.read_csv(path, usecols=DATASET_COLUMNS).copy()
        df = df.fillna("")
        frames.append(df)

    combined = pd.concat(frames, ignore_index=True)
    combined["show_id"] = combined["show_id"].astype(str)
    weights = load_field_weights()
    combined["combined_text"] = combined.apply(combine_text_fields, axis=1, weights=weights)
    return combined


def count_dataset_rows(*csv_paths: str) -> int:
    total = 0
    for path in csv_paths:
        total += len(pd.read_csv(path, usecols=["show_id"]))
    return total


def build_text_vectors(texts: list[str]) -> list[list[float]]:
    vectorizer = HashingVectorizer(
        n_features=DATASET_VECTOR_SIZE,
        alternate_sign=False,
        norm="l2",
    )
    matrix = vectorizer.transform(texts)
    return matrix.toarray().tolist()


def build_dataset_points(df: pd.DataFrame) -> list[models.PointStruct]:
    vectors = build_text_vectors(df["combined_text"].tolist())
    points = []

    for index, row in df.reset_index(drop=True).iterrows():
        payload = {column: row[column] for column in DATASET_COLUMNS}
        payload["source_text"] = row["combined_text"]
        points.append(
            models.PointStruct(
                id=index + 1,
                vector=vectors[index],
                payload=payload,
            )
        )

    return points


def should_recreate_dataset(
    client: QdrantClient,
    collection_name: str,
    import_mode: str = DEFAULT_IMPORT_MODE,
    csv_paths: list[str] | None = None,
) -> bool:
    mode = import_mode.lower()

    if mode not in {"missing", "recreate"}:
        raise ValueError("QDRANT_IMPORT_MODE must be 'missing' or 'recreate'.")

    if mode == "recreate":
        return True

    if not client.collection_exists(collection_name):
        return True

    current_count = count_points(client, collection_name)
    if current_count == 0:
        return True

    if csv_paths:
        expected_count = count_dataset_rows(*csv_paths)
        if current_count != expected_count:
            return True

    return False


def import_csvs_to_qdrant(
    client: QdrantClient,
    collection_name: str,
    csv_paths: list[str],
    recreate: bool = True,
    batch_size: int = 256,
) -> int:
    create_collection(
        client=client,
        collection_name=collection_name,
        vector_size=DATASET_VECTOR_SIZE,
        recreate=recreate,
    )

    df = load_dataset_rows(*csv_paths)
    points = build_dataset_points(df)

    for start in range(0, len(points), batch_size):
        client.upsert(
            collection_name=collection_name,
            points=points[start:start + batch_size],
            wait=True,
        )

    return len(points)


def ensure_dataset_imported(
    client: QdrantClient,
    collection_name: str,
    csv_paths: list[str],
    import_mode: str = DEFAULT_IMPORT_MODE,
    batch_size: int = 256,
) -> tuple[int, bool]:
    recreate = should_recreate_dataset(
        client=client,
        collection_name=collection_name,
        import_mode=import_mode,
        csv_paths=csv_paths,
    )

    if not recreate:
        return count_points(client, collection_name), False

    inserted = import_csvs_to_qdrant(
        client=client,
        collection_name=collection_name,
        csv_paths=csv_paths,
        recreate=True,
        batch_size=batch_size,
    )
    return inserted, True
