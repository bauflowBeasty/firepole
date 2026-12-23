"""Compile every .ts translation into the .qm file the app loads.

Usage: python scripts/build_translations.py
"""

import subprocess
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
I18N = ROOT / "src" / "firepole" / "i18n"


def lrelease() -> str:
    return str(Path(sysconfig.get_path("scripts")) / "pyside6-lrelease")


def main() -> int:
    for ts_file in sorted(I18N.glob("*.ts")):
        qm_file = ts_file.with_suffix(".qm")
        result = subprocess.run([lrelease(), str(ts_file), "-qm", str(qm_file)], check=False)
        if result.returncode != 0:
            return result.returncode
        print(f"Built {qm_file.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
