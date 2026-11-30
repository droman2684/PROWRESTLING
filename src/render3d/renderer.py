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
from dataclasses import dataclass, field
from pathlib import Path

import moderngl
import numpy as np

from render3d import arena, crowd
from render3d import ring_spec as RS
from render3d.ropes import Ropes
from render3d.rig_solver import N_BONES, RuntimeRigSolver, skin_mats_to_dual_quats

ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = ROOT / "assets" / "models3d"
BUILDS = ("cruiser", "heavy", "super", "referee")
N_MATS = 18

# Material slots (see tools/blender3d/export_wrestlers.py GEAR + head detail remap below)
MAT_SHIRT, MAT_TRUNKS, MAT_KNEEPADS, MAT_BOOTS, MAT_SKIN = 0, 1, 2, 3, 4
MAT_TAPE, MAT_SOLE, MAT_HAIR, MAT_SCLERA, MAT_IRIS = 6, 10, 11, 13, 14

# (roughness, f0, sheen) per material
_PBR = {
    MAT_SHIRT: (0.80, 0.03, 0.6), MAT_TRUNKS: (0.38, 0.06, 0.0), MAT_KNEEPADS: (0.45, 0.05, 0.0),
    MAT_BOOTS: (0.30, 0.07, 0.0), MAT_SKIN: (0.46, 0.035, 0.0), MAT_TAPE: (0.85, 0.03, 0.3),
    MAT_SOLE: (0.70, 0.03, 0.0), MAT_HAIR: (0.65, 0.04, 0.0), MAT_SCLERA: (0.25, 0.04, 0.0),
    MAT_IRIS: (0.20, 0.05, 0.0),
}

SKIN_TONES = ((0.93, 0.76, 0.62), (0.82, 0.62, 0.47), (0.62, 0.43, 0.30), (0.40, 0.27, 0.18))


@dataclass
class Look:
    """Per-wrestler appearance (colours are sRGB 0..1)."""
    build: str = "heavy"
    skin: tuple = SKIN_TONES[1]
    trunks: tuple = (0.06, 0.06, 0.07)
    boots: tuple = (0.06, 0.06, 0.07)
    kneepads: tuple = (0.06, 0.06, 0.07)
    tape: tuple = (0.92, 0.92, 0.90)
    hair: tuple = (0.07, 0.05, 0.04)
    shirt: tuple = (0.95, 0.95, 0.95)
    sole: tuple = (0.05, 0.05, 0.05)
    bald: bool = False
    stripes: bool = True              # referee shirt stripes (fans: plain shirts)
    scale: float = 1.0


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


