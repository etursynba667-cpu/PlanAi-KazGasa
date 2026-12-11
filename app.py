import io
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import streamlit as st
from matplotlib.patches import Arc, Rectangle

st.set_page_config(page_title="PlanAI — AI үй жобалау", page_icon="📐", layout="wide")

KIND = {
    "single": ("Бір қанатты есік", 0.9, "door"),
    "double": ("Қос қанатты есік", 1.4, "door"),
    "slide": ("Жылжымалы есік (купе)", 1.8, "door"),
    "entr": ("Кіреберіс есік", 1.0, "door"),
    "arch": ("Ашық арка", 1.2, "door"),
    "win": ("Стандартты терезе", 1.5, "win"),
    "pano": ("Панорамалық терезе", 2.4, "win"),
    "wc": ("Жуынатын бөлме терезесі", 0.6, "win"),
}
WALLS = {"N": "Солтүстік (жоғары)", "S": "Оңтүстік (төмен)", "W": "Батыс (сол)", "E": "Шығыс (оң)"}
TYPES = ["Қонақ бөлме", "Жатын бөлме", "Балалар бөлмесі", "Ас үй", "Жуынатын бөлме", "Дәліз", "Кабинет", "Қойма"]
TINT = {"Қонақ бөлме": "#eef5f1", "Жатын бөлме": "#eef1f8", "Балалар бөлмесі": "#f8f1ea", "Ас үй": "#f8f4e6",
        "Жуынатын бөлме": "#e6f3f7", "Дәліз": "#f1f1f1", "Кабинет": "#f2eef7", "Қойма": "#eeeeea"}
NEEDWIN = ["Қонақ бөлме", "Жатын бөлме", "Балалар бөлмесі", "Ас үй", "Кабинет"]
INK = "#1c2b35"

q = lambda v: round(v * 10) / 10
S = st.session_state


# ---------------------------------------------------------------- күй
def uid():
    S.uid += 1
    return S.uid


def init():
    S.uid, S.ver, S.ai = 0, 0, False
    S.rooms, S.ops = [], []

    def R(name, x, y, w, h):
        r = dict(id=uid(), name=name, type=name, x=x, y=y, w=w, h=h)
        S.rooms.append(r)
        return r

    def O(r, wall, kind, pos, swing="in", hinge="L"):
        S.ops.append(dict(id=uid(), rid=r["id"], wall=wall, kind=kind, pos=pos, swing=swing, hinge=hinge))

    a, b, c = R("Қонақ бөлме", 0, 0, 6, 4.5), R("Ас үй", 6, 0, 4, 4.5), R("Дәліз", 0, 4.5, 10, 1.5)
    d, e, f = R("Жатын бөлме", 0, 6, 4.5, 4), R("Балалар бөлмесі", 4.5, 6, 3, 4), R("Жуынатын бөлме", 7.5, 6, 2.5, 4)
    O(a, "N", "pano", 1.8); O(a, "S", "single", 0.8); O(a, "E", "arch", 1.4)
    O(b, "N", "win", 1.2); O(b, "S", "single", 2.6, "in", "R")
    O(c, "E", "entr", 0.25, "out")
    O(d, "N", "single", 0.8, "out"); O(d, "W", "win", 1.3)
    O(e, "N", "single", 0.7, "out", "R"); O(e, "S", "win", 0.75)
    O(f, "N", "single", 0.8, "out"); O(f, "S", "wc", 1.0)


if "rooms" not in S:
    init()


def room(i):
    return next((r for r in S.rooms if r["id"] == i), None)


def ops_of(i):
    return [p for p in S.ops if p["rid"] == i]


area = lambda r: r["w"] * r["h"]
KW = lambda p: KIND[p["kind"]][1]


# ---------------------------------------------------------------- геометрия
def geom(r, w):
    x, y, W, H = r["x"], r["y"], r["w"], r["h"]
    return {"N": ((x, y), (1, 0), (0, 1), W), "S": ((x, y + H), (1, 0), (0, -1), W),
            "W": ((x, y), (0, 1), (1, 0), H), "E": ((x + W, y), (0, 1), (-1, 0), H)}[w]


def inside(r, x, y):
    e = 1e-6
    return r["x"] + e < x < r["x"] + r["w"] - e and r["y"] + e < y < r["y"] + r["h"] - e


