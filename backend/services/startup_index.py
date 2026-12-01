"""
startup_index.py — build the Qdrant collections PaleoPAL needs, when they're missing.

A fresh install has an empty Qdrant. Rather than asking people to run indexing scripts, the backend
checks at startup and builds whatever is missing from files in the repository:

- `clean_examples`: the example catalog (libraries/example_library/catalog.jsonl), one record per
  notebook code cell; the planning flow finds its examples here.
- `sparql_queries` and `ontology_entities`: used by the SPARQL agent.

A collection that already exists is left alone, so restarts are quick. Embeddings come from the local
sentence model, so building costs no API credits. Runs in a background thread: the backend answers
requests meanwhile (examples simply come back empty until `clean_examples` is built).
"""

from __future__ import annotations

import logging
import sys
import threading
from pathlib import Path
from typing import Callable

logger = logging.getLogger(__name__)

_BACKEND = Path(__file__).resolve().parents[1]
_LIBRARIES = _BACKEND / "libraries"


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


def builders() -> dict[str, Callable[[], None]]:
    """Collection name -> how to build it."""
    from qdrant_config import COLLECTION_NAMES
    return {"clean_examples": _build_examples,
            COLLECTION_NAMES["sparql"]: _build_sparql,
            COLLECTION_NAMES["ontology"]: _build_ontology}


def ensure_collections(existing: Callable[[], list[str]],
                       to_build: dict[str, Callable[[], None]]) -> dict[str, str]:
    """Build each collection that isn't there yet. One failure doesn't stop the others."""
    have = set(existing())
    outcome = {}
    for name, build in to_build.items():
        if name in have:
            outcome[name] = "present"
            continue
        logger.info("Building the %s collection (first start; this can take a few minutes)", name)
        try:
            build()
            outcome[name] = "built"
            logger.info("Built the %s collection", name)
        except Exception as e:  # keep the backend up; the log says what's missing
            outcome[name] = f"failed: {e}"
            logger.error("Couldn't build the %s collection: %s", name, e)
    return outcome


def _run() -> None:
    try:
        if str(_LIBRARIES) not in sys.path:
            sys.path.insert(0, str(_LIBRARIES))
        from qdrant_config import get_qdrant_manager
        manager = get_qdrant_manager()
        ensure_collections(manager.list_collections, builders())
    except Exception as e:
        logger.error("Startup indexing didn't run: %s", e)


def start_in_background() -> threading.Thread:
    thread = threading.Thread(target=_run, name="startup-index", daemon=True)
    thread.start()
    return thread
