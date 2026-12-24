"""WRC34: what the big screen over the stage shows.

Entrances: the wrestler's own video: his name and picture over moving stripes in his colour, or the picture
or GIF the player put in titantron/. In the match: the promotion's logo, the match card, and the moments
(the count, a finisher, the winner). Drawn small with pygame about 20 times a second; the renderer
(WrestlingRenderer.set_tron) puts it on the screen over the arch, lit from behind.
"""
from __future__ import annotations

import math

import pygame

SIZE = (512, 256)
FPS = 20.0


def _portrait(wid: str, h: int):
    """The wrestler's menu portrait at height h (a created wrestler: his body's, in his own colours)."""
    import os
    from app_paths import get_resource_root
    import roster
    ent = roster.ROSTER_BY_ID.get(wid) or {}
    base = str(ent.get("base_legend") or wid)
    for n in (wid, base):
        p = os.path.join(get_resource_root(), "build", "live", "cache", f"hero_{n}.png")
        if os.path.exists(p):
            img = pygame.image.load(p)
            if n != wid or ent.get("attire_rgb"):
                try:
                    from render3d import attire
                    img = attire.recolor_surface(img, ent.get("attire_rgb"), trim_rgb=ent.get("trim_rgb"))
                except Exception:
                    pass
            box = img.get_bounding_rect()
            if box.w > 4:
                img = img.subsurface(box)
            return pygame.transform.smoothscale(img, (max(1, int(img.get_width() * h / img.get_height())), h))
    return None


