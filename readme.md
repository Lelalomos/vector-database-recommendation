# Qdrant Setup Guide

This document explains how to configure, start, and test the Qdrant setup in this project.

## Files

- `vector_db/docker-compose.yml`: Docker services for Qdrant and the test runner
- `vector_db/Dockerfile`: shared image for Qdrant import and Qdrant tests
- `vector_db/.env`: configurable values for ports, container name, and test collection
- `vector_db/qdrant_setup.py`: Python helper functions for Qdrant operations
- `vector_db/scripts/run_qdrant_checks.py`: smoke test script
- `vector_db/scripts/import_csv_to_qdrant.py`: imports selected CSV columns into Qdrant
- `vector_db/scripts/build_qdrant_docker.sh`: builds the Qdrant helper Docker image
- `vector_db/scripts/start_qdrant_compose.sh`: starts the Qdrant Docker Compose stack
- `vector_db/scripts/run_qdrant_tests.sh`: runs Qdrant Docker tests in an isolated stack and cleans it up
- `vector_db/scripts/verify_qdrant_import.py`: verifies dataset point count and sample `show_id` against source files
- `tests/test_qdrant_integration.py`: integration tests for connection, insert, search, and delete
- `tests/test_qdrant_csv_import.py`: tests for CSV loading and import

## Configuration

The Qdrant Docker setup reads values from `vector_db/.env`.

Current variables:

- `QDRANT_CONTAINER_NAME`: Docker container name for the Qdrant service
- `QDRANT_HTTP_PORT`: host port mapped to Qdrant HTTP port `6333`
- `QDRANT_GRPC_PORT`: host port mapped to Qdrant gRPC port `6334`
- `QDRANT_URL`: Qdrant URL used by the test container
- `QDRANT_COLLECTION`: collection name used for tests and smoke checks
- `QDRANT_DATASET_COLLECTION`: collection name used for the CSV dataset import
- `QDRANT_IMPORT_MODE`: `missing` to import only when the dataset is absent, or `recreate` to reload every startup
- `QDRANT_API_KEY`: admin API key for Qdrant code access
- `QDRANT_READ_ONLY_API_KEY`: read-only API key for Qdrant
- `QDRANT_FIELD_WEIGHTS_PATH`: path to the field weight config file inside `vector_db/`

Example:

```env
QDRANT_CONTAINER_NAME=dsassignment-qdrant
QDRANT_HTTP_PORT=6333
QDRANT_GRPC_PORT=6334
QDRANT_URL=http://qdrant:6333
QDRANT_COLLECTION=netflix_content_test
QDRANT_DATASET_COLLECTION=netflix_content_dataset
QDRANT_IMPORT_MODE=missing
QDRANT_API_KEY=local-qdrant-admin-key
QDRANT_READ_ONLY_API_KEY=local-qdrant-readonly-key
```

## Authentication

This setup uses Qdrant native API key authentication only.

Where to find the API key:

- `vector_db/.env`
- `QDRANT_API_KEY=local-qdrant-admin-key`

Use that key for:

- browser access to the dashboard
- code access through the Qdrant client
- API requests to Qdrant

## Logging

The Qdrant stack writes service logs to stdout.

Logging behavior:

- Qdrant runs with `RUST_LOG=info`
- the import service prints dataset import progress and results
- Docker log rotation is enabled with `max-size=10m` and `max-file=3`

## Start Qdrant

Start the default stack:

```bash
docker compose -f vector_db/docker-compose.yml up --build
```

Helper scripts:

```bash
bash vector_db/scripts/build_qdrant_docker.sh
bash vector_db/scripts/start_qdrant_compose.sh
```

What happens on startup:

- `qdrant` starts first
- `qdrant-import` waits for Qdrant health
- the dataset import runs automatically
- when the import finishes, the dataset collection is ready inside Qdrant
- `qdrant-import` stays running after success so the stack remains healthy without an exited import container
- `qdrant` and `qdrant-import` use `restart: unless-stopped`, so Docker starts them again after host reboot unless you stopped them manually

Start in background:

```bash
docker compose -f vector_db/docker-compose.yml up -d --build
```

Check running services:

```bash
docker compose -f vector_db/docker-compose.yml ps
```

Open Qdrant UI or API:

```text
http://localhost:6333/dashboard
```

Use the API key from `vector_db/.env` when requested.

## Run Integration Tests

Run the Docker-based integration tests:

```bash
bash vector_db/scripts/run_qdrant_tests.sh
```

What this tests:

- connection to Qdrant
- collection creation
- point insert
- vector search
- point delete
- API key enforcement

## Run Smoke Checks

Run the smoke test script:

```bash
docker compose -f vector_db/docker-compose.yml run --rm qdrant-tests python vector_db/scripts/run_qdrant_checks.py
```

Expected result:

- `Connection check: ok`
- `Insert check: ok`
- `Search check: ok`
- `Delete check: ok`

## Import CSV Data

Field weights config:

- file: `vector_db/field_weights.json`
- required fields: `director`, `cast`, `genres`, `description`
- each value is a percentage
- all values must sum to `100`

Default config:

```json
{
  "director": 10,
  "cast": 30,
  "genres": 40,
  "description": 20
}
```

How weights are applied:

- larger percentages repeat that field more times in the combined text before vectorization
- the worker uses the same file for query text generation, so search stays aligned with imported vectors

The dataset import uses only these columns from both CSV files:

- `show_id`
- `director`
- `cast`
- `genres`
- `description`

Run the import:

```bash
docker compose -f vector_db/docker-compose.yml run --rm qdrant-tests python vector_db/scripts/import_csv_to_qdrant.py
```

Expected result:

- `Dataset import: ok (...)`
- With `QDRANT_IMPORT_MODE=missing`, the script skips reimport if the collection already has data.
- With `QDRANT_IMPORT_MODE=recreate`, the script reloads the dataset every time.

Import behavior summary:

- `missing`: import only when the dataset collection does not exist or has zero points
- `recreate`: delete and rebuild the dataset collection on every import run

Important note:

- `missing` checks whether the collection exists and has points
- it now recreates the dataset if the current point count does not match the source CSV row count

Run the import verification script:

```bash
docker compose -f vector_db/docker-compose.yml run --rm qdrant-tests python vector_db/scripts/verify_qdrant_import.py
```

Expected result:

- `netflix_content_dataset verify: ok (...)`
- `qdrant import verify: ok (...)`

How vectors are created:

- The importer combines `director`, `cast`, `genres`, and `description` into one text field.
- It uses a local `HashingVectorizer` to create deterministic vectors.
- `show_id` is stored in payload and not used as vector text.

## Stop Services

Stop the containers:

```bash
docker compose -f vector_db/docker-compose.yml down
```

Stop the containers and remove the Qdrant volume:

```bash
docker compose -f vector_db/docker-compose.yml down -v
```

## Notes

- `QDRANT_URL` uses the Docker service name `qdrant`, so it should stay as `http://qdrant:6333` for the test container.
- If port `6333` or `6334` is already in use on your machine, change `QDRANT_HTTP_PORT` or `QDRANT_GRPC_PORT` in `vector_db/.env`.
- The current test vectors are fixed on purpose so search results stay deterministic.
- Qdrant OSS uses API keys for native auth in this setup.
- The browser dashboard does not automatically read Docker `.env`, so you may need to paste the API key when the dashboard asks for it.
