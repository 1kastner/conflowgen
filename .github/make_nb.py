import json

from debug2_samples import SAMPLES

cells = [{
    "cell_type": "code",
    "metadata": {},
    "execution_count": None,
    "outputs": [],
    "source": "import json\nimport IPython.display\nfrom IPython.display import Markdown\nshell = get_ipython()\nbundle, meta = shell.display_formatter.format(Markdown('### headline'))\nprint('mimebundle keys:', json.dumps(list(bundle.keys())))\nprint('text/plain value:', repr(bundle.get('text/plain'))[:200])",
}]
for name, md in SAMPLES.items():
    cells.append({
        "cell_type": "code",
        "metadata": {},
        "execution_count": None,
        "outputs": [],
        "source": "import IPython.display\nfrom IPython.display import Markdown\ndisplay(Markdown(SAMPLES[" + json.dumps(name) + "]))",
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
with open("repro/src/test.ipynb", "w") as f:
    json.dump(nb, f, indent=1)
