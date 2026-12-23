"""Extract translatable strings from the source into the .ts files.

Usage: python scripts/update_translations.py
"""

import subprocess
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "firepole"
I18N = PACKAGE / "i18n"
LANGUAGES = ["es"]


def lupdate() -> str:
    return str(Path(sysconfig.get_path("scripts")) / "pyside6-lupdate")


def main() -> int:
    I18N.mkdir(exist_ok=True)
    sources = sorted(str(p.relative_to(ROOT)) for p in PACKAGE.rglob("*.py"))
    for code in LANGUAGES:
        ts_file = str((I18N / f"firepole_{code}.ts").relative_to(ROOT))
        result = subprocess.run(
            [lupdate(), *sources, "-ts", ts_file, "-no-obsolete"], cwd=ROOT, check=False
        )
        if result.returncode != 0:
            return result.returncode
        print(f"Updated {ts_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
