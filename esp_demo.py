import math
import random
import time
import tkinter as tk
from tkinter import colorchooser, ttk

# --- KLEUREN ---
BG = "#050606"
BGS = "#030404"      # scene-achtergrond, ook om dingen naar weg te faden
PANEL = "#0b0d0e"
PANEL_HI = "#151a1b"
TEXT = "#cdd8d8"
DIM = "#667476"
TEAL = "#7fb5b0"
RED = "#d81f35"

DEFAULT_COLORS = {
    "ct": "#6fa8ff", "t": "#e0283c", "bones": "#dfe8e8", "health": "#5fd0b5", "hp_text": "#eef3f3",
    "weapon": "#e8a0a8", "cham_outline": "#e8f4f4", "fov": "#7fb5b0", "crosshair": "#ffffff",
}
PRESETS = {
    "Red": "#d81f35", "Teal": "#7fb5b0", "CS Blue": "#5b9bd5",
    "Green": "#6dff4a", "Purple": "#a06bff",
}
BEHAVIORS = ["Idle", "Patrol", "Strafe", "Jump", "Panic"]
HITBOXES = ["Closest", "Head", "Neck", "Chest", "Pelvis", "Arms", "Legs"]
# welke botten bij welke hitbox horen
HITBOX_KEYS = {
    "Head": ("head",), "Neck": ("neck",), "Chest": ("chest",), "Pelvis": ("pelvis",),
    "Arms": ("sh_l", "sh_r", "el_l", "el_r", "hand_l", "hand_r"),
    "Legs": ("hip_l", "hip_r", "knee_l", "knee_r", "foot_l", "foot_r"),
}
WEAPON = {"ct": "Assault Rifle", "t": "Pistol"}
SKINS = {"ct": "#4f7fd6", "t": "#b89a62"}

# --- SCENE ---
SCENE_W, SCENE_H = 740, 680
S = 2.2                      # grootte figuren
FEET_Y = 610                 # grond
CT_X, T_X = 185, 555
HEAD_R = 8 * S
RESPAWN_TIME = 3.0

# stilstaande pose, y is negatief naar boven, (0, 0) = tussen de voeten
BASE = {
    "head": (0, -172), "neck": (0, -150), "chest": (0, -128), "pelvis": (0, -96),
    "sh_l": (-30, -142), "sh_r": (30, -142), "el_l": (-44, -104), "el_r": (44, -104),
    "hand_l": (-50, -66), "hand_r": (50, -66), "hip_l": (-14, -96), "hip_r": (14, -96),
    "knee_l": (-18, -50), "knee_r": (18, -50), "foot_l": (-20, -2), "foot_r": (20, -2),
}
# 3 lijnen per figuur: romp, armen, benen
CHAINS = (
    ("head", "neck", "chest", "pelvis"),
    ("hand_l", "el_l", "sh_l", "sh_r", "el_r", "hand_r"),
    ("foot_l", "knee_l", "hip_l", "hip_r", "knee_r", "foot_r"),
)


def mix(c1, c2, f):
    """mengt twee kleuren, f=0 is c1, f=1 is c2"""
    f = max(0.0, min(1.0, f))
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(x * (1 - f) + y * f) for x, y in zip(a, b))


