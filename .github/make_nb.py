import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from debug2_samples import SAMPLES  # noqa: E402

cells = [{
    "cell_type": "code",
    "metadata": {},
    "execution_count": None,
    "outputs": [],
    "source": "import json\nfrom IPython.display import Markdown\nshell = get_ipython()\nbundle, meta = shell.display_formatter.format(Markdown('### headline'))\nprint('mimebundle keys:', json.dumps(list(bundle.keys())))\nprint('text/plain value:', repr(bundle.get('text/plain'))[:200])",
}]
for name in SAMPLES:
    cells.append({
        "cell_type": "code",
        "metadata": {},
        "execution_count": None,
        "outputs": [],
        "source": "from debug2_samples import SAMPLES\nfrom IPython.display import Markdown, display\ndisplay(Markdown(SAMPLES[" + json.dumps(name) + "]))",
    })
nb = {
    "cells": cells,
    "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3"},
        "nbsphinx": {"execute": "never"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}
os.makedirs("repro/src", exist_ok=True)
with open("repro/src/test.ipynb", "w") as f:
    json.dump(nb, f, indent=1)
