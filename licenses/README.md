# License Texts and Attribution

Full canonical texts for the main license families used by this project:

- `Apache-2.0.txt` — Apache License 2.0 (transformers, PyArrow, MiniLM, Qwen, Hugging Face Hub; copied from the installed transformers 4.57.6 distribution).
- `MIT.txt` — MIT License (FastAPI, LightGBM, Pydantic, llama-cpp-python, Vite, React, ESLint, project code; copied from the installed FastAPI 0.170.6 distribution).
- `BSD-3-Clause.txt` — BSD 3-Clause (scikit-learn, SciPy, pandas, Uvicorn, Starlette, Joblib; copied from the installed scikit-learn 1.9.1 distribution).
- `BSD-2-Clause.txt` — BSD 2-Clause (nginx base image; generic canonical text).
- `ledger.json` — machine-readable inventory of models, data terms, Python dependencies, frontend dependencies, and container bases with verified versions and license identifiers.

PyTorch wheels bundle additional third-party notices in `.dist-info/licenses/` inside the installed wheel; NumPy and SciPy distribute their own composite license files in their wheels. Those upstream notices remain in the installed Python environment and container image. The Python 3.11 and Node.js base images include their own upstream license files; the Alpine nginx image includes nginx's BSD-2-Clause license and Alpine package licenses.

Model weights are not committed to Git. The MiniLM and Qwen Apache-2.0 notices are in `NOTICE.md`; the pinned Qwen GGUF and MiniLM snapshot files are fetched from their upstream repositories under Apache-2.0, and the API Docker image includes this directory and `NOTICE.md`.
