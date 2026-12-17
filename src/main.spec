# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('../scripts', 'scripts'), ('../templates', 'templates'), ('../assets', 'assets'), ('../translations', 'translations')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
# FFmpeg runs in a subprocess and loads its DLLs beside ffmpeg.exe.
ffmpeg_dir = (Path(SPECPATH).parent / 'assets/ffmpeg/bin').resolve()
qt_exclusions = {
    'bin/opengl32sw.dll',
    'bin/qt6pdf.dll',
    'plugins/imageformats/qpdf.dll',
    'plugins/imageformats/qicns.dll',
    'plugins/imageformats/qtga.dll',
    'plugins/imageformats/qtiff.dll',
    'plugins/imageformats/qwbmp.dll',
    'plugins/platforms/qminimal.dll',
    'plugins/platforms/qoffscreen.dll',
}


def keep_entry(entry):
    dest, source, _ = entry
    path = Path(dest).as_posix().lower()
    if '/' not in path and path.endswith('.dll') and Path(source).resolve().parent == ffmpeg_dir:
        return False
    if path.startswith('pyqt6/qt6/'):
        relative = path.removeprefix('pyqt6/qt6/')
        return not relative.startswith('translations/') and relative not in qt_exclusions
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