def _frames(path):
    """[(surface filling the screen, seconds)] of a picture or an animated GIF."""
    try:
        raw = pygame.image.load_animation(str(path))
        raw = [(s, max(0.03, d / 1000.0)) for s, d in raw]
    except Exception:
        raw = [(pygame.image.load(str(path)), 1.0)]
    out = []
    for s, d in raw[:240]:
        w, h = s.get_size()
        k = min(SIZE[0] / w, SIZE[1] / h)
        cover = max(SIZE[0] / w, SIZE[1] / h)
        k = cover if cover / k < 1.25 else k          # nearly the right shape: fill it; otherwise show it whole
        im = pygame.transform.smoothscale(s.convert_alpha() if pygame.display.get_surface() else s.convert(32),
                                          (max(1, int(w * k)), max(1, int(h * k))))
        f = pygame.Surface(SIZE)
        f.fill((6, 8, 16))
        f.blit(im, im.get_rect(center=(SIZE[0] // 2, SIZE[1] // 2)))
        out.append((f, d))
    return out


def _dim(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


class Titantron:
    def __init__(self, ring_id: str = "wwf"):
        self.ring_id = ring_id
        self.surf = pygame.Surface(SIZE)
        self.key = None              # what is on: ("entrance", id, ...) / ("logo",) / ...
        self.t0 = 0.0
        self.last = -1.0
        self.version = 0             # bumps with every new picture: the renderer uploads on a change
        self._cache: dict = {}
        self._flash = (None, 0.0)

    # --- pieces -------------------------------------------------------------------------------
    def _get(self, key, make):
        if key not in self._cache:
            try:
                self._cache[key] = make()
            except Exception:
                self._cache[key] = None
        return self._cache[key]

    def _word(self, text, size, col, max_w):
        from render3d import studio_ui as UI

        def make():
            s = size
            f = UI.font(s, "ExtraBold")
            while s > 14 and f.size(text)[0] > max_w:
                s -= 2
                f = UI.font(s, "ExtraBold")
            shade, face = f.render(text, True, (4, 6, 14)), f.render(text, True, col)
            out = pygame.Surface((face.get_width() + 4, face.get_height() + 4), pygame.SRCALPHA)
            out.blit(shade, (4, 4))
            out.blit(face, (0, 0))
            return out
        return self._get(("w", text, size, col, max_w), make)

    def _stripes(self, t, col, col2):
        s = self.surf
        s.fill(_dim(col, 0.22))
        off = int(t * 90) % 96
        for i in range(-3, 8):
            x = i * 96 + off
            pygame.draw.polygon(s, _dim(col, 0.42), ((x, 256), (x + 44, 256), (x + 172, 0), (x + 128, 0)))
            pygame.draw.polygon(s, _dim(col2, 0.5), ((x + 52, 256), (x + 58, 256), (x + 186, 0), (x + 180, 0)))
        beat = max(0.0, 1.0 - (t * 2.1 % 1.0) * 2.6)          # a pulse about twice a second
        if beat > 0.02:
            g = int(56 * beat)
            s.fill((g, g, g), special_flags=pygame.BLEND_RGB_ADD)

    # --- the pictures ---------------------------------------------------------------------------
    def _logo(self, t):
        def make():
            from render3d.ring_themes import get_ring_theme, ring_logo_path
            th = get_ring_theme(self.ring_id)
            raw = pygame.image.load(str(ring_logo_path(self.ring_id)))
            k = min(400 / raw.get_width(), 190 / raw.get_height())
            return (pygame.transform.smoothscale(raw, (int(raw.get_width() * k), int(raw.get_height() * k))),
                    tuple(th["accent"]), tuple(th["apron_bg"]))
        got = self._get(("logo", self.ring_id), make)
        if got is None:
            self._stripes(t, (40, 80, 200), (220, 180, 60))
            return
        img, acc, bg = got
        self._stripes(t * 0.35, bg if sum(bg) > 60 else (40, 60, 140), acc)
        k = 1.0 + 0.03 * math.sin(t * 1.4)
        im = pygame.transform.smoothscale(img, (int(img.get_width() * k), int(img.get_height() * k)))
        self.surf.blit(im, im.get_rect(center=(256, 128)))

    def _entrance(self, t, ids, name, nick, col):
        import my_media
        if self.__dict__.get("_pic", (None,))[0] != self.key:      # looked up once as he comes on, not every picture
            self._pic = (self.key, next((p for p in (my_media.picture_of(i) for i in ids) if p is not None), None))
        pic = self._pic[1]
        if pic is not None:
            fr = self._get(("pic", str(pic)), lambda: _frames(pic))
            if fr:
                total = sum(d for _s, d in fr)
                u = t % total
                for s, d in fr:
                    if u < d or s is fr[-1][0]:
                        self.surf.blit(s, (0, 0))
                        return
                    u -= d
        self._stripes(t, col, (250, 214, 90))
        s = self.surf
        phase = t % 9.0
        if t < 0.35:                                   # it starts dark, then bursts on
            s.fill(_dim((255, 255, 255), t / 0.35))
            return
        if phase < 2.6:                                # the name, slammed in
            k = 1.0 + 1.6 * max(0.0, 1.0 - phase / 0.28) ** 2
            for i, w in enumerate(self._lines(name)):
                im = self._word(w, 92 if len(self._lines(name)) > 1 else 110, (255, 255, 255), 480)
                if k > 1.01:
                    im = pygame.transform.smoothscale(im, (int(im.get_width() * k), int(im.get_height() * k)))
                n = len(self._lines(name))
                s.blit(im, im.get_rect(center=(256, 128 + (i - (n - 1) / 2) * 92)))
        else:                                          # him, sliding across, and his nickname
            faces = [self._get(("face", i, 330), lambda i=i: _portrait(i, 330)) for i in ids]
            faces = [f for f in faces if f is not None]
            q = phase - 2.6
            slide = 60 * math.exp(-q * 5.0)
            for i, f in enumerate(faces):
                x = 118 + i * 116 + q * 5 - slide * 3
                s.blit(f, f.get_rect(midtop=(int(x), 8 - int(q * 6))))
            x0 = 220 + (len(faces) - 1) * 104
            if len(ids) == 1:
                rows = [name.split()[-1]]
            else:                                      # a team: a line for each man, or its name word by word
                rows = [r.split()[-1] for r in name.split(" & ")] if " & " in name else self._lines(name)
            for i, row in enumerate(rows):
                word = self._word(row, 78 if len(rows) == 1 else 54, (255, 255, 255), 500 - x0)
                s.blit(word, (int(x0 + slide * 4), 74 if len(rows) == 1 else 44 + i * 54))
            if nick:
                n2 = self._word(nick, 30, (250, 214, 90), 496 - x0)
                s.blit(n2, (int(x0 + slide * 7), 160))
        if phase > 8.75 or 2.45 < phase < 2.6:         # a white cut between shots
            s.fill((150, 150, 150), special_flags=pygame.BLEND_RGB_ADD)

    @staticmethod
    def _lines(name):
        ws = name.split()
        return [name] if len(ws) < 2 or len(name) < 9 else [" ".join(ws[:-1]), ws[-1]]

    def _versus(self, t, sides):
        s = self.surf
        self._stripes(t * 0.5, (36, 60, 130), (196, 40, 50))
        for i, (ids, name) in enumerate(sides[:2]):
            f = self._get(("face", ids[0], 250), lambda ids=ids: _portrait(ids[0], 250))
            x = 104 if i == 0 else 408
            if f is not None:
                s.blit(f, f.get_rect(midtop=(x, 6)))
            pygame.draw.rect(s, (8, 10, 20), pygame.Rect(0 if i == 0 else 260, 206, 252, 50))
            w = self._word(name, 38, (255, 255, 255), 236)
            s.blit(w, w.get_rect(center=(126 if i == 0 else 386, 231)))
        v = self._word("VS", 84, (250, 214, 90), 120)
        s.blit(v, v.get_rect(center=(256, 118)))

    def _moment(self, t, text, col):
        self._stripes(t * 2.0, col, (255, 255, 255))
        k = 1.0 + 0.9 * max(0.0, 1.0 - t / 0.2)
        im = self._word(text, 190 if len(text) < 3 else 88, (255, 255, 255), 490)
        if k > 1.01:
            im = pygame.transform.smoothscale(im, (int(im.get_width() * k), int(im.get_height() * k)))
        self.surf.blit(im, im.get_rect(center=(256, 128)))

    # --- each frame -----------------------------------------------------------------------------
    def _show(self, key, now, draw) -> None:
        if key != self.key:
            self.key, self.t0, self.last = key, now, -1.0
        if now - self.last < 1.0 / FPS and self.last >= 0.0:
            return
        self.last = now
        draw(max(0.0, now - self.t0))
        self.version += 1

    def entrance(self, now: float, director) -> None:
        slot = director.active_slot
        if slot is None:
            self.logo(now)
            return
        ids = [slot.legend_id] + ([slot.partner.legend_id] if slot.partner is not None else [])
        name, nick = str(slot.name), str(slot.nickname or "")
        self._show(("entrance", director.active_idx, *ids), now,
                   lambda t: self._entrance(t, ids, name, nick, slot.profile.accent_rgb))

    def logo(self, now: float) -> None:
        self._show(("logo",), now, self._logo)

    def match(self, now: float, sim) -> None:
        """The count, a finisher, the winner; between them the logo and the match card in turn."""
        m = getattr(sim, "match", None)
        if getattr(m, "is_victory", False) and getattr(m, "winner", None) is not None:
            w = m.winner
            from render3d import entrance3d
            wid = str(w.roster_id)
            self._show(("winner", wid), now, lambda t: self._entrance(
                t + 0.35, [wid], str(w.name).upper(), "YOUR WINNER", entrance3d.get_profile(wid).accent_rgb))
            return
        pin = m.active_pin_or_sub() if (m is not None and hasattr(m, "active_pin_or_sub")) else None
        n = int(getattr(pin, "pin_count", 0) or 0) if pin is not None and pin.kind == "pin" else 0
        if n >= 1:
            self._flash = (("count", str(n), (190, 30, 40)), now + 1.0)
        else:
            for w in getattr(sim, "wrestlers", ()):
                if str(getattr(w, "state", "")) == "throw_atk" and getattr(w, "momentum", 1.0) <= 1.0 \
                        and float(getattr(w, "state_time", 9.0)) < 0.85 and getattr(w, "finisher", ""):
                    self._flash = (("finisher", str(w.finisher).upper(), (170, 90, 20)), now + 2.2)
                    break
        f, until = self._flash
        if f is not None and now < until:
            self._show(f, now, lambda t: self._moment(t, f[1], f[2]))
            return
        sides = self._sides(sim)
        if len(sides) == 2 and now % 24.0 > 14.0:
            self._show(("versus",), now, lambda t: self._versus(t, sides))
        else:
            self.logo(now)

    @staticmethod
    def _sides(sim):
        teams: dict = {}
        ws = list(getattr(sim, "wrestlers", ()))
        if str(getattr(sim, "match_mode", "")) == "TAG TEAM":
            for w in ws:
                teams.setdefault(getattr(w, "team_id", 0), []).append(w)
        elif len(ws) == 2:
            teams = {i: [w] for i, w in enumerate(ws)}
        return [([str(w.roster_id) for w in g], " & ".join(str(w.name).upper().split()[-1] for w in g) if len(g) > 1
                 else str(g[0].name).upper()) for g in teams.values()]