class Bot:
    def __init__(self, team, cx):
        self.team, self.cx = team, cx
        self.push = -1 if cx < SCENE_W / 2 else 1     # richting waarin hij wegschiet bij een treffer
        self.ox = self.oy = self.vx = self.phase = 0.0
        self.mode, self.next_switch = "Idle", 0.0
        self.panic_x, self.next_panic = 0.0, 0.0
        self.flinch = self.flash = self.fall = 0.0
        self.shown_hp = self.ghost_hp = 100.0         # ghost loopt langzamer achter
        self.dead_at = None
        self.pose = dict(BASE)

    def update(self, dt, now, choice, speed, alive):
        # Random = om de paar sec iets nieuws
        if choice == "Random":
            if now >= self.next_switch:
                self.mode, self.next_switch = random.choice(BEHAVIORS), now + random.uniform(2, 5)
        else:
            self.mode = choice
        tx, ty, m = self.ox, 0.0, self.mode
        if alive:
            tx = 0.0
            if m == "Patrol":
                tx = 40 * math.sin(now * 0.9 * speed)
            elif m == "Strafe":
                tx = 50 * (2 / math.pi) * math.asin(math.sin(now * 2.2 * speed))
            elif m == "Jump":
                ty = -abs(math.sin(now * 3.2 * speed)) * 70
            elif m == "Panic":
                if now >= self.next_panic:
                    self.panic_x, self.next_panic = random.uniform(-45, 45), now + 0.4 / speed
                tx, ty = self.panic_x, -abs(math.sin(now * 12 * speed)) * 10

        # smooth naar doel, exp zodat het op elke fps hetzelfde is
        old = self.ox
        self.ox += (tx - self.ox) * (1 - math.exp(-dt * 10))
        self.oy += (ty - self.oy) * (1 - math.exp(-dt * 25))
        self.vx += ((self.ox - old) / dt - self.vx) * (1 - math.exp(-dt * 12))
        self.phase += dt * (5 + abs(self.vx) * 0.1)
        self.flinch = max(0.0, self.flinch - dt * 4)
        self.flash = max(0.0, self.flash - dt * 6)
        self.fall = max(0.0, min(1.0, self.fall + (3 * dt if not alive else -6 * dt)))
        self._build_pose(now, alive)

    def _build_pose(self, now, alive):
        p = {k: [v[0], v[1]] for k, v in BASE.items()}
        move = min(1.0, abs(self.vx) / 40) if alive else 0.0
        swing = math.sin(self.phase) * move
        air = min(1.0, max(0.0, -self.oy / 40))              # 0 = grond, 1 = hoog
        breathe = math.sin(now * 2.2) * 1.2
        for k in ("head", "neck", "sh_l", "sh_r"):
            p[k][1] += breathe
        for k in ("head", "neck", "chest", "sh_l", "sh_r"):
            p[k][0] += self.flinch * 7 * self.push           # klap bij treffer
        p["head"][0] += self.flinch * 5 * self.push
        for side, sign in (("l", 1), ("r", -1)):
            s = swing * sign
            p["foot_" + side][0] += s * 14
            p["foot_" + side][1] -= max(0, s) * 8 + air * 16
            p["knee_" + side][0] += s * 7
            p["knee_" + side][1] -= max(0, s) * 5 + air * 9
            p["el_" + side][0] -= s * 4
            p["hand_" + side][0] -= s * 8
            p["hand_" + side][1] -= air * 12
        for pt in p.values():                                # dood = inzakken
            pt[0] *= 1 + 0.5 * self.fall
            pt[1] *= 1 - 0.82 * self.fall
        self.pose = p

    def pt(self, key):
        x, y = self.pose[key]
        return self.cx + self.ox + x * S, FEET_Y + self.oy + y * S

    def box(self):
        cx = self.cx + self.ox
        top = FEET_Y + self.oy + BASE["head"][1] * S - HEAD_R - 10
        return cx - 50 * S - 12, top, cx + 50 * S + 12, FEET_Y + self.oy + 4

    def touches_body(self, x, y, reach=9):
        """binnen reach px van een stokje = geraakt"""
        for chain in CHAINS:
            for a, b in zip(chain, chain[1:]):
                (x1, y1), (x2, y2) = self.pt(a), self.pt(b)
                dx, dy = x2 - x1, y2 - y1
                # dichtstbijzijnde punt op de lijn
                t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / ((dx * dx + dy * dy) or 1)))
                if math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)) <= reach:
                    return True
        return False


