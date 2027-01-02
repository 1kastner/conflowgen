import glob
import json
import pathlib

import nbformat

out = pathlib.Path("../debug-out3")
out.mkdir(exist_ok=True)

cands = sorted(glob.glob("../debug-html/**/previews.ipynb", recursive=True))
if cands:
    nb_path = cands[0]
else:
    # fallback: execute the notebook ourselves
    import nbclient
    nb_path = "debug-docs/notebooks/previews.ipynb"
    nb = nbformat.read(nb_path, as_version=4)
    client = nbclient.NotebookClient(
        nb, timeout=900, kernel_name="python3",
        resources={"metadata": {"path": "debug-docs/notebooks"}},
    )
    client.execute()
    nb_path = "executed_previews.ipynb"
    nbformat.write(nb, nb_path)

nb = nbformat.read(nb_path, as_version=4)

import nbsphinx
from nbsphinx import markdown2rst

manifest = []
idx = 0
for cell in nb.cells:
    for output in cell.get("outputs", []):
        data = output.get("data", {}) if hasattr(output, "get") else {}
        md = data.get("text/markdown")
        if md is None:
            continue
        name = "out%03d" % idx
        (out / (name + ".md.txt")).write_text(md, encoding="utf-8")
        try:
            rst = markdown2rst(md)
        except Exception as e:  # noqa: BLE001
            rst = "ERROR: " + repr(e)
        (out / (name + ".rst.txt")).write_text(rst, encoding="utf-8")
        manifest.append({
            "name": name,
            "output_type": output.get("output_type"),
            "keys": sorted(data.keys()),
            "md_len": len(md),
        })
        idx += 1

(out / "_manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
print("dumped", idx, "markdown outputs from", nb_path)