def interior(r, w):
    o, d, n, L = geom(r, w)
    c = 0
    for f in (0.25, 0.5, 0.75):
        px, py = o[0] + d[0] * L * f - n[0] * 0.2, o[1] + d[1] * L * f - n[1] * 0.2
        if any(k is not r and inside(k, px, py) for k in S.rooms):
            c += 1
    return c


thick = lambda r, w: 0.13 if interior(r, w) else 0.35


def overlaps():
    pairs = []
    for i, a in enumerate(S.rooms):
        for b in S.rooms[i + 1:]:
            if (a["x"] < b["x"] + b["w"] - .01 and b["x"] < a["x"] + a["w"] - .01 and
                    a["y"] < b["y"] + b["h"] - .01 and b["y"] < a["y"] + a["h"] - .01):
                pairs.append((a, b))
    return pairs


def fits_err(p, pos):
    L = geom(room(p["rid"]), p["wall"])[3]
    w = KW(p)
    if pos < -1e-9 or pos + w > L + 1e-9:
        return "Қабырға шекарасынан асып кетеді"
    for o in S.ops:
        if o is not p and o["rid"] == p["rid"] and o["wall"] == p["wall"] and \
                pos < o["pos"] + KW(o) - 1e-9 and o["pos"] < pos + w - 1e-9:
            return "Басқа есік не тереземен қабаттасады"
    return ""


def clamp_ops(r):
    for p in ops_of(r["id"]):
        L = geom(r, p["wall"])[3]
        if KW(p) > L:
            S.ops.remove(p)
            st.toast(f"{KIND[p['kind']][0]} қабырғаға сыймай, өшірілді")
        else:
            p["pos"] = max(0, min(p["pos"], q(L - KW(p))))


def has_access(r):
    for p in S.ops:
        if KIND[p["kind"]][2] != "door":
            continue
        o, d, n, _ = geom(room(p["rid"]), p["wall"])
        m = p["pos"] + KW(p) / 2
        for s in (-0.2, 0.2):
            if inside(r, o[0] + d[0] * m + n[0] * s, o[1] + d[1] * m + n[1] * s):
                return True
    return False


def magnet(r):
    bx, by, dx, dy = r["x"], r["y"], 0.5, 0.5
    for o in S.rooms:
        if o is r:
            continue
        for c in (o["x"] + o["w"], o["x"] - r["w"], o["x"], o["x"] + o["w"] - r["w"]):
            if abs(r["x"] - c) < dx:
                dx, bx = abs(r["x"] - c), c
        for c in (o["y"] + o["h"], o["y"] - r["h"], o["y"], o["y"] + o["h"] - r["h"]):
            if abs(r["y"] - c) < dy:
                dy, by = abs(r["y"] - c), c
    r["x"], r["y"] = q(max(0, bx)), q(max(0, by))


