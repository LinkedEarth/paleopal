# PaleoPAL backend

The PaleoPAL server (FastAPI). It receives requests from the VS Code extension, plans the answer with PaleoPAL's guides, writes and checks the code, and returns the cells.

| Folder | What's in it |
|---|---|
| `workflows/` | PaleoPAL's guides (spectral analysis, visualization) and the Pyleoclim parameter reference |
| `agents/code/` | The planning flow: reading the notebook, interpreting the request, writing the steps, checking the code, and the chat |
| `references/` | API references for Pyleoclim, PyLiPD and PyleoTUPS, used by the code checks |
| `libraries/` | What's indexed for search: the example catalog, SPARQL queries, the ontology (see its README) |
| `scripts/` | Maintenance scripts (references, example catalog, release check) |
| `services/`, `routers/` | Server services and API endpoints |

To run PaleoPAL, see the [installation page](https://linked.earth/paleopal/getting-started/docker.html). To run the backend outside Docker, for development, see [Local development setup](https://linked.earth/paleopal/getting-started/local-setup.html).

## Tests

The tests use the standard library's `unittest`. Run each file from this folder, e.g.:

```bash
cd backend
python agents/code/test_verification.py
```
