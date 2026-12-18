# Copilot instructions — CISE Motors Efficiency

Purpose
- Quickly orient an AI coding agent to this repository: it's an exploratory data +plotting workspace focused on motor/system efficiency (IEC 61800-9-2).

Big picture
- Primary artifacts: interactive Jupyter notebooks and a small plotting script. Notebooks drive the analysis and are the authoritative workflow. Key files discovered: `motor_efficiency_plots.ipynb`, `cise_plots.ipynb`, `iec61800-9-2_efficiency_plots.ipynb` and the script-like file `motor_efficiency_plot` (a Python text file without a `.py` extension).
- Data sources are Excel workbooks at the repo root (e.g., `SRM_Data.xlsx`, `61800-9-2 Plots.xlsx`). Code reads these directly — prefer relative paths when modifying code.

Developer workflows (what humans do here)
- Inspect and run notebooks interactively in VS Code or Jupyter. Notebooks are the primary interface for experiments and figures.
- To run the standalone plot code: invoke Python on the repository root file. Example (PowerShell):

```powershell
python "motor_efficiency_plot"
```

- Recommended virtualenv setup (if adding dependencies):

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install numpy matplotlib pandas openpyxl jupyter
```

Project-specific conventions and patterns
- Notebooks are exploratory and include plotting code that uses `numpy` and `matplotlib` (see the top cell of `motor_efficiency_plots.ipynb` and `motor_efficiency_plot`). Follow the same import aliases (`import numpy as np`, `import matplotlib.pyplot as plt`).
- Data is stored in Excel files at repo root; code expects those filenames to remain stable. Use `pandas.read_excel` with explicit sheet names when reading data.
- There is at least one Python text file with no `.py` extension (`motor_efficiency_plot`). Do not assume every runnable script has a `.py` suffix — handle such files by their contents or run them explicitly as shown above.

Integration points & external deps
- Dependencies observed or likely required: `numpy`, `matplotlib`, `pandas`, `openpyxl` (for Excel). Notebooks may run in a lightweight local environment; CI / packaging is not present.
- External inputs: Excel files (`SRM_Data.xlsx`, `61800-9-2 Plots.xlsx`). Keep changes to these files coordinated with any data-processing edits.

Where to look for examples
- Quick plotting example: open [motor_efficiency_plots.ipynb](motor_efficiency_plots.ipynb) — the first notebook cell shows the plotting pattern used across the repo.
- Script example: open the file `motor_efficiency_plot` at repo root to see a concise plotting script using the notebook style (no module structure).

How the agent should behave when editing
- Preserve notebook cell structure and visualization choices unless the user asks for algorithmic changes. When modifying notebooks, prefer small, incremental edits and leave comments in the cell explaining intent.
- When introducing new scripts, give them a `.py` extension and add a short README note explaining execution. If you must modify `motor_efficiency_plot`, consider adding `if __name__ == "__main__":` guard.

What not to assume
- There is no build system, test suite, or CI configuration in this repo; do not attempt to run or modify CI pipelines that don't exist.
- Do not assume package versions — suggest a minimal requirements list when adding dependencies.

Questions for the maintainer
- Do you want exploratory notebooks preserved with output cells, or cleaned (no-output) versions for version control?
- Should the `motor_efficiency_plot` file be normalized to a `.py` script, or left as-is for now?

If anything here is unclear or you want more detail on a specific notebook or data flow, tell me which file to inspect next.
