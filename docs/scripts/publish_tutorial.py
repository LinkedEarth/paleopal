"""Publish a tutorial notebook on the PaleoPAL website.

    python docs/scripts/publish_tutorial.py <notebook.ipynb> <name>

Reads the card's description and tags from docs/tutorials/meta/<name>.yml and writes
docs/tutorials/<name>.ipynb, which Quarto renders without running it. The source
notebook is not changed. In the published copy:

- the title (page and card) is the notebook's first-line `# ...` heading, which is then
  dropped from the page;
- a legend explains the three kinds of cell below;
- if the meta file names a `starter` (a path under docs/tutorials/), a button to download it;
- requests (markdown cells starting with `@paleopal`) become grey "Request" boxes;
- PaleoPAL's cells (labelled in metadata.paleopal) get an orange bar;
- the researcher's other markdown cells after the first become blue tutorial notes;
- Python warnings are removed from the outputs (they're noise for readers, and show
  paths on the computer that ran the notebook); other output, e.g. progress bars, stays.

Rerun it whenever the notebook changes. Styles are in docs/styles.css.
"""
import json
import re
import sys
from pathlib import Path

import yaml

TUTORIALS = Path(__file__).resolve().parent.parent / "tutorials"
TAG_GROUPS = ("science", "paleopal", "software")

LEGEND = """::: {.tutorial-legend}
[Request]{.legend-request} what you type in a markdown cell, starting with `@paleopal`

[PaleoPAL]{.legend-paleopal} cells PaleoPAL wrote

[Note]{.legend-note} notes added for this tutorial
:::"""


def starter_button(path):
    """A download button for the starter notebook, which must exist."""
    if not (TUTORIALS / path).is_file():
        sys.exit(f"Starter notebook not found: docs/tutorials/{path}")
    return ("To try it yourself, download the starter notebook, open it in VS Code with PaleoPAL "
            "running, and run its code cells.\n\n"
            f"[Download the starter notebook]({path}){{.btn .btn-outline-primary download=\"{Path(path).name}\"}}")


# "path/file.py:123: UserWarning: message", then the source line Python repeats under it.
WARNING = re.compile(r"[^\n\r]*\.py:\d+: \w*Warning: [^\n]*\n(?:  [^\n]*\n)?")


def without_warnings(outputs):
    """The cell's outputs with Python warnings removed (and outputs left empty dropped)."""
    kept = []
    for out in outputs:
        if out.get("output_type") == "stream":
            text = WARNING.sub("", "".join(out["text"]))
            if not text.strip():
                continue
            out = {**out, "text": text.splitlines(True)}
        kept.append(out)
    return kept


def front_matter(title, meta):
    lines = ["---", f"title: {json.dumps(title, ensure_ascii=False)}",
             f"description: {json.dumps(meta['description'], ensure_ascii=False)}"]
    for group in TAG_GROUPS:
        lines.append(f"{group}: {json.dumps(meta.get(group, []), ensure_ascii=False)}")
    lines.append("---")
    return "\n".join(lines)


def mark(cell, index):
    """The cell's text for the website, marked by who wrote it."""
    text = "".join(cell["source"])
    by_paleopal = bool(cell.get("metadata", {}).get("paleopal"))
    if cell["cell_type"] == "code":
        return "#| classes: paleopal-cell\n" + text if by_paleopal else text
    if cell["cell_type"] != "markdown":
        return text
    if index == 0:
        return re.sub(r"\A# [^\n]*\n+", "", text)
    if by_paleopal:
        return "::: {.paleopal-cell}\n" + text + "\n:::"
    if re.match(r"\s*@(paleopal|agent)\b", text):
        return ('::: {.paleopal-request}\n<span class="request-label">Request</span>\n\n`'
                + text.strip() + "`\n:::")
    return '::: {.callout-note appearance="simple"}\n' + text + "\n:::"


def publish(source, name):
    meta = yaml.safe_load((TUTORIALS / "meta" / f"{name}.yml").read_text())
    nb = json.loads(Path(source).read_text())
    heading = re.match(r"# ([^\n]+)", "".join(nb["cells"][0]["source"]))
    if not heading:
        sys.exit("The notebook's first cell must start with a '# Title' line.")
    cells = []
    for i, cell in enumerate(nb["cells"]):
        cell = dict(cell)
        cell["source"] = mark(cell, i).splitlines(True)
        if "outputs" in cell:
            cell["outputs"] = without_warnings(cell["outputs"])
        cells.append(cell)
    nb["cells"] = [
        {"cell_type": "raw", "id": "quarto-front", "metadata": {},
         "source": front_matter(heading.group(1).strip(), meta).splitlines(True)},
        {"cell_type": "markdown", "id": "tutorial-legend", "metadata": {},
         "source": LEGEND.splitlines(True)},
    ]
    if meta.get("starter"):
        nb["cells"].append({"cell_type": "markdown", "id": "tutorial-starter", "metadata": {},
                            "source": starter_button(meta["starter"]).splitlines(True)})
    nb["cells"] += cells
    dest = TUTORIALS / f"{name}.ipynb"
    dest.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n")
    print(f"Wrote {dest} ({len(cells)} cells from {source})")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    publish(sys.argv[1], sys.argv[2])
