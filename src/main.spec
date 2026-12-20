# -*- mode: python ; coding: utf-8 -*-
from importlib.metadata import distribution
from pathlib import Path


extension = Path(SPECPATH) / "mcsr_uploader.pyd"
if not extension.is_file():
    raise FileNotFoundError("Run python tools/uploader/build_extension.py before packaging")

licenses = [
    (str(item.locate()), f"licenses/{package}")
    for package in ("blinker", "pystray", "Pillow", "six", "tendo")
    for item in distribution(package).files
    if item.name in {"LICENSE.txt", "LICENSE", "COPYING", "COPYING.LGPL"}
]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=licenses + [('../tools/uploader/LICENSE-biliup.txt', 'licenses'), ('../scripts', 'scripts'), ('../templates', 'templates'), ('../assets', 'assets'), ('../translations/*.json', 'translations'), ('../webui', 'webui')],
    hiddenimports=['pystray._win32'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'PyQt6', 'playwright',
        # The tray only reads and writes ICO files. Dialogs use tkinter directly.
        'PIL.AvifImagePlugin', 'PIL._avif',
        'PIL.WebPImagePlugin', 'PIL._webp',
        'PIL.ImageCms', 'PIL._imagingcms',
        'PIL.ImageTk', 'PIL._imagingtk',
    ],
    noarchive=False,
    optimize=0,
)
# FFmpeg runs in a subprocess and loads its DLLs beside ffmpeg.exe.
ffmpeg_dir = (Path(SPECPATH).parent / 'assets/ffmpeg/bin').resolve()
def keep_entry(entry):
    dest, source, _ = entry
    path = Path(dest).as_posix().lower()
    if path.startswith("assets/biliup/"):
        return False
    if '/' not in path and path.endswith('.dll') and Path(source).resolve().parent == ffmpeg_dir:
        return False
    return True


a.binaries = list(filter(keep_entry, a.binaries))
a.datas = list(filter(keep_entry, a.datas))
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='main',
    icon='../webui/running.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='main',
)