# ---------------------------------------------------------------- сызба
def render(sel_room=None, sel_op=None):
    fig, ax = plt.subplots(figsize=(11, 8))
    ax.set_aspect("equal")
    ax.axis("off")
    if S.rooms:
        ax.set_xlim(min(r["x"] for r in S.rooms) - 1.6, max(r["x"] + r["w"] for r in S.rooms) + 1.6)
        ax.set_ylim(max(r["y"] + r["h"] for r in S.rooms) + 1.6, min(r["y"] for r in S.rooms) - 1.6)
    for r in S.rooms:
        ax.add_patch(Rectangle((r["x"], r["y"]), r["w"], r["h"], fc=TINT.get(r["type"], "#eee"), ec="none", zorder=1))
    for r in S.rooms:
        for w in "NSWE":
            o, d, n, L = geom(r, w)
            t = thick(r, w)
            hor = w in "NS"
            ax.add_patch(Rectangle((o[0] - t / 2, o[1] - t / 2), L + t if hor else t, t if hor else L + t,
                                   fc=INK, ec="none", zorder=2))
    for p in S.ops:
        r = room(p["rid"])
        o, d, n, L = geom(r, p["wall"])
        t, w = thick(r, p["wall"]), KW(p)
        pt = lambda pos, off: (o[0] + d[0] * pos + n[0] * off, o[1] + d[1] * pos + n[1] * off)
        hor = p["wall"] in "NS"
        tt = t + 0.04
        ax.add_patch(Rectangle((o[0] + d[0] * p["pos"] - (0 if hor else tt / 2), o[1] + d[1] * p["pos"] - (tt / 2 if hor else 0)),
                               w if hor else tt, tt if hor else w, fc="#fbfcfd", ec="none", zorder=3))
        line = lambda a, b, c=INK, lw=1.0, ls="-": ax.plot([a[0], b[0]], [a[1], b[1]], color=c, lw=lw, ls=ls, zorder=4)
        k = p["kind"]
        if KIND[k][2] == "win":
            box = [pt(p["pos"], -t / 2), pt(p["pos"] + w, -t / 2), pt(p["pos"] + w, t / 2), pt(p["pos"], t / 2)]
            ax.add_patch(plt.Polygon(box, fill=False, ec=INK, lw=1, zorder=4))
            for off in ([-t / 6, 0, t / 6] if t > 0.2 else [0]):
                line(pt(p["pos"], off), pt(p["pos"] + w, off), "#2e86a8", 0.9)
        else:
            m = n if p["swing"] == "in" else (-n[0], -n[1])
            hp, op = (p["pos"], p["pos"] + w) if p["hinge"] == "L" else (p["pos"] + w, p["pos"])
            line(pt(p["pos"], -t / 2), pt(p["pos"], t / 2))
            line(pt(p["pos"] + w, -t / 2), pt(p["pos"] + w, t / 2))

            def leaf(hp, op, ln, lw):
                H, Oo = pt(hp, 0), pt(op, 0)
                line(H, (H[0] + m[0] * ln, H[1] + m[1] * ln), INK, lw)
                a1 = math.degrees(math.atan2(Oo[1] - H[1], Oo[0] - H[0]))
                a2 = math.degrees(math.atan2(m[1], m[0]))
                t1, t2 = (a1, a2) if (a2 - a1) % 360 < 180 else (a2, a1)
                ax.add_patch(Arc(H, 2 * ln, 2 * ln, theta1=t1, theta2=t2, color="#6f8796", lw=0.8, zorder=4))

            if k == "single":
                leaf(hp, op, w, 2)
            elif k == "entr":
                leaf(hp, op, w, 3)
            elif k == "double":
                leaf(p["pos"], p["pos"] + w / 2, w / 2, 2)
                leaf(p["pos"] + w, p["pos"] + w / 2, w / 2, 2)
            elif k == "slide":
                line(pt(p["pos"], -t / 6), pt(p["pos"] + w * .55, -t / 6), INK, 2.4)
                line(pt(p["pos"] + w * .45, t / 6), pt(p["pos"] + w, t / 6), INK, 2.4)
            else:
                line(pt(p["pos"], 0), pt(p["pos"] + w, 0), "#6f8796", 1, "--")
        if p["id"] == sel_op:
            ax.add_patch(Rectangle((min(pt(p["pos"], -.3)[0], pt(p["pos"] + w, .3)[0]), min(pt(p["pos"], -.3)[1], pt(p["pos"] + w, .3)[1])),
                                   abs(pt(p["pos"] + w, .3)[0] - pt(p["pos"], -.3)[0]), abs(pt(p["pos"] + w, .3)[1] - pt(p["pos"], -.3)[1]),
                                   fill=False, ec="#0b6e8a", lw=2, zorder=6))
    for r in S.rooms:
        ax.text(r["x"] + r["w"] / 2, r["y"] + r["h"] / 2, f"{r['name']}\n{r['w']:.1f} × {r['h']:.1f} м\n{area(r):.1f} м²",
                ha="center", va="center", fontsize=8, color="#14232e", zorder=5, linespacing=1.5)
        for w in "NSWE":
            if interior(r, w):
                continue
            o, d, n, L = geom(r, w)
            A = (o[0] - n[0] * .85, o[1] - n[1] * .85)
            B = (A[0] + d[0] * L, A[1] + d[1] * L)
            ax.annotate("", xy=A, xytext=B, arrowprops=dict(arrowstyle="|-|,widthA=.3,widthB=.3", lw=.7, color="#4f6573"), zorder=2)
            ax.text((A[0] + B[0]) / 2 - n[0] * .3, (A[1] + B[1]) / 2 - n[1] * .3, f"{L:.1f} м", fontsize=7,
                    color="#4f6573", ha="center", va="center", rotation=0 if w in "NS" else 90)
    for r in {id(x): x for pr in overlaps() for x in pr}.values():
        ax.add_patch(Rectangle((r["x"], r["y"]), r["w"], r["h"], fc=(.82, .21, .23, .14), ec="#d0363b", lw=3, zorder=6))
    sr = room(sel_room)
    if sr:
        ax.add_patch(Rectangle((sr["x"] - .08, sr["y"] - .08), sr["w"] + .16, sr["h"] + .16, fill=False, ec="#0b6e8a", lw=1.4, ls="--", zorder=6))
    return fig


