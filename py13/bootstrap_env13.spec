from PyInstaller.utils.hooks import Tree

datas = [
    Tree('UW-Automation/modules13', prefix='modules13')
]


a = Analysis(
    ['UW-Automation/bootstrap_env.py'],
    pathex=['.'],              
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