@dataclass
class Camera:
    target: tuple = (0.0, 0.0, arena.MAT_H + 30.0)
    azimuth_deg: float = -62.0        # direction the camera sits, measured from +x (ccw)
    elevation_deg: float = 40.0
    half_height: float = 150.0        # ortho half-height in inches (zoom)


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
uniform vec4 u_ref;          // shirt bottom z, collar z, sleeve end |x|, trousers |x| limit
uniform vec2 u_shoulder;     // rest-pose shoulder (|x|, z), for sleeve stripes
uniform int u_stripes;
""" + _LIGHT_FN + """
float above(float v, float edge) {
    float w = max(fwidth(v), 1e-4);
    return smoothstep(edge - w, edge + w, v);
}
vec3 g_alb; float g_rough; float g_f0; float g_sheen; float g_skin;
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
    vec3 V = normalize(u_cam_dir);
    if (dot(N, V) < -0.2) N = -N;
    vec3 L = normalize(u_key_dir);
    float tint = clamp(v_tint, 0.05, 1.2);
    g_alb = pow(u_mat_col[mid], vec3(2.2)) * tint;
    g_rough = u_mat_pbr[mid].x; g_f0 = u_mat_pbr[mid].y; g_sheen = u_mat_pbr[mid].z;
    g_skin = (mid == 4) ? 1.0 : 0.0;
    float sss = 0.0;
    if (mid == 4) {
        vec4 sd = texture(u_skin_detail, v_uv);
        g_alb = mix(g_alb, g_alb * vec3(1.16, 0.74, 0.68) + vec3(0.05, 0.008, 0.006), sd.r * 0.55);
        g_alb *= clamp(0.70 + sd.g * 0.60, 0.55, 1.10);
        sss = 0.35 + 0.65 * sd.b;
        g_rough = mix(g_rough, 0.30, u_sweat);       // sweat sheen builds over a match
        vec3 r = v_rest;
        float ax = abs(r.x);
        if (u_hair_on == 1) {
            float t = smoothstep(u_hair.z - 0.5, u_hair.z + 1.5, r.y);
            float line = mix(u_hair.y, u_hair.x, t);
            float ear = (ax > 2.9 && r.y > u_hair.z - 0.6 && r.y < u_hair.z + 2.9) ? 1.0 : 0.0;
            float hz = r.z > u_hair.y - 3.0 ? above(r.z, line + ear * 1.6) : 0.0;
            layer(11, hz, 1.0);
        }
        if (u_outfit == 0) {
            float in_x = 1.0 - above(ax, u_trunk.z);
            float tr = above(r.z, u_trunk.x) * (1.0 - above(r.z, u_trunk.y)) * in_x;
            float band = above(r.z, u_trunk.y - 0.9);
            layer(1, tr, mix(1.0, 0.70, band));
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
    vec3 diff_skin = u_key_col * mix(ndl * mix(0.22, 1.0, sh), wrap, 0.5) + vec3(0.22, 0.06, 0.03) * term * sss;
    vec3 diff = mix(diff_hard, diff_skin, skin_w);
    float hemi = 0.5 + 0.5 * N.z;
    vec3 amb = mix(vec3(0.10, 0.12, 0.16), vec3(0.30, 0.31, 0.34), hemi);
    float ndv = max(dot(N, V), 0.0);
    vec3 rim = vec3(0.30, 0.32, 0.38) * pow(1.0 - ndv, 3.0) * (0.4 + 0.6 * hemi) * mix(0.4, 0.6, skin_w);
    vec3 spec = u_key_col * ggx(N, V, L, g_rough, g_f0) * ndl * sh;
    vec3 sheen = g_alb * pow(1.0 - ndv, 4.0) * 0.08 * g_sheen;
    vec3 col = g_alb * (amb + diff * 1.15) + spec + rim + sheen;
    frag = vec4(tonemap(col), 1.0);
}
"""

STATIC_VERT = """
#version 330
in vec3 in_pos; in vec3 in_norm; in vec3 in_col; in vec2 in_uv; in float in_tex;
out vec3 v_world; out vec3 v_norm; out vec3 v_col; out vec4 v_shadow; out vec2 v_uv; out float v_tex;
uniform mat4 u_vp; uniform mat4 u_light_vp;
void main() {
    v_world = in_pos; v_norm = in_norm; v_col = in_col; v_uv = in_uv; v_tex = in_tex;
    v_shadow = u_light_vp * vec4(in_pos, 1.0);
    gl_Position = u_vp * vec4(in_pos, 1.0);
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
""" + _LIGHT_FN + """
void main() {
    vec3 N = normalize(v_norm);
    vec3 V = normalize(u_cam_dir);
    if (dot(N, V) < 0.0) N = -N;
    vec3 L = normalize(u_key_dir);
    vec3 base = v_col;
    int t = int(v_tex + 0.5);
    float glow = 0.0;
    if (t == 1) base *= texture(u_tex_mat, v_uv).rgb;
    else if (t == 2) base *= texture(u_tex_apron, v_uv).rgb;
    else if (t == 3) { base *= texture(u_tex_banner, v_uv).rgb; glow = 0.55; }
    vec3 albedo = pow(base, vec3(2.2));
    float ndl = max(dot(N, L), 0.0);
    float sh = shadow_at(v_shadow, ndl);
    // Ring lighting pools on the ring; the crowd sits in a dimmer house light.
    float r = length(v_world.xy);
    float pool = mix(0.30, 1.0, 1.0 - smoothstep(u_spot_r * 0.75, u_spot_r * 1.6, r));
    vec3 diff = u_key_col * ndl * mix(0.30, 1.0, sh) * pool;
    float hemi = 0.5 + 0.5 * N.z;
    vec3 amb = mix(vec3(0.06, 0.07, 0.09), vec3(0.22, 0.23, 0.26), hemi) * mix(0.75, 1.0, pool);
    vec3 spec = u_key_col * ggx(N, V, L, 0.55, 0.04) * ndl * sh * pool * 0.5;
    frag = vec4(tonemap(albedo * (amb + diff * 1.1 + glow) + spec), 1.0);
}
"""

CROWD_VERT = """
#version 330
in vec2 in_corner;
in vec3 in_base; in float in_facing; in float in_variant; in float in_phase; in float in_scale; in float in_mode;
out vec2 v_uv;
uniform mat4 u_vp;
uniform vec3 u_right; uniform vec3 u_up;
uniform float u_view_face;   // facing angle that looks straight at the camera
uniform float u_time; uniform float u_excite;
uniform vec2 u_cell_in; uniform float u_origin_v;
uniform float u_yaws; uniform float u_poses; uniform float u_rows;
void main() {
    float step_a = 6.28318530718 / u_yaws;
    float rel = in_facing - u_view_face;
    float k = mod(floor(rel / step_a + 0.5), u_yaws);
    float pose_i = 0.0;
    float bob = 0.0;
    if (in_mode > 0.5) {
        pose_i = 2.0;
        bob = abs(sin(u_time * 3.1 + in_phase)) * 1.6 * (0.4 + u_excite);
    } else {
        float clap_rate = 2.4 + fract(in_phase * 7.13) * 1.6;
        float active = step(1.0 - (0.25 + 0.6 * u_excite), fract(in_phase * 3.7));
        pose_i = (active > 0.5 && sin(u_time * clap_rate * 6.28318 + in_phase) > 0.0) ? 1.0 : 0.0;
        if (u_excite > 0.85 && fract(in_phase * 5.3) < (u_excite - 0.85) * 4.0) { pose_i = 2.0; }
    }
    float row = in_variant * u_poses + pose_i;
    vec3 p = in_base + vec3(0.0, 0.0, bob)
           + u_right * (in_corner.x - 0.5) * u_cell_in.x * in_scale
           + u_up * (in_corner.y - u_origin_v) * u_cell_in.y * in_scale;
    v_uv = vec2((k + in_corner.x) / u_yaws, (row + 1.0 - in_corner.y) / u_rows);
    gl_Position = u_vp * vec4(p, 1.0);
}
"""

CROWD_FRAG = """
#version 330
in vec2 v_uv;
out vec4 frag;
uniform sampler2D u_atlas;
uniform float u_house;       // house-light level for the seats
void main() {
    vec4 c = texture(u_atlas, v_uv);
    if (c.a < 0.5) discard;
    frag = vec4(c.rgb * u_house, 1.0);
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
    f /= np.linalg.norm(f)
    s = np.cross(f, up)
    s /= np.linalg.norm(s)
    u = np.cross(s, f)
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


def camera_matrices(cam: Camera, aspect: float):
    az, el = math.radians(cam.azimuth_deg), math.radians(cam.elevation_deg)
    to_cam = np.array((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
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
    def __init__(self, ctx, prog, shadow_prog, path: Path):
        d = np.load(path, allow_pickle=False)
        names = [str(x) for x in d["joint_names"]]
        self.solver = RuntimeRigSolver({n: d["joint_pos"][i] for i, n in enumerate(names)})
        self.height_in = float(d["height_in"])
        parts = []
        self.shoulder = (float(abs(d["joint_pos"][names.index("l-shoulder")][0])) - 0.6,
                         float(d["joint_pos"][names.index("l-shoulder")][2]))
        self.is_ref = str(d["build"]) == "referee"
        files = set(d.files)
        self.hair = tuple(float(v) for v in d["paint_hair"]) if "paint_hair" in files else (999.0, 999.0, 0.0)
        self.trunk = tuple(float(v) for v in d["paint_trunk"]) if "paint_trunk" in files else (0.0, 0.0, 0.0)
        self.knee_l = tuple(float(v) for v in d["paint_knee_l"]) if "paint_knee_l" in files else (0.0, 0.0, -99.0)
        self.knee_r = tuple(float(v) for v in d["paint_knee_r"]) if "paint_knee_r" in files else (0.0, 0.0, -99.0)
        self.ref = tuple(float(v) for v in d["paint_ref"]) if "paint_ref" in files else (0.0, 0.0, 0.0, 0.0)
        part_names = [str(x) for x in d["part_names"]]
        for part in ("body", "boots", "head_details"):
            if part not in part_names:
                continue
            mat = d[f"{part}__mat"].astype(np.float32)
            if part == "head_details":
                # Eyes were authored on stripe/belt slots; move them off the tape/sole slots.
                mat = np.where(mat == 6, MAT_SCLERA, np.where(mat == 10, MAT_IRIS, mat)).astype(np.float32)
            parts.append(np.hstack([
                d[f"{part}__pos"], d[f"{part}__norm"], d[f"{part}__uv"], mat[:, None],
                d[f"{part}__tint"][:, None], d[f"{part}__j_idx"].astype(np.float32), d[f"{part}__j_w"],
            ]).astype("f4"))
        data = np.vstack(parts)
        self.n_verts = len(data)
        self.vbo = ctx.buffer(data.tobytes())
        fmt = "3f 3f 2f 1f 1f 4f 4f"
        self.vao = ctx.vertex_array(prog, [(self.vbo, fmt, "in_pos", "in_norm", "in_uv", "in_mat",
                                            "in_tint", "in_joints", "in_weights")])
        self.shadow_vao = ctx.vertex_array(shadow_prog, [(self.vbo, "3f 12x 8x 4x 4x 4f 4f", "in_pos",
                                                          "in_joints", "in_weights")])


class WrestlingRenderer:
    def __init__(self, ctx: moderngl.Context, size=(1280, 720), samples: int = 4, shadow_size: int = 2048):
        self.ctx = ctx
        self.size = size
        self.prog_actor = ctx.program(vertex_shader=ACTOR_VERT, fragment_shader=ACTOR_FRAG)
        self.prog_actor_sh = ctx.program(vertex_shader=ACTOR_SHADOW_VERT, fragment_shader=EMPTY_FRAG)
        self.prog_static = ctx.program(vertex_shader=STATIC_VERT, fragment_shader=STATIC_FRAG)
        self.prog_static_sh = ctx.program(vertex_shader=STATIC_SHADOW_VERT, fragment_shader=EMPTY_FRAG)

        self.builds = {b: _BuildMesh(ctx, self.prog_actor, self.prog_actor_sh, MODELS_DIR / f"wrestler_{b}.npz")
                       for b in BUILDS if (MODELS_DIR / f"wrestler_{b}.npz").exists()}

        self.prog_crowd = ctx.program(vertex_shader=CROWD_VERT, fragment_shader=CROWD_FRAG)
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
        self.key_col = (1.05, 1.02, 0.97)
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

    def _init_world(self):
        ctx = self.ctx
        arena_npz = MODELS_DIR / "arena_classic.npz"
        if arena_npz.exists():
            d = np.load(arena_npz)
            self._world = self._static_vao((d["pos"], d["norm"], d["col"], d["uv"], d["tex"]))
        else:  # procedural Phase 1 fallback
            ring = arena.build_ring().arrays()
            world = arena.build_arena().arrays()
            self._world = self._static_vao(tuple(np.concatenate([a, b]) for a, b in zip(ring, world)))
        self.tex_mat = self._load_tex("tex_mat.png")
        self.tex_apron = self._load_tex("tex_apron.png")
        self.tex_banner = self._load_tex("tex_banner.png")
        self.ropes = Ropes()
        self._ropes = self._static_vao(self.ropes.triangles(), dynamic=True)
        self._ropes_dirty = False
        # Crowd
        self.crowd_meta = crowd.load_meta(MODELS_DIR)
        self._crowd = None
        self.crowd_count = 0
        if self.crowd_meta:
            self.crowd_atlas = self._load_tex(crowd.ATLAS_PNG, flip=False)
            inst = crowd.instances(n_variants=self.crowd_meta["variants"])
            self.crowd_count = len(inst)
            corners = np.array([(0, 0), (1, 0), (1, 1), (0, 0), (1, 1), (0, 1)], dtype="f4")
            cbo = ctx.buffer(corners.tobytes())
            ibo = ctx.buffer(inst.astype("f4").tobytes())
            self._crowd = ctx.vertex_array(self.prog_crowd, [
                (cbo, "2f", "in_corner"),
                (ibo, "3f 1f 1f 1f 1f 1f/i", "in_base", "in_facing", "in_variant", "in_phase", "in_scale",
                 "in_mode"),
            ])
        self.time = 0.0
        self.excite = 0.35

    def _alloc(self, size):
        self.size = size
        self.msaa_fbo = self.ctx.framebuffer(
            color_attachments=[self.ctx.renderbuffer(size, 4, samples=self.samples)],
            depth_attachment=self.ctx.depth_renderbuffer(size, samples=self.samples))
        self.color_tex = self.ctx.texture(size, 4)
        self.resolve_fbo = self.ctx.framebuffer(color_attachments=[self.color_tex])

    def resize(self, size):
        if tuple(size) != tuple(self.size):
            self._alloc(tuple(size))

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

    def _set_actor_uniforms(self, prog, actor: Actor, dq_r, dq_d):
        prog["u_model"].write(_gl(model_matrix(actor)))
        prog["u_dq_real"].write(dq_r.astype("f4").tobytes())
        prog["u_dq_dual"].write(dq_d.astype("f4").tobytes())

    def update(self, dt: float) -> None:
        """Advance world animation (ropes, crowd clock). Call at the sim tick rate."""
        self.ropes.update(dt)
        self.time += dt

    def render(self, cam: Camera, actors: list[Actor], target=None, draw_world: bool = True,
               clear=None):
        """Draw a frame. target: a moderngl.Framebuffer (default: the resolved colour texture).
        draw_world=False draws only the actors (used to bake crowd sprites); clear overrides the
        RGBA clear colour (alpha 0 for a transparent background)."""
        ctx = self.ctx
        aspect = self.size[0] / self.size[1]
        vp, to_cam = camera_matrices(cam, aspect)
        light_vp = self._light_vp((0.0, 0.0, arena.MAT_H))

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
            moving = self.ropes.energy() > 1e-3
            if moving or self._ropes_dirty:
                self._ropes[2].write(self._static_data(self.ropes.triangles()))
                self._ropes_dirty = moving   # one more rebuild after settling to land at rest
            self._world[1].render(moderngl.TRIANGLES)
            self._ropes[1].render(moderngl.TRIANGLES)
        self.prog_actor_sh["u_light_vp"].write(_gl(light_vp))
        for a, r, d in solved:
            self._set_actor_uniforms(self.prog_actor_sh, a, r, d)
            self.builds[a.look.build].shadow_vao.render(moderngl.TRIANGLES)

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
            self.tex_mat.use(location=2)
            self.tex_apron.use(location=3)
            self.tex_banner.use(location=4)
            ps["u_tex_mat"].value = 2
            ps["u_tex_apron"].value = 3
            ps["u_tex_banner"].value = 4
            self._world[0].render(moderngl.TRIANGLES)
            self._ropes[0].render(moderngl.TRIANGLES)
            if self._crowd is not None:
                self._draw_crowd(cam, vp, to_cam)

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
            cols[MAT_TAPE] = look.tape
            cols[MAT_HAIR] = look.hair
            cols[MAT_SHIRT] = look.shirt
            cols[MAT_SOLE] = look.sole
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
            pa["u_hair_on"].value = 0 if look.bald else 1
            if bm.is_ref:
                pa["u_ref"].value = bm.ref
            else:
                pa["u_trunk"].value = bm.trunk
                pa["u_knee_l"].value = bm.knee_l
                pa["u_knee_r"].value = bm.knee_r
            self._set_actor_uniforms(pa, a, r, d)
            self.builds[look.build].vao.render(moderngl.TRIANGLES)

        # 3. Resolve
        ctx.copy_framebuffer(target or self.resolve_fbo, self.msaa_fbo)

    def _draw_crowd(self, cam, vp, to_cam):
        m = self.crowd_meta
        pc = self.prog_crowd
        f = -np.asarray(to_cam, float)
        right = np.cross(f, (0.0, 0.0, 1.0))
        right /= np.linalg.norm(right)
        up = np.cross(right, f)
        pc["u_vp"].write(_gl(vp))
        pc["u_right"].value = tuple(float(v) for v in right)
        pc["u_up"].value = tuple(float(v) for v in up)
        pc["u_view_face"].value = math.radians(cam.azimuth_deg)
        pc["u_time"].value = self.time
        pc["u_excite"].value = float(self.excite)
        pc["u_cell_in"].value = tuple(m["cell_in"])
        pc["u_origin_v"].value = m["origin_v"]
        pc["u_yaws"].value = float(m["yaws"])
        pc["u_poses"].value = float(m["poses"])
        pc["u_rows"].value = float(m["variants"] * m["poses"])
        pc["u_house"].value = 0.80
        self.crowd_atlas.use(location=5)
        pc["u_atlas"].value = 5
        self._crowd.render(moderngl.TRIANGLES, instances=self.crowd_count)

    def read_pixels(self, components: int = 3) -> bytes:
        return self.resolve_fbo.read(components=components)