class App:
    def __init__(self, root):
        self.root = root
        root.title("ESP Demo")
        root.configure(bg=BG)
        root.resizable(False, False)
        # combobox dropdown is een gewone listbox, moet je zo kleuren
        for opt, val in (("background", PANEL_HI), ("foreground", TEXT), ("font", ("Georgia", 9)),
                         ("selectBackground", "#3a1217"), ("selectForeground", TEXT)):
            root.option_add(f"*TCombobox*Listbox.{opt}", val)

        self.accent = PRESETS["Red"]
        self.colors = dict(DEFAULT_COLORS)
        self.swatches, self.themed = {}, []

        v = tk.BooleanVar
        self.show = {"ct": v(value=True), "t": v(value=True)}
        self.esp = {k: v(value=True) for k in ("box", "bones", "health", "hp_text", "weapon")}
        self.cham_on, self.aim_on, self.aim_draw_fov, self.aim_blatant = (v(value=x) for x in (False, True, True, False))
        self.aim_fov, self.speed = tk.DoubleVar(value=120), tk.DoubleVar(value=1.0)
        self.aim_smooth_x, self.aim_smooth_y = tk.DoubleVar(value=8), tk.DoubleVar(value=8)
        self.aim_hitbox, self.aim_team = tk.StringVar(value="Closest"), tk.StringVar(value="Both")
        self.preset = tk.StringVar(value="Red")
        self.behavior = {"ct": tk.StringVar(value="Patrol"), "t": tk.StringVar(value="Strafe")}
        self.hp = {"ct": tk.DoubleVar(value=100), "t": tk.DoubleVar(value=100)}

        self.bots = {"ct": Bot("ct", CT_X), "t": Bot("t", T_X)}
        self.mouse = [SCENE_W / 2, SCENE_H / 2]
        self.aim = [SCENE_W / 2, SCENE_H / 2]
        self.lock, self.lmb, self.fx = None, False, []
        self.shots = self.hits = self.kills = 0
        self.next_fire = 0.0
        self.last = time.perf_counter()

        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        self._build_panel()
        self._build_scene()
        self._apply_theme()
        self._tick()

    # --- THEMA ---
    @property
    def border(self):
        return mix(self.accent, "#000000", 0.72)

    def _themed(self, widget, kind):
        # onthoudt widget zodat hij meekleurt met het accent
        self.themed.append((widget, kind))
        return widget

    def _apply_theme(self):
        opts = {"fg": ("fg", self.accent), "hl": ("highlightbackground", self.border), "bg": ("bg", self.border)}
        for w, kind in self.themed:
            w.config(**{opts[kind][0]: opts[kind][1]})
        st, acc, bd, F = self.style, self.accent, self.border, ("Georgia", 10)
        st.configure("TNotebook", background=PANEL, borderwidth=0, tabmargins=0)
        st.configure("TNotebook.Tab", background=PANEL_HI, foreground=DIM, padding=(14, 5), borderwidth=0,
                     font=("Georgia", 10, "bold"))
        st.map("TNotebook.Tab", background=[("selected", bd)], foreground=[("selected", acc)])
        st.configure("TCheckbutton", background=PANEL, foreground=TEXT, font=F, focuscolor=PANEL,
                     indicatorbackground=PANEL_HI, indicatorforeground=acc, padding=2)
        st.map("TCheckbutton", background=[("active", PANEL)], foreground=[("active", TEAL)],
               indicatorbackground=[("active", PANEL_HI)])
        st.configure("TCombobox", fieldbackground=PANEL_HI, background=PANEL_HI, foreground=TEXT, arrowcolor=acc,
                     bordercolor=bd, lightcolor=PANEL_HI, darkcolor=PANEL_HI, padding=2)
        st.map("TCombobox", fieldbackground=[("readonly", PANEL_HI)], foreground=[("readonly", TEXT)],
               selectbackground=[("readonly", PANEL_HI)], selectforeground=[("readonly", TEXT)],
               background=[("active", bd)])
        st.configure("Horizontal.TScale", background=acc, troughcolor=PANEL_HI, bordercolor=bd,
                     lightcolor=acc, darkcolor=acc)
        st.configure("TButton", background=PANEL_HI, foreground=acc, bordercolor=bd, lightcolor=PANEL_HI,
                     darkcolor=PANEL_HI, focuscolor=PANEL_HI, font=("Georgia", 9, "bold"), padding=(10, 3))
        st.map("TButton", background=[("active", bd)])

    # --- PANEEL ---
    def _build_panel(self):
        panel = self._themed(tk.Frame(self.root, bg=PANEL, width=330, highlightthickness=1), "hl")
        panel.pack(side="left", fill="y", padx=(10, 0), pady=10)
        panel.pack_propagate(False)
        self._themed(tk.Label(panel, text="ESP DEMO", bg=PANEL, font=("Georgia", 20, "bold")), "fg").pack(pady=(14, 6))

        nb = ttk.Notebook(panel)
        nb.pack(fill="both", expand=True, padx=8, pady=(10, 0))
        for name, build in (("Visuals", self._tab_visuals), ("Aimbot", self._tab_aimbot), ("Misc", self._tab_misc)):
            tab = tk.Frame(nb, bg=PANEL)
            nb.add(tab, text=name)
            build(tab)
        ttk.Button(panel, text="RESET COLORS", command=self._reset_colors).pack(pady=10)

    def _section(self, parent, text, first=False):
        if not first:
            self._themed(tk.Frame(parent, height=1), "bg").pack(fill="x", padx=12, pady=(8, 0))
        self._themed(tk.Label(parent, text=text, bg=PANEL, font=("Georgia", 9, "bold")), "fg").pack(
            anchor="w", padx=14, pady=(6, 2))

    def _row(self, parent, label=None):
        row = tk.Frame(parent, bg=PANEL)
        row.pack(fill="x", padx=14, pady=1)
        if label:
            tk.Label(row, text=label, bg=PANEL, fg=TEXT, font=("Georgia", 10)).pack(side="left")
        return row

    def _swatch(self, row, key):
        sw = self._themed(tk.Label(row, bg=self.colors[key], width=3, cursor="hand2", highlightthickness=1), "hl")
        sw.pack(side="right")
        sw.bind("<Button-1>", lambda _e: self._pick(key))
        self.swatches[key] = sw

    def _check(self, parent, label, var, color_key=None):
        row = self._row(parent)
        ttk.Checkbutton(row, text=label, variable=var).pack(side="left")
        if color_key:
            self._swatch(row, color_key)
        return row

    def _color(self, parent, label, key):
        self._swatch(self._row(parent, label), key)

    def _option(self, parent, label, var, values, command=None):
        box = ttk.Combobox(self._row(parent, label), textvariable=var, values=values, state="readonly",
                           width=13, font=("Georgia", 9))
        box.pack(side="right")
        box.bind("<<ComboboxSelected>>", lambda _e: (box.selection_clear(), command and command(var.get())))

    def _slider(self, parent, label, var, lo, hi, fmt="{:.0f}"):
        row = self._row(parent, label)
        val = tk.Label(row, bg=PANEL, fg=DIM, font=("Consolas", 9), width=5, anchor="e")
        val.pack(side="right")
        ttk.Scale(row, from_=lo, to=hi, variable=var, length=110).pack(side="right", padx=4)
        refresh = lambda *_: val.config(text=fmt.format(var.get()))
        var.trace_add("write", refresh)
        refresh()

    def _tab_visuals(self, f):
        self._section(f, "TEAMS", first=True)
        self._check(f, "CT model", self.show["ct"], "ct")
        self._check(f, "T model", self.show["t"], "t")
        self._section(f, "ESP")
        self._check(f, "Box", self.esp["box"])
        self._check(f, "Bones", self.esp["bones"], "bones")
        self._check(f, "Health bar", self.esp["health"], "health")
        self._check(f, "HP text", self.esp["hp_text"], "hp_text")
        self._check(f, "Weapon", self.esp["weapon"], "weapon")
        self._section(f, "CHAMS")
        self._check(f, "Chams (team colors)", self.cham_on, "cham_outline")

    def _tab_aimbot(self, f):
        self._section(f, "AIM ASSIST", first=True)
        self._check(f, "Enabled", self.aim_on)
        self._check(f, "Blatant mode", self.aim_blatant)
        self._option(f, "Hitbox", self.aim_hitbox, HITBOXES)
        self._option(f, "Team", self.aim_team, ["Both", "CT", "T"])
        self._section(f, "SMOOTHING")
        self._slider(f, "X smoothing", self.aim_smooth_x, 1, 30)
        self._slider(f, "Y smoothing", self.aim_smooth_y, 1, 30)
        self._section(f, "FOV")
        self._slider(f, "Size", self.aim_fov, 10, 320)
        self._check(f, "Show circle", self.aim_draw_fov, "fov")
        self._color(f, "Crosshair", "crosshair")

    def _tab_misc(self, f):
        self._section(f, "UI", first=True)
        self._option(f, "Theme", self.preset, list(PRESETS), command=self._on_preset)
        self._section(f, "BOTS")
        self._option(f, "CT behavior", self.behavior["ct"], BEHAVIORS + ["Random"])
        self._option(f, "T behavior", self.behavior["t"], BEHAVIORS + ["Random"])
        self._slider(f, "Speed", self.speed, 0.4, 3, "{:.1f}x")

    def _build_scene(self):
        self.canvas = c = self._themed(tk.Canvas(self.root, width=SCENE_W, height=SCENE_H, bg=BGS,
                                                 cursor="none", highlightthickness=1), "hl")
        c.pack(side="left", padx=10, pady=10)
        # raster één keer tekenen, verandert nooit
        for g in range(0, max(SCENE_W, SCENE_H), 56):
            c.create_line(g, 0, g, SCENE_H, fill="#090c0d")
            c.create_line(0, g, SCENE_W, g, fill="#090c0d")
        c.create_text(12, 10, anchor="nw", text="live preview", fill=DIM, font=("Georgia", 9, "italic"))
        for ev in ("<Motion>", "<B1-Motion>"):
            c.bind(ev, self._on_motion)
        c.bind("<ButtonPress-1>", lambda _e: setattr(self, "lmb", True))
        c.bind("<ButtonRelease-1>", lambda _e: setattr(self, "lmb", False))

    # --- TEKEN-HELPERS ---
    # alles met tag "dyn" wordt elk frame gewist en opnieuw getekend
    def line(self, *pts, **kw):
        return self.canvas.create_line(*pts, tags="dyn", **kw)

    def oval(self, *box, **kw):
        return self.canvas.create_oval(*box, tags="dyn", **kw)

    def rect(self, *box, **kw):
        return self.canvas.create_rectangle(*box, tags="dyn", **kw)

    def poly(self, *pts, **kw):
        return self.canvas.create_polygon(*pts, tags="dyn", **kw)

    def text(self, x, y, **kw):
        return self.canvas.create_text(x, y, tags="dyn", **kw)

    # --- CALLBACKS ---
    def _pick(self, key):
        _rgb, hx = colorchooser.askcolor(color=self.colors[key], title="Pick color")
        if hx:
            self.colors[key] = hx
            self.swatches[key].config(bg=hx)

    def _on_preset(self, name):
        self.accent = PRESETS[name]
        self._apply_theme()

    def _reset_colors(self):
        self.colors.update(DEFAULT_COLORS)
        for k, sw in self.swatches.items():
            sw.config(bg=self.colors[k])

    def _on_motion(self, e):
        self.mouse[:] = [e.x, e.y]

    # --- SPEL-LOGICA ---
    def _alive(self, team):
        return self.hp[team].get() > 0

    def _update_aim(self, dt):
        mx, my = self.mouse
        self.lock = None
        # dichtstbijzijnde target binnen de FOV
        if self.aim_on.get():
            hb, best = self.aim_hitbox.get(), None
            keys = tuple(BASE) if hb == "Closest" else HITBOX_KEYS[hb]
            for team, bot in self.bots.items():
                if not (self.show[team].get() and self._alive(team)) or self.aim_team.get() not in ("Both", team.upper()):
                    continue
                for k in keys:
                    px, py = bot.pt(k)
                    d = math.hypot(px - mx, py - my)
                    if d <= self.aim_fov.get() and (best is None or d < best[0]):
                        best = (d, px, py)
            if best:
                self.lock = best[1:]
        tx, ty = self.lock or (mx, my)
        # hogere smoothing = trager
        rx = 60 / max(1.0, self.aim_smooth_x.get()) if self.lock else 45
        ry = 60 / max(1.0, self.aim_smooth_y.get()) if self.lock else 45
        self.aim[0] += (tx - self.aim[0]) * (1 - math.exp(-rx * dt))
        self.aim[1] += (ty - self.aim[1]) * (1 - math.exp(-ry * dt))

    def _fire(self, now):
        x, y = self.aim
        self.shots += 1
        self.fx.append({"kind": "tracer", "t0": now, "life": 0.08, "x": x, "y": y})
        for team, bot in self.bots.items():
            if not (self.show[team].get() and self._alive(team)):
                continue
            # hit = hoofd of dicht bij een stokje, de ESP-box telt niet mee
            hx, hy = bot.pt("head")
            head = math.hypot(x - hx, y - hy) <= HEAD_R + 4
            if head or bot.touches_body(x, y):
                self._damage(team, bot, head, x, y, now)
                break
        else:
            self.fx.append({"kind": "spark", "t0": now, "life": 0.25, "x": x, "y": y})

    def _damage(self, team, bot, head, x, y, now):
        dmg = random.randint(38, 50) if head else random.randint(8, 16)
        hp = max(0, int(self.hp[team].get()) - dmg)
        self.hp[team].set(hp)
        self.hits += 1
        bot.flinch = bot.flash = 1.0
        # tekst aan de kant van het midden, zodat hij niet over de hp-tekst valt
        l, _t, r, _b = bot.box()
        tx, anchor = (r + 10, "w") if bot.push < 0 else (l - 16, "e")
        self.fx.append({"kind": "hit", "t0": now, "life": 0.18, "x": x, "y": y})
        self.fx.append({"kind": "text", "t0": now, "life": 0.9, "x": tx, "y": y, "anchor": anchor,
                        "text": f"HEADSHOT -{dmg}" if head else f"-{dmg}", "color": RED if head else TEXT})
        if hp == 0:
            bot.dead_at = now
            self.kills += 1
            self.fx.append({"kind": "text", "t0": now, "life": 1.2, "x": tx, "y": y + 22, "anchor": anchor,
                            "text": "KILL", "color": self.accent})

    def _step(self, dt, now):
        for team, bot in self.bots.items():
            hp = self.hp[team].get()
            if bot.dead_at is not None and now - bot.dead_at > RESPAWN_TIME:     # respawn
                self.hp[team].set(100)
                hp, bot.dead_at = 100, None
            bot.update(dt, now, self.behavior[team].get(), self.speed.get(), hp > 0)
            bot.shown_hp += (hp - bot.shown_hp) * (1 - math.exp(-dt * 20))
            bot.ghost_hp += (max(hp, bot.shown_hp) - bot.ghost_hp) * (1 - math.exp(-dt * 2.5))
        self._update_aim(dt)
        if self.lmb and now >= self.next_fire:                # vasthouden = blijven schieten
            self.next_fire = now + 0.14
            self._fire(now)

    # --- TEKENEN ---
    def _stick(self, bot, color, width):
        for chain in CHAINS:
            self.line(*[c for k in chain for c in bot.pt(k)], fill=color, width=width, capstyle="round", joinstyle="round")

    def _draw_head(self, bot, fill, outline, width):
        hx, hy = bot.pt("head")
        self.oval(hx - HEAD_R, hy - HEAD_R, hx + HEAD_R, hy + HEAD_R, fill=fill, outline=outline, width=width)
        return hx, hy

    def _draw_model(self, bot):
        fade = bot.fall * 0.6
        fade_to = lambda c: mix(c, BGS, fade)
        self._stick(bot, fade_to(mix(SKINS[bot.team], "#ffffff", bot.flash * 0.8)), 5)
        edge = fade_to("#0b1020")
        if bot.team == "ct":                                  # helm
            hx, hy = self._draw_head(bot, fade_to("#c8a07a"), edge, 2)
            self.canvas.create_arc(hx - HEAD_R - 2, hy - HEAD_R - 3, hx + HEAD_R + 2, hy + HEAD_R - 2, start=0,
                                   extent=180, fill=fade_to("#1d3a73"), outline=edge, style="chord", tags="dyn")
        else:                                                 # bivakmuts
            hx, hy = self._draw_head(bot, fade_to("#1b1b1b"), edge, 2)
            self.rect(hx - HEAD_R * 0.7, hy - HEAD_R * 0.2, hx + HEAD_R * 0.7, hy + HEAD_R * 0.15,
                      fill=fade_to("#c8a07a"), outline="")

    def _draw_chams(self, bot):
        fade = bot.fall * 0.6
        fill, out = mix(self.colors[bot.team], BGS, fade), mix(self.colors["cham_outline"], BGS, fade)
        self._stick(bot, out, 11)
        self._stick(bot, fill, 7)
        self._draw_head(bot, fill, out, 3)

    def _draw_esp(self, bot):
        team_color = self.colors[bot.team]
        cx = bot.cx + bot.ox
        l, t, r, b = bot.box()
        if self.esp["bones"].get():
            bc = self.colors["bones"]
            self._stick(bot, bc, 2)
            for name in BASE:
                if name != "head":
                    x, y = bot.pt(name)
                    self.oval(x - 3, y - 3, x + 3, y + 3, fill=bc, outline="")
            hx, hy = bot.pt("head")
            self.oval(hx - HEAD_R, hy - HEAD_R, hx + HEAD_R, hy + HEAD_R, outline=bc, width=2)
        if self.esp["box"].get():
            self.rect(l, t, r, b, outline=team_color, width=2)
            for x, y, dx, dy in ((l, t, 1, 1), (r, t, -1, 1), (l, b, 1, -1), (r, b, -1, -1)):
                self.line(x + dx * 20, y, x, y, x, y + dy * 20, fill=self.accent, width=3)
        hp = int(self.hp[bot.team].get())
        if self.esp["health"].get():
            bx = l - 9
            self.rect(bx, t, bx + 5, b, fill="#000000", outline=self.border)
            for value, color in ((bot.ghost_hp, self.accent), (bot.shown_hp, self.colors["health"])):
                self.rect(bx, b - (b - t) * max(0, value) / 100, bx + 5, b, fill=color, outline="")
        y = t - 4
        if self.esp["hp_text"].get():
            self.text(cx, y, text=f"{hp} HP", fill=self.colors["hp_text"], font=("Consolas", 11, "bold"), anchor="s")
            y -= 16
        self.text(cx, y, text=bot.team.upper(), fill=team_color, font=("Georgia", 12, "bold"), anchor="s")
        if self.esp["weapon"].get():
            self.text(cx, b + 6, text=WEAPON[bot.team], fill=self.colors["weapon"], font=("Georgia", 11, "italic"), anchor="n")

    def _draw_crate(self):
        x1, x2, y1, y2 = T_X - 10, T_X + 120, FEET_Y - 190, FEET_Y + 2
        self.rect(x1, y1, x2, y2, fill="#17130f", outline="#2c2318", width=2)
        for i in range(1, 5):
            y = y1 + i * (y2 - y1) / 5
            self.line(x1, y, x2, y, fill="#241c13")
        self.line(x1, y1, x2, y2, x2, y1, x1, y2, fill="#241c13", width=2)

    def _draw_fx(self, now):
        alive = []
        for fx in self.fx:
            f = (now - fx["t0"]) / fx["life"]
            if f >= 1:
                continue
            alive.append(fx)
            x, y, kind = fx["x"], fx["y"], fx["kind"]
            if kind == "tracer":
                self.line(SCENE_W / 2, SCENE_H, x, y, fill=mix("#ffe9a8", BGS, f), width=2)
            elif kind == "spark":
                r = 4 + f * 14
                self.oval(x - r, y - r, x + r, y + r, outline=mix(TEXT, BGS, f))
            elif kind == "hit":
                for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                    self.line(x + dx * 5, y + dy * 5, x + dx * 13, y + dy * 13, fill=mix("#ffffff", BGS, f), width=2)
            else:                                             # zwevende tekst
                self.text(x, y - f * 40, text=fx["text"], fill=mix(fx["color"], BGS, f * f),
                          font=("Consolas", 12, "bold"), anchor=fx["anchor"])
        self.fx = alive

    def _draw_aim_overlay(self):
        mx, my = self.mouse
        if self.aim_on.get() and self.aim_draw_fov.get():
            r = self.aim_fov.get()
            self.oval(mx - r, my - r, mx + r, my + r, outline=self.colors["fov"], dash=(4, 4))
        ax, ay = self.aim
        col = self.accent if self.lock else self.colors["crosshair"]
        if self.lock:
            self.line(ax, ay, *self.lock, fill=self.accent, dash=(2, 3))
            self.text(ax + 12, ay - 14, text="LOCK", fill=self.accent, font=("Consolas", 9, "bold"), anchor="w")
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            self.line(ax + dx * 4, ay + dy * 4, ax + dx * 11, ay + dy * 11, fill=col, width=2)
        self.oval(ax - 1, ay - 1, ax + 1, ay + 1, fill=col, outline="")

    def _tick(self):
        start = now = time.perf_counter()
        dt = max(0.001, min(0.05, now - self.last))           # echte tijd, blijft soepel bij een trage frame
        self.last = now
        self._step(dt, now)

        self.canvas.delete("dyn")
        pulse = (math.sin(now * 3) + 1) / 2
        visible = [b for t, b in self.bots.items() if self.show[t].get()]
        for bot in visible:                                   # gloed onder de voeten
            col = self.colors[bot.team]
            r = 105 + pulse * 5
            self.oval(bot.cx - r, FEET_Y - r * 0.16, bot.cx + r, FEET_Y + r * 0.16, fill=mix(BGS, col, 0.12), outline="")
            self.oval(bot.cx - 62, FEET_Y - 8, bot.cx + 62, FEET_Y + 8, outline=mix(BGS, col, 0.6))
        for bot in visible:
            self._draw_model(bot)
        self._draw_crate()
        if self.cham_on.get():                                # chams over de kist = door muren heen
            for bot in visible:
                self._draw_chams(bot)
        for bot in visible:
            if self._alive(bot.team):
                self._draw_esp(bot)
            elif bot.dead_at is not None:
                left = max(0, RESPAWN_TIME - (now - bot.dead_at))
                self.text(bot.cx + bot.ox, FEET_Y - 70, text=f"DEAD  {left:.1f}s", fill=DIM, font=("Consolas", 11, "bold"))
        self._draw_fx(now)
        acc = round(100 * self.hits / self.shots) if self.shots else 0
        self.text(14, SCENE_H - 12, anchor="sw", fill=DIM, font=("Consolas", 9),
                  text=f"M1: shoot (hold to spray)    kills {self.kills}    acc {acc}%")
        self._draw_aim_overlay()
        self.canvas.update_idletasks()                        # meteen tekenen, anders meet je het niet mee
        spent = int((time.perf_counter() - start) * 1000)
        if spent >= 14:                                       # al te traag, niet nog wachten
            self.root.after_idle(self._tick)
        else:
            self.root.after(max(1, 16 - spent), self._tick)


if __name__ == "__main__":
    try:    # Windows wacht standaard ~15 ms, dit zet het op 1 ms
        import ctypes
        ctypes.windll.winmm.timeBeginPeriod(1)
    except (AttributeError, OSError):
        pass
    root = tk.Tk()
    App(root)
    root.mainloop()