"""Bake the crowd sprite atlas from the wrestlers' own bodies in street clothes (render3d.crowd FANS and poses).

    .venv\\Scripts\\python tools\\bake_crowd_atlas.py [--sheet out.png]

Each cell is one person x pose x yaw at 3x size, brought down. The trunks and boots are covered: a T-shirt or
sweatshirt hangs off the shoulders, trousers and trainers below, a folding chair behind. Writes:
  assets/models3d/crowd_atlas.png   the light on them; cloth and hair in grey, faces in colour
  assets/models3d/crowd_mask.png    which part is shirt, trousers, hair, skin (R, G, B, A), half size
  assets/models3d/crowd_atlas.json  the layout the crowd shader needs
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import moderngl  # noqa: E402
import numpy as np  # noqa: E402
import pygame  # noqa: E402

from render3d import crowd  # noqa: E402
from render3d.live_rig import _CLOSING, get_live_rig, tex_path  # noqa: E402
from render3d.renderer import MODELS_DIR, _gl  # noqa: E402

SS = 3
POSES_ACROSS = 3
SLIM = 0.88                    # wrestlers are wider than people

VS = """
#version 330
""" + _CLOSING + """
in vec3 in_pos; in vec3 in_norm; in vec2 in_uv; in vec4 in_bi; in vec4 in_bw; in float in_ao;
in vec3 in_half; in vec3 in_fist; in vec3 in_nhalf; in vec3 in_nfist; in float in_fch; in vec4 in_part; in float in_puff;
in vec3 in_soft;
uniform mat4 u_vp; uniform mat4 u_bones[32]; uniform vec3 u_scale; uniform float u_fist; uniform vec3 u_shift;
out vec3 v_n; out vec2 v_uv; out float v_ao; out vec4 v_part; out vec3 v_rest; out vec3 v_p;
void main() {
    float f = in_fch > 0.5 ? u_fist : 0.0;
    float cloth = clamp(in_part.x + in_part.y, 0.0, 1.0);
    vec3 n0 = normalize(mix(in_norm + closing(f, in_nhalf - in_norm, in_nfist - in_norm), in_soft, 0.75 * cloth));
    vec3 p0 = in_pos + closing(f, in_half, in_fist) + in_soft * in_puff;
    mat4 S = u_bones[int(in_bi.x)] * in_bw.x + u_bones[int(in_bi.y)] * in_bw.y
           + u_bones[int(in_bi.z)] * in_bw.z + u_bones[int(in_bi.w)] * in_bw.w;
    vec3 p = (S * vec4(p0, 1.0)).xyz * u_scale + u_shift;
    v_n = mat3(S) * n0; v_uv = in_uv; v_ao = in_ao; v_part = in_part; v_rest = in_pos; v_p = p;
    gl_Position = u_vp * vec4(p, 1.0);
}
"""
# lit from the ring in front of the fan (+y) and the rig above it, a little from behind
LIGHT = """
vec3 light(vec3 n, float ao) {
    float front = max(dot(n, normalize(vec3(0.10, 0.72, 0.62))), 0.0), top = max(dot(n, vec3(0.0, 0.10, 0.99)), 0.0);
    float back = max(dot(n, normalize(vec3(-0.3, -0.75, 0.45))), 0.0);
    return (vec3(0.30, 0.31, 0.35) * (0.72 + 0.28 * n.z) + vec3(1.0, 0.96, 0.90) * 0.72 * front
            + vec3(0.95, 0.97, 1.0) * 0.20 * top + vec3(0.62, 0.72, 0.95) * 0.20 * back) * ao;
}
"""
FS = """
#version 330
""" + LIGHT + """
in vec3 v_n; in vec2 v_uv; in float v_ao; in vec4 v_part; in vec3 v_rest; in vec3 v_p;
layout(location = 0) out vec4 o_col;
layout(location = 1) out vec4 o_mask;
uniform sampler2D u_tex; uniform vec3 u_skin; uniform vec3 u_print; uniform vec3 u_chest; uniform vec3 u_cam;
uniform float u_hair_lum;
void main() {
    vec3 n = normalize(v_n);
    if (dot(n, u_cam) < 0.0) n = -n;
    vec3 t = pow(texture(u_tex, v_uv).rgb, vec3(2.2));
    vec4 pt = v_part;
    float cloth = max(pt.x, pt.y);
    // folds: long soft creases, across the shirt and down the trousers
    vec3 q = v_rest;
    float a = sin(q.z * 0.95 + 2.1 * sin(q.x * 0.42 + 0.7) + q.y * 0.5), b = sin(q.x * 1.5 + q.z * 0.42 + 1.6 * sin(q.z * 0.33));
    n = normalize(n + cloth * (0.13 * a * vec3(0.25, 0.1, 1.0) + 0.11 * b * vec3(1.0, 0.2, 0.15)));
    float ao = mix(0.55, 1.0, smoothstep(0.0, 0.9, v_ao));
    float lum = dot(t, vec3(0.299, 0.587, 0.114));
    // hair in the atlas is grey: its strands, not its colour
    float hair = pt.z;
    if (hair > 0.0) {
        // the face is redder and lighter than what grows round it
        float sl = dot(u_skin, vec3(0.299, 0.587, 0.114)), hl = min(u_hair_lum, sl * 0.55);
        float skinny = smoothstep(mix(hl, sl, 0.18), mix(hl, sl, 0.42), lum)
                     * smoothstep(1.05, 1.20, t.r / max(t.g, 0.002)) * (1.0 - smoothstep(3.2, 4.6, t.r / max(t.b, 0.002)));
        hair *= 1.0 - skinny;
    }
    float bare = pt.w * (1.0 - hair);
    vec3 c = t;
    c = mix(c, vec3(clamp(lum / max(u_hair_lum, 0.004), 0.35, 1.6) * 0.50), hair);
    c = mix(c, vec3(0.25) * (0.94 + 0.05 * a * b), cloth);        // a quarter: the shader makes it up, and a seam shows grey, not white
    // a print across the chest
    vec2 d = (q.xz - u_chest.xy);
    float front = step(0.0, dot(normalize(v_rest - vec3(v_rest.x, u_chest.z, v_rest.z) + 1e-4), vec3(0.0, u_print.z, 0.0)));
    float ink = 0.0;
    if (u_print.x > 0.5 && u_print.x < 1.5)
        ink = step(abs(d.x), 4.6) * (step(abs(d.y), 1.3) + step(abs(d.y + 2.4), 0.4));
    else if (u_print.x > 1.5) ink = step(abs(d.y - 1.4), 0.7) + step(abs(d.y + 1.0), 0.7);     // two hoops
    ink = clamp(ink, 0.0, 1.0) * front * step(0.5, pt.x);
    vec3 L = light(n, ao);
    vec3 V = u_cam, H = normalize(normalize(vec3(0.10, 0.72, 0.62)) + V);
    float sp = pow(max(dot(n, H), 0.0), 26.0) * (0.10 * bare + 0.16 * hair) * ao;
    vec3 col = mix(c, vec3(0.80, 0.79, 0.74), ink) * L + vec3(sp);
    o_col = vec4(pow(clamp(col, 0.0, 1.0), vec3(1.0 / 2.2)), 1.0);
    o_mask = vec4(pt.x * (1.0 - ink), pt.y, hair, bare);
}
"""
VS_CHAIR = """
#version 330
in vec3 in_pos; in vec3 in_norm; uniform mat4 u_vp; out vec3 v_n;
void main() { v_n = in_norm; gl_Position = u_vp * vec4(in_pos, 1.0); }
"""
FS_CHAIR = """
#version 330
""" + LIGHT + """
in vec3 v_n; layout(location = 0) out vec4 o_col; layout(location = 1) out vec4 o_mask;
void main() { o_col = vec4(pow(vec3(0.075, 0.078, 0.088) * light(normalize(v_n), 1.0) * 1.5, vec3(1.0 / 2.2)), 1.0); o_mask = vec4(0.0); }
"""


def _ramp(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def chair() -> np.ndarray:
    """A folding chair behind the origin, the sitter facing +y: (pos, normal) triangles."""
    out = []

    def box(c, s, tilt=0.0):
        c, s = np.asarray(c, float), np.asarray(s, float) / 2
        ct, st = math.cos(tilt), math.sin(tilt)
        R = np.array(((1, 0, 0), (0, ct, -st), (0, st, ct)))
        for ax in range(3):
            for sg in (-1, 1):
                n = np.zeros(3)
                n[ax] = sg
                u, v = np.roll(np.eye(3), ax + 1, 0)[0], None
                u = np.eye(3)[(ax + 1) % 3]
                v = np.eye(3)[(ax + 2) % 3]
                q = [n * s + (i * u + j * v) * s for i, j in ((-1, -1), (1, -1), (1, 1), (-1, -1), (1, 1), (-1, 1))]
                out.extend(np.concatenate((c + R @ p, R @ n)) for p in q)
    h = crowd.SEAT_H
    box((0, -9.0, h - 1.0), (17.5, 16.0, 1.3))
    box((0, -18.4, h + 13.0), (17.0, 1.0, 7.5), 0.12)
    for x in (-8.6, 8.6):
        box((x, -18.0, h + 7.0), (1.1, 1.1, 24.0), 0.12)
        box((x, -9.0, h / 2), (1.1, 1.1, h + 4.0), 0.55)
        box((x, -9.0, h / 2), (1.1, 1.1, h + 4.0), -0.55)
    return np.asarray(out, dtype="f4")


class Fan:
    """One person's mesh, with what each point of it wears."""

    def __init__(self, ctx, prog, legend, height, sleeve, print_):
        self.rig = rig = get_live_rig(legend)
        v, idx = rig.drawn_mesh()
        self.k = height / rig.height
        pos, nrm, uv, bi, bw = v[:, :3], v[:, 3:6], v[:, 6:8], v[:, 8:12].astype(int), v[:, 12:16]
        n = len(v)
        W = np.zeros((n, len(rig.names)), "f4")
        for j in range(4):
            np.add.at(W, (np.arange(n), bi[:, j]), bw[:, j])
        w = lambda *names: W[:, [rig.idx[x] for x in names if x in rig.idx]].sum(1)
        at = lambda nm: (rig.A @ rig.rest[rig.idx[nm]])[:3, 3]
        head = w("Head", "HeadTop_End", "headfront")
        neck = w("Neck")
        z, hz = pos[:, 2], at("Hips")[2]
        hair_fall = np.clip(v[:, 17], 0.0, 1.0) * (v[:, 18] < 0.5)            # long hair over the shoulders
        up = np.maximum(_ramp(0.45, 0.7, head + 0.75 * neck), _ramp(0.1, 0.3, hair_fall))
        up = np.where(z > at("Head")[2], np.maximum(up, _ramp(0.2, 0.5, head)), up)
        arm = np.zeros(n)                                                      # bare arm
        sides = (("Left", 1), ("Right", 2))
        for s, _c in sides:
            sh, el, wr = at(s + "Arm"), at(s + "ForeArm"), at(s + "Hand")
            d = (el - sh) / np.linalg.norm(el - sh)
            t = ((pos - sh) @ d) / np.linalg.norm(el - sh)
            d2 = (wr - el) / np.linalg.norm(wr - el)
            t2 = ((pos - el) @ d2) / np.linalg.norm(wr - el)
            on = _ramp(0.4, 0.6, w(s + "Arm", s + "ForeArm", s + "Hand"))
            if sleeve > 0.5:
                bare = _ramp(0.86, 0.90, t2) * _ramp(0.3, 0.6, w(s + "ForeArm", s + "Hand"))
            else:
                bare = np.maximum(_ramp(0.62, 0.66, t), _ramp(0.5, 0.7, w(s + "ForeArm", s + "Hand")))
            arm = np.maximum(arm, on * bare)
        legs = w("LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase", "Hips")
        ankle = min(at("LeftFoot")[2], at("RightFoot")[2])
        shoe = _ramp(0.4, 0.6, w("LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase")) * (1.0 - _ramp(ankle - 0.6, ankle + 0.4, z))
        pants = (1.0 - _ramp(hz - 2.2, hz - 1.6, z)) * _ramp(0.3, 0.6, legs) * (1.0 - up) * (1.0 - arm) * (1.0 - shoe)
        shirt = np.clip(1.0 - up - arm - pants - shoe, 0.0, 1.0)
        # what he is really like under it doesn't show: smooth the shape's normals over neighbours
        _, ids = np.unique(np.round(pos * 200).astype(np.int64), axis=0, return_inverse=True)
        ids = ids.reshape(-1)
        m = ids.max() + 1
        tri = ids[idx.astype(int)].reshape(-1, 3)
        by = lambda x: np.stack([np.bincount(ids, x[:, j], m) for j in range(3)], 1) / np.bincount(ids, minlength=m)[:, None]
        P, N = by(pos), by(nrm)
        for _ in range(14):
            acc, cnt = np.zeros_like(N), np.zeros(m)
            for i in range(3):
                for j in range(3):
                    acc += np.stack([np.bincount(tri[:, i], N[tri[:, j], c], m) for c in range(3)], 1)
                cnt += np.bincount(tri[:, i], minlength=m) * 3
            N = acc / np.maximum(cnt, 1)[:, None]
            N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        del P
        soft = N[ids]
        waist = np.exp(-((z - (hz + 5.0)) / 6.0) ** 2)
        puff = shirt * (0.55 + 0.9 * waist) + pants * (0.55 + 0.5 * _ramp(hz - 10, hz - 28, z)) + shoe * 0.1
        # tape, gloves and boots: skin and trainers of one colour, taken from the man's own face
        surf = pygame.image.load(str(tex_path(legend)))
        px = pygame.surfarray.array3d(surf)
        uvi = np.stack((np.clip(uv[:, 0] % 1.0 * px.shape[0], 0, px.shape[0] - 1), np.clip((1.0 - uv[:, 1] % 1.0) * px.shape[1], 0, px.shape[1] - 1)), 1).astype(int)
        col = (px[uvi[:, 0], uvi[:, 1]] / 255.0) ** 2.2
        fw = at("LeftToeBase") - at("LeftFoot")
        self.front = 1.0 if fw[1] > 0 else -1.0
        face = (head > 0.6) & ((pos[:, 1] - at("Head")[1]) * self.front > 2.0) & (z < at("Head")[2] + 5.0) & (z > at("Head")[2])
        red = col[:, 0] > 1.15 * col[:, 1]
        lum = col @ (0.299, 0.587, 0.114)
        ok = face & red
        ok &= lum > (np.percentile(lum[ok], 55) if ok.sum() > 20 else 0.0)          # not his moustache
        self.skin = np.median(col[ok], 0) if ok.sum() > 10 else np.array((0.5, 0.28, 0.18))
        top = (head > 0.6) & (z > rig.pos[:, 2].max() - 2.5)
        self.hair_lum = float(np.median(col[top] @ (0.299, 0.587, 0.114)))
        self.bald = legend in ("bundy",)
        part = np.stack((shirt, pants, up * (0.0 if self.bald else 1.0), np.maximum(up, arm)), 1)
        self.flat = arm                                                        # painted in his skin colour
        chest = at("Spine2")
        self.print_ = (float(print_), 0.0, self.front)
        self.chest = (float(chest[0]), float(chest[2]) + 1.0, float(chest[1]))
        data = np.hstack((v[:, :16], v[:, 16:17], v[:, 19:22], v[:, 24:33], v[:, 22:23], part, puff[:, None], soft, arm[:, None], shoe[:, None])).astype("f4")
        vbo = ctx.buffer(data.tobytes())
        self.vao = ctx.vertex_array(prog, [(vbo, "3f 3f 2f 4f 4f 1f 3f 3f 3f 3f 1f 4f 1f 3f 1f 1f", "in_pos", "in_norm", "in_uv", "in_bi",
                                            "in_bw", "in_ao", "in_half", "in_fist", "in_nhalf", "in_nfist", "in_fch", "in_part",
                                            "in_puff", "in_soft", "in_arm", "in_shoe")], ctx.buffer(idx.tobytes()))
        self.tex = ctx.texture(surf.get_size(), 3, pygame.image.tobytes(surf, "RGB", True))
        self.tex.build_mipmaps()

    def place(self, joints, sitting):
        """Bone matrices and where to put him: on the chair, or on his feet."""
        S = self.rig.skin_mats(joints, ground=not sitting, limit=False)
        bones = np.zeros((32, 4, 4), "f4")
        bones[:len(S)] = S
        scale = np.array((SLIM * self.k, SLIM * self.k, self.k))
        shift = np.zeros(3)
        if sitting:
            r = self.rig
            seat = np.zeros(len(r.pos), bool)
            for j in range(4):
                seat |= np.isin(r.bi[:, j], [r.idx["Hips"], r.idx["LeftUpLeg"], r.idx["RightUpLeg"]]) & (r.bw[:, j] > 0.6)
            p = np.concatenate((r.pos[seat], np.ones((seat.sum(), 1))), 1)
            q = np.einsum("nk,nkij,nj->ni", r.bw[seat], S[r.bi[seat]], p)[:, :3] * scale
            hip = (S[r.idx["Hips"]] @ np.append((r.A @ r.rest[r.idx["Hips"]])[:3, 3], 1.0))[:3] * scale
            near = np.abs(q[:, 1] - hip[1]) < 5.0
            shift = np.array((-hip[0], -11.0 - hip[1], crowd.SEAT_H + 0.3 - np.percentile(q[near][:, 2], 3)))
        return bones, scale, shift


