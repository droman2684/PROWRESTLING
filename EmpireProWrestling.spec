# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller v1.0 Release Spec for Empire Pro Wrestling (3D Exhibition, Title Ladder & Federation Mode)."""
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

ROOT = Path(SPECPATH).resolve()

# WRC1.3: one version string, from src/version.py, stamped into the exe's file properties
_ver_ns = {}
exec((ROOT / "src" / "version.py").read_text(encoding="utf-8"), _ver_ns)
VERSION = _ver_ns["__version__"]
_ver_tuple = tuple(int(x) for x in VERSION.split(".")) + (0,)
_ver_file = ROOT / "build" / "version_info.txt"
_ver_file.parent.mkdir(parents=True, exist_ok=True)
_ver_file.write_text(
    "VSVersionInfo(ffi=FixedFileInfo(filevers=%r, prodvers=%r), kids=[StringFileInfo([StringTable('040904B0', ["
    "StringStruct('ProductName', 'Empire Sports Pro Wrestling'), StringStruct('FileDescription', 'Empire Sports Pro Wrestling'), "
    "StringStruct('FileVersion', %r), StringStruct('ProductVersion', %r)])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])"
    % (_ver_tuple, _ver_tuple, VERSION, VERSION),
    encoding="utf-8",
)

# Bundle only the required 3D runtime assets (28 live 3D legends + referee, poses, UI, audio, fonts, models)
datas = [
    (str(ROOT / "assets" / "ui3d"), "assets/ui3d"),
    (str(ROOT / "assets" / "belts"), "assets/belts"),
    (str(ROOT / "assets" / "fonts"), "assets/fonts"),
    (str(ROOT / "assets" / "anim3d"), "assets/anim3d"),
    (str(ROOT / "assets" / "models3d"), "assets/models3d"),
    (str(ROOT / "assets" / "audio_wrestlefest"), "assets/audio_wrestlefest"),
    (str(ROOT / "assets" / "music"), "assets/music"),
    (str(ROOT / "assets" / "voice"), "assets/voice"),
    (str(ROOT / "assets" / "roster_active.json"), "assets"),
    (str(ROOT / "build" / "hybrid_hd2d_atlas"), "build/hybrid_hd2d_atlas"),
]
# Add live 3D rigs & textures, excluding dev test harnesses
for p in sorted((ROOT / "build" / "live").iterdir()):
    if "harness" in p.name.lower():
        continue
    datas.append((str(p), "build/live"))
# Add every *_poses.json required by LiveRig
for p in sorted((ROOT / "build" / "sprites").glob("*_poses.json")):
    datas.append((str(p), "build/sprites"))

hiddenimports = (
    collect_submodules("moderngl")
    + collect_submodules("glcontext")
    + collect_submodules("render3d")
    + collect_submodules("ui3d")
    + [
        "app_paths",
        "audio3d",
        "crowd3d",
        "chain_wrestling",
        "combat_tactics",
        "multiplayer3d",
        "multiman3d",
        "caw3d",
        "difficulty3d",
        "feel_profile",
        "audio_dsp",
        "move_engine",
        "display_presenter",
        "wrestler_profiles",
        "ui_mouse",
        "claude_booker",
        "exhibition3d",
        "play3d",
        "prototype",
        "main",
        "roster",
        "title_ladder3d",
        "federation3d",
        "career3d",
        "ui3d.career_hub",
        "render3d.finisher_library",
        "match_modes3d",
        "match_action",
        "ratings",
        "movesets",
        "env_collision",
        "rumble_manager",
        "match_manager",
        "match_rules",
        "match_rating",
        "ai_brain",
        "combat_rules",
        "sim_core",
        "sim_style",
        "sim_ai",
        "sim_bodies",
        "sim_grapple",
        "sim_positions",
        "sim_rating",
        "sfx",
        "ring",
        "referee",
        "props",
        "moves",
        "animator",
        "collision",
        "collision_shapes",
        "commentary",
        "arena_atmosphere",
        "broadcast_ui",
        "ui_kit",
        "hud_renderer",
        "sprite_32bit",
        "depth_3d_fx",
        "anim_manifest",
        "grapple_moves_v2",
        "replay_buffer",
        "settings_store",
        "select_screen",
        "career_mode",
        "custom_legends",
        "present3d",
        "version",
    ]
)

a = Analysis(
    [str(ROOT / "src" / "exhibition3d.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "IPython", "pytest", "PIL"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="EmpireProWrestling",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=str(ROOT / "assets" / "ui3d" / "epw_icon.ico"),
    version=str(_ver_file),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="EmpireProWrestling",
)
