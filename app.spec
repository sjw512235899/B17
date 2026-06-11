# -*- mode: python ; coding: utf-8 -*-

added_files = [('D:\\B17deploycodes_20241030\\config', 'config')]

a = Analysis(
    ['app.py',
     'D:\\B17deploycodes_20241030\\utils\\tools.py',
     'D:\\B17deploycodes_20241030\\utils\\rabbitconn.py',
     'D:\\B17deploycodes_20241030\\utils\\postgresql.py',
     'D:\\B17deploycodes_20241030\\utils\\multiprocessmanager.py',
     'D:\\B17deploycodes_20241030\\models\\SIPDM_V9.py',
     'D:\\B17deploycodes_20241030\\models\\model_CAE.py'],
    pathex=['D:\\B17deploycodes_20241030'],
    binaries=[],
    datas=added_files,
    hiddenimports=['sklearn'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='app',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # 禁用 UPX
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['sineva.ico'],
    onefile=True,  # 确保使用 onefile
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,  # 禁用 UPX
    upx_exclude=[],
    name='monitor',  # 这部分配置不会影响 onefile
)
