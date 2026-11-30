"""Ring and arena measurements shared by the Blender arena export and the runtime renderer.

Pure Python (no pygame / numpy / bpy) so tools/blender3d/export_arena.py can import it inside
Blender. Units are inches, z up, ring centred on the origin.
"""

RING_HALF = 120.0          # 20 ft between the ropes
APRON_OUT = 22.0           # apron beyond the rope line
APRON_HALF = RING_HALF + APRON_OUT
MAT_H = 44.0               # mat surface height above the arena floor
POST_INSET = 2.5           # posts sit this far outside the rope corner
POST_R = 3.2
POST_H = 58.0              # post height above the mat
ROPE_HEIGHTS = (20.0, 34.0, 48.0)
ROPE_R = 0.95
ROPE_SAG = 1.4             # static mid-span sag (inches)
PAD_SIZE = (7.0, 7.0, 9.0)
FLOOR_MAT_W = 54.0         # dark ringside mats beyond the apron
FLOOR_HALF = APRON_HALF + FLOOR_MAT_W
BARRICADE_DIST = FLOOR_HALF + 14.0
BARRICADE_H = 44.0
CROWD_ROWS = 10
CROWD_ROW_DEPTH = 34.0
CROWD_ROW_RISE = 15.0
CROWD_FIRST = BARRICADE_DIST + 20.0

# Texture ids carried per vertex by the static arena meshes (0 = vertex colour only).
TEX_NONE, TEX_MAT, TEX_APRON, TEX_BANNER, TEX_FLOOR = 0, 1, 2, 3, 4
