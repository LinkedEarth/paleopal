# Libraries

What PaleoPAL searches by similarity, stored in Qdrant. The backend builds these collections itself when it starts, and rebuilds one when its sources change, so there's no indexing step to run.

| Collection | Built from | Used for |
|---|---|---|
| `clean_examples` | `example_library/catalog.jsonl`: one entry per code cell from LinkedEarth's tutorials and PaleoBooks | The code examples shown for each step |
| SPARQL queries | `sparql_library/queries/` | Writing queries to the LinkedEarth graph |
| Ontology entities | `ontology_library/ontology/indexing_data.json` | Matching terms to the LinkedEarth Ontology |

The catalog is built by `backend/scripts/build_example_catalog.py` from the notebooks in `notebook_library/my_notebooks/`, which a GitHub Action keeps up to date from the manifest.

The rules (which steps an analysis needs, and why) are not here: they're in PaleoPAL's guides, `backend/workflows/`, kept apart so that rules don't compete with examples in a search.

The other folders (`readthedocs_library`, `literature_library`, `general_library`, `index_everything.sh`) belong to PaleoPAL's earlier design and aren't used by the current one.

Documentation: https://linked.earth/paleopal/
