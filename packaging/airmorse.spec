# PyInstaller recipe for the Windows build. Run: pyinstaller packaging/airmorse.spec
import os

from PyInstaller.utils.hooks import collect_all

ROOT = os.path.dirname(SPECPATH)

datas, binaries, hiddenimports = collect_all("mediapipe")
datas += [(os.path.join(ROOT, "airmorse", "models", "hand_landmarker.task"), "airmorse/models")]
hiddenimports += ["pynput.keyboard._win32", "pynput.mouse._win32"]

a = Analysis(
    [os.path.join(ROOT, "main.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AirMorse",
    console=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="AirMorse")
