"""Real-time ModernGL renderer for 3D wrestlers in an overhead broadcast view (Phase 1).

Pipeline (ported and slimmed from Baseball Pro's render/gl3d.py):
  - Skinned MakeHuman wrestlers (assets/models3d/wrestler_<build>.npz), dual-quaternion GPU
    skinning driven by render3d.rig_solver.
  - Per-wrestler attire colours by material id (trunks, boots, kneepads, tape, hair, skin).
  - Skin shading: wrap lighting + warm subsurface term + skin_detail.png face detail.
  - One overhead arena key light with a 2048 PCF shadow map, plus hemisphere fill and a rim.
  - Static ring/arena geometry from render3d.arena.
  - Orthographic high 3/4 camera, ring rotated diagonally (broadcast framing).
  - 4x MSAA offscreen target, resolved to the window or read back for headless screenshots.

Coordinates: inches, z up, ring centred on the origin, mat surface at arena.MAT_H.
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from pathlib import Path

if os.environ.get("FPSPW_PURE_2D") == "1":
    moderngl = None  # Pure 2D mode never touches OpenGL/ModernGL
else:
    try:
        import moderngl
    except ImportError:
        moderngl = None
import numpy as np

from render3d.fastmath import cross3, vlen

from render3d import arena, crowd
from render3d import ring_spec as RS
from render3d import ring_hardware
from render3d.ropes import Ropes
from render3d.rig_solver import N_BONES, RuntimeRigSolver, skin_mats_to_dual_quats

def _resource_root() -> Path:
    """Project root in a source checkout, or the PyInstaller bundle root when frozen."""
    try:
        from app_paths import get_resource_root
        return Path(get_resource_root())
    except Exception:
        return Path(__file__).resolve().parents[2]


ROOT = _resource_root()
MODELS_DIR = ROOT / "assets" / "models3d"
BASE_BUILDS = ("cruiser", "cruiser_tall", "heavy", "heavy_round", "heavy_muscle", "super", "giant", "referee")
# Per-legend bodies (tools/blender3d/export_wrestlers.py LEGENDS) -> wrestler_legend_<id>.npz
LEGEND_BUILDS = tuple(sorted(p.stem[len("wrestler_"):] for p in MODELS_DIR.glob("wrestler_legend_*.npz")))
BUILDS = BASE_BUILDS + LEGEND_BUILDS
ATTIRES = ("trunks", "tights", "singlet", "singlet_tights")
HAIR_STYLES = ("short", "long", "bald", "buzz", "horseshoe", "mane", "afro", "feathered")
FACIAL_HAIR = ("none", "stubble", "mustache", "goatee", "beard", "horseshoe")
FACE_PAINTS = ("none", "warrior")
# Mesh parts drawn per hair style (painted scalp hair is separate, see u_hair_on)
HAIR_PARTS = {"short": ("hair_short",), "long": ("hair_short", "hair_long"), "bald": (), "buzz": (),
              "horseshoe": ("hair_horseshoe",), "mane": ("hair_mane",),
              "afro": ("hair_afro",), "feathered": ("hair_feathered",)}
MESH_PARTS = ("body", "boots", "head_details", "hair_short", "hair_long", "hair_horseshoe", "hair_mane",
              "hair_afro", "hair_feathered")
N_MATS = 18

# Material slots (see tools/blender3d/export_wrestlers.py GEAR + head detail remap below)
MAT_SHIRT, MAT_TRUNKS, MAT_KNEEPADS, MAT_BOOTS, MAT_SKIN = 0, 1, 2, 3, 4
MAT_TAPE, MAT_SOLE, MAT_HAIR, MAT_SCLERA, MAT_IRIS, MAT_TRIM = 6, 10, 11, 13, 14, 15
MAT_PAINT_A, MAT_PAINT_B = 16, 17
MAT_BAND, MAT_HEAD_A, MAT_HEAD_B, MAT_GEAR = 7, 8, 9, 12
OUTLINE_COL = (0.07, 0.045, 0.04)

# (roughness, f0, sheen) per material
_PBR = {
    MAT_SHIRT: (0.80, 0.03, 0.6), MAT_TRUNKS: (0.30, 0.07, 0.85), MAT_KNEEPADS: (0.50, 0.05, 0.3),
    MAT_BOOTS: (0.26, 0.08, 0.2), MAT_SKIN: (0.40, 0.032, 0.0), MAT_TAPE: (0.85, 0.03, 0.3),
    MAT_SOLE: (0.70, 0.03, 0.0), MAT_HAIR: (0.65, 0.04, 0.0), MAT_SCLERA: (0.25, 0.04, 0.0),
    MAT_IRIS: (0.20, 0.05, 0.0),
}

SKIN_TONES = ((0.87, 0.65, 0.51), (0.78, 0.55, 0.40), (0.60, 0.40, 0.28), (0.39, 0.26, 0.17))


@dataclass
class Look:
    """Per-wrestler appearance (colours are sRGB 0..1)."""
    build: str = "heavy"
    skin: tuple = SKIN_TONES[1]
    trunks: tuple = (0.06, 0.06, 0.07)
    boots: tuple = (0.06, 0.06, 0.07)
    kneepads: tuple = (0.06, 0.06, 0.07)
    hair: tuple = (0.07, 0.05, 0.04)
    shirt: tuple = (0.95, 0.95, 0.95)
    sole: tuple = (0.05, 0.05, 0.05)
    bald: bool = False                # legacy switch: same as hair_style="bald"
    stripes: bool = True              # referee shirt stripes (fans: plain shirts)
    scale: float = 1.0
    # Phase 7 appearance
    hair_style: str = "short"         # short | long | bald
    facial_hair: str = "none"         # none | stubble | mustache | goatee | beard
    attire: str = "trunks"            # trunks | tights | singlet
    trim: tuple = (0.92, 0.92, 0.92)  # waistband / boot-cuff trim colour
    tape: bool = True                 # wrist tape on/off
    face_paint: str = "none"          # none | warrior
    band: tuple | None = None         # wristband colour (None: white tape / bare)
    headwear: str = "none"            # none | bandana
    head_a: tuple = (0.80, 0.08, 0.08)
    head_b: tuple = (0.98, 0.85, 0.15)
    elbow_pad: tuple | None = None    # right elbow pad colour
    armbands: tuple | None = None     # upper-arm bands (Warrior tassel bands)
    tattoo: str = "none"              # none | tribal_l (left shoulder + upper arm)
    paint_a: tuple = (0.10, 0.10, 0.12)
    paint_b: tuple = (0.95, 0.78, 0.12)


@dataclass
class Actor:
    """One body to draw this frame."""
    look: Look
    joints: dict                      # game-joint pose (render3d.poses)
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0                    # height above the mat
    facing: float = 0.0               # radians, 0 = +x, ccw
    extra: dict = field(default_factory=dict)


CAGE_CUTAWAY = False      # True: thin the cage away in front of the wrestlers (WRC8.1); the user wants it whole


@dataclass
class Camera:
    target: tuple = (0.0, 0.0, arena.MAT_H + 30.0)
    azimuth_deg: float = -62.0        # direction the camera sits, measured from +x (ccw)
    elevation_deg: float = 40.0
    half_height: float = 150.0        # ortho half-height in inches (zoom)
    projection: str = "ortho"         # "ortho" (classic broadcast) | "perspective" (telephoto TV lens)
    fov_deg: float = 30.0             # perspective vertical FOV (28-34 deg telephoto sports broadcast)
    tv: float = 0.0                   # WRC29: 0..1 into the low TV view (near stands cleared, far ones dimmed)


# ---------------------------------------------------------------------------------------------
# Shaders
# ---------------------------------------------------------------------------------------------
_SKIN_FN = """
uniform vec4 u_dq_real[52];
uniform vec4 u_dq_dual[52];
void skin_dq(in vec3 p, in vec3 n, in vec4 ji_f, in vec4 w, out vec3 po, out vec3 no) {
    ivec4 ji = ivec4(ji_f + 0.5);
    vec4 r0 = u_dq_real[ji.x], d0 = u_dq_dual[ji.x];
    vec4 r1 = u_dq_real[ji.y], d1 = u_dq_dual[ji.y];
    vec4 r2 = u_dq_real[ji.z], d2 = u_dq_dual[ji.z];
    vec4 r3 = u_dq_real[ji.w], d3 = u_dq_dual[ji.w];
    if (dot(r0, r1) < 0.0) { r1 = -r1; d1 = -d1; }
    if (dot(r0, r2) < 0.0) { r2 = -r2; d2 = -d2; }
    if (dot(r0, r3) < 0.0) { r3 = -r3; d3 = -d3; }
    vec4 br = r0 * w.x + r1 * w.y + r2 * w.z + r3 * w.w;
    vec4 bd = d0 * w.x + d1 * w.y + d2 * w.z + d3 * w.w;
    float il = 1.0 / max(length(br), 1e-6);
    br *= il; bd *= il;
    po = p + 2.0 * cross(br.xyz, cross(br.xyz, p) + br.w * p)
           + 2.0 * (br.w * bd.xyz - bd.w * br.xyz + cross(br.xyz, bd.xyz));
    no = n + 2.0 * cross(br.xyz, cross(br.xyz, n) + br.w * n);
}
"""

ACTOR_VERT = """
#version 330
in vec3 in_pos; in vec3 in_norm; in vec2 in_uv; in float in_mat; in float in_tint;
in vec4 in_joints; in vec4 in_weights;
out vec3 v_world; out vec3 v_norm; out vec2 v_uv; out float v_mat; out float v_tint;
out vec4 v_shadow; out vec3 v_rest;
uniform mat4 u_vp; uniform mat4 u_light_vp; uniform mat4 u_model;
""" + _SKIN_FN + """
void main() {
    vec3 p, n;
    skin_dq(in_pos, in_norm, in_joints, in_weights, p, n);
    v_rest = in_pos;
    vec4 w = u_model * vec4(p, 1.0);
    v_world = w.xyz;
    v_norm = normalize(mat3(u_model) * n);
    v_uv = in_uv; v_mat = in_mat; v_tint = in_tint;
    v_shadow = u_light_vp * w;
    gl_Position = u_vp * w;
}
"""

ACTOR_SHADOW_VERT = """
#version 330
in vec3 in_pos; in vec3 in_norm; in vec4 in_joints; in vec4 in_weights;
uniform mat4 u_light_vp; uniform mat4 u_model;
""" + _SKIN_FN + """
void main() {
    vec3 p, n;
    skin_dq(in_pos, in_norm, in_joints, in_weights, p, n);
    gl_Position = u_light_vp * u_model * vec4(p, 1.0);
}
"""

ACTOR_OUTLINE_VERT = """
#version 330
in vec3 in_pos; in vec3 in_norm; in vec4 in_joints; in vec4 in_weights;
uniform mat4 u_vp; uniform mat4 u_model; uniform float u_width;
""" + _SKIN_FN + """
void main() {
    vec3 p, n;
    skin_dq(in_pos, in_norm, in_joints, in_weights, p, n);
    vec4 w = u_model * vec4(p + normalize(n) * u_width, 1.0);
    gl_Position = u_vp * w;
}
"""

OUTLINE_FRAG = """
#version 330
uniform vec3 u_col;
out vec4 frag;
void main() { frag = vec4(u_col, 1.0); }
"""

SPRITE_VERT = """
#version 330
in vec3 in_pos; in vec2 in_uv;
uniform mat4 u_vp;
out vec2 v_uv;
void main() { v_uv = in_uv; gl_Position = u_vp * vec4(in_pos, 1.0); }
"""

SPRITE_FRAG = """
#version 330
in vec2 v_uv;
uniform sampler2D u_tex;
uniform vec4 u_tint;          // rgb multiplier, a = overall alpha
uniform float u_cutout;       // alpha test threshold (sprites) / 0 for soft shadows
out vec4 frag;
void main() {
    vec4 c = texture(u_tex, v_uv);
    if (c.a < u_cutout) discard;
    frag = vec4(c.rgb * u_tint.rgb, c.a * u_tint.a);
}
"""

STATIC_SHADOW_VERT = """
#version 330
in vec3 in_pos;
uniform mat4 u_light_vp;
void main() { gl_Position = u_light_vp * vec4(in_pos, 1.0); }
"""

EMPTY_FRAG = """
#version 330
void main() {}
"""

_LIGHT_FN = """
uniform sampler2DShadow u_shadow_map;
uniform vec3 u_cam_dir;      // direction from scene toward the camera (ortho)
uniform vec3 u_key_dir;      // direction toward the key light
uniform vec3 u_key_col;
float shadow_at(vec4 sc, float ndl) {
    vec3 pr = sc.xyz / sc.w * 0.5 + 0.5;
    if (pr.x < 0.0 || pr.x > 1.0 || pr.y < 0.0 || pr.y > 1.0 || pr.z > 1.0) return 1.0;
    float bias = max(0.0016 * (1.0 - ndl), 0.0005);
    vec2 tx = 1.0 / vec2(textureSize(u_shadow_map, 0));
    float s = 0.0;
    for (int dx = -1; dx <= 1; dx++)
        for (int dy = -1; dy <= 1; dy++)
            s += texture(u_shadow_map, vec3(pr.xy + vec2(dx, dy) * tx * 1.2, pr.z - bias));
    return s / 9.0;
}
float ggx(vec3 N, vec3 V, vec3 L, float r, float f0) {
    vec3 H = normalize(V + L);
    float ndh = max(dot(N, H), 0.0), ndv = max(dot(N, V), 1e-3), ndl = max(dot(N, L), 1e-3);
    float a2 = r * r * r * r;
    float d = ndh * ndh * (a2 - 1.0) + 1.0;
    float D = a2 / (3.14159265 * d * d + 1e-5);
    float k = (r + 1.0) * (r + 1.0) / 8.0;
    float G = (ndv / (ndv * (1.0 - k) + k)) * (ndl / (ndl * (1.0 - k) + k));
    float F = f0 + (1.0 - f0) * pow(1.0 - max(dot(H, V), 0.0), 5.0);
    return D * G * F / (4.0 * ndv * ndl + 1e-4);
}
vec3 tonemap(vec3 c) {
    c = (c * (2.51 * c + 0.03)) / (c * (2.43 * c + 0.59) + 0.14);   // ACES fit
    return pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
}
"""

ACTOR_FRAG = """
#version 330
in vec3 v_world; in vec3 v_norm; in vec2 v_uv; in float v_mat; in float v_tint; in vec4 v_shadow;
in vec3 v_rest;
out vec4 frag;
uniform sampler2D u_skin_detail;
uniform vec3 u_mat_col[18];
uniform vec3 u_mat_pbr[18];
uniform float u_sweat;
// Attire painted on the skin from rest-pose position (anti-aliased edges), see export_wrestlers.
uniform int u_outfit;        // 0 wrestler, 1 referee
uniform vec3 u_trunk;        // bottom z, top z, |x| limit
uniform vec3 u_knee_l;
uniform vec3 u_knee_r;
uniform vec3 u_hair;         // hairline z at the front, at the back, head centre y
uniform int u_hair_on;
uniform int u_attire;        // 0 trunks, 1 tights, 2 singlet
uniform float u_boot_top;    // rest z of the boot cuff
uniform float u_chest_z;     // rest z of the singlet top line
uniform vec4 u_face;         // jaw z, eye z, head centre y, eye |x|
uniform int u_facial;        // 0 none, 1 stubble, 2 mustache, 3 goatee, 4 beard, 5 horseshoe
uniform int u_facepaint;     // 0 none, 1 warrior (base 16 + accents 17)
uniform int u_headwear;      // 0 none, 1 bandana (8 base, 9 pattern)
uniform int u_elbow_pad;     // right elbow pad (12)
uniform int u_armbands;      // upper-arm bands (12)
uniform vec3 u_elbow_r;      // rest-pose right elbow
uniform vec3 u_shoulder_r;   // rest-pose right shoulder
uniform int u_tattoo;        // 0 none, 1 tribal on the left shoulder / upper arm
uniform float u_toon;        // 0 realistic .. 1 illustrated (banded light, hard highlights)
uniform float u_facet;       // 0 smooth .. 1 flat polygon facets (squarer, game-like planes)
uniform vec4 u_ref;          // shirt bottom z, collar z, sleeve end |x|, trousers |x| limit
uniform vec2 u_shoulder;     // rest-pose shoulder (|x|, z), for sleeve stripes
uniform int u_stripes;
""" + _LIGHT_FN + """
float above(float v, float edge) {
    float w = max(fwidth(v), 1e-4);
    return smoothstep(edge - w, edge + w, v);
}
vec3 g_alb; float g_rough; float g_f0; float g_sheen; float g_skin; float g_drop;
float hash3(vec3 p) { return fract(sin(dot(p, vec3(12.9898, 78.233, 37.719))) * 43758.5453); }
float vnoise(vec3 p) {
    vec3 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float n000 = hash3(i), n100 = hash3(i + vec3(1, 0, 0)), n010 = hash3(i + vec3(0, 1, 0)), n110 = hash3(i + vec3(1, 1, 0));
    float n001 = hash3(i + vec3(0, 0, 1)), n101 = hash3(i + vec3(1, 0, 1)), n011 = hash3(i + vec3(0, 1, 1)), n111 = hash3(i + vec3(1, 1, 1));
    return mix(mix(mix(n000, n100, f.x), mix(n010, n110, f.x), f.y), mix(mix(n001, n101, f.x), mix(n011, n111, f.x), f.y), f.z);
}
void layer(int m, float cov, float tint) {
    if (cov <= 0.0) return;
    g_alb = mix(g_alb, pow(u_mat_col[m], vec3(2.2)) * tint, cov);
    g_rough = mix(g_rough, u_mat_pbr[m].x, cov);
    g_f0 = mix(g_f0, u_mat_pbr[m].y, cov);
    g_sheen = mix(g_sheen, u_mat_pbr[m].z, cov);
    g_skin *= (1.0 - cov);
}
float ref_stripes() {
    float coord = v_rest.x / 1.1;
    if (abs(v_rest.x) > u_shoulder.x + 2.0)
        coord = atan(v_rest.y, v_rest.z - u_shoulder.y) * 2.2;
    float fw = max(fwidth(coord), 1e-4);
    float a = coord - 0.5 * fw, b = coord + 0.5 * fw;
    float ia = floor(a) * 0.5 + min(fract(a), 0.5);
    float ib = floor(b) * 0.5 + min(fract(b), 0.5);
    return clamp((ib - ia) / fw, 0.0, 1.0);
}
void main() {
    int mid = clamp(int(v_mat + 0.5), 0, 17);
    vec3 N = normalize(v_norm);
    vec3 Nf = normalize(cross(dFdx(v_world), dFdy(v_world)));
    if (dot(Nf, N) < 0.0) Nf = -Nf;
    N = normalize(mix(N, Nf, u_facet));
    vec3 V = normalize(u_cam_dir);
    if (dot(N, V) < -0.2) N = -N;
    vec3 L = normalize(u_key_dir);
    float occ = clamp(v_tint, 0.05, 1.2);   // baked muscle-definition / cavity shading
    g_alb = pow(u_mat_col[mid], vec3(2.2));
    g_rough = u_mat_pbr[mid].x; g_f0 = u_mat_pbr[mid].y; g_sheen = u_mat_pbr[mid].z;
    g_skin = (mid == 4) ? 1.0 : 0.0;
    g_drop = 0.0;
    float sss = 0.0;
    if (mid == 3 && u_outfit == 0) {
        // RC9 leather boots: lace bands up the front, a little wear on the toe / creases
        float front = smoothstep(0.4, 1.6, v_rest.y - 0.0);
        float lace = step(fract(v_rest.z * 1.35), 0.22) * front * (1.0 - above(v_rest.z, u_boot_top - 0.6));
        g_alb = mix(g_alb, g_alb * 0.45 + vec3(0.02), lace * 0.9);
        g_rough = mix(g_rough, 0.55, vnoise(v_rest * 1.7) * 0.5);
    }
    if (mid == 4) {
        vec4 sd = texture(u_skin_detail, v_uv);
        g_alb = mix(g_alb, g_alb * vec3(1.10, 0.82, 0.76) + vec3(0.02, 0.004, 0.003), sd.r * 0.30);
        g_alb *= clamp(0.70 + sd.g * 0.60, 0.55, 1.10);
        // RC9 micro texture (pores / fine mottling), tan lines and sweat droplets
        float micro = vnoise(v_rest * 3.1) * 0.6 + vnoise(v_rest * 7.3) * 0.4;
        g_alb *= 0.955 + 0.09 * micro;
        g_rough = clamp(g_rough + (micro - 0.5) * 0.12, 0.12, 0.9);
        if (u_outfit == 0) {
            float tan_top = above(v_rest.z, u_trunk.y) * (1.0 - above(v_rest.z, u_trunk.y + 1.1));
            float tan_bot = above(v_rest.z, u_trunk.x - 1.1) * (1.0 - above(v_rest.z, u_trunk.x));
            float tanl = max(tan_top, tan_bot) * (1.0 - above(abs(v_rest.x), u_trunk.z)) * (u_attire == 0 ? 1.0 : 0.0);
            g_alb = mix(g_alb, g_alb * vec3(1.10, 1.07, 1.05), tanl * 0.6);
        }
        float drops = step(0.955, hash3(floor(v_rest * 3.4))) * smoothstep(0.25, 0.85, u_sweat);
        g_drop = drops;
        // natural skin: gentle large-scale mottling (cheeks, shoulders, knuckles warmer) and redder
        // creases from the baked occlusion, no blanket saturation boost
        vec3 rp = v_rest * 0.21;
        float mot = sin(rp.x * 1.7 + sin(rp.z * 1.3)) * sin(rp.z * 1.1 + rp.y * 0.9) * 0.5 + 0.5;
        g_alb *= mix(vec3(0.97, 0.985, 1.0), vec3(1.04, 0.985, 0.96), mot);
        float below_jaw = 1.0 - above(v_rest.z, u_face.x - 1.0);
        g_alb = mix(g_alb, g_alb * vec3(1.08, 0.86, 0.80), clamp((1.0 - occ) * 1.6, 0.0, 0.55) * below_jaw);
        sss = 0.35 + 0.65 * sd.b;
        g_rough = mix(g_rough, 0.28, u_sweat);       // sweat sheen builds over a match
        vec3 r = v_rest;
        float ax = abs(r.x);
        if (u_facial > 0 && u_outfit == 0) {
            // Facial hair from the skin-detail beard mask (alpha), shaped by style.
            float bm = sd.a;
            float jaw = u_face.x;
            float m = 0.0;
            if (u_facial == 1) m = bm * 0.36;
            else if (u_facial == 2) {
                float lip = above(r.z, jaw + 1.62) * (1.0 - above(r.z, jaw + 3.0));
                m = bm * 0.92 * lip * (1.0 - above(ax, 1.5));
            } else if (u_facial == 3) m = bm * 0.92 * (1.0 - above(ax, 1.62));
            else if (u_facial == 5) {
                // horseshoe: thick mustache running past the corners of the mouth down to the jaw
                float lip = above(r.z, jaw + 1.62) * (1.0 - above(r.z, jaw + 3.1)) * (1.0 - above(ax, 1.7));
                float drop = above(ax, 0.95) * (1.0 - above(ax, 1.45)) * above(r.z, jaw + 0.25)
                           * (1.0 - above(r.z, jaw + 2.2)) * above(r.y, u_face.z + 3.0);
                m = max(bm * 0.95 * lip, 0.95 * drop);
            }
            else m = bm * 0.90;
            if (m > 0.01) {
                float g = fract(sin(dot(floor(v_uv * 520.0), vec2(12.9898, 78.233))) * 43758.5453);
                float clump = fract(sin(dot(floor(v_uv * 140.0), vec2(39.3468, 11.135))) * 24634.6345);
                layer(11, clamp(m * (0.62 + 0.30 * g + 0.25 * clump), 0.0, 0.95), 0.72 + 0.25 * g);
            }
        }
        if (u_facepaint == 1 && u_outfit == 0) {
            // Warrior-style paint: full face base, a bright band through the eyes, forehead streaks
            float front = above(r.y, u_face.z + 0.9);
            float face = front * above(r.z, u_face.x - 0.2) * (1.0 - above(r.z, u_hair.x + 0.6)) * (1.0 - above(ax, 3.4));
            float band = 1.0 - above(abs(r.z - u_face.y), 0.75);
            float streak = above(r.z, u_face.y + 0.8) * (1.0 - above(fract(ax * 0.9 - r.z * 0.35), 0.28));
            layer(16, face, 1.0);
            layer(17, face * max(band, streak), 1.0);
        }
        if (u_headwear == 1 && u_outfit == 0) {
            // Bandana over the crown, knotted at the back; tiny pattern in the second colour
            float head = above(r.z, u_face.y + 1.15) * (1.0 - above(ax, 5.0));
            float pat = step(0.72, fract(sin(dot(floor(v_rest.xz * 1.6), vec2(12.9898, 78.233))) * 43758.5453));
            layer(8, head, 1.0);
            layer(9, head * pat, 1.0);
            float knot = above(-(r.y - u_face.z), 2.8) * above(r.z, u_face.y) * (1.0 - above(r.z, u_face.y + 2.4))
                       * (1.0 - above(ax, 1.4));
            layer(8, knot, 0.85);
        }
        vec3 ra = vec3(abs(r.x), r.y, r.z);
        if (u_elbow_pad == 1 && u_outfit == 0 && r.x > 0.0) {
            float pad = 1.0 - above(length((r - u_elbow_r) / vec3(1.0, 1.0, 1.3)), 2.3);
            layer(12, pad, 1.0);
        }
        if (u_armbands == 1 && u_outfit == 0) {
            vec3 sh = vec3(abs(u_shoulder_r.x), u_shoulder_r.y, u_shoulder_r.z);
            vec3 el = vec3(abs(u_elbow_r.x), u_elbow_r.y, u_elbow_r.z);
            vec3 seg = el - sh;
            float tt = dot(ra - sh, seg) / dot(seg, seg);
            float rad = length(ra - (sh + seg * tt));
            float band = above(tt, 0.50) * (1.0 - above(tt, 0.64)) * (1.0 - above(rad, 5.5));
            layer(12, band, 1.0);
        }
        if (u_tattoo == 1 && u_outfit == 0 && r.x < 0.0) {
            // RC8 tribal tattoo: interlocking flame bands over the left deltoid down the upper arm
            vec3 sh = vec3(-abs(u_shoulder_r.x), u_shoulder_r.y, u_shoulder_r.z);
            vec3 el = vec3(-abs(u_elbow_r.x), u_elbow_r.y, u_elbow_r.z);
            vec3 seg = el - sh;
            float tt = dot(r - sh, seg) / dot(seg, seg);
            vec3 cl = sh + seg * clamp(tt, 0.0, 1.0);
            float rad = length(r - cl);
            float ang = atan(r.y - cl.y, r.z - cl.z);
            float flame = sin(ang * 3.0 + tt * 9.0) * 0.5 + 0.5;
            float band = smoothstep(0.35, 0.55, flame) * (1.0 - smoothstep(0.78, 0.92, flame));
            float region = above(tt, -0.15) * (1.0 - above(tt, 0.72)) * (1.0 - above(rad, 3.9));
            float chest = above(-r.x, 2.0) * (1.0 - above(-r.x, sh.x * -1.0 + 1.0)) * above(r.z, sh.z - 5.0)
                        * (1.0 - above(r.z, sh.z + 0.5)) * above(r.y, 0.5) * band;
            float ink = max(region * band, chest * 0.85);
            if (ink > 0.01) {
                g_alb = mix(g_alb, vec3(0.035, 0.03, 0.035), ink * 0.85);
            }
        }
        if (u_hair_on == 1) {
            float t = smoothstep(u_hair.z - 0.5, u_hair.z + 1.5, r.y);
            float line = mix(u_hair.y, u_hair.x, t);
            float ear = (ax > 2.9 && r.y > u_hair.z - 0.6 && r.y < u_hair.z + 2.9) ? 1.0 : 0.0;
            float hz = r.z > u_hair.y - 3.0 ? above(r.z, line + ear * 1.6) : 0.0;
            layer(11, hz, 1.0);
        }
        if (u_outfit == 0) {
            float in_x = 1.0 - above(ax, u_trunk.z);
            float bot = (u_attire == 1) ? u_boot_top - 0.2 : u_trunk.x;   // tights reach the boots
            if (u_attire == 3) {
                // singlet over full tights: legs in the trim colour down to the boots
                float legs = above(r.z, u_boot_top - 0.2) * (1.0 - above(r.z, u_trunk.x + 0.3)) * (1.0 - above(ax, u_trunk.z));
                layer(15, legs, 1.0);
            }
            float top = (u_attire == 2 || u_attire == 3) ? u_chest_z + 3.2 : u_trunk.y;
            float tr = above(r.z, bot) * (1.0 - above(r.z, top)) * in_x;
            if (u_attire == 2 || u_attire == 3) {
                // singlet straps over the shoulders
                float strap = above(r.z, u_chest_z - 0.2) * (1.0 - above(r.z, u_chest_z + 9.0))
                            * (1.0 - above(abs(ax - 4.7), 0.85)) * (1.0 - above(ax, u_trunk.z));
                tr = max(tr, strap);
            }
            float band = above(r.z, u_trunk.y - 0.9) * (1.0 - above(r.z, u_trunk.y));
            layer(1, tr, 1.0);
            layer(15, tr * band, 1.0);                                   // waistband trim
            float kl = 1.0 - above(length((r - u_knee_l) / vec3(1.0, 1.3, 0.85)), 3.5);
            float kr = 1.0 - above(length((r - u_knee_r) / vec3(1.0, 1.3, 0.85)), 3.5);
            layer(2, max(kl, kr), 1.0);
        } else {
            float pants = (1.0 - above(r.z, u_ref.x)) * (1.0 - above(ax, u_ref.w));
            layer(1, pants, 1.0);
            float shirt = above(r.z, u_ref.x) * (1.0 - above(r.z, u_ref.y)) * (1.0 - above(ax, u_ref.z));
            float st = (u_stripes == 1) ? ref_stripes() : 0.0;
            layer(0, shirt, mix(1.0, 0.012 / max(u_mat_col[0].r, 0.05), st));
        }
    }
    float skin_w = g_skin;
    float ndl_raw = dot(N, L);
    float ndl = max(ndl_raw, 0.0);
    float sh = shadow_at(v_shadow, ndl);
    vec3 diff_hard = u_key_col * ndl * mix(0.22, 1.0, sh);
    float wrap = max((ndl_raw + 0.4) / 1.4, 0.0) * mix(0.4, 1.0, sh);
    float term = pow(1.0 - abs(ndl_raw), 2.5) * mix(0.4, 1.0, sh);
    vec3 diff_skin = u_key_col * mix(ndl * mix(0.22, 1.0, sh), wrap, 0.28) + vec3(0.30, 0.07, 0.03) * term * sss;
    vec3 diff = mix(diff_hard, diff_skin, skin_w);
    float hemi = 0.5 + 0.5 * N.z;
    // Broadcast-arena look: darker fill, hard key, cool back-rim and an oily sweat highlight.
    vec3 amb = mix(vec3(0.045, 0.05, 0.07), vec3(0.20, 0.205, 0.225), hemi);
    float ndv = max(dot(N, V), 0.0);
    vec3 back = normalize(vec3(-u_cam_dir.xy, 0.0) * 0.9 + vec3(0.0, 0.0, 0.55));
    float rim_k = max(dot(N, back), 0.0) * pow(1.0 - ndv, 1.6);
    vec3 rim = vec3(0.62, 0.68, 0.82) * rim_k * mix(0.35, 0.75, skin_w)
             + vec3(0.16, 0.17, 0.20) * pow(1.0 - ndv, 3.0) * hemi * 0.5;
    float occ_l = mix(1.0, occ, 0.85);
    vec3 spec = u_key_col * ggx(N, V, L, g_rough, g_f0) * ndl * sh;
    spec += u_key_col * ggx(N, V, L, 0.48, 0.028) * ndl * sh * skin_w * (0.25 + 0.6 * u_sweat);  // sweat sheen
    vec3 sheen = g_alb * pow(1.0 - ndv, 2.0) * 0.55 * g_sheen + u_key_col * pow(1.0 - ndv, 6.0) * 0.12 * g_sheen;
    spec += u_key_col * ggx(N, V, L, 0.12, 0.05) * ndl * sh * g_drop * 2.2;           // sweat beads glint
    vec3 col = g_alb * (amb * occ * occ + diff * 1.28 * occ_l) + spec * occ * occ + rim * occ_l + sheen;
    if (u_toon > 0.0) {
        // Illustrated look (the 2D originals): three flat light bands with soft-but-tight edges,
        // warm hue-shifted shadows on skin, a crisp highlight; definition still follows the muscles.
        float ld = dot(diff * occ_l, vec3(0.3333)) / max(dot(u_key_col, vec3(0.3333)), 1e-3);
        float band = 0.46 + 0.50 * smoothstep(0.14, 0.30, ld) + 0.16 * smoothstep(0.80, 0.90, ld);
        band *= mix(0.72, 1.0, smoothstep(0.55, 0.95, occ));
        vec3 shade = mix(vec3(1.0), mix(vec3(0.74, 0.56, 0.52), vec3(0.62, 0.62, 0.72), 1.0 - skin_w),
                         1.0 - smoothstep(0.34, 0.60, band));
        float sp = smoothstep(0.30, 0.38, dot(spec, vec3(0.3333)));
        vec3 toon = g_alb * u_key_col * band * 1.18 * shade + vec3(sp) * mix(0.28, 0.40, skin_w)
                  + rim * occ_l * 0.6
                  + u_key_col * skin_w * smoothstep(0.35, 0.9, u_sweat) * (0.10 * pow(1.0 - ndv, 2.0) + 0.5 * g_drop * ndl);
        col = mix(col, toon, u_toon * 0.85);
    }
    vec3 outc = tonemap(col);
    outc *= mix(0.42, 1.0, smoothstep(0.03, 0.30, ndv));   // soft contour line, like the sprite outlines
    frag = vec4(outc, 1.0);
}
"""

STATIC_VERT = """
#version 330
in vec3 in_pos; in vec3 in_norm; in vec3 in_col; in vec2 in_uv; in float in_tex;
out vec3 v_world; out vec3 v_norm; out vec3 v_col; out vec4 v_shadow; out vec2 v_uv; out float v_tex;
uniform mat4 u_vp; uniform mat4 u_light_vp;
uniform vec4 u_mat_impact;     // (ix, iy, depth_in, radius_in) spring canvas depression on heavy slams
void main() {
    vec3 p = in_pos;
    if (int(in_tex + 0.5) == 1 && abs(u_mat_impact.z) > 0.005) {
        float d = length(p.xy - u_mat_impact.xy);
        float w = exp(-(d * d) / max(1.0, u_mat_impact.w * u_mat_impact.w));
        // Keep ring edges bolted down while bowing the interior mat canvas
        float edge = clamp((118.0 - max(abs(p.x), abs(p.y))) / 28.0, 0.0, 1.0);
        p.z -= u_mat_impact.z * w * edge;
    }
    v_world = p; v_norm = in_norm; v_col = in_col; v_uv = in_uv; v_tex = in_tex;
    v_shadow = u_light_vp * vec4(p, 1.0);
    gl_Position = u_vp * vec4(p, 1.0);
}
"""

STATIC_FRAG = """
#version 330
in vec3 v_world; in vec3 v_norm; in vec3 v_col; in vec4 v_shadow; in vec2 v_uv; in float v_tex;
out vec4 frag;
uniform float u_spot_r;      // arena spotlight radius around the ring (inches)
uniform sampler2D u_tex_mat;
uniform sampler2D u_tex_apron;
uniform sampler2D u_tex_banner;
uniform sampler2D u_tex_logo;   // WRC43: the promotion's logo, on the turnbuckle pads
uniform sampler2D u_tex_tron;   // WRC34: the live picture on the big screen
uniform float u_tron_on;
uniform float u_cut_on;      // WRC8.1: 1 while drawing a cage: cut it away in front of the wrestlers
uniform int u_ncut;
uniform vec4 u_cuts[12];     // per wrestler: xyz his middle, w the cut radius across the view (inches)
""" + _LIGHT_FN + """
float hash2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise2(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash2(i), hash2(i + vec2(1.0, 0.0)), f.x),
               mix(hash2(i + vec2(0.0, 1.0)), hash2(i + vec2(1.0, 1.0)), f.x), f.y);
}
// what shiny things mirror: dark stands, a paler band of crowd at eye level, the lamp rig overhead
vec3 arena_env(vec3 R) {
    float lamps = smoothstep(0.62, 0.80, R.z) * (0.65 + 0.35 * sin(atan(R.y, R.x) * 8.0));
    float crowd = exp(-R.z * R.z * 9.0) * (0.75 + 0.25 * sin(atan(R.y, R.x) * 23.0));
    float mat_up = smoothstep(-0.15, -0.7, R.z);
    return vec3(0.030, 0.034, 0.045) + vec3(0.17, 0.16, 0.17) * crowd + vec3(1.25, 1.20, 1.08) * lamps
         + vec3(0.42, 0.47, 0.52) * mat_up;
}
const float BAYER4[16] = float[16](0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0,
                                   3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0);