def to_bytes(fig, fmt):
    b = io.BytesIO()
    fig.savefig(b, format=fmt, dpi=200, bbox_inches="tight", facecolor="white")
    return b.getvalue()


def make_dxf():
    s = "0\nSECTION\n2\nENTITIES\n"
    mm = lambda v: round(v * 1000)

    def L(layer, a, b, c, d):
        return f"0\nLINE\n8\n{layer}\n10\n{mm(a)}\n20\n{-mm(b)}\n30\n0\n11\n{mm(c)}\n21\n{-mm(d)}\n31\n0\n"

    for r in S.rooms:
        x, y, w, h = r["x"], r["y"], r["w"], r["h"]
        s += L("WALLS", x, y, x + w, y) + L("WALLS", x + w, y, x + w, y + h) + L("WALLS", x + w, y + h, x, y + h) + L("WALLS", x, y + h, x, y)
        s += f"0\nTEXT\n8\nTEXT\n10\n{mm(x + w / 2)}\n20\n{-mm(y + h / 2)}\n30\n0\n40\n200\n1\n{r['name']} {w:.1f}x{h:.1f} m\n"
    for p in S.ops:
        o, d, n, _ = geom(room(p["rid"]), p["wall"])
        a = (o[0] + d[0] * p["pos"], o[1] + d[1] * p["pos"])
        s += L("WINDOWS" if KIND[p["kind"]][2] == "win" else "DOORS", a[0], a[1], a[0] + d[0] * KW(p), a[1] + d[1] * KW(p))
    return (s + "0\nENDSEC\n0\nEOF\n").encode("utf-8")


# ---------------------------------------------------------------- AI тексеру
def ai_check():
    out = [("err", f"«{a['name']}» мен «{b['name']}» қабаттасып тұр. Бірін жылжытыңыз.") for a, b in overlaps()]
    if not any(p["kind"] == "entr" for p in S.ops):
        out.append(("warn", "Кіреберіс есік жоқ. Сыртқы қабырғаға «Кіреберіс есік» қойыңыз."))
    for r in S.rooms:
        mine, mn = ops_of(r["id"]), min(r["w"], r["h"])
        if r["type"] in NEEDWIN and not any(KIND[p["kind"]][2] == "win" for p in mine):
            out.append(("warn", f"«{r['name']}»: терезе жоқ. Табиғи жарық пен ауа алмасуы жеткіліксіз."))
        if not has_access(r):
            out.append(("err", f"«{r['name']}»: есік жетіспейді, бөлме тұйық қалды. Көрші бөлмемен шектес қабырғаға есік не арка қойыңыз."))
        if r["type"] == "Дәліз":
            if mn < 1.2:
                out.append(("warn", f"«{r['name']}» тым тар ({mn:.1f} м). Кемі 1,2 м болуы керек, дәлізді кеңейтіңіз."))
            if area(r) > 12 or mn > 2.4:
                out.append(("warn", f"«{r['name']}» тым үлкен ({area(r):.1f} м²). Артық аумақты көрші бөлмелерге беріңіз."))
        if r["type"] == "Жатын бөлме" and area(r) < 9:
            out.append(("warn", f"«{r['name']}» шағын ({area(r):.1f} м²). Жатын бөлме кемі 9 м² болғаны жөн."))
    if not out:
        out.append(("ok", "Жоспар таза. Елеулі ескерту табылмады."))
    return out


# ---------------------------------------------------------------- интерфейс
st.markdown("""<style>
.block-container{padding-top:1.2rem;max-width:1500px}
h1{font-size:1.7rem!important;margin-bottom:0}
.stTabs [data-baseweb="tab"]{font-weight:700}
</style>""", unsafe_allow_html=True)
st.title("📐 PlanAI")
st.caption("AI үй жобалау: бөлме, есік және терезе жоспары")

left, right = st.columns([2.2, 1])
bump = lambda: S.__setitem__("ver", S.ver + 1)