def signs() -> pygame.Surface:
    """The posterboards: marker lettering on card, no two alike."""
    import random
    pygame.font.init()
    rng = random.Random(7)
    w, h = crowd.SIGN_PX
    out = pygame.Surface((w * crowd.SIGNS_ACROSS, h * math.ceil(len(crowd.SIGNS) / crowd.SIGNS_ACROSS)))
    for i, (lines, card, ink, second) in enumerate(crowd.SIGNS):
        s = pygame.Surface((w * 2, h * 2))
        s.fill(card)
        rows = lines.split("/")
        slot = (h * 2 - 40) / len(rows)
        for r, text in enumerate(rows):
            col = second if r % 2 else ink
            f = pygame.font.SysFont("comicsansms,segoeprint,arial", 150, bold=True)
            x, glyphs = 0, []
            for c in text:                                   # each letter by hand: a little up, down, askew
                g = f.render(c, True, col)
                bold = pygame.Surface((g.get_width() + 6, g.get_height() + 6), pygame.SRCALPHA)
                for dx, dy in ((0, 0), (5, 0), (0, 5), (5, 5), (3, 2)):
                    bold.blit(g, (dx, dy))
                g = pygame.transform.rotozoom(bold, rng.uniform(-5, 5), 1.0)
                glyphs.append((g, x, rng.uniform(-7, 7) + 10))
                x += f.size(c)[0] + 4
            line = pygame.Surface((x + 16, f.get_height() + 24), pygame.SRCALPHA)
            for g, gx, gy in glyphs:
                line.blit(g, (gx, gy))
            line = line.subsurface(line.get_bounding_rect())
            k = min((w * 2 - 44) / line.get_width(), (slot - 10) / line.get_height())
            line = pygame.transform.smoothscale(line, (int(line.get_width() * k), int(line.get_height() * k)))
            s.blit(line, ((w * 2 - line.get_width()) // 2, int(20 + slot * r + (slot - line.get_height()) / 2)))
        out.blit(pygame.transform.smoothscale(s, (w, h)), (i % crowd.SIGNS_ACROSS * w, i // crowd.SIGNS_ACROSS * h))
    return out


def main():
    t0 = time.time()
    pygame.init()
    ctx = moderngl.create_standalone_context(require=330)
    cw, ch = crowd.CELL_PX
    global VS, FS
    vs = VS.replace("in vec3 in_soft;", "in vec3 in_soft; in float in_arm; in float in_shoe; out float v_arm; out float v_shoe;").replace(
        "v_p = p;", "v_p = p; v_arm = in_arm; v_shoe = in_shoe;")
    fs = FS.replace("in vec3 v_p;", "in vec3 v_p; in float v_arm; in float v_shoe;").replace(
        "    vec3 c = t;\n", "    vec3 c = mix(t, u_skin, v_arm);\n    c = mix(c, vec3(0.55, 0.55, 0.56) * (v_rest.z < 1.1 ? 1.3 : 0.55), v_shoe);\n")
    prog = ctx.program(vertex_shader=vs, fragment_shader=fs)
    pc = ctx.program(vertex_shader=VS_CHAIR, fragment_shader=FS_CHAIR)
    size = (cw * SS, ch * SS)
    ms = ctx.framebuffer([ctx.renderbuffer(size, 4, samples=4), ctx.renderbuffer(size, 4, samples=4)], ctx.depth_renderbuffer(size, samples=4))
    out = ctx.framebuffer([ctx.texture(size, 4), ctx.texture(size, 4)])
    cdat = chair()
    cvao = lambda R: ctx.vertex_array(pc, [(ctx.buffer(np.hstack((cdat[:, :3] @ R.T, cdat[:, 3:] @ R.T)).astype("f4").tobytes()), "3f 3f", "in_pos", "in_norm")])
    # an orthographic camera in front of the fan, who faces +y; the yaws turn the camera, not the light
    el = math.radians(crowd.ELEVATION)
    w_in, h_in = crowd.CELL_IN
    n_v, n_p, n_y = len(crowd.FANS), len(crowd.FAN_POSES), crowd.N_YAWS
    cols, rows = POSES_ACROSS * n_y, n_v * math.ceil(n_p / POSES_ACROSS)
    atlas = np.zeros((rows * ch, cols * cw, 4), np.uint8)
    mask = np.zeros((rows * ch // 2, cols * cw // 2, 4), np.uint8)
    plain = cvao(np.eye(3))

    def camera(yaw):
        az = math.pi / 2 + yaw                                  # where the camera stands, seen from the fan
        to = np.array((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
        right = np.cross(-to, (0, 0, 1.0))
        right /= np.linalg.norm(right)
        up = np.cross(right, -to)
        M = np.eye(4)
        M[0, :3], M[1, :3], M[2, :3] = right / (w_in / 2), up / (h_in / 2), -to / 200.0
        M[1, 3] = -1.0 + 2.0 * crowd.ORIGIN_V
        return M, to

    def shrink(tex, w, h):
        a = np.frombuffer(tex.read(), np.uint8).reshape(size[1], size[0], 4)[::-1].astype(np.float32)
        fy, fx = size[1] // h, size[0] // w
        return a.reshape(h, fy, w, fx, 4).mean((1, 3)), a, fy, fx
    for vi, (legend, height, sleeve, pr) in enumerate(crowd.FANS):
        fan = Fan(ctx, prog, legend, height, sleeve, pr)
        prog["u_skin"].value = tuple(map(float, fan.skin))
        prog["u_hair_lum"].value = fan.hair_lum
        prog["u_print"].value = fan.print_
        prog["u_chest"].value = fan.chest
        for pi, (_nm, fn, sitting, fist) in enumerate(crowd.FAN_POSES):
            bones, scale, shift = fan.place(fn(), sitting)
            prog["u_bones"].write(np.ascontiguousarray(bones.transpose(0, 2, 1)).tobytes())
            prog["u_scale"].value, prog["u_shift"].value = tuple(map(float, scale)), tuple(map(float, shift))
            prog["u_fist"].value = fist
            for k in range(n_y):
                M, to = camera(k * math.pi / (n_y - 1))
                ms.use()
                ms.clear(0, 0, 0, 0)
                ctx.enable(moderngl.DEPTH_TEST)
                prog["u_vp"].write(_gl(M))
                pc["u_vp"].write(_gl(M))
                prog["u_cam"].value = tuple(map(float, to))
                fan.tex.use(0)
                fan.vao.render()
                plain.render()
                ctx.copy_framebuffer(out, ms)
                small, full, _fy, _fx = shrink(out.color_attachments[0], cw, ch)
                al = small[..., 3:4]
                rgb = small[..., :3] * 255.0 / np.maximum(al, 1.0)       # colours not darkened by the empty part
                # what lies round the edge takes the edge's colour, for the smaller copies
                fill, have = small[..., :3].copy(), al.copy() / 255.0
                for _ in range(5):
                    f2 = sum(np.roll(np.roll(fill, a, 0), b, 1) for a in (-1, 0, 1) for b in (-1, 0, 1))
                    h2 = sum(np.roll(np.roll(have, a, 0), b, 1) for a in (-1, 0, 1) for b in (-1, 0, 1))
                    fill, have = np.where(have > 0.02, fill, f2), np.where(have > 0.02, have, h2)
                rgb = np.where(al > 4.0, rgb, fill / np.maximum(have, 0.02))
                y, x = (vi * math.ceil(n_p / POSES_ACROSS) + pi // POSES_ACROSS) * ch, ((pi % POSES_ACROSS) * n_y + k) * cw
                atlas[y:y + ch, x:x + cw] = np.clip(np.concatenate((rgb, al), 2) + 0.5, 0, 255)
                msk, _f, _a, _b = shrink(out.color_attachments[1], cw // 2, ch // 2)
                alh = al.reshape(ch // 2, 2, cw // 2, 2, 1).mean((1, 3))
                mask[y // 2:(y + ch) // 2, x // 2:(x + cw) // 2] = np.clip(msk * 255.0 / np.maximum(alh, 8.0), 0, 255)
        print(f"  {legend:10s} {vi + 1}/{n_v}  {time.time() - t0:.0f} s", flush=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    for name, a in ((crowd.ATLAS_PNG, atlas), (crowd.MASK_PNG, mask)):
        pygame.image.save(pygame.image.frombytes(a.tobytes(), (a.shape[1], a.shape[0]), "RGBA"), str(MODELS_DIR / name))
    pygame.image.save(signs(), str(MODELS_DIR / crowd.SIGNS_PNG))
    meta = {"yaws": n_y, "mirrored": True, "poses": n_p, "variants": n_v, "poses_across": POSES_ACROSS, "columns": cols, "rows": rows,
            "cell_px": [cw, ch], "cell_in": list(crowd.CELL_IN), "origin_v": crowd.ORIGIN_V, "elevation_deg": crowd.ELEVATION,
            "pose_names": [p[0] for p in crowd.FAN_POSES]}
    (MODELS_DIR / crowd.ATLAS_JSON).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"wrote crowd atlas {atlas.shape[1]}x{atlas.shape[0]} in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
