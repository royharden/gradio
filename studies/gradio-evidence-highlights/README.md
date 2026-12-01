# Synthetic evidence highlights

This study takes synthetic text and caller-supplied character ranges, then
renders the corresponding tokens through Gradio's `HighlightedText.postprocess`.
The formatter sorts a copy of the input ranges, rejects overlaps and validates
the 4,096 UTF-8 byte limit before it imports Gradio. Offsets count Python
Unicode code points. Adjacent ranges labeled `evidence` combine.

An `evidence` range from 6 to 10 in `alpha beta` yields:

```json
[{"token":"alpha ","class_or_confidence":null},{"token":"beta","class_or_confidence":"evidence"}]
```

The study uses fixed synthetic test cases and runs entirely in Python with zero
services started.

## Run the checks

Use x86-64 Linux or WSL with Python 3.10 and `libseccomp.so.2`.
Install the dependencies in a virtual environment, then run the checks.

```sh
python3.10 -m venv .venv
.venv/bin/python -m pip install -r requirements-linux.txt
.venv/bin/python -B offline_run.py
```

Dependency installation accesses the package index. The 55 dependency entries
pin the original resolved versions without wheel hashes. The test process uses
disposable configuration and cache directories, disables analytics, and requires
kernel-denied network operations in its parent and child probes before it runs
the eight synthetic contract checks.

The reference is [Gradio 6.31.0](https://github.com/gradio-app/gradio/tree/07341609c68bb98701e7db9ba9e2ad6c0fb2acb4).
The test suite checks the installed version and compares the installed
`HighlightedText` and analytics sources with SHA-256 digests from that commit.
The check covers those two files. Gradio is a separate
[Apache-2.0 dependency](https://github.com/gradio-app/gradio/blob/07341609c68bb98701e7db9ba9e2ad6c0fb2acb4/LICENSE).
