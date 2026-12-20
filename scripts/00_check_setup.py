"""Checks that the setup for platform Step 1 works.

Run it from the project folder, with the virtual environment active:
    python scripts/00_check_setup.py

It checks two things:
  1. The Python libraries import (pandas, PyMuPDF, pytesseract, Pillow).
  2. The Tesseract OCR program can be found and actually runs.
"""

import importlib
import os
import shutil
import sys
from importlib.metadata import version
from pathlib import Path


def find_tesseract():
    """Return the path to tesseract.exe (or `tesseract` on macOS/Linux), or None.

    Order: the TESSERACT_CMD environment variable, then the PATH,
    then the default Windows install folder (winget does not always add it to PATH).
    """
    from_env = os.environ.get("TESSERACT_CMD")
    if from_env and Path(from_env).exists():
        return from_env
    on_path = shutil.which("tesseract")
    if on_path:
        return on_path
    windows_default = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    if windows_default.exists():
        return str(windows_default)
    return None


def main():
    problems = []
    print(f"Python {sys.version.split()[0]}  ({sys.executable})")

    # 1. Libraries. Each one is tried separately so one failure doesn't hide the others.
    #    (import name, name pip knows it by)
    libraries = [("pandas", "pandas"), ("pymupdf", "PyMuPDF"),
                 ("PIL", "Pillow"), ("pytesseract", "pytesseract")]
    for import_name, pip_name in libraries:
        try:
            importlib.import_module(import_name)
            print(f"  ok  {pip_name} {version(pip_name)}")
        except ImportError:
            problems.append(f"{pip_name} is not installed (run: python -m pip install -r requirements.txt)")

    # 2. The Tesseract program itself (pytesseract is only the bridge to it).
    tesseract_path = find_tesseract()
    if tesseract_path is None:
        problems.append("Tesseract OCR was not found (see the README, 'Install Tesseract')")
    else:
        try:
            import pytesseract
        except ImportError:
            pytesseract = None
    if tesseract_path is not None and pytesseract is not None:
        pytesseract.pytesseract.tesseract_cmd = tesseract_path
        try:
            print(f"  ok  Tesseract {pytesseract.get_tesseract_version()}  ({tesseract_path})")
        except Exception as error:  # Tesseract exists but won't run
            problems.append(f"Tesseract was found but did not run: {error}")

    print()
    if problems:
        print("Setup is NOT complete:")
        for problem in problems:
            print("  -", problem)
        sys.exit(1)
    print("Setup complete. Platform Step 1 passes.")


if __name__ == "__main__":
    main()
