from pathlib import Path
import sys
from PyInstaller.utils.hooks import collect_data_files, copy_metadata

root = Path(SPECPATH).parents[1]
sys.path.insert(0, str(root))
from curriculum.audit import load_audit

evidence_paths = {
    Path(citation.rpartition(":")[0].replace("\\", "/"))
    for entry in load_audit()
    for citation in entry.evidence
}
datas = [
    (str(root / "assets"), "assets"),
    (str(root / "packaging" / "windows" / "ALPHA-NOTES.txt"), "."),
    (str(root / "packaging" / "windows" / "THIRD-PARTY-NOTICES.txt"), "."),
    (str(Path(sys.base_prefix) / "LICENSE.txt"), "licenses/python"),
]
datas += [(str(root / path), str(path.parent)) for path in sorted(evidence_paths)]
datas += collect_data_files("curriculum", includes=["*.json"])
datas += collect_data_files("pygame", includes=["docs/generated/LGPL.txt"])
datas += copy_metadata("pygame")
datas += copy_metadata("edge-tts", recursive=True)

a = Analysis(
    [str(root / "desktop_launcher.py")],
    pathex=[str(root)],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True,
    name="TonysMathAdventureAlpha", debug=False,
    bootloader_ignore_signals=False, strip=False, upx=False,
    console=False, disable_windowed_traceback=False,
)
coll = COLLECT(
    exe, a.binaries, a.datas, strip=False, upx=False,
    name="TonysMathAdventureAlpha",
)
