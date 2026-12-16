# Build on Apple Silicon with PyInstaller 6.22.3 from the project root.
from pathlib import Path
import runpy
from PyInstaller.utils.hooks import collect_data_files

root = Path(SPECPATH).parent
version = runpy.run_path(str(root / 'config.py'))['VERSION']
name = 'Avatar Spirits'
analysis = Analysis(
    [str(root / 'main.py')],
    pathex=[str(root)],
    datas=[(str(root / 'assets'), 'assets'), *collect_data_files('pygame')],
    hiddenimports=['glcontext.darwin'],
    excludes=['tkinter', 'pytest'],
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz, analysis.scripts, [], exclude_binaries=True, name=name,
    console=False, upx=False, target_arch='arm64',
)
folder = COLLECT(exe, analysis.binaries, analysis.datas, name=name, upx=False)
app = BUNDLE(
    folder,
    name=name + '.app',
    icon=str(root / 'launchers' / 'spirits.icns'),
    bundle_identifier='com.rjda2010.avatarspirits',
    version=version,
    info_plist={
        'CFBundleDisplayName': name,
        'CFBundleShortVersionString': version,
        'CFBundleVersion': version,
        'LSApplicationCategoryType': 'public.app-category.role-playing-games',
        'NSLocalNetworkUsageDescription': 'Speel met anderen in een coöpkamer op je lokale netwerk.',
    },
)