void main() {
    if (u_cut_on > 0.5) {
        // a cage bar on the camera's side of the action, within the cut radius of the line of
        // sight through it, goes (ordered dither, so it thins to nothing toward the middle)
        vec3 Vc = normalize(u_cam_dir);
        float keep = 1.0;
        for (int i = 0; i < u_ncut; i++) {
            vec3 d = v_world - u_cuts[i].xyz;
            float along = dot(d, Vc);
            float r = length(d - along * Vc) / u_cuts[i].w;
            if (along > 0.5) keep = min(keep, smoothstep(0.66, 1.0, r));
        }
        if (keep < 1.0) {
            ivec2 pc = ivec2(gl_FragCoord.xy) & 3;
            if (keep * 16.0 <= BAYER4[pc.y * 4 + pc.x] + 0.5) discard;
        }
    }
    vec3 N = normalize(v_norm);
    vec3 V = normalize(u_cam_dir);
    if (dot(N, V) < 0.0) N = -N;
    vec3 L = normalize(u_key_dir);
    vec3 base = v_col;
    int t = int(v_tex + 0.5);
    float glow = 0.0;
    float rough = 0.58;
    float f0 = 0.04;
    float spec_k = 0.45;
    float env_k = 0.0;
    float metal = 0.0;
    if (t == 1) {
        // WRC43: heavy cotton canvas stretched over padding. The weave shows only as close as it can be resolved.
        base *= texture(u_tex_mat, v_uv).rgb;
        vec2 px = fwidth(v_world.xy);
        float far = max(px.x, px.y);
        float weave = 1.0 - smoothstep(0.10, 0.45, far);
        vec2 q = v_world.xy * 6.2;
        vec2 cloth = vec2(cos(q.x) * sin(q.y), sin(q.x) * cos(q.y)) * 0.045 * weave;
        vec2 slack = vec2(noise2(v_world.xy * 0.060) + 0.5 * noise2(v_world.xy * 0.17),
                          noise2(v_world.yx * 0.060 + 31.0) + 0.5 * noise2(v_world.yx * 0.17 + 9.0)) - 0.75;
        N = normalize(N + vec3(cloth + slack * 0.075, 0.0));
        // use: faint boot scuffs and grime, most where the men stand; darker where canvas meets a post
        float use = noise2(v_world.xy * vec2(0.09, 0.23)) * noise2(v_world.yx * vec2(0.31, 0.07) + 5.0);
        base *= 1.0 - 0.13 * use * (1.0 - smoothstep(70.0, 128.0, max(abs(v_world.x), abs(v_world.y))));
        float dp = length(abs(v_world.xy) - vec2(126.2));
        base *= 1.0 - 0.42 * exp(-dp * dp / 55.0);
        rough = 0.90;
        f0 = 0.018;
        spec_k = 0.22;
    } else if (t == 2) {
        if (v_world.z > 120.0) {
            // WRC19.2: Backlit wide-screen Titantron video header (crisp unpleated glowing display)
            base *= u_tron_on > 0.5 ? texture(u_tex_tron, v_uv).rgb : texture(u_tex_apron, v_uv).rgb;
            glow = u_tron_on > 0.5 ? 0.95 : 0.62;
            rough = 0.28;
            f0 = 0.06;
            spec_k = 0.25;
        } else {
            // Draped fabric/vinyl apron skirt: subtle vertical pleat normal wave + matte sheen
            base *= texture(u_tex_apron, v_uv).rgb;
            float along = (abs(N.x) > 0.5) ? v_world.y : v_world.x;
            float pleat = cos(along * 0.24) * 0.065;
            vec3 tang = (abs(N.x) > 0.5) ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
            N = normalize(N + tang * pleat);
            rough = 0.78;
            f0 = 0.03;
            spec_k = 0.30;
        }
    } else if (t == 3) {
        base *= texture(u_tex_banner, v_uv).rgb;
        glow = 0.48;
        rough = 0.85;
        spec_k = 0.15;
    } else if (t == 5) {
        // WRC43: a rope wound in tape: each turn laps the last, so a fine edge spirals along it
        float turn = v_uv.x / 1.55 + v_uv.y / 6.2831853;
        float seen = 1.0 - smoothstep(0.18, 0.55, fwidth(v_uv.x / 1.55));
        float at_end = min(v_uv.x, 240.0 - v_uv.x);
        float sleeve = 1.0 - smoothstep(13.0, 13.4, at_end);
        float lap = fract(turn);
        float edge = smoothstep(0.0, 0.10, lap) * (1.0 - smoothstep(0.90, 1.0, lap));
        vec3 along = (abs(v_world.x) > abs(v_world.y)) ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
        N = normalize(N + along * ((lap - 0.5) * 0.30 + (1.0 - edge) * 0.35) * seen);
        base *= mix(1.0, 0.72 + 0.28 * edge, seen);
        float dirt = noise2(vec2(v_uv.x * 0.35, floor(turn) * 0.7 + v_world.z));
        base *= 0.90 + 0.12 * dirt;
        base = mix(base, base * 0.30 + vec3(0.025), sleeve);
        base *= mix(0.72, 1.0, smoothstep(-0.9, 0.25, N.z));
        rough = mix(0.44, 0.36, sleeve) + 0.10 * dirt;
        f0 = 0.045;
        spec_k = 0.75;
        env_k = 0.55;
    } else if (t == 6) {
        // vinyl over foam: fine grain, a stitched seam inside a piped edge, creases, the promotion's logo
        rough = 0.40;
        f0 = 0.05;
        spec_k = 0.85;
        env_k = 0.9;
        if (v_uv.y < 50.0) {
            vec2 a = abs(v_uv) / vec2(5.3, 5.5);
            float m = pow(pow(a.x, 6.0) + pow(a.y, 6.0), 1.0 / 6.0);
            float px = max(fwidth(m), 1e-4);
            float seam = 1.0 - smoothstep(0.012, 0.012 + max(0.018, px), abs(m - 0.80));
            float dash = step(0.35, fract((v_uv.x + v_uv.y * 1.01) * 1.6));
            float sg = 1.0 - smoothstep(0.02, 0.10, fwidth(v_uv.x));
            vec3 tx = normalize(cross(vec3(0.0, 0.0, 1.0), N));
            vec3 ty = cross(N, tx);
            float cr = noise2(vec2(v_uv.x * 0.9 + noise2(v_uv * 0.6) * 2.0, v_uv.y * 0.32)) - 0.5;
            float cg = noise2(v_uv.yx * vec2(1.3, 0.4) + 7.0) - 0.5;
            vec2 grain = vec2(noise2(v_uv * 9.0), noise2(v_uv * 9.0 + 17.0)) - 0.5;
            N = normalize(N + tx * (cr * 0.22 + grain.x * 0.10 * sg) + ty * (cg * 0.18 + grain.y * 0.10 * sg));
            vec2 luv = v_uv / 7.4 + 0.5;
            if (all(greaterThan(luv, vec2(0.0))) && all(lessThan(luv, vec2(1.0)))) {
                vec4 lg = texture(u_tex_logo, luv);
                base = mix(base, lg.rgb, lg.a * 0.94);
            }
            base *= 1.0 - 0.45 * seam;
            base = mix(base, vec3(0.80), seam * dash * sg * 0.45);
            rough += 0.12 * (grain.x + cr);
        }
    } else if (t == 7) {
        // bare steel: brushed, a little worn; screw threads where uv.y says so
        float br = noise2(vec2(v_uv.x * 14.0, v_world.z * 3.0));
        if (v_uv.y > 0.5) {
            float th = 1.0 - smoothstep(0.10, 0.30, fwidth(v_uv.x));
            N = normalize(N + normalize(vec3(-v_world.xy, 0.0)) * cos(v_uv.x * 26.0) * 0.45 * th);
        }
        base *= 0.86 + 0.18 * br;
        rough = 0.27 + 0.12 * br;
        f0 = 0.52;
        spec_k = 1.0;
        env_k = 1.0;
        metal = 0.75;
    } else if (t == 8) {
        // enamel paint on steel
        float worn = noise2(vec2(atan(N.y, N.x) * 2.0, v_world.z * 0.25)) * noise2(v_world.xz * 1.9);
        base *= 0.92 + 0.16 * worn;
        rough = 0.24 + 0.16 * worn;
        f0 = 0.05;
        spec_k = 0.95;
        env_k = 1.0;
    } else {
        // Untextured ring/arena geometry: distinguish ringside rubber mats, steel hardware & ropes
        float a_xy = max(abs(v_world.x), abs(v_world.y));
        if (v_world.z < 1.2 && a_xy > 138.0 && a_xy < 245.0) {
            // Interlocking black rubber ringside floor mats (48-in tile seams + matte rubber grain)
            vec2 tile = abs(fract((v_world.xy + 24.0) / 48.0) - 0.5);
            float seam = smoothstep(0.485, 0.50, max(tile.x, tile.y));
            base *= mix(1.0, 0.62, seam);
            float grain = sin(v_world.x * 2.1) * sin(v_world.y * 2.1) * 0.03;
            base *= (1.0 + grain);
            rough = 0.86;
            f0 = 0.03;
            spec_k = 0.25;
        } else {
            // Guardrails, ring steps & arena structure
            float sat = max(max(base.r, base.g), base.b) - min(min(base.r, base.g), base.b);
            if (sat < 0.12 && base.r > 0.35 && v_world.z > 2.0) {
                // Brushed aluminum steps & steel guardrails
                rough = 0.30;
                f0 = 0.32;
                spec_k = 0.85;
            } else {
                rough = 0.48;
                f0 = 0.05;
                spec_k = 0.45;
            }
        }
    }
    vec3 albedo = pow(clamp(base, 0.0, 1.0), vec3(2.2));
    float ndl = max(dot(N, L), 0.0);
    float sh = shadow_at(v_shadow, ndl);
    // Overhead arena truss spotlight pools dramatically on the ring; ringside & crowd sit deeper in house light
    float r = length(v_world.xy);
    float pool = mix(0.24, 1.0, 1.0 - smoothstep(u_spot_r * 0.68, u_spot_r * 1.55, r));
    // Extra crisp central overhead ring-rig hotspot on the canvas
    float ring_spot = (t == 1) ? mix(0.88, 1.08, 1.0 - smoothstep(40.0, 165.0, r)) : 1.0;
    vec3 diff = u_key_col * ndl * mix(0.26, 1.0, sh) * pool * ring_spot;
    float hemi = 0.5 + 0.5 * N.z;
    vec3 amb = mix(vec3(0.05, 0.06, 0.085), vec3(0.20, 0.215, 0.25), hemi) * mix(0.72, 1.0, pool);
    vec3 spec = u_key_col * ggx(N, V, L, rough, f0) * ndl * sh * pool * spec_k;
    // Secondary cool arena overhead fill glint on metal/ropes
    vec3 L2 = normalize(vec3(-0.35, 0.45, 0.85));
    float ndl2 = max(dot(N, L2), 0.0);
    spec += vec3(0.72, 0.80, 0.96) * ggx(N, V, L2, max(0.32, rough), f0) * ndl2 * pool * spec_k * 0.35;
    if (env_k > 0.0) {
        float fr = pow(1.0 - max(dot(N, V), 0.0), 5.0);
        vec3 F = mix(vec3(f0), albedo + 0.12, metal);
        F += (max(vec3(1.0 - rough), F) - F) * fr;
        vec3 E = mix(arena_env(reflect(-V, N)), vec3(0.16, 0.17, 0.19), clamp(rough * 1.1 - 0.15, 0.0, 1.0));
        spec += E * F * env_k * mix(0.55, 1.0, sh) * pool;
    }
    frag = vec4(tonemap(albedo * (1.0 - metal * 0.8) * (amb + diff * 1.12 + glow) + spec), 1.0);
}
"""

# WRC29: the stands on the camera's side of the ring (they stood in front of the apron in the TV view)
_TV_FN = """
const float TV_DIM = 0.42;
bool near_side(vec2 p, vec2 to_cam) {
    vec2 side = abs(p.x) > abs(p.y) ? vec2(sign(p.x), 0.0) : vec2(0.0, sign(p.y));
    return dot(side, to_cam) > 0.0;
}
"""

CROWD_VERT = """
#version 330
""" + _TV_FN + """
in vec2 in_corner;
in vec3 in_base; in float in_facing; in float in_variant; in float in_phase; in float in_scale; in float in_mode;
in vec3 in_shirt; in vec3 in_pants; in vec3 in_hair; in vec3 in_skin;
out vec2 v_uv; out float v_flash; out vec2 v_local; out float v_lit; out vec3 v_sweep;
out vec3 v_shirt; out vec3 v_pants; out vec3 v_hair; out vec3 v_skin;
uniform mat4 u_vp;
uniform vec3 u_pop;          // WRC8.3: strength, x, y of the latest big moment
uniform vec3 u_right; uniform vec3 u_up;
uniform float u_view_face;   // facing angle that looks straight at the camera
uniform float u_time; uniform float u_excite;
uniform vec2 u_cell_in; uniform float u_origin_v;
uniform float u_yaws; uniform float u_poses; uniform vec3 u_grid;    // WRC44.2: poses across, columns, rows
uniform vec3 u_tv;           // WRC29: TV view amount, ground direction to the camera
void main() {
    if (u_tv.x > 0.5 && near_side(in_base.xy, u_tv.yz)) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
    // which way he is turned: baked for one side, mirrored for the other
    float step_a = 3.14159265359 / (u_yaws - 1.0);
    float rel = mod(in_facing - u_view_face + 3.14159265359, 6.28318530718) - 3.14159265359;
    float k = min(floor(abs(rel) / step_a + 0.5), u_yaws - 1.0);
    float side = rel > 0.0 ? 1.0 : -1.0;
    // poses: 0 sitting, 1 leaning in, 2-3 clapping, 4-5 on his feet
    float pose_i = 0.0;
    float bob = 0.0;
    float cheer = 4.0 + step(0.0, sin(u_time * (4.2 + fract(in_phase * 3.3) * 2.6) + in_phase * 9.0));
    if (in_mode > 0.5) {
        pose_i = cheer;
        bob = abs(sin(u_time * 3.1 + in_phase)) * 1.6 * (0.4 + u_excite);
    } else {
        float clap_rate = 2.4 + fract(in_phase * 7.13) * 1.6;
        float active = step(1.0 - (0.25 + 0.6 * u_excite), fract(in_phase * 3.7));
        pose_i = active > 0.5 ? (sin(u_time * clap_rate * 6.28318 + in_phase) > 0.0 ? 3.0 : 2.0)
                              : step(0.55, fract(in_phase * 1.37 + floor(u_time * 0.11 + in_phase) * 0.618));   // shifts in his seat
        if (u_excite > 0.85 && fract(in_phase * 5.3) < (u_excite - 0.85) * 4.0) { pose_i = cheer; }
        // WRC8.3: a big moment brings the section nearest it to its feet
        float near_pop = u_pop.x * exp(-length(in_base.xy - u_pop.yz) / 340.0);
        if (fract(in_phase * 2.91) < near_pop * 0.95) {
            pose_i = cheer;
            bob = abs(sin(u_time * 3.4 + in_phase)) * 1.8 * near_pop;
        }
    }
    // WRC8.3 lighting: spill from the ring lights the front rows, the back rows sit in house light;
    // at high excitement a coloured follow-spot sweeps the stands
    float ring_d = max(abs(in_base.x), abs(in_base.y));
    v_lit = (0.66 + 0.62 * exp(-max(0.0, ring_d - 250.0) / 300.0)) * (1.0 - TV_DIM * u_tv.x);
    float ang = atan(in_base.y, in_base.x);
    float sweep = pow(max(0.0, cos(ang - u_time * 0.45)), 60.0) + pow(max(0.0, cos(ang + 2.6 + u_time * 0.31)), 60.0);
    float on = clamp((u_excite - 0.55) * 2.4, 0.0, 1.0) + u_pop.x * 0.6;
    v_sweep = mix(vec3(0.55, 0.62, 1.0), vec3(1.0, 0.72, 0.42), step(0.5, fract(in_phase * 1.7))) * sweep * on * 0.55;
    // AAA-3: Classic 1990s arena camera flashbulb storm intensifying with crowd excitement!
    float bucket = floor(u_time * 9.0 + in_phase * 13.7);
    float h = fract(sin(bucket * 91.3458 + in_phase * 47.11) * 47453.5453);
    float thresh = mix(0.9965, 0.978, clamp(u_excite, 0.0, 1.0));
    v_flash = (h > thresh) ? (1.0 - fract(u_time * 9.0 + in_phase * 13.7)) : 0.0;
    if (k > u_yaws - 2.5) v_flash = 0.0;                    // WRC44.2: his own head hides the bulb from behind
    v_local = in_corner;
    vec3 p = in_base + vec3(0.0, 0.0, bob)
           + u_right * (in_corner.x - 0.5) * u_cell_in.x * in_scale
           + u_up * (in_corner.y - u_origin_v) * u_cell_in.y * in_scale;
    float across = mod(pose_i, u_grid.x);
    float row = in_variant * ceil(u_poses / u_grid.x) + floor(pose_i / u_grid.x);
    float cx = side > 0.0 ? in_corner.x : 1.0 - in_corner.x;
    v_uv = vec2((across * u_yaws + k + mix(0.01, 0.99, cx)) / u_grid.y, (row + 1.0 - in_corner.y) / u_grid.z);
    v_shirt = pow(in_shirt, vec3(2.2)) * 1.15; v_pants = pow(in_pants, vec3(2.2)) * 1.15; v_hair = in_hair; v_skin = in_skin;
    gl_Position = u_vp * vec4(p, 1.0);
}
"""

OVERLAY_VERT = """
#version 330
in vec2 in_pos;
out vec2 v_uv;
void main() { v_uv = in_pos * 0.5 + 0.5; v_uv.y = 1.0 - v_uv.y; gl_Position = vec4(in_pos, 0.0, 1.0); }
"""

BLIT_VERT = """
#version 330
in vec2 in_pos;
out vec2 v_uv;
void main() { v_uv = in_pos * 0.5 + 0.5; gl_Position = vec4(in_pos, 0.0, 1.0); }
"""

OVERLAY_FRAG = """
#version 330
in vec2 v_uv;
out vec4 frag;
uniform sampler2D u_tex;
void main() { frag = texture(u_tex, v_uv); }
"""

POST_VERT = """
#version 330
in vec2 in_pos;
out vec2 v_uv;
void main() { v_uv = in_pos * 0.5 + 0.5; gl_Position = vec4(in_pos, 0.0, 1.0); }
"""

POST_FRAG = """
#version 330
in vec2 v_uv;
out vec4 frag;
uniform sampler2D u_tex;
uniform vec2 u_res;
uniform float u_pixel_h;       // 0 = native HD; >0 = virtual retro pixel height (e.g. 320 or 225)
uniform float u_scanline;      // 0..0.3 subtle CRT scanline darkening
uniform float u_quant;         // 0 = continuous; >0 = color levels per channel (e.g. 20 or 32)
uniform float u_sat;           // post saturation boost
uniform float u_contrast;      // post contrast boost
uniform float u_vignette;      // subtle broadcast arena edge vignette
uniform float u_bloom;         // 0..1 HDR broadcast bloom glow strength (pyro, lights, flashbulbs)
void main() {
    vec2 uv = v_uv;
    if (u_pixel_h > 1.0) {
        float aspect = u_res.x / max(1.0, u_res.y);
        vec2 grid = vec2(floor(u_pixel_h * aspect + 0.5), u_pixel_h);
        uv = (floor(uv * grid) + 0.5) / grid;
    }
    vec4 s = texture(u_tex, uv);
    vec3 c = s.rgb;
    if (u_bloom > 0.005) {
        // Kawase-inspired 8-tap HDR bright-pass bloom halo for spotlights, Titantron, pyro & flashbulbs
        vec2 px = 1.0 / max(vec2(1.0), u_res);
        vec3 bsum = vec3(0.0);
        vec2 offs[8] = vec2[8](
            vec2(-2.5, -2.5), vec2(2.5, -2.5), vec2(-2.5, 2.5), vec2(2.5, 2.5),
            vec2(-5.5, 0.0), vec2(5.5, 0.0), vec2(0.0, -5.5), vec2(0.0, 5.5)
        );
        for (int i = 0; i < 8; i++) {
            vec3 smp = texture(u_tex, clamp(uv + offs[i] * px, vec2(0.001), vec2(0.999))).rgb;
            float hi = max(max(smp.r, smp.g), smp.b);
            bsum += smp * smoothstep(0.82, 1.35, hi);
        }
        c += (bsum * 0.125) * u_bloom;
    }
    if (abs(u_contrast - 1.0) > 0.005) {
        c = clamp((c - 0.5) * u_contrast + 0.5, 0.0, 1.0);
    }
    if (abs(u_sat - 1.0) > 0.005) {
        float luma = dot(c, vec3(0.299, 0.587, 0.114));
        c = clamp(mix(vec3(luma), c, u_sat), 0.0, 1.0);
    }
    if (u_quant > 1.0) {
        c = floor(c * u_quant + 0.5) / u_quant;
    }
    if (u_scanline > 0.005) {
        float row_y = (u_pixel_h > 1.0) ? (v_uv.y * u_pixel_h) : (v_uv.y * u_res.y * 0.5);
        float sl = 0.5 + 0.5 * cos(row_y * 6.2831853);
        c *= 1.0 - u_scanline * (1.0 - sl);
    }
    if (u_vignette > 0.005) {
        vec2 d = (v_uv - 0.5) * vec2(1.15, 1.0);
        float vig = smoothstep(0.38, 0.95, dot(d, d));
        c *= 1.0 - u_vignette * vig;
    }
    frag = vec4(clamp(c, 0.0, 1.0), s.a);
}
"""

VISUAL_STYLE_ORDER: tuple[str, ...] = ("cel_arcade", "retro_32bit", "arcade_sprite", "standard")
VISUAL_STYLES: dict[str, dict] = {
    "standard": {
        "label": "STANDARD 3D",
        "toon": 0.0, "sat": 1.0, "rim": 0.0, "contour": 0.0, "outline_in": 0.0,
        "pixel_h": 0.0, "scanline": 0.0, "quant": 0.0, "post_sat": 1.0, "post_contrast": 1.0, "vignette": 0.0,
    },
    "cel_arcade": {
        "label": "ARCADE CEL 3D",
        "toon": 0.88, "sat": 1.24, "rim": 0.95, "contour": 0.55, "outline_in": 0.42,
        "pixel_h": 0.0, "scanline": 0.0, "quant": 0.0, "post_sat": 1.18, "post_contrast": 1.08, "vignette": 0.22,
    },
    "retro_32bit": {
        "label": "32-BIT RETRO 3D",
        "toon": 0.45, "sat": 1.18, "rim": 0.45, "contour": 0.35, "outline_in": 0.26,
        "pixel_h": 320.0, "scanline": 0.14, "quant": 32.0, "post_sat": 1.16, "post_contrast": 1.12, "vignette": 0.26,
    },
    "arcade_sprite": {
        "label": "ARCADE 2.5D SPRITE",
        "toon": 1.0, "sat": 1.30, "rim": 0.70, "contour": 0.80, "outline_in": 0.58,
        "pixel_h": 225.0, "scanline": 0.08, "quant": 20.0, "post_sat": 1.22, "post_contrast": 1.14, "vignette": 0.18,
    },
}

CROWD_FRAG = """
#version 330
in vec2 v_uv; in float v_flash; in vec2 v_local; in float v_lit; in vec3 v_sweep;
in vec3 v_shirt; in vec3 v_pants; in vec3 v_hair; in vec3 v_skin;
out vec4 frag;
uniform sampler2D u_atlas;
uniform sampler2D u_who;     // WRC44.2: how much of each pixel is shirt, trousers, hair, skin
uniform float u_house;       // house-light level for the seats
uniform float u_flashes;     // WRC11.4: Settings > FLASHES (1 on, 0.35 reduced, 0 off)
void main() {
    vec4 c = texture(u_atlas, v_uv);
    if (c.a < 0.5) discard;
    // his own clothes, hair and skin over the light in the picture
    vec4 who = texture(u_who, v_uv);
    vec3 wear = vec3(1.0) + who.r * (v_shirt * 4.0 - 1.0) + who.g * (v_pants * 4.0 - 1.0) + who.b * (v_hair * 2.0 - 1.0) + who.a * (v_skin - 1.0);
    vec3 lin = pow(c.rgb, vec3(2.2)) * max(wear, 0.0);
    vec3 muted = pow(lin, vec3(1.0 / 2.2));
    muted = mix(vec3(dot(muted, vec3(0.299, 0.587, 0.114))), muted, 0.86);
    vec3 outc = muted * (u_house * 0.92 * v_lit + v_sweep * u_flashes);
    if (v_flash > 0.05 && u_flashes > 0.0) {
        float d = length((v_local - vec2(0.5, 0.60)) * vec2(1.0, 1.4));
        float bulb = exp(-d * d * 26.0) * v_flash * u_flashes;
        outc += vec3(1.65, 1.62, 1.55) * bulb;
    }
    frag = vec4(outc, 1.0);
}
"""

# WRC19.2: Instanced animated wrestling fan posterboard signs in the crowd risers
SIGN_VERT = """
#version 330
""" + _TV_FN + """
in vec2 in_corner;
in vec3 in_base; in vec3 in_col; in float in_phase; in vec2 in_size;
out vec2 v_uv; out vec3 v_col; out float v_phase; out float v_lit;
uniform mat4 u_vp; uniform vec3 u_right; uniform vec3 u_up;
uniform float u_time; uniform float u_excite;
uniform vec3 u_tv;
void main() {
    if (u_tv.x > 0.5 && near_side(in_base.xy, u_tv.yz)) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
    float wave = sin(u_time * (2.6 + fract(in_phase) * 1.4) + in_phase);
    float tilt = wave * (0.09 + 0.10 * u_excite);
    float lift = abs(wave) * (2.2 + 5.0 * u_excite);
    vec2 lc = (in_corner - vec2(0.5, 0.0)) * in_size;
    float ct = cos(tilt), st = sin(tilt);
    vec2 rc = vec2(lc.x * ct - lc.y * st, lc.x * st + lc.y * ct);
    vec3 p = in_base + vec3(0.0, 0.0, lift) + u_right * rc.x + u_up * rc.y;
    float ring_d = max(abs(in_base.x), abs(in_base.y));
    v_lit = (0.58 + 0.55 * exp(-max(0.0, ring_d - 250.0) / 310.0)) * (1.0 - TV_DIM * u_tv.x);
    v_uv = in_corner;
    v_col = in_col;
    v_phase = in_phase;
    gl_Position = u_vp * vec4(p, 1.0);
}
"""

SIGN_FRAG = """
#version 330
in vec2 v_uv; in vec3 v_col; in float v_phase; in float v_lit;
out vec4 frag;
uniform float u_house;
uniform sampler2D u_signs; uniform vec2 u_sign_grid;     // WRC44.2: hand-lettered card (tools/bake_crowd_atlas.py)
void main() {
    float i = floor(v_col.x + 0.5);
    vec2 at = vec2(mod(i, u_sign_grid.x), floor(i / u_sign_grid.x));
    vec2 uv = mix(vec2(0.012), vec2(0.988), vec2(v_uv.x, 1.0 - v_uv.y));
    vec3 col = texture(u_signs, (at + uv) / u_sign_grid).rgb;
    float bend = 0.90 + 0.10 * sin(v_uv.x * 3.1 + v_phase);                      // card isn't quite flat
    frag = vec4(col * bend * (u_house * v_lit * 0.86), 1.0);
}
"""

# WRC19.1 & WRC19.2: Translucent glass (Elimination Chamber pods) & soft volumetric spotlight cones
TRANS_VERT = """
#version 330
in vec3 in_pos; in vec3 in_norm; in vec3 in_col; in vec2 in_uv;
out vec3 v_world; out vec3 v_norm; out vec3 v_col; out vec2 v_uv;
uniform mat4 u_vp;
void main() {
    v_world = in_pos;
    v_norm = in_norm;
    v_col = in_col;
    v_uv = in_uv;
    gl_Position = u_vp * vec4(in_pos, 1.0);
}
"""

TRANS_FRAG = """
#version 330
in vec3 v_world; in vec3 v_norm; in vec3 v_col; in vec2 v_uv;
out vec4 frag;
uniform vec3 u_cam_dir;
uniform float u_alpha;
uniform float u_beam;        // 0 = Chamber bulletproof plexiglass, 1 = soft volumetric spotlight cone
uniform float u_cut_on;      // WRC8.1/WRC19.1: cut plexiglass along line-of-sight through wrestlers
uniform int u_ncut;
uniform vec4 u_cuts[12];
void main() {
    vec3 N = normalize(v_norm);
    vec3 V = normalize(u_cam_dir);
    float ndv = abs(dot(N, V));
    if (u_beam > 0.5) {
        // Soft volumetric spotlight cone: brightest near lamp, softly feathered on silhouette edges
        float edge = pow(ndv, 1.35);
        float vertical = smoothstep(0.0, 0.35, v_uv.y) * (0.45 + 0.55 * v_uv.y);
        float a = u_alpha * edge * vertical;
        if (a < 0.002) discard;
        frag = vec4(v_col, a);
    } else {
        float cut_k = 1.0;
        if (u_cut_on > 0.5) {
            for (int i = 0; i < u_ncut; i++) {
                vec3 d = v_world - u_cuts[i].xyz;
                float along = dot(d, V);
                float r = length(d - along * V) / u_cuts[i].w;
                if (along > -8.0) cut_k = min(cut_k, smoothstep(0.66, 0.98, r));
            }
            if (cut_k <= 0.01) discard;
        }
        // Elimination Chamber plexiglass: see-through center with crisp Fresnel specular glass rim
        float fres = pow(1.0 - ndv, 2.2);
        float streak = 0.08 * pow(max(0.0, sin((v_world.x + v_world.y) * 0.09 + v_world.z * 0.04)), 6.0);
        vec3 col = v_col * (0.78 + 0.45 * fres) + vec3(0.38, 0.48, 0.58) * (fres * 0.65 + streak);
        float a = clamp(u_alpha + fres * 0.24 + streak * 0.35, 0.08, 0.56) * cut_k;
        frag = vec4(col, a);
    }
}
"""

VFX_VERT = """
#version 330
in vec2 in_corner;
in vec3 in_pos; in float in_size; in vec4 in_col;
out vec2 v_loc; out vec4 v_col;
uniform mat4 u_vp; uniform vec3 u_right; uniform vec3 u_up;
void main() {
    vec3 p = in_pos + u_right * ((in_corner.x - 0.5) * in_size) + u_up * ((in_corner.y - 0.5) * in_size);
    v_loc = in_corner - 0.5;
    v_col = in_col;
    gl_Position = u_vp * vec4(p, 1.0);
}
"""

VFX_FRAG = """
#version 330
in vec2 v_loc; in vec4 v_col;
out vec4 frag;
void main() {
    float r2 = dot(v_loc, v_loc) * 4.0;
    if (r2 > 1.0) discard;
    float soft = (1.0 - r2);
    frag = vec4(v_col.rgb, v_col.a * soft * soft);
}
"""


# ---------------------------------------------------------------------------------------------
# Math helpers
# ---------------------------------------------------------------------------------------------
def _gl(M: np.ndarray) -> bytes:
    return np.ascontiguousarray(M.T, dtype="f4").tobytes()


def look_at(eye, target, up=(0.0, 0.0, 1.0)) -> np.ndarray:
    eye, target, up = (np.asarray(v, float) for v in (eye, target, up))
    f = target - eye
    f /= vlen(f)
    s = cross3(f, up)
    s /= vlen(s)
    u = cross3(s, f)
    M = np.eye(4)
    M[0, :3], M[1, :3], M[2, :3] = s, u, -f
    M[:3, 3] = -M[:3, :3] @ eye
    return M


def ortho(half_w, half_h, near, far) -> np.ndarray:
    M = np.eye(4)
    M[0, 0] = 1.0 / half_w
    M[1, 1] = 1.0 / half_h
    M[2, 2] = -2.0 / (far - near)
    M[2, 3] = -(far + near) / (far - near)
    return M


def perspective(fov_deg: float, aspect: float, near: float, far: float) -> np.ndarray:
    f = 1.0 / math.tan(math.radians(fov_deg) * 0.5)
    M = np.zeros((4, 4), dtype=float)
    M[0, 0] = f / max(1e-4, aspect)
    M[1, 1] = f
    M[2, 2] = (far + near) / (near - far)
    M[2, 3] = (2.0 * far * near) / (near - far)
    M[3, 2] = -1.0
    return M


def _tv_uniform(cam) -> tuple:
    az = math.radians(cam.azimuth_deg)
    return (float(getattr(cam, "tv", 0.0)), math.cos(az), math.sin(az))


def camera_matrices(cam: Camera, aspect: float):
    az, el = math.radians(cam.azimuth_deg), math.radians(cam.elevation_deg)
    to_cam = np.array((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    if getattr(cam, "projection", "ortho") == "perspective":
        fov = max(18.0, min(60.0, float(getattr(cam, "fov_deg", 30.0))))
        dist = cam.half_height / math.tan(math.radians(fov * 0.5))
        eye = np.asarray(cam.target, float) + to_cam * dist
        view = look_at(eye, cam.target)
        proj = perspective(fov, aspect, max(12.0, dist * 0.05), dist + 4000.0)
        return proj @ view, to_cam
    dist = 3000.0
    eye = np.asarray(cam.target, float) + to_cam * dist
    view = look_at(eye, cam.target)
    proj = ortho(cam.half_height * aspect, cam.half_height, 10.0, 7000.0)
    return proj @ view, to_cam


def model_matrix(actor: Actor) -> np.ndarray:
    # Figure faces +y; rotate so it faces `facing` (0 = +x).
    a = actor.facing - math.pi / 2.0
    c, s = math.cos(a), math.sin(a)
    k = actor.look.scale
    M = np.eye(4)
    M[0, 0], M[0, 1], M[1, 0], M[1, 1] = c * k, -s * k, s * k, c * k
    M[2, 2] = k
    M[:3, 3] = (actor.x, actor.y, arena.MAT_H + actor.z)
    return M


# ---------------------------------------------------------------------------------------------
# Renderer
# ---------------------------------------------------------------------------------------------
class _BuildMesh:
    def __init__(self, ctx, prog, shadow_prog, path: Path, outline_prog=None):
        d = np.load(path, allow_pickle=False)
        names = [str(x) for x in d["joint_names"]]
        self.solver = RuntimeRigSolver({n: d["joint_pos"][i] for i, n in enumerate(names)})
        self.height_in = float(d["height_in"])
        parts = []
        self.shoulder = (float(abs(d["joint_pos"][names.index("l-shoulder")][0])) - 0.6,
                         float(d["joint_pos"][names.index("l-shoulder")][2]))
        self.is_ref = str(d["build"]) == "referee"
        jp = {n: d["joint_pos"][i] for i, n in enumerate(names)}
        self.elbow_r = tuple(float(v) for v in jp.get("r-elbow", (0.0, 0.0, -99.0)))
        self.shoulder_r = tuple(float(v) for v in jp.get("r-shoulder", (0.0, 0.0, -99.0)))
        files = set(d.files)
        self.hair = tuple(float(v) for v in d["paint_hair"]) if "paint_hair" in files else (999.0, 999.0, 0.0)
        self.trunk = tuple(float(v) for v in d["paint_trunk"]) if "paint_trunk" in files else (0.0, 0.0, 0.0)
        self.knee_l = tuple(float(v) for v in d["paint_knee_l"]) if "paint_knee_l" in files else (0.0, 0.0, -99.0)
        self.knee_r = tuple(float(v) for v in d["paint_knee_r"]) if "paint_knee_r" in files else (0.0, 0.0, -99.0)
        self.ref = tuple(float(v) for v in d["paint_ref"]) if "paint_ref" in files else (0.0, 0.0, 0.0, 0.0)
        part_names = [str(x) for x in d["part_names"]]
        self.ranges = {}
        cursor = 0
        for part in MESH_PARTS:
            if part not in part_names:
                continue
            mat = d[f"{part}__mat"].astype(np.float32)
            if part == "head_details":
                # Eyes were authored on stripe/belt slots; move them off the tape/sole slots.
                mat = np.where(mat == 6, MAT_SCLERA, np.where(mat == 10, MAT_IRIS, mat)).astype(np.float32)
            n_part = len(d[f"{part}__pos"])
            self.ranges[part] = (cursor, n_part)
            cursor += n_part
            parts.append(np.hstack([
                d[f"{part}__pos"], d[f"{part}__norm"], d[f"{part}__uv"], mat[:, None],
                d[f"{part}__tint"][:, None], d[f"{part}__j_idx"].astype(np.float32), d[f"{part}__j_w"],
            ]).astype("f4"))
        data = np.vstack(parts)
        self.boot_top = float(d["paint_boot_top"]) if "paint_boot_top" in files else 0.0
        self.chest_z = float(d["paint_chest_z"]) if "paint_chest_z" in files else 0.0
        self.face = tuple(float(v) for v in d["paint_face"]) if "paint_face" in files else (0.0, 0.0, 0.0, 1.3)
        self.n_verts = len(data)
        self.vbo = ctx.buffer(data.tobytes())
        fmt = "3f 3f 2f 1f 1f 4f 4f"
        self.vao = ctx.vertex_array(prog, [(self.vbo, fmt, "in_pos", "in_norm", "in_uv", "in_mat",
                                            "in_tint", "in_joints", "in_weights")])
        self.shadow_vao = ctx.vertex_array(shadow_prog, [(self.vbo, "3f 12x 8x 4x 4x 4f 4f", "in_pos",
                                                          "in_joints", "in_weights")])
        self.outline_vao = None
        if outline_prog is not None:
            self.outline_vao = ctx.vertex_array(outline_prog, [(self.vbo, "3f 3f 8x 4x 4x 4f 4f", "in_pos", "in_norm",
                                                                "in_joints", "in_weights")])


class _BuildCache(dict):
    """Build meshes load on first use (per-legend bodies are only read when that legend appears);
    an unknown or missing build falls back to the generic heavyweight."""

    def __init__(self, loader):
        super().__init__()
        self._loader = loader

    def get_or_load(self, b):
        path = MODELS_DIR / f"wrestler_{b}.npz"
        if path.exists():
            self[b] = self._loader(path)
            return self[b]
        return None

    def __missing__(self, b):
        got = self.get_or_load(b)
        if got is None:
            got = self["heavy"]
            self[b] = got
        return got


class WrestlingRenderer:
    def __init__(self, ctx: moderngl.Context, size=(1280, 720), samples: int = 4, shadow_size: int = 2048):
        self.ctx = ctx
        self.size = size
        self.out_size = tuple(size)     # WRC14.3: the window; size is the 3D scene's (smaller with max_render_h)
        self.max_render_h = 0           # 0: the scene renders at the window size
        self._crowd_all = None
        self.prog_actor = ctx.program(vertex_shader=ACTOR_VERT, fragment_shader=ACTOR_FRAG)
        self.prog_actor_sh = ctx.program(vertex_shader=ACTOR_SHADOW_VERT, fragment_shader=EMPTY_FRAG)
        self.prog_static = ctx.program(vertex_shader=STATIC_VERT, fragment_shader=STATIC_FRAG)
        self.prog_static_sh = ctx.program(vertex_shader=STATIC_SHADOW_VERT, fragment_shader=EMPTY_FRAG)

        self.prog_outline = ctx.program(vertex_shader=ACTOR_OUTLINE_VERT, fragment_shader=OUTLINE_FRAG)
        self.prog_sprite = ctx.program(vertex_shader=SPRITE_VERT, fragment_shader=SPRITE_FRAG)
        self._sprite_vbo = ctx.buffer(reserve=6 * 5 * 4)
        self._sprite_vao = ctx.vertex_array(self.prog_sprite, [(self._sprite_vbo, "3f 2f", "in_pos", "in_uv")])
        self._sprite_tex: dict = {}
        self._shadow_tex = None
        self.toon = 1.0               # illustrated style (0 = realistic)
        self.facet = 0.45             # squarer, faceted planes (0 = smooth)
        self.outline_in = 0.30        # ink line width (inches)
        self.builds = _BuildCache(lambda path: _BuildMesh(ctx, self.prog_actor, self.prog_actor_sh, path,
                                                          self.prog_outline))
        # Lazy-load procedural wrestler meshes on demand via _BuildCache.__missing__; only referee is always needed.
        self.builds.get_or_load("referee")

        self.prog_crowd = ctx.program(vertex_shader=CROWD_VERT, fragment_shader=CROWD_FRAG)
        self.prog_signs = ctx.program(vertex_shader=SIGN_VERT, fragment_shader=SIGN_FRAG)
        self.prog_trans = ctx.program(vertex_shader=TRANS_VERT, fragment_shader=TRANS_FRAG)
        self.prog_vfx = ctx.program(vertex_shader=VFX_VERT, fragment_shader=VFX_FRAG)
        self.prog_overlay = ctx.program(vertex_shader=OVERLAY_VERT, fragment_shader=OVERLAY_FRAG)
        self.prog_post = ctx.program(vertex_shader=POST_VERT, fragment_shader=POST_FRAG)
        vfx_corners = np.array([(0, 0), (1, 0), (1, 1), (0, 0), (1, 1), (0, 1)], dtype="f4")
        self._vfx_corner_vbo = ctx.buffer(vfx_corners.tobytes())
        self._vfx_inst_vbo = ctx.buffer(reserve=512 * 8 * 4, dynamic=True)
        self._vfx_vao = ctx.vertex_array(
            self.prog_vfx,
            [
                (self._vfx_corner_vbo, "2f", "in_corner"),
                (self._vfx_inst_vbo, "3f 1f 4f /i", "in_pos", "in_size", "in_col"),
            ],
        )
        self.hdr_bloom = True
        self.house_light = 0.80
        self._mat_impact_xy = (0.0, 0.0)
        self._mat_impact_depth = 0.0
        self._mat_impact_vel = 0.0
        self._mat_impact_rad = 36.0
        quad = np.array([(-1, -1), (1, -1), (1, 1), (-1, -1), (1, 1), (-1, 1)], dtype="f4")
        quad_buf = ctx.buffer(quad.tobytes())
        self._overlay_vao = ctx.vertex_array(self.prog_overlay, [(quad_buf, "2f", "in_pos")])
        self.prog_blit = ctx.program(vertex_shader=BLIT_VERT, fragment_shader=OVERLAY_FRAG)
        self._blit_vao = ctx.vertex_array(self.prog_blit, [(quad_buf, "2f", "in_pos")])
        self._post_vao = ctx.vertex_array(self.prog_post, [(quad_buf, "2f", "in_pos")])
        self._overlay_tex = None
        self.visual_style = "standard"
        self._init_world()

        # Skin detail texture
        import pygame
        surf = pygame.image.load(str(MODELS_DIR / "skin_detail.png"))
        surf = pygame.transform.flip(surf, False, True)
        self.skin_tex = ctx.texture(surf.get_size(), 4, pygame.image.tobytes(surf, "RGBA"))
        self.skin_tex.build_mipmaps()

        # Shadow map
        self.shadow_tex = ctx.depth_texture((shadow_size, shadow_size))
        self.shadow_tex.compare_func = "<="
        self.shadow_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.shadow_fbo = ctx.framebuffer(depth_attachment=self.shadow_tex)

        self.samples = samples
        self._alloc(size)

        self.key_dir = np.array((0.30, -0.45, 1.0))
        self.key_dir /= np.linalg.norm(self.key_dir)
        self.key_col = (1.02, 0.98, 0.92)
        self.clear_col = (0.02, 0.025, 0.03)

    def _static_vao(self, arrays, dynamic=False):
        data = self._static_data(arrays)
        vbo = self.ctx.buffer(data.tobytes(), dynamic=dynamic)
        vao = self.ctx.vertex_array(self.prog_static, [(vbo, "3f 3f 3f 2f 1f", "in_pos", "in_norm", "in_col",
                                                        "in_uv", "in_tex")])
        svao = self.ctx.vertex_array(self.prog_static_sh, [(vbo, "3f 12x 12x 8x 4x", "in_pos")])
        return vao, svao, vbo

    @staticmethod
    def _static_data(arrays):
        if len(arrays) == 3:
            pos, nrm, col = arrays
            uv = np.zeros((len(pos), 2), np.float32)
            tex = np.zeros((len(pos), 1), np.float32)
        else:
            pos, nrm, col, uv, tex = arrays
            tex = tex.reshape(-1, 1)
        return np.hstack([pos, nrm, col, uv, tex]).astype("f4")

    def _load_tex(self, name, flip=True, mipmaps=True):
        import pygame
        path = MODELS_DIR / name
        if not path.exists():
            surf = pygame.Surface((4, 4), pygame.SRCALPHA)
            surf.fill((255, 255, 255, 255))
        else:
            surf = pygame.image.load(str(path))
        if flip:
            surf = pygame.transform.flip(surf, False, True)
        tex = self.ctx.texture(surf.get_size(), 4, pygame.image.tobytes(surf, "RGBA"))
        if mipmaps:
            tex.build_mipmaps()
            tex.anisotropy = 8.0
        return tex

    def _trans_vao(self, arrays):
        data = self._static_data(arrays)
        vbo = self.ctx.buffer(data.tobytes())
        vao = self.ctx.vertex_array(self.prog_trans, [(vbo, "3f 3f 3f 2f 4x", "in_pos", "in_norm", "in_col",
                                                       "in_uv")])
        return vao, vbo

    def _init_world(self):
        ctx = self.ctx
        arena_npz = MODELS_DIR / "arena_classic.npz"
        if arena_npz.exists():
            d = np.load(arena_npz)
            world_arrays = arena.carve_entrance_aisle(d["pos"], d["norm"], d["col"], d["uv"], d["tex"])
            self._world = self._static_vao(ring_hardware.strip_old_corners(*world_arrays))
        else:  # procedural Phase 1 fallback
            ring = arena.build_ring().arrays()
            world = arena.build_arena().arrays()
            self._world = self._static_vao(tuple(np.concatenate([a, b]) for a, b in zip(ring, world)))
        self._ring_tex_cache = {}
        self.ring_theme = "wwf"
        self.tex_mat = None
        self.tex_apron = None
        self.tex_banner = None
        self.tex_tron = None
        self._tron_seen = None
        self._rope_colors = None
        self.ropes = Ropes()
        self.set_ring_theme("wwf")
        self._ropes = self._static_vao(self.ropes.triangles(colors=self._rope_colors), dynamic=True)
        # Match-type props (cage / hell in a cell / chamber / ladder / belt / table) + classic entrance aisle & ring hardware
        self._cage = self._static_vao(arena.build_cage().arrays())
        self._hiac = self._static_vao(arena.build_hell_in_a_cell().arrays())
        self._chamber = self._static_vao(arena.build_elimination_chamber().arrays())
        self._chamber_glass = self._trans_vao(arena.build_elimination_chamber_glass().arrays())
        self._entrance_set = self._static_vao(arena.build_entrance_set().arrays_tex())
        self._ring_hardware = self._static_vao(arena.build_ring_hardware().arrays())
        self._lighting_truss = self._static_vao(arena.build_lighting_truss().arrays())
        self._vol_beams = self._trans_vao(arena.build_volumetric_beams().arrays_tex())
        self._props_vbo_cap = 0
        self._props = None
        self._props_key = None
        self._props_n = 0
        self._ropes_dirty = False
        # Crowd + animated fan signs
        self.crowd_meta = crowd.load_meta(MODELS_DIR)
        self._crowd = None
        self.crowd_count = 0
        self._signs = None
        self.sign_count = 0
        if self.crowd_meta:
            self.crowd_atlas = self._load_tex(crowd.ATLAS_PNG, flip=False)
            self.crowd_mask = self._load_tex(crowd.MASK_PNG, flip=False)
            inst = crowd.instances(n_variants=self.crowd_meta["variants"])
            self.crowd_count = len(inst)
            corners = np.array([(0, 0), (1, 0), (1, 1), (0, 0), (1, 1), (0, 1)], dtype="f4")
            cbo = ctx.buffer(corners.tobytes())
            self._crowd_all = np.hstack((inst, crowd.outfits(inst)))
            self._crowd = self._crowd_vao(self._crowd_all)
            self.sign_tex = self._load_tex(crowd.SIGNS_PNG, flip=False)
            s_inst = crowd.sign_instances()
            self.sign_count = len(s_inst)
            if self.sign_count > 0:
                sibo = ctx.buffer(s_inst.astype("f4").tobytes())
                self._signs = ctx.vertex_array(self.prog_signs, [
                    (cbo, "2f", "in_corner"),
                    (sibo, "3f 3f 1f 2f/i", "in_base", "in_col", "in_phase", "in_size"),
                ])
        self.time = 0.0
        self.excite = 0.35

    def _crowd_vao(self, rows):
        corners = np.array([(0, 0), (1, 0), (1, 1), (0, 0), (1, 1), (0, 1)], dtype="f4")
        return self.ctx.vertex_array(self.prog_crowd, [
            (self.ctx.buffer(corners.tobytes()), "2f", "in_corner"),
            (self.ctx.buffer(rows.astype("f4").tobytes()), "3f 1f 1f 1f 1f 1f 3f 3f 3f 3f/i", "in_base", "in_facing",
             "in_variant", "in_phase", "in_scale", "in_mode", "in_shirt", "in_pants", "in_hair", "in_skin"),
        ])

    def set_tron(self, tron) -> None:
        """WRC34: put a render3d.titantron.Titantron's picture on the big screen (None: the promotion's
        banner). Uploaded only when it has a new one."""
        import pygame
        if tron is None:
            self.tex_tron = None
            self._tron_seen = None
            return
        if self._tron_seen == (id(tron), tron.version):
            return
        self._tron_seen = (id(tron), tron.version)
        data = pygame.image.tobytes(tron.surf, "RGB", True)
        if self.tex_tron is None:
            if getattr(self, "_tron_tex", None) is None:
                self._tron_tex = self.ctx.texture(tron.surf.get_size(), 3, data)
            self.tex_tron = self._tron_tex
        self.tex_tron.write(data)

    def set_ring_theme(self, theme_id: str | None) -> str:
        """Swap ring mat, apron, banner textures, and rope colors to one of the 6 promotion rings."""
        from render3d.ring_themes import get_ring_theme, ring_texture_names
        theme = get_ring_theme(theme_id)
        tid = theme["id"]
        if tid == self.ring_theme and self.tex_mat is not None:
            return tid
        cached = self._ring_tex_cache.get(tid)
        if cached is None:
            m_name, a_name, b_name = ring_texture_names(tid)
            tex_m = self._load_tex(m_name) or self._load_tex("tex_mat.png")
            tex_a = self._load_tex(a_name) or self._load_tex("tex_apron.png")
            tex_b = self._load_tex(b_name) or self._load_tex("tex_banner.png")
            cached = self._ring_tex_cache[tid] = (tex_m, tex_a, tex_b)
        self.tex_mat, self.tex_apron, self.tex_banner = cached
        self._rope_colors = theme.get("rope_colors")
        old = getattr(self, "_corners", None)
        self._corners = self._static_vao(ring_hardware.corners(theme))     # WRC43: posts, turnbuckles, pads
        for o in old or ():
            o.release()
        logo = self._ring_tex_cache.get(tid + ":logo")
        if logo is None:
            logo = self._ring_tex_cache[tid + ":logo"] = self._pad_logo(theme)
        self.tex_logo = logo
        self._ropes_dirty = True
        self.ring_theme = tid
        return tid

    def _pad_logo(self, theme):
        """The promotion's logo, centred in a square, for the turnbuckle pads."""
        import pygame
        from render3d.ring_themes import RING_LOGOS_DIR
        sq = pygame.Surface((256, 256), pygame.SRCALPHA)
        path = RING_LOGOS_DIR / str(theme.get("logo", ""))
        if path.is_file():
            im = pygame.image.load(str(path))
            box = im.get_bounding_rect()
            im = im.subsurface(box)
            k = 236.0 / max(box.size)
            im = pygame.transform.smoothscale(im, (max(1, int(box.w * k)), max(1, int(box.h * k))))
            sq.blit(im, ((256 - im.get_width()) // 2, (256 - im.get_height()) // 2))
        tex = self.ctx.texture((256, 256), 4, pygame.image.tobytes(sq, "RGBA", True))
        tex.build_mipmaps()
        tex.anisotropy = 4.0
        return tex

    def set_visual_style(self, style_id: str) -> str:
        key = str(style_id or "standard").strip().lower()
        self.visual_style = key if key in VISUAL_STYLES else "standard"
        return self.visual_style

    def cycle_visual_style(self) -> str:
        if self.visual_style in VISUAL_STYLE_ORDER:
            idx = (VISUAL_STYLE_ORDER.index(self.visual_style) + 1) % len(VISUAL_STYLE_ORDER)
            self.visual_style = VISUAL_STYLE_ORDER[idx]
        else:
            self.visual_style = VISUAL_STYLE_ORDER[0]
        return self.visual_style

    @property
    def visual_style_label(self) -> str:
        return str(VISUAL_STYLES.get(self.visual_style, VISUAL_STYLES["standard"])["label"])

    def _alloc(self, size):
        for attr in ("msaa_fbo", "resolve_fbo", "post_fbo", "color_tex", "post_tex", "_msaa_col", "_msaa_dep"):
            obj = getattr(self, attr, None)
            if obj is not None:
                try:
                    obj.release()
                except Exception:
                    pass
        self.size = size
        # AAA-3: HDR RGBA16F render targets with graceful fallback to 8-bit on older drivers
        try:
            self._msaa_col = self.ctx.renderbuffer(size, 4, samples=self.samples, dtype="f2")
            self._msaa_dep = self.ctx.depth_renderbuffer(size, samples=self.samples)
            self.msaa_fbo = self.ctx.framebuffer(color_attachments=[self._msaa_col], depth_attachment=self._msaa_dep)
            self.color_tex = self.ctx.texture(size, 4, dtype="f2")
            self.resolve_fbo = self.ctx.framebuffer(color_attachments=[self.color_tex])
            self.hdr_active = True
        except Exception:
            self._msaa_col = self.ctx.renderbuffer(size, 4, samples=self.samples)
            self._msaa_dep = self.ctx.depth_renderbuffer(size, samples=self.samples)
            self.msaa_fbo = self.ctx.framebuffer(color_attachments=[self._msaa_col], depth_attachment=self._msaa_dep)
            self.color_tex = self.ctx.texture(size, 4)
            self.resolve_fbo = self.ctx.framebuffer(color_attachments=[self.color_tex])
            self.hdr_active = False
        self.post_tex = self.ctx.texture(size, 4)
        self.post_fbo = self.ctx.framebuffer(color_attachments=[self.post_tex])

    def resize(self, size):
        self.out_size = tuple(size)
        want = self._scene_size(size)
        if tuple(want) != tuple(self.size):
            self._alloc(tuple(want))

    def _scene_size(self, size) -> tuple:
        w, h = int(size[0]), int(size[1])
        cap = int(self.max_render_h or 0)
        if cap and h > cap:
            return (max(1, round(w * cap / h)), cap)
        return (w, h)

    def set_max_render_height(self, h: int) -> None:
        """WRC14.3 LOW preset: draw the 3D scene at most h pixels tall, stretched to the window."""
        self.max_render_h = int(h or 0)
        self.resize(self.out_size)

    def set_crowd_density(self, frac: float) -> None:
        """WRC14.3 LOW preset: draw a share of the crowd (front rows stay full, the back thins out)."""
        if self._crowd is None:
            return
        inst = self._crowd_all
        frac = max(0.1, min(1.0, float(frac)))
        if frac < 0.999:
            import numpy as _np
            rng = _np.random.default_rng(11)
            z = inst[:, 2]
            back = z > (z.min() + 0.35 * (z.max() - z.min()))       # rows behind the first third
            keep = ~back | (rng.random(len(inst)) < (frac - 0.35) / 0.65)
            inst = inst[keep]
        self._crowd = self._crowd_vao(inst)
        self.crowd_count = len(inst)
        self.crowd_density = frac

    def solve(self, actor: Actor):
        bm = self.builds[actor.look.build]
        mats, _ = bm.solver.solve(actor.joints)
        return mats

    def _light_vp(self, center):
        L = self.key_dir
        eye = np.asarray(center, float) + L * 2000.0
        up = (0.0, 1.0, 0.0) if abs(L[2]) > 0.95 else (0.0, 0.0, 1.0)
        view = look_at(eye, center, up)
        half = arena.RING_HALF + arena.APRON_OUT + 60.0
        return ortho(half, half, 100.0, 4000.0) @ view

    def _draw_parts(self, bm, look, shadow: bool = False, outline: bool = False) -> None:
        wanted = ["body", "boots", "head_details"]
        if not look.bald:
            parts = HAIR_PARTS.get(look.hair_style, ("hair_short",))
            if parts and any(p not in bm.ranges for p in parts):
                parts = ("hair_short", "hair_long") if look.hair_style != "short" else ("hair_short",)
            wanted.extend(parts)
        vao = bm.shadow_vao if shadow else (bm.outline_vao if outline else bm.vao)
        if outline:
            wanted = [w for w in wanted if w != "head_details"]
        for part in wanted:
            rng = bm.ranges.get(part)
            if rng and rng[1] > 0:
                vao.render(moderngl.TRIANGLES, vertices=rng[1], first=rng[0])

    def _set_actor_uniforms(self, prog, actor: Actor, dq_r, dq_d):
        prog["u_model"].write(_gl(model_matrix(actor)))
        prog["u_dq_real"].write(dq_r.astype("f4").tobytes())
        prog["u_dq_dual"].write(dq_d.astype("f4").tobytes())

    def trigger_mat_impact(self, x: float, y: float, strength: float = 2.6, radius: float = 42.0) -> None:
        """AAA-3: Trigger a damped spring depression in the ring canvas under a slam/dive landing."""
        self._mat_impact_xy = (float(x), float(y))
        self._mat_impact_depth = max(self._mat_impact_depth, min(5.5, float(strength)))
        self._mat_impact_vel = 14.0
        self._mat_impact_rad = max(18.0, float(radius))

    def reset_world(self) -> None:
        """WRC8.4: a new match: still ropes, a flat canvas and the crowd clock back at zero (so a
        match's frames don't depend on what was drawn before it)."""
        from render3d.ropes import Ropes
        self.ropes = Ropes()
        self._ropes_dirty = True
        self._mat_impact_depth = self._mat_impact_vel = 0.0
        self.time = 0.0

    def update(self, dt: float) -> None:
        """Advance world animation (ropes, canvas spring bounce, crowd clock). Call at the sim tick rate."""
        self.ropes.update(dt)
        if abs(self._mat_impact_depth) > 1e-3 or abs(self._mat_impact_vel) > 1e-3:
            acc = -260.0 * self._mat_impact_depth - 14.0 * self._mat_impact_vel
            self._mat_impact_vel += acc * dt
            self._mat_impact_depth += self._mat_impact_vel * dt
            if abs(self._mat_impact_depth) < 1e-3 and abs(self._mat_impact_vel) < 0.05:
                self._mat_impact_depth = 0.0
                self._mat_impact_vel = 0.0
        self.time += dt

    def _props_vao(self, props):
        """Dynamic triangle buffer for ladders / belts / announce desk / weapons this frame (cached when unchanged)."""
        if not props:
            self._props_key = None
            self._props_n = 0
            return 0
        key = tuple(props)
        if key == self._props_key and self._props is not None:
            return self._props_n
        parts = []
        for pr in props:
            kind = pr[0]
            if kind == "ladder":
                parts.append(arena.build_ladder(*pr[1:]).arrays())
            elif kind == "belt":
                parts.append(arena.build_belt(*pr[1:]).arrays())
            elif kind == "table":
                parts.append(arena.build_table(*pr[1:]).arrays())
            elif kind == "announce_desk":
                parts.append(arena.build_announce_desk(*pr[1:]).arrays())
            elif kind == "weapon":
                parts.append(arena.build_weapon(pr[1], pr[2:5], pr[5:8], pr[8:11]).arrays())
        if not parts:
            self._props_key = key
            self._props_n = 0
            return 0
        arrs = tuple(np.concatenate([p[i] for p in parts]) for i in range(3))
        data = self._static_data(arrs)
        if self._props is None or data.nbytes > self._props_vbo_cap:
            self._props_vbo_cap = max(data.nbytes, 65536)
            vbo = self.ctx.buffer(reserve=self._props_vbo_cap, dynamic=True)
            vao = self.ctx.vertex_array(self.prog_static, [(vbo, "3f 3f 3f 2f 1f", "in_pos", "in_norm", "in_col",
                                                            "in_uv", "in_tex")])
            svao = self.ctx.vertex_array(self.prog_static_sh, [(vbo, "3f 12x 12x 8x 4x", "in_pos")])
            self._props = (vao, svao, vbo)
        self._props[2].write(data.tobytes())
        self._props_key = key
        self._props_n = len(data)
        return self._props_n

    def _tex_for(self, surf):
        """GL texture for a pygame surface (cached; sprite frames are long-lived cached surfaces)."""
        import pygame
        key = id(surf)
        hit = self._sprite_tex.get(key)
        if hit is not None and hit[0] is surf:
            return hit[1]
        img = pygame.transform.flip(surf.convert_alpha() if pygame.display.get_init() and pygame.display.get_surface()
                                    else surf, False, True)
        tex = self.ctx.texture(img.get_size(), 4, pygame.image.tobytes(img, "RGBA"))
        tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
        tex.repeat_x = tex.repeat_y = False
        if len(self._sprite_tex) > 1500:
            for k in list(self._sprite_tex)[:500]:
                self._sprite_tex.pop(k)[1].release()
        self._sprite_tex[key] = (surf, tex)
        return tex

    def _shadow_texture(self):
        if self._shadow_tex is None:
            n = 64
            yy, xx = np.mgrid[0:n, 0:n]
            d = np.sqrt(((xx - n / 2 + 0.5) / (n / 2)) ** 2 + ((yy - n / 2 + 0.5) / (n / 2)) ** 2)
            a = np.clip(1.0 - d, 0.0, 1.0) ** 1.4
            rgba = np.zeros((n, n, 4), dtype=np.uint8)
            rgba[..., 3] = (a * 255).astype(np.uint8)
            self._shadow_tex = self.ctx.texture((n, n), 4, rgba.tobytes())
        return self._shadow_tex

    def _draw_quad(self, corners, tex, tint=(1.0, 1.0, 1.0, 1.0), cutout=0.5, flip_u=False, v0=0.0, v1=1.0):
        (p0, p1, p2, p3) = corners          # bottom-left, bottom-right, top-right, top-left
        u0, u1 = (1.0, 0.0) if flip_u else (0.0, 1.0)
        data = np.array([*p0, u0, v0, *p1, u1, v0, *p2, u1, v1,
                         *p0, u0, v0, *p2, u1, v1, *p3, u0, v1], dtype="f4")
        self._sprite_vbo.write(data.tobytes())
        tex.use(location=5)
        ps = self.prog_sprite
        ps["u_tex"].value = 5
        ps["u_tint"].value = tuple(float(c) for c in tint)
        ps["u_cutout"].value = float(cutout)
        self._sprite_vao.render(moderngl.TRIANGLES, vertices=6)

    def _draw_sprites(self, cam, vp, sprites):
        """Screen-aligned billboards standing at their feet (depth-tested against the ring) plus a
        soft contact shadow on the floor under each."""
        if not sprites:
            return
        ctx = self.ctx
        az = math.radians(cam.azimuth_deg)
        el = math.radians(cam.elevation_deg)
        right = np.array((-math.sin(az), math.cos(az), 0.0))
        back = np.array((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        up = cross3(back, right)
        up /= vlen(up)
        self.prog_sprite["u_vp"].write(_gl(vp))
        ctx.enable(moderngl.BLEND)
        ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        # shadows first (no depth write), then sprites far-to-near
        ctx.depth_mask = False
        st = self._shadow_texture()
        for sp in sprites:
            fx, fy, fz = sp["foot"]
            hw, hd = sp.get("shadow", (14.0, 8.0))
            z = sp.get("floor_z", fz) + 0.25
            c = [(fx - hw, fy - hd, z), (fx + hw, fy - hd, z), (fx + hw, fy + hd, z), (fx - hw, fy + hd, z)]
            self._draw_quad(c, st, (0.0, 0.0, 0.0, 0.42), cutout=0.0)
        ctx.depth_mask = True
        order = sorted((s for s in sprites if not s.get("shadow_only")),
                       key=lambda s: float(np.dot(np.asarray(s["foot"]), back)))
        # Depth fit (ortho, so moving a point along the view ray never changes where it lands on
        # screen): above the mat a sprite is a VERTICAL card standing at its feet (the depth of a
        # standing body, so far ropes / posts stay behind it); whatever would dip below the mat lies
        # flat on the mat toward the camera (lying bodies and landings no longer vanish into it).
        ce, se = math.cos(el), max(1e-3, math.sin(el))
        zup = np.array((0.0, 0.0, 1.0))
        lift = 1.2
        for i, sp in enumerate(order):
            surf = sp["surf"]
            tex = self._tex_for(surf)
            w_px, h_px = surf.get_size()
            ipp = sp["in_per_px"]
            foot = np.asarray(sp["foot"], dtype=float) + back * (0.8 * i)   # painter order breaks ties
            ax = sp["anchor_px"]                       # anchor x in pixels from the left (unflipped)
            if sp.get("flip"):
                ax = w_px - ax
            lx, rx = -ax * ipp, (w_px - ax) * ipp
            u_bot = -sp.get("anchor_drop_px", 0.0) * ipp
            u_top = u_bot + h_px * ipp
            floor = float(sp.get("floor_z", foot[2])) + lift

            def pt(x, u):
                vert = foot + right * x + zup * (u / ce)
                if vert[2] >= floor - 1e-6:
                    return vert
                # same screen point, on the mat plane
                base = foot + right * x + up * u
                return base + back * ((floor - base[2]) / se)
            u_split = min(u_top, max(u_bot, (floor - foot[2]) * ce))
            tint = sp.get("tint", (1.0, 1.0, 1.0, 1.0))
            flip = bool(sp.get("flip"))
            span = max(1e-6, u_top - u_bot)
            for ua, ub in ((u_bot, u_split), (u_split, u_top)):
                if ub - ua < 1e-6:
                    continue
                c = [tuple(pt(lx, ua)), tuple(pt(rx, ua)), tuple(pt(rx, ub)), tuple(pt(lx, ub))]
                self._draw_quad(c, tex, tint, cutout=0.5, flip_u=flip,
                                v0=(ua - u_bot) / span, v1=(ub - u_bot) / span)
        ctx.disable(moderngl.BLEND)

    @staticmethod
    def cage_cuts(cam: Camera, actors, live=None) -> list:
        """WRC8.1: where to cut the cage away: one cylinder along the line of sight through each
        wrestler (actors in the figure fallback, or live rig items whose foot point is world
        inches), 100 in across, fully clear to 62 in. The camera target if there are none."""
        pts = [(float(a.x), float(a.y), arena.MAT_H + float(a.z) + 34.0) for a in actors
               if getattr(getattr(a, "look", None), "build", "") != "referee"]
        for it in live or ():
            if it.get("legend") != "referee" and it.get("foot") is not None:
                fx, fy, fz = (float(v) for v in it["foot"][:3])
                pts.append((fx, fy, fz + 34.0))
        if not pts:
            t = cam.target
            pts = [(float(t[0]), float(t[1]), float(t[2]))]
        return [(x, y, z, 100.0) for x, y, z in pts[:12]]

    def render(self, cam: Camera, actors: list[Actor], target=None, draw_world: bool = True,
               clear=None, cage: bool = False, props=None, sprites=None, live=None):
        """Draw a frame (see _render_frame). With a scaled scene (LOW preset) a frame for the window
        is drawn at the scene size and stretched onto the target."""
        if target is not None and tuple(self.size) != tuple(self.out_size):
            self._render_frame(cam, actors, None, draw_world, clear, cage, props, sprites, live)
            target.use()
            self.ctx.viewport = (0, 0) + tuple(self.out_size)
            self.ctx.disable(moderngl.DEPTH_TEST)
            self.ctx.disable(moderngl.BLEND)
            self.post_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
            self.post_tex.use(location=6)
            self.prog_blit["u_tex"].value = 6
            self._blit_vao.render(moderngl.TRIANGLES)
            self.ctx.enable(moderngl.DEPTH_TEST)
            return
        return self._render_frame(cam, actors, target, draw_world, clear, cage, props, sprites, live)

    def _render_frame(self, cam: Camera, actors: list[Actor], target=None, draw_world: bool = True,
                      clear=None, cage: bool = False, props=None, sprites=None, live=None):
        """Draw a frame. target: a moderngl.Framebuffer (default: the resolved colour texture).
        draw_world=False draws only the actors (used to bake crowd sprites); clear overrides the
        RGBA clear colour (alpha 0 for a transparent background)."""
        ctx = self.ctx
        aspect = self.size[0] / self.size[1]
        vp, to_cam = camera_matrices(cam, aspect)
        # AAA-3: Shadow frustum tracks camera target softly so ringside brawls cast crisp shadows too
        sh_cx = max(-110.0, min(110.0, float(cam.target[0]) * 0.35))
        sh_cy = max(-110.0, min(110.0, float(cam.target[1]) * 0.35))
        light_vp = self._light_vp((sh_cx, sh_cy, arena.MAT_H))

        solved = []
        for a in actors:
            mats = self.solve(a)
            r, d, _scale = skin_mats_to_dual_quats(mats)
            solved.append((a, r, d))

        # 1. Shadow pass
        self.shadow_fbo.use()
        self.shadow_fbo.clear(depth=1.0)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.CULL_FACE)
        self.prog_static_sh["u_light_vp"].write(_gl(light_vp))
        if draw_world:
            if live:
                from render3d import rope_contact
                rope_contact.collide(self.ropes, live)            # WRC45: against the bodies as they are drawn
            moving = self.ropes.energy() > 1e-3
            if moving or self._ropes_dirty:
                self._ropes[2].write(self.ropes.vertex_data(self._rope_colors))
                self._ropes_dirty = moving   # one more rebuild after settling to land at rest
            self._world[1].render(moderngl.TRIANGLES)
            self._ring_hardware[1].render(moderngl.TRIANGLES)
            self._corners[1].render(moderngl.TRIANGLES)
            self._entrance_set[1].render(moderngl.TRIANGLES)
            self._ropes[1].render(moderngl.TRIANGLES)
            n_props = self._props_vao(props)
            if n_props:
                self._props[1].render(moderngl.TRIANGLES, vertices=n_props)
            if cage == "hiac":
                self._hiac[1].render(moderngl.TRIANGLES)
            elif cage == "chamber":
                self._chamber[1].render(moderngl.TRIANGLES)
            elif cage:
                self._cage[1].render(moderngl.TRIANGLES)
        if live:
            if getattr(self, "_live", None) is None:
                from render3d.live_rig import LiveDrawer
                self._live = LiveDrawer(ctx)
            self._live.draw_shadow(light_vp, live)
        self.prog_actor_sh["u_light_vp"].write(_gl(light_vp))
        for a, r, d in solved:
            self._set_actor_uniforms(self.prog_actor_sh, a, r, d)
            self._draw_parts(self.builds[a.look.build], a.look, shadow=True)

        # 2. Main pass
        self.msaa_fbo.use()
        ctx.viewport = (0, 0) + tuple(self.size)
        cc = clear if clear is not None else (*self.clear_col, 1.0)
        self.msaa_fbo.clear(*cc, depth=1.0)
        self.shadow_tex.use(location=0)
        self.skin_tex.use(location=1)
        for prog in (self.prog_static, self.prog_actor):
            prog["u_vp"].write(_gl(vp))
            prog["u_light_vp"].write(_gl(light_vp))
            prog["u_shadow_map"].value = 0
            prog["u_cam_dir"].value = tuple(float(v) for v in to_cam)
            prog["u_key_dir"].value = tuple(float(v) for v in self.key_dir)
            prog["u_key_col"].value = self.key_col
        if draw_world:
            ps = self.prog_static
            ps["u_spot_r"].value = RS.BARRICADE_DIST
            ps["u_mat_impact"].value = (
                float(self._mat_impact_xy[0]), float(self._mat_impact_xy[1]),
                float(self._mat_impact_depth), float(self._mat_impact_rad),
            )
            self.tex_mat.use(location=2)
            self.tex_apron.use(location=3)
            self.tex_banner.use(location=4)
            ps["u_tex_mat"].value = 2
            ps["u_tex_apron"].value = 3
            ps["u_tex_banner"].value = 4
            self.tex_logo.use(location=9)
            ps["u_tex_logo"].value = 9
            ps["u_tex_tron"].value = 7
            ps["u_tron_on"].value = 1.0 if self.tex_tron is not None else 0.0
            if self.tex_tron is not None:
                self.tex_tron.use(location=7)
            self._world[0].render(moderngl.TRIANGLES)
            self._ring_hardware[0].render(moderngl.TRIANGLES)
            self._corners[0].render(moderngl.TRIANGLES)
            self._entrance_set[0].render(moderngl.TRIANGLES)
            self._lighting_truss[0].render(moderngl.TRIANGLES)
            self._ropes[0].render(moderngl.TRIANGLES)
            if n_props:
                self._props[0].render(moderngl.TRIANGLES, vertices=n_props)
            if cage and getattr(self, "cage_in_view", True):
                cuts = self.cage_cuts(cam, actors, live)
                ps["u_ncut"].value = len(cuts)
                ps["u_cuts"].write(np.array(cuts + [(0.0, 0.0, 0.0, 1.0)] * (12 - len(cuts)), dtype="f4").tobytes())
                ps["u_cut_on"].value = 1.0 if CAGE_CUTAWAY else 0.0
                if cage == "hiac":
                    self._hiac[0].render(moderngl.TRIANGLES)
                elif cage == "chamber":
                    self._chamber[0].render(moderngl.TRIANGLES)
                else:
                    self._cage[0].render(moderngl.TRIANGLES)
                ps["u_cut_on"].value = 0.0
            if self._crowd is not None:
                self._draw_crowd(cam, vp, to_cam)
            if self._signs is not None and self.sign_count > 0:
                self._draw_signs(cam, vp, to_cam)

        pa = self.prog_actor
        pa["u_skin_detail"].value = 1
        for a, r, d in solved:
            look = a.look
            cols = np.full((N_MATS, 3), 0.5, dtype="f4")
            pbr = np.tile(np.array((0.6, 0.04, 0.0), dtype="f4"), (N_MATS, 1))
            for mid, v in _PBR.items():
                pbr[mid] = v
            cols[MAT_SKIN] = look.skin
            cols[MAT_TRUNKS] = look.trunks
            cols[MAT_BOOTS] = look.boots
            cols[MAT_KNEEPADS] = look.kneepads
            cols[MAT_TAPE] = (0.92, 0.92, 0.90)
            cols[MAT_HAIR] = look.hair
            cols[MAT_SHIRT] = look.shirt
            cols[MAT_SOLE] = look.sole
            cols[MAT_TRIM] = look.trim
            cols[MAT_PAINT_A] = look.paint_a
            cols[MAT_PAINT_B] = look.paint_b
            cols[MAT_TAPE] = (0.92, 0.92, 0.90)
            if look.band is not None:
                cols[MAT_TAPE] = look.band
            elif not look.tape:
                cols[MAT_TAPE] = look.skin
            cols[MAT_HEAD_A] = look.head_a
            cols[MAT_HEAD_B] = look.head_b
            cols[MAT_GEAR] = look.elbow_pad if look.elbow_pad is not None else (look.armbands or (0.1, 0.1, 0.1))
            cols[MAT_SCLERA] = (0.86, 0.84, 0.80)
            cols[MAT_IRIS] = (0.10, 0.07, 0.05)
            pa["u_mat_col"].write(cols.tobytes())
            pa["u_mat_pbr"].write(pbr.tobytes())
            pa["u_sweat"].value = float(a.extra.get("sweat", 0.15))
            bm = self.builds[look.build]
            pa["u_outfit"].value = 1 if bm.is_ref else 0
            pa["u_shoulder"].value = bm.shoulder
            pa["u_stripes"].value = 1 if look.stripes else 0
            pa["u_hair"].value = bm.hair
            bald = look.bald or look.hair_style in ("bald", "horseshoe")
            pa["u_hair_on"].value = 0 if bald else 1
            pa["u_facepaint"].value = FACE_PAINTS.index(look.face_paint) if look.face_paint in FACE_PAINTS else 0
            pa["u_attire"].value = {"trunks": 0, "tights": 1, "singlet": 2, "singlet_tights": 3}.get(look.attire, 0)
            pa["u_headwear"].value = 1 if look.headwear == "bandana" else 0
            pa["u_elbow_pad"].value = 1 if look.elbow_pad is not None else 0
            pa["u_armbands"].value = 1 if look.armbands is not None else 0
            pa["u_elbow_r"].value = bm.elbow_r
            pa["u_shoulder_r"].value = bm.shoulder_r
            pa["u_toon"].value = float(self.toon)
            pa["u_tattoo"].value = 1 if look.tattoo == "tribal_l" else 0
            pa["u_facet"].value = float(self.facet)
            pa["u_boot_top"].value = bm.boot_top
            pa["u_chest_z"].value = bm.chest_z
            pa["u_face"].value = bm.face
            pa["u_facial"].value = FACIAL_HAIR.index(look.facial_hair) if look.facial_hair in FACIAL_HAIR else 0
            if bm.is_ref:
                pa["u_ref"].value = bm.ref
            else:
                pa["u_trunk"].value = bm.trunk
                pa["u_knee_l"].value = bm.knee_l
                pa["u_knee_r"].value = bm.knee_r
            self._set_actor_uniforms(pa, a, r, d)
            self._draw_parts(bm, look)

        # 2a. Live characters (skinned image-to-3D models, render3d.live_rig), then sprite wrestlers
        #     (billboards in the 3D ring; entries with "shadow_only" just lay a contact shadow)
        style_cfg = VISUAL_STYLES.get(self.visual_style, VISUAL_STYLES["standard"])
        if live:
            if getattr(self, "_live", None) is None:
                from render3d.live_rig import LiveDrawer
                self._live = LiveDrawer(ctx)
            self._live.draw(vp, cam, live, light_vp=light_vp, shadow_tex=self.shadow_tex, key_dir=self.key_dir,
                            style=style_cfg)
        if sprites:
            self._draw_sprites(cam, vp, sprites)
        if draw_world:
            self._draw_vfx(cam, vp, to_cam)
            if cage == "chamber" and getattr(self, "cage_in_view", True):
                cuts_gl = self.cage_cuts(cam, actors, live) if CAGE_CUTAWAY else None
                self._draw_trans(self._chamber_glass[0], vp, to_cam, alpha=0.22, beam=False, cuts=cuts_gl)
            self._draw_trans(self._vol_beams[0], vp, to_cam, alpha=0.055, beam=True)

        # 2b. Ink outlines (inverted hull): back faces pushed out along the normals, drawn dark.
        if self.outline_in > 0.0 and solved:
            po = self.prog_outline
            po["u_vp"].write(_gl(vp))
            po["u_col"].value = OUTLINE_COL
            ctx.enable(moderngl.CULL_FACE)
            ctx.cull_face = "front"
            for a, r, d in solved:
                bm = self.builds[a.look.build]
                if bm.outline_vao is None:
                    continue
                po["u_width"].value = float(self.outline_in) / max(0.5, a.look.scale)
                self._set_actor_uniforms(po, a, r, d)
                self._draw_parts(bm, a.look, outline=True)
            ctx.cull_face = "back"
            ctx.disable(moderngl.CULL_FACE)

        # 3. Resolve (+ HDR bloom / post-processing pass)
        use_post = (self.visual_style != "standard" or (self.hdr_bloom and draw_world))
        if not use_post or not draw_world:
            ctx.copy_framebuffer(target or self.post_fbo, self.msaa_fbo)
        else:
            ctx.copy_framebuffer(self.resolve_fbo, self.msaa_fbo)
            dest = target if target is not None else self.post_fbo
            dest.use()
            ctx.viewport = (0, 0) + tuple(self.size)
            ctx.disable(moderngl.DEPTH_TEST)
            ctx.disable(moderngl.BLEND)
            px_h = float(style_cfg.get("pixel_h", 0.0))
            self.color_tex.filter = (
                (moderngl.NEAREST, moderngl.NEAREST) if px_h > 1.0 else (moderngl.LINEAR, moderngl.LINEAR)
            )
            self.color_tex.use(location=6)
            pp = self.prog_post
            pp["u_tex"].value = 6
            pp["u_res"].value = (float(self.size[0]), float(self.size[1]))
            pp["u_pixel_h"].value = px_h
            pp["u_scanline"].value = float(style_cfg.get("scanline", 0.0))
            pp["u_quant"].value = float(style_cfg.get("quant", 0.0))
            pp["u_sat"].value = float(style_cfg.get("post_sat", 1.0))
            pp["u_contrast"].value = float(style_cfg.get("post_contrast", 1.0))
            pp["u_vignette"].value = float(style_cfg.get("vignette", 0.0))
            pp["u_bloom"].value = 0.28 if self.hdr_bloom else 0.0
            self._post_vao.render(moderngl.TRIANGLES)
            ctx.enable(moderngl.DEPTH_TEST)

    def _draw_vfx(self, cam, vp, to_cam) -> None:
        """AAA-3: Render depth-tested 3D particles (sweat, dust, wood splinters, stage pyro) in MSAA pass."""
        try:
            from render3d.impact_vfx import global_vfx
            rows = global_vfx().gpu_particle_rows()
        except Exception:
            return
        n = len(rows)
        if n <= 0:
            return
        if n > 512:
            rows = rows[:512]
            n = 512
        self._vfx_inst_vbo.write(rows.tobytes())
        f = -np.asarray(to_cam, float)
        right = cross3(f, (0.0, 0.0, 1.0))
        rn = vlen(right) or 1.0
        right /= rn
        up = cross3(right, f)
        pv = self.prog_vfx
        pv["u_vp"].write(_gl(vp))
        pv["u_right"].value = tuple(float(v) for v in right)
        pv["u_up"].value = tuple(float(v) for v in up)
        ctx = self.ctx
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.enable(moderngl.BLEND)
        ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        ctx.depth_mask = False
        self._vfx_vao.render(moderngl.TRIANGLES, vertices=6, instances=n)
        ctx.depth_mask = True
        ctx.disable(moderngl.BLEND)

    def _draw_crowd(self, cam, vp, to_cam):
        m = self.crowd_meta
        pc = self.prog_crowd
        f = -np.asarray(to_cam, float)
        right = cross3(f, (0.0, 0.0, 1.0))
        right /= vlen(right)
        up = cross3(right, f)
        pc["u_vp"].write(_gl(vp))
        pc["u_right"].value = tuple(float(v) for v in right)
        pc["u_up"].value = tuple(float(v) for v in up)
        pc["u_view_face"].value = math.radians(cam.azimuth_deg)
        pc["u_time"].value = self.time
        pc["u_tv"].value = _tv_uniform(cam)
        pc["u_excite"].value = float(self.excite)
        try:
            import accessibility as _ACC
            pc["u_flashes"].value = float(_ACC.flash_mult())
        except Exception:
            pc["u_flashes"].value = 1.0
        pc["u_pop"].value = tuple(float(v) for v in getattr(self, "pop", (0.0, 0.0, 0.0)))
        pc["u_cell_in"].value = tuple(m["cell_in"])
        pc["u_origin_v"].value = m["origin_v"]
        pc["u_yaws"].value = float(m["yaws"])
        pc["u_poses"].value = float(m["poses"])
        pc["u_grid"].value = (float(m["poses_across"]), float(m["columns"]), float(m["rows"]))
        pc["u_house"].value = float(getattr(self, "house_light", 0.80))
        self.crowd_atlas.use(location=5)
        pc["u_atlas"].value = 5
        self.crowd_mask.use(location=8)
        pc["u_who"].value = 8
        self._crowd.render(moderngl.TRIANGLES, instances=self.crowd_count)

    def _draw_signs(self, cam, vp, to_cam) -> None:
        """WRC19.2: Draw animated fan posterboard signs waving in the crowd risers."""
        ps = self.prog_signs
        f = -np.asarray(to_cam, float)
        right = cross3(f, (0.0, 0.0, 1.0))
        rn = vlen(right) or 1.0
        right /= rn
        up = cross3(right, f)
        ps["u_vp"].write(_gl(vp))
        ps["u_right"].value = tuple(float(v) for v in right)
        ps["u_up"].value = tuple(float(v) for v in up)
        ps["u_time"].value = float(self.time)
        ps["u_tv"].value = _tv_uniform(cam)
        ps["u_excite"].value = float(self.excite)
        ps["u_house"].value = float(getattr(self, "house_light", 0.80))
        self.sign_tex.use(location=8)
        ps["u_signs"].value = 8
        ps["u_sign_grid"].value = (float(crowd.SIGNS_ACROSS), float(math.ceil(len(crowd.SIGNS) / crowd.SIGNS_ACROSS)))
        self._signs.render(moderngl.TRIANGLES, instances=self.sign_count)

    def _draw_trans(self, vao, vp, to_cam, *, alpha: float, beam: bool, cuts=None) -> None:
        """WRC19.1/WRC19.2: Draw translucent geometry (Chamber plexiglass pods or volumetric beams)."""
        pt = self.prog_trans
        pt["u_vp"].write(_gl(vp))
        pt["u_cam_dir"].value = tuple(float(v) for v in to_cam)
        pt["u_alpha"].value = float(alpha)
        pt["u_beam"].value = 1.0 if beam else 0.0
        if cuts and not beam:
            pt["u_ncut"].value = len(cuts)
            pt["u_cuts"].write(np.array(cuts + [(0.0, 0.0, 0.0, 1.0)] * (12 - len(cuts)), dtype="f4").tobytes())
            pt["u_cut_on"].value = 1.0
        else:
            pt["u_cut_on"].value = 0.0
        ctx = self.ctx
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.enable(moderngl.BLEND)
        if beam:
            ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE
        else:
            ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        ctx.depth_mask = False
        vao.render(moderngl.TRIANGLES)
        ctx.depth_mask = True
        ctx.disable(moderngl.BLEND)

    def draw_overlay(self, surface, target=None) -> None:
        """Alpha-blend a pygame RGBA surface (same size as the frame) over the finished frame:
        broadcast overlays such as count numbers. Call after render()."""
        import pygame
        size = surface.get_size()
        # WRC14.1: upload the surface's own pixels (no 2.3 ms RGBA conversion per frame at 720p); a 32-bit
        # ARGB surface is B,G,R,A in memory, which the texture swizzles back
        bgra = (surface.get_bitsize() == 32 and surface.get_masks() == (0xFF0000, 0xFF00, 0xFF, 0xFF000000)
                and surface.get_pitch() == size[0] * 4)
        if self._overlay_tex is None or self._overlay_tex.size != size:
            self._overlay_tex = self.ctx.texture(size, 4)
            self._overlay_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        if bgra:
            self._overlay_tex.swizzle = "BGRA"
            self._overlay_tex.write(surface.get_view("1"))
        else:
            self._overlay_tex.swizzle = "RGBA"
            self._overlay_tex.write(pygame.image.tobytes(surface, "RGBA"))
        fbo = target or self.post_fbo
        fbo.use()
        self.ctx.viewport = (0, 0) + tuple(self.size if target is None else self.out_size)
        self.ctx.disable(moderngl.DEPTH_TEST)
        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        self._overlay_tex.use(location=6)
        self.prog_overlay["u_tex"].value = 6
        self._overlay_vao.render(moderngl.TRIANGLES)
        self.ctx.disable(moderngl.BLEND)
        self.ctx.enable(moderngl.DEPTH_TEST)

    def read_pixels(self, components: int = 3) -> bytes:
        return self.post_fbo.read(components=components)
