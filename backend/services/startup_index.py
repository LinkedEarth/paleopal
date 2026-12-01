"""
startup_index.py — build the Qdrant collections PaleoPAL needs, when they're missing or out of date.

A fresh install has an empty Qdrant. Rather than asking people to run indexing scripts, the backend
checks at startup and builds whatever is needed from files in the repository:

- `clean_examples`: the example catalog (libraries/example_library/catalog.jsonl), one record per
  notebook code cell; the planning flow finds its examples here.
- `sparql_queries` and `ontology_entities`: used by the SPARQL agent.

Each build records a fingerprint of the files it was built from (and of the embedding model) in
data/index_fingerprints.json. A collection is rebuilt when it's missing or when its fingerprint has
changed, so `git pull` + `docker compose up -d --build` brings in a new catalog; otherwise it's left
alone and restarts stay quick. Embeddings come from the local sentence model, so building costs no API
credits. Runs in a background thread: the backend answers requests meanwhile (examples simply come
back empty until `clean_examples` is built).
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

logger = logging.getLogger(__name__)

_BACKEND = Path(__file__).resolve().parents[1]
_LIBRARIES = _BACKEND / "libraries"
FINGERPRINTS = _BACKEND / "data" / "index_fingerprints.json"


@dataclass
class Collection:
    build: Callable[[], None]
    sources: list[Path]   # files and folders the collection is built from


def _build_examples() -> None:
    sys.path.insert(0, str(_BACKEND / "scripts"))
    import index_example_catalog
    from qdrant_config import get_qdrant_manager
    manager = get_qdrant_manager()
    docs = index_example_catalog.documents(index_example_catalog.CATALOG)
    manager.create_collection("clean_examples", force_recreate=True)
    manager.index_documents("clean_examples", docs)


def _build_sparql() -> None:
    # The script imports its neighbour (sparql_query_loader) and reads queries/ relative to its own
    # folder, so put that folder on the path and give it the full path.
    folder = _LIBRARIES / "sparql_library"
    sys.path.insert(0, str(folder))
    from sparql_library.index_queries import build_index
    build_index(queries_dir=folder / "queries", force_recreate=True)


def _build_ontology() -> None:
    folder = _LIBRARIES / "ontology_library"
    from ontology_library.index_ontology import build_index
    build_index(data_file=folder / "ontology" / "indexing_data.json", force_recreate=True)


def collections() -> dict[str, Collection]:
    """Collection name -> how to build it and what it's built from."""
    from qdrant_config import COLLECTION_NAMES
    sparql, ontology = _LIBRARIES / "sparql_library", _LIBRARIES / "ontology_library"
    return {
        "clean_examples": Collection(_build_examples, [
            _LIBRARIES / "example_library" / "catalog.jsonl",
            _BACKEND / "scripts" / "index_example_catalog.py"]),
        COLLECTION_NAMES["sparql"]: Collection(_build_sparql, [
            sparql / "queries", sparql / "index_queries.py", sparql / "sparql_query_loader.py"]),
        COLLECTION_NAMES["ontology"]: Collection(_build_ontology, [
            ontology / "ontology" / "indexing_data.json", ontology / "index_ontology.py"]),
    }


def fingerprint(sources: list[Path], model: str) -> str:
    """A hash of the sources' contents (folders: every file in them, in order) and the model name."""
    h = hashlib.sha256(model.encode())
    for source in sources:
        files = sorted(p for p in source.rglob("*") if p.is_file()) if source.is_dir() else [source]
        for f in files:
            if "__pycache__" in f.parts:
                continue
            h.update(str(f.relative_to(source.parent)).encode())
            h.update(f.read_bytes())
    return h.hexdigest()


def _load(path: Path) -> dict[str, str]:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def ensure_collections(existing: Callable[[], list[str]], wanted: dict[str, Collection],
                       model: str, record: Path = FINGERPRINTS) -> dict[str, str]:
    """Build each collection that's missing or whose sources changed. One failure doesn't stop the
    others, and a failed build records no fingerprint, so it's tried again at the next start."""
    have = set(existing())
    recorded = _load(record)
    outcome = {}
    for name, collection in wanted.items():
        try:
            current = fingerprint(collection.sources, model)
        except OSError as e:
            outcome[name] = f"failed: {e}"
            logger.error("Couldn't read the sources of the %s collection: %s", name, e)
            continue
        if name in have and recorded.get(name) == current:
            outcome[name] = "present"
            continue
        why = "its sources changed" if name in have else "it's missing"
        logger.info("Building the %s collection, because %s (this can take a minute)", name, why)
        try:
            collection.build()
        except Exception as e:  # keep the backend up; the log says what's missing
            outcome[name] = f"failed: {e}"
            logger.error("Couldn't build the %s collection: %s", name, e)
            continue
        recorded[name] = current
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(json.dumps(recorded, indent=2))
        outcome[name] = "built"
        logger.info("Built the %s collection", name)
    return outcome


def _run() -> None:
    try:
        if str(_LIBRARIES) not in sys.path:
            sys.path.insert(0, str(_LIBRARIES))
        from qdrant_config import get_qdrant_manager, EMBED_MODEL_NAME
        manager = get_qdrant_manager()
        outcome = ensure_collections(manager.list_collections, collections(), EMBED_MODEL_NAME)
        current = [name for name, result in outcome.items() if result == "present"]
        if current:
            logger.info("Up to date, nothing to rebuild: %s", ", ".join(current))
    except Exception as e:
        logger.error("Startup indexing didn't run: %s", e)


def start_in_background() -> threading.Thread:
    thread = threading.Thread(target=_run, name="startup-index", daemon=True)
    thread.start()
    return thread
