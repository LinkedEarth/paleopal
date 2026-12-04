![PaleoPAL Logo](https://github.com/LinkedEarth/Logos/blob/master/PaleoPAL/PaleoPal_rectangular_light.png?raw=true)

[![DOI](https://zenodo.org/badge/990262252.svg)](https://doi.org/10.5281/zenodo.19341100)

# PaleoPAL: An AI Assistant for Paleoclimatology

PaleoPAL is an AI assistant for paleoclimate research that works with you in your Jupyter notebook, in VS Code. Ask in your own words, and PaleoPAL answers with new cells: code built on the open-source tools of the [LinkedEarth](https://linked.earth) project, such as [Pyleoclim](https://pyleoclim-util.readthedocs.io/), each step explained, with the reasons for it. It follows guides written by scientists, builds on the code you've already written, and asks you when a choice is yours to make.

## Documentation

Everything is on the documentation site: **https://linked.earth/paleopal/**

- [The philosophy behind PaleoPAL](https://linked.earth/paleopal/getting-started/philosophy.html): what it is designed to do, and how
- [Installing PaleoPAL](https://linked.earth/paleopal/getting-started/docker.html) and the [VS Code extension](https://linked.earth/paleopal/getting-started/vscode-extension.html)
- [Using PaleoPAL in VS Code](https://linked.earth/paleopal/getting-started/using-paleopal-vscode.html)
- [Tutorials](https://linked.earth/paleopal/tutorials/): real notebook sessions with PaleoPAL
- [Release notes](https://linked.earth/paleopal/releases.html)

## Repository

| Folder | What's in it |
|---|---|
| `backend/` | The PaleoPAL server (FastAPI), with its guides (`backend/workflows/`) and the code examples it draws on |
| `vscode-extension/` | The VS Code extension |
| `docs/` | The documentation site (Quarto) |
| `frontend/` | The web interface, being reworked |

PaleoPAL runs with Docker: `docker compose up -d --build`. See the [installation page](https://linked.earth/paleopal/getting-started/docker.html) for the full steps.

Questions and problems: [GitHub issues](https://github.com/LinkedEarth/PaleoPAL/issues).

## Acknowledgement

The development of PaleoPAL is supported by the National Science Foundation (NSF #2425885).
