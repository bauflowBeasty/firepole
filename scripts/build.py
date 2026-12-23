"""Build the portable Windows zip: dist/Firepole-<version>-win64.zip.

Usage: python scripts/build.py
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
WORK = ROOT / "build"
TOOLS = ROOT / "tools"


def run(*args: str) -> None:
    subprocess.run([sys.executable, *args], check=True, cwd=ROOT)


def main() -> int:
    sys.path.insert(0, str(ROOT / "src"))
    from firepole import __version__

    app_dir = DIST / "Firepole"
    if app_dir.exists():
        # PyInstaller deletes what it can before failing on locked files, which breaks the copy.
        probe = DIST / "Firepole.lock-check"
        try:
            app_dir.rename(probe)
            probe.rename(app_dir)
        except OSError:
            print(f"{app_dir} is in use. Quit Firepole (and close Explorer windows there) first.")
            return 1

    if not (TOOLS / "versions.json").exists():
        run("scripts/fetch_tools.py")
    run("scripts/build_translations.py")
    run(
        "-m",
        "PyInstaller",
        "packaging/firepole.spec",
        "--noconfirm",
        "--distpath",
        str(DIST),
        "--workpath",
        str(WORK),
    )
    # The work folder holds an intermediate Firepole.exe that cannot run on its own.
    shutil.rmtree(WORK, ignore_errors=True)

    shutil.copytree(TOOLS, app_dir / "tools", dirs_exist_ok=True)
    shutil.copy2(ROOT / "LICENSE", app_dir / "LICENSE")

    archive = shutil.make_archive(
        str(DIST / f"Firepole-{__version__}-win64"), "zip", DIST, "Firepole"
    )
    print(f"Built {archive}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
