# PyInstaller build recipe. Run through scripts/build.py, not directly.
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

ROOT = Path(SPECPATH).parent
PACKAGE = ROOT / "src" / "firepole"

analysis = Analysis(
    [str(PACKAGE / "__main__.py")],
    pathex=[str(ROOT / "src")],
    datas=[
        (str(PACKAGE / "i18n" / "*.qm"), "firepole/i18n"),
        (str(PACKAGE / "resources" / "*"), "firepole/resources"),
        *collect_data_files("qfluentwidgets"),
    ],
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    exclude_binaries=True,
    name="Firepole",
    console=False,
    icon=str(PACKAGE / "resources" / "firepole.ico"),
)
coll = COLLECT(exe, analysis.binaries, analysis.datas, name="Firepole")