with right:
    t1, t2, t3 = st.tabs(["Бөлмелер", "Есік пен терезе", "Талдау және экспорт"])

    # ---- Бөлмелер
    with t1:
        with st.form("add_room", clear_on_submit=False):
            st.markdown("**Жаңа бөлме қосу**")
            c1, c2 = st.columns(2)
            n_name = c1.text_input("Атауы", "Жаңа бөлме")
            n_type = c2.selectbox("Түрі", TYPES, index=7)
            c3, c4 = st.columns(2)
            n_w = c3.number_input("Ені, м", 1.0, 30.0, 3.0, 0.1)
            n_h = c4.number_input("Ұзындығы, м", 1.0, 30.0, 3.0, 0.1)
            if st.form_submit_button("Бөлме қосу", type="primary", use_container_width=True):
                y = q(max([r["y"] + r["h"] for r in S.rooms] + [0]) + 1)
                nr = dict(id=uid(), name=n_name.strip() or "Жаңа бөлме", type=n_type, x=0.0, y=y, w=q(n_w), h=q(n_h))
                S.rooms.append(nr)
                S.sel_room = nr["id"]
                bump()
                st.rerun()
        if S.rooms:
            ids = [r["id"] for r in S.rooms]
            if S.get("sel_room") not in ids:
                S.sel_room = ids[0]
            sid = st.selectbox("Бөлме таңдау", ids, key="sel_room",
                               format_func=lambda i: f"{room(i)['name']} · {area(room(i)):.1f} м²")
            r = room(sid)
            k = f"{sid}_{S.ver}"
            c1, c2 = st.columns(2)
            r["name"] = c1.text_input("Атауы", r["name"], key=f"nm{k}") or r["name"]
            r["type"] = c2.selectbox("Түрі", TYPES, index=TYPES.index(r["type"]) if r["type"] in TYPES else 7, key=f"ty{k}")
            c1, c2 = st.columns(2)
            nw = c1.number_input("Ені, м", 1.0, 40.0, float(r["w"]), 0.1, key=f"w{k}")
            nh = c2.number_input("Ұзындығы, м", 1.0, 40.0, float(r["h"]), 0.1, key=f"h{k}")
            if (nw, nh) != (r["w"], r["h"]):
                r["w"], r["h"] = q(nw), q(nh)
                clamp_ops(r)
            c1, c2 = st.columns(2)
            r["x"] = q(c1.number_input("X орны, м", 0.0, 60.0, float(r["x"]), 0.1, key=f"x{k}"))
            r["y"] = q(c2.number_input("Y орны, м", 0.0, 60.0, float(r["y"]), 0.1, key=f"y{k}"))

            def rotate():
                r["w"], r["h"] = r["h"], r["w"]
                clamp_ops(r)
                bump()

            def snap_grid(rr):
                for kk in ("x", "y", "w", "h"):
                    rr[kk] = q(rr[kk])
                bump()

            def do_magnet():
                magnet(r)
                bump()

            def delete():
                S.rooms.remove(r)
                S.ops = [p for p in S.ops if p["rid"] != r["id"]]
                bump()

            c1, c2 = st.columns(2)
            c1.button("↻ 90° бұру", on_click=rotate, use_container_width=True)
            c2.button("🧲 Магнитпен жабыстыру", on_click=do_magnet, use_container_width=True)
            c1, c2 = st.columns(2)
            c1.button("10 см торға туралау", on_click=snap_grid, args=(r,), use_container_width=True)
            c2.button("Бөлмені өшіру", on_click=delete, use_container_width=True)
            if st.button("Барлығын торға туралау", use_container_width=True):
                for rr in S.rooms:
                    snap_grid(rr)
                st.rerun()
        else:
            st.info("Бөлме жоқ. Жоғарыдан қосыңыз.")

    # ---- Есік пен терезе
    with t2:
        if not S.rooms:
            st.info("Алдымен бөлме қосыңыз.")
        else:
            st.markdown("**Жаңа элемент орнату**")
            rid = st.selectbox("Бөлме", [r["id"] for r in S.rooms], format_func=lambda i: room(i)["name"], key="op_room")
            wall = st.radio("Қабырға", list(WALLS), format_func=WALLS.get, horizontal=True)
            kind = st.selectbox("Түрі", list(KIND), format_func=lambda k: f"{KIND[k][0]} ({round(KIND[k][1] * 1000)} мм)")
            if st.button("Орнату", type="primary", use_container_width=True):
                p = dict(id=uid(), rid=rid, wall=wall, kind=kind, pos=0.0, swing="in", hinge="L")
                L = geom(room(rid), wall)[3]
                pos, ok = 0.3, False
                while pos + KW(p) <= L + 1e-9:
                    if not fits_err(p, q(pos)):
                        p["pos"], ok = q(pos), True
                        break
                    pos += 0.1
                if ok:
                    S.ops.append(p)
                    S.sel_op = p["id"]
                    bump()
                    st.rerun()
                else:
                    st.error("Бұл қабырғада орын жеткіліксіз.")
            st.divider()
            if S.ops:
                oids = [p["id"] for p in S.ops]
                if S.get("sel_op") not in oids:
                    S.sel_op = oids[0]
                oid = st.selectbox("Орнатылған элемент", oids, key="sel_op", format_func=lambda i: (
                    lambda p: f"{KIND[p['kind']][0]} · {room(p['rid'])['name']} · {WALLS[p['wall']].split(' ')[0]}")(next(x for x in S.ops if x["id"] == i)))
                p = next(x for x in S.ops if x["id"] == oid)
                L = geom(room(p["rid"]), p["wall"])[3]
                hi = round(L - KW(p), 1)
                if hi > 0:
                    v = st.slider("Қабырға бойымен орны, м", 0.0, hi, float(min(p["pos"], hi)), 0.1, key=f"pos{oid}_{S.ver}")
                    err = fits_err(p, q(v))
                    if err:
                        st.error(err)
                    else:
                        p["pos"] = q(v)
                else:
                    st.warning("Қабырға тым қысқа, элемент сыймайды.")

                def flip(key, a, b):
                    p[key] = b if p[key] == a else a
                    bump()

                if KIND[p["kind"]][2] == "door":
                    c1, c2 = st.columns(2)
                    c1.button(f"Ашылу: {'ішке' if p['swing'] == 'in' else 'сыртқа'} ⇄", on_click=flip, args=("swing", "in", "out"),
                              disabled=p["kind"] in ("arch", "slide"), use_container_width=True)
                    c2.button(f"Ілмек: {'сол' if p['hinge'] == 'L' else 'оң'} ⇄", on_click=flip, args=("hinge", "L", "R"),
                              disabled=p["kind"] not in ("single", "entr", "double"), use_container_width=True)

                def del_op():
                    S.ops.remove(p)
                    bump()

                st.button("Элементті өшіру", on_click=del_op, use_container_width=True)
            else:
                st.info("Әзірге есік не терезе жоқ.")

    # ---- Талдау және экспорт
    with t3:
        if st.button("AI талдау жасау", type="primary", use_container_width=True):
            S.ai = True
        if S.ai:
            for lvl, txt in ai_check():
                {"err": st.error, "warn": st.warning, "ok": st.success}[lvl](txt)
        st.markdown("**Бөлме аудандары мен жарық**")
        rows = []
        for r in S.rooms:
            wa = sum(KW(p) * 1.5 for p in ops_of(r["id"]) if KIND[p["kind"]][2] == "win")
            rt = wa / area(r) * 100
            rows.append({"Бөлме": r["name"], "Өлшемі": f"{r['w']:.1f} × {r['h']:.1f} м", "Аудан, м²": round(area(r), 1),
                         "Жарық": f"{rt:.0f}%" if (r["type"] in NEEDWIN or wa) else "—"})
        if rows:
            st.dataframe(rows, hide_index=True, use_container_width=True)
        st.metric("Жалпы аудан", f"{sum(area(r) for r in S.rooms):.1f} м²")
        st.caption("Жарық: терезе ауданының (биіктігі 1,5 м) еден ауданына қатынасы. Тұрғын бөлмеге кемі 12,5% ұсынылады.")
        st.markdown("**Экспорт**")
        slot = st.container()

with left:
    if S.rooms:
        fig = render(S.get("sel_room"), S.get("sel_op") if S.ops else None)
        pairs = overlaps()
        if pairs:
            st.error("Қабаттасу бар: " + "; ".join(f"«{a['name']}» мен «{b['name']}»" for a, b in pairs))
        st.pyplot(fig, use_container_width=True)
        png, pdf = to_bytes(fig, "png"), to_bytes(fig, "pdf")
        plt.close(fig)
        with slot:
            c1, c2, c3 = st.columns(3)
            c1.download_button("PNG", png, "planai.png", "image/png", use_container_width=True)
            c2.download_button("PDF", pdf, "planai.pdf", "application/pdf", use_container_width=True)
            c3.download_button("DXF", make_dxf(), "planai.dxf", "application/dxf", use_container_width=True)
    else:
        st.info("Жоспар бос. Оң жақтан бөлме қосыңыз.")
