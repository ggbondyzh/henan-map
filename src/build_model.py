# -*- coding: utf-8 -*-
"""Build the Henan 2D map model: 18 city pieces -> one assembled map, plus a nested board layer."""
import json, math, os
import numpy as np
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union

W_H = 1000.0          # canvas width in SVG units
PAD = 0.10            # margin around the province

# 原图取色（由扫描件逐市取色还原）
PALETTE = {
    "郑州市": "#dbb5cb", "开封市": "#e4e2b3", "洛阳市": "#dcb5a1", "平顶山市": "#e4ddac",
    "安阳市": "#abc55a", "鹤壁市": "#dcbaaa", "新乡市": "#e2bb6d", "焦作市": "#a1bd53",
    "濮阳市": "#e2beda", "许昌市": "#9ab453", "漯河市": "#ccb4a4", "三门峡市": "#abbc52",
    "南阳市": "#e3b4cc", "商丘市": "#d4accb", "信阳市": "#eae3b5", "周口市": "#dcb265",
    "驻马店市": "#aabc4b", "济源市": "#ccb26c",
}

# ---------- 板块划分 ----------
# 口径一：中原文化五大子文化区（对应豫中、豫东、豫西、豫南、豫北）
CULTURE = [
    ("豫北", "河内文化区", ["安阳市", "鹤壁市", "新乡市", "濮阳市", "焦作市", "济源市"], "#6f9e4a",
     "以焦作、济源（河内、覃怀）为中心。夏代迁都河内“原”，《尚书·禹贡》载“覃怀底绩，至于衡漳”；秦汉以后覃怀、河内一直是河朔名邦。北缘接太行山区的磁山、后冈一系商文化谱系。",
     "殷墟甲骨文 · 朝歌卫国 · 河内覃怀 · 邺城遗韵",
     "中原官话为主；济源、孟州及太行山前属晋语，安阳东部属冀鲁官话"),
    ("豫西", "河洛文化区", ["三门峡市", "洛阳市", "平顶山市"], "#c96f3a",
     "以洛阳、嵩山为核心，东至荥阳、西至潼关函谷关。仰韶—庙底沟—王湾—新砦—二里头一脉相承，2020年文旅部批复在洛阳设立“河洛文化生态保护实验区”，被誉为中华文化的主根主脉。",
     "仰韶庙底沟 · 二里头夏都 · 汉魏洛阳城 · 隋唐洛阳城",
     "中原官话洛黄片"),
    ("豫中", "天中文化区", ["郑州市", "许昌市", "漯河市"], "#b5769f",
     "“豫州为九州之中”，郑韩故都、许都与汉魏之交的中枢。裴李岗、大河村、王城岗、瓦店构成中原核心聚落群，郑州商城为商代早期都城。",
     "裴李岗 · 大河村彩陶 · 商城古都 · 许都 · 说文解字",
     "中原官话郑开片"),
    ("豫东", "黄淮文化区", ["开封市", "商丘市", "周口市"], "#5b7fb3",
     "黄河中下游与淮河上游交汇之地，水文化、商文化、汉文化三位一体。汴京、睢阳、陈州皆为古都，淮阳太昊陵传伏羲，鹿邑太清宫为老子故里。",
     "北宋东京城 · 州桥遗址 · 应天书院 · 宋都古城 · 太昊陵",
     "中原官话商周片、开淮片"),
    ("豫南", "楚文化区", ["南阳市", "信阳市", "驻马店市"], "#d4557f",
     "先秦周代楚地文化遗存，方城楚长城、申楚旧地即在此。汝南为“豫州之中”即天中，盘古、梁祝、重阳、嫘祖等创世传说在此密集（汝南与豫中天中文化区在文献中常交错）。",
     "宛城医圣 · 方城楚长城 · 独山玉 · 盘古梁祝嫘祖",
     "南阳属西南官话，信阳属江淮官话，驻马店属中原官话"),
]

# 各市的文化坐标（代表遗址 / 古国都城 / 文化符号）
CULT_TAGS = {
    "郑州市": "新郑裴李岗（裴李岗文化）· 大河村仰韶彩陶 · 郑州商城（商代早期都城）· 登封王城岗 · 嵩山少林 · 黄帝故里",
    "开封市": "北宋东京城与州桥遗址 · 《清明上河图》· 大宋武侠城 · 朱仙镇 · 兰考焦桐",
    "洛阳市": "偃师二里头（夏都）· 汉魏洛阳城 · 隋唐洛阳城 · 龙门石窟 · 白马寺 · 函谷关《道德经》· 玄奘故里",
    "平顶山市": "叶县叶公问政 · 应国墓地青铜器 · 宝丰曹魏故里与汝瓷 · 汝州风穴寺 · 鲁山人化石与昭君故里",
    "安阳市": "殷墟与甲骨文 · 洹北商城 · 中国文字博物馆 · 红旗渠 · 太行大峡谷 · 岳飞庙",
    "鹤壁市": "朝歌（殷商晚期都城）· 卫国辛村遗址与康侯簋 · 云梦山鬼谷子 · 淇河与浚县 · 大伾山",
    "新乡市": "牧野之战与比干庙 · 潞王陵 · 卫河 · 辉县百泉 · 新乡贤（史来贺等）",
    "焦作市": "河内郡与覃怀（禹贡“覃怀底绩”）· 陈家沟竹林七贤 · 云台山 · 太极拳 · 嘉应观",
    "濮阳市": "帝丘卫国与戚城会盟 · 西水坡遗址（中华龙都·龙图腾）· 仓颉庙与造字传说 · 孙子兵法城",
    "许昌市": "许都曹魏故都 · 曹丞相府 · 灞陵桥关羽夜读春秋 · 禹王锁蛟井 · 青凉山",
    "漯河市": "舞阳贾湖遗址（骨笛·八千年前）· 许慎《说文解字》与漯水 · 沙澧 · 漯河食品城",
    "三门峡市": "渑池仰韶村 · 陕县庙底沟与虢国墓地 · 西坡遗址 · 陕州地坑院 · 灵宝函谷关老子《道德经》· 黄河三峡",
    "南阳市": "宛城（医圣张仲景故里）· 卧龙岗诸葛亮躬耕 · 方城楚长城 · 独山玉 · 南阳府衙与汉画馆",
    "商丘市": "宋都睢阳与南都 · 应天书院 · 商丘古城 · 芒砀山汉梁王陵 · 燧皇陵 · 阏伯台",
    "信阳市": "申楚旧地与固始侯古堆（黄国）· 鸡公山 · 大别山 · 信阳毛尖 · 淮河南岸南北文化交汇",
    "周口市": "陈州淮阳太昊陵（伏羲）· 鹿邑太清宫（老子故里）· 项城 · 沙颍河 · 羲皇故都与道教祖庭",
    "驻马店市": "汝南天中 · 泌阳盘古 · 汝南梁祝 · 上蔡重阳 · 西平嫘祖 · 嵖岈山 · 确山竹沟",
    "济源市": "轵邑（战国四轵）· 覃怀（禹贡）· 济渎庙 · 王屋山愚公移山 · 黄河三峡 · 五龙口",
}
BASES = {"culture": {"name": "中原文化五大子文化区", "boards": CULTURE}}
# 工具栏用的短名（图例与面包屑仍用全称）
SHORT_BOARD = {
    "culture": {"豫北": "豫北", "豫西": "豫西", "豫中": "豫中", "豫南": "豫南", "豫东": "豫东"},
}
METRO = {"郑州市", "洛阳市", "开封市", "新乡市", "焦作市", "许昌市", "平顶山市", "漯河市", "济源市"}

R = 6378137.0
def merc(lon, lat):
    return R * math.radians(lon), R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))

def load(p):
    return json.load(open(p, encoding="utf-8"))

def rings_of(geom):
    out = []
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    for poly in polys:
        for i, ring in enumerate(poly):
            out.append((np.asarray(ring, dtype=np.float64), i == 0))
    return out

city_raw = load("henan_full.json")
cities_raw = [{"name": f["properties"]["name"], "code": f["properties"]["adcode"],
               "geom": f["geometry"], "rings": rings_of(f["geometry"])} for f in city_raw["features"]]

allx, ally = [], []
for c in cities_raw:
    for ring, _ in c["rings"]:
        for lon, lat in ring:
            x, y = merc(lon, lat); allx.append(x); ally.append(y)
minx, maxx, miny, maxy = min(allx), max(allx), min(ally), max(ally)
scale = (W_H * (1 - 2 * PAD)) / (maxx - minx)
CW = W_H
CH = (maxy - miny) * scale + W_H * 2 * PAD
OX = (CW - (maxx - minx) * scale) / 2.0
OY = W_H * PAD

def proj(lon, lat):
    x, y = merc(lon, lat)
    return (OX + (x - minx) * scale, OY + (maxy - y) * scale)

def proj_arr(lon, lat):
    """向量化投影（供 shapely transform 使用）。"""
    x = R * np.radians(lon)
    y = R * np.log(np.tan(np.pi / 4 + np.radians(lat) / 2))
    return OX + (x - minx) * scale, OY + (maxy - y) * scale

def path_of(rings):
    parts = []
    for ring, _ in rings:
        pts = [proj(lo, la) for lo, la in ring]
        parts.append("M" + "L".join("%.1f %.1f" % p for p in pts) + "Z")
    return "".join(parts)

def pip(pt, rings):
    x, y = pt; inside = False
    for ring, _ in rings:
        n = len(ring)
        for i in range(n):
            x1, y1 = ring[i]; x2, y2 = ring[(i + 1) % n]
            if (y1 > y) != (y2 > y):
                if x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                    inside = not inside
    return inside

def label_point(rings):
    P = []
    biggest = None
    for ring, is_ext in rings:
        Q = np.array([proj(lo, la) for lo, la in ring])
        if is_ext:
            P.extend(Q.tolist())
            if biggest is None or len(Q) > len(biggest):
                biggest = Q
    P = np.array(P)
    centroid = biggest.mean(axis=0)
    cand = (float(centroid[0]), float(centroid[1]))
    if not pip(cand, rings):
        xs, ys = P[:, 0], P[:, 1]
        bx0, bx1, by0, by1 = xs.min(), xs.max(), ys.min(), ys.max()
        sx = max((bx1 - bx0) / 30.0, 0.5); sy = max((by1 - by0) / 30.0, 0.5)
        bestd, bestp = -1, cand
        for yy in np.arange(by0, by1 + 1e-9, sy):
            for xx in np.arange(bx0, bx1 + 1e-9, sx):
                p = (float(xx), float(yy))
                if not pip(p, rings):
                    continue
                d = np.sqrt(((P - np.array(p)) ** 2).sum(axis=1)).min()
                if d > bestd:
                    bestd, bestp = d, p
        cand = bestp
    clr = float(np.sqrt(((P - np.array(cand)) ** 2).sum(axis=1)).min())
    return cand, clr, (float(centroid[0]), float(centroid[1]))

def short(n):
    for suf in ("市", "县", "区"):
        if n.endswith(suf) and len(n) > 2:
            return n[:-1]
    return n

cities = []
LABEL_ADJ = {"鹤壁市": (15, 5)}
LABEL_ABS = {"安阳市": (583, 130), "三门峡市": (170, 380)}
FONT_OVERRIDE = {"安阳市": 18.5, "鹤壁市": 12.0, "三门峡市": 15.0, "濮阳市": 13.5, "济源市": 13.0}
for c in cities_raw:
    n = c["name"]
    lp, clr, cen = label_point(c["rings"])
    ax, ay = LABEL_ADJ.get(n, (0, 0))
    lx, ly = lp[0] + ax, lp[1] + ay
    if n in LABEL_ABS:
        lx, ly = LABEL_ABS[n]
    xs = [proj(lo, la)[0] for ring, _ in c["rings"] for lo, la in ring]
    ys = [proj(lo, la)[1] for ring, _ in c["rings"] for lo, la in ring]
    fs = FONT_OVERRIDE.get(n, max(12.5, min(26.0, clr * 0.82)))
    cities.append({
        "name": n, "short": short(n), "code": c["code"], "color": PALETTE[n],
        "path": path_of(c["rings"]), "lx": round(lx, 1), "ly": round(ly, 1),
        "cx": round(cen[0], 1), "cy": round(cen[1], 1), "fs": round(fs, 1),
        "cult": CULT_TAGS[n],
        "bbox": [round(min(xs), 1), round(min(ys), 1), round(max(xs), 1), round(max(ys), 1)],
        "metro": n in METRO,
    })

# ---------- 板块边界（真实并集轮廓） ----------
def shapely_of(c):
    polys = c["geom"]["coordinates"] if c["geom"]["type"] == "MultiPolygon" else [c["geom"]["coordinates"]]
    gs = []
    for poly in polys:
        shell = poly[0]
        holes = poly[1:]
        gs.append(Polygon(shell, holes))
    return gs[0] if len(gs) == 1 else MultiPolygon(gs)

geo = {c["name"]: shapely_of(c) for c in cities_raw}

def union_path(geom):
    parts = []
    polys = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
    for poly in polys:
        for ring in [poly.exterior] + list(poly.interiors):
            pts = [proj(lo, la) for lo, la in ring.coords]
            parts.append("M" + "L".join("%.1f %.1f" % p for p in pts) + "Z")
    return "".join(parts)

def proj_rings(geom):
    out = []
    polys = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
    for poly in polys:
        for ring in [poly.exterior] + list(poly.interiors):
            out.append(np.array([proj(lo, la) for lo, la in ring.coords]))
    return out

def pip_proj(pt, rings):
    x, y = pt; inside = False
    for ring in rings:
        n = len(ring)
        for i in range(n):
            x1, y1 = ring[i]; x2, y2 = ring[(i + 1) % n]
            if (y1 > y) != (y2 > y):
                if x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                    inside = not inside
    return inside

def max_inscribed(geom_wgs, avoid_pts=(), min_gap=26.0):
    """最大内切点（在投影坐标下用 shapely 腐蚀求解），并避开已有标注点。"""
    from shapely.ops import transform as sh_transform
    from shapely.geometry import Point
    pg = sh_transform(lambda x, y: proj_arr(x, y), geom_wgs)
    lo, hi = 0.0, 160.0
    for _ in range(26):
        mid = (lo + hi) / 2.0
        er = pg.buffer(-mid)
        if er.is_empty or er.area <= 0:
            hi = mid
        else:
            lo = mid
    cands = []
    for f in (1.0, 0.95, 0.88, 0.78, 0.66, 0.54, 0.42, 0.3):
        er = pg.buffer(-lo * f)
        if er.is_empty:
            continue
        x0, y0, x1, y1 = er.bounds
        for yy in np.arange(y0, y1 + 1e-9, 3.0):
            for xx in np.arange(x0, x1 + 1e-9, 3.0):
                pt = Point(float(xx), float(yy))
                if er.contains(pt):
                    cands.append(pt)
        cands.append(er.representative_point())
    if not cands:
        return (float(pg.centroid.x), float(pg.centroid.y)), 0.0
    scored = []
    for pt in cands:
        clr = float(pg.boundary.distance(pt))
        gap = min((math.hypot(pt.x - q[0], pt.y - q[1]) for q in avoid_pts), default=999.0)
        scored.append((clr, gap, pt))
    best_clr = max(s[0] for s in scored)
    good = [s for s in scored if s[0] >= best_clr * 0.5]
    pick = max(good, key=lambda s: s[1]) if good else max(scored, key=lambda s: s[0])
    return (float(pick[2].x), float(pick[2].y)), pick[0]

boards_out = {}
CITY_LABEL_PTS = [(c["lx"], c["ly"]) for c in cities]
for key, base in BASES.items():
    arr = []
    for name, sub, members, color, desc, symbol, dialect in base["boards"]:
        u = unary_union([geo[m] for m in members])
        lpt, _clr = max_inscribed(u, avoid_pts=CITY_LABEL_PTS)
        lx, ly = lpt
        arr.append({"key": name, "name": name, "sub": sub, "short": SHORT_BOARD[key][name],
                    "color": color, "desc": desc, "symbol": symbol, "dialect": dialect,
                    "cities": members, "outline": union_path(u),
                    "lx": round(lx, 1), "ly": round(ly, 1),
                    "bbox": [round(min(p[0] for p in [proj(lo, la) for c2 in cities_raw if c2["name"] in members for ring, _ in c2["rings"] for lo, la in ring]), 1),
                             round(min(p[1] for p in [proj(lo, la) for c2 in cities_raw if c2["name"] in members for ring, _ in c2["rings"] for lo, la in ring]), 1),
                             round(max(p[0] for p in [proj(lo, la) for c2 in cities_raw if c2["name"] in members for ring, _ in c2["rings"] for lo, la in ring]), 1),
                             round(max(p[1] for p in [proj(lo, la) for c2 in cities_raw if c2["name"] in members for ring, _ in c2["rings"] for lo, la in ring]), 1)]})
    boards_out[key] = {"name": base["name"], "boards": arr}

DATA = {"view": {"w": round(CW, 1), "h": round(CH, 1)}, "cities": cities, "bases": boards_out}

tpl = open("model_simple.html", encoding="utf-8").read()
html = tpl.replace("/*__DATA__*/", json.dumps(DATA, ensure_ascii=False, separators=(",", ":")))
open("henan_2d_model.html", "w", encoding="utf-8").write(html)
print("wrote henan_2d_model.html (%.1f KB)" % (len(html.encode("utf-8")) / 1024))

feats = []
for f in city_raw["features"]:
    p = dict(f["properties"])
    p.update({"level": "city", "parent": "河南省", "color": PALETTE[p["name"]],
              "board_culture": next(b[0] for b in CULTURE if p["name"] in b[2]),
              "sub_culture": next(b[1] for b in CULTURE if p["name"] in b[2]),
              "cult_tags": CULT_TAGS[p["name"]]})
    feats.append({"type": "Feature", "properties": p, "geometry": f["geometry"]})
json.dump({"type": "FeatureCollection", "features": feats},
          open("henan_2d_model.geojson", "w", encoding="utf-8"), ensure_ascii=False)
print("wrote henan_2d_model.geojson (%d features)" % len(feats))

for key in BASES:
    print("--", key)
    for b in boards_out[key]["boards"]:
        print("   %-14s %s  n=%d  label=(%.0f,%.0f)  %s" %
              (b["name"], b["color"], len(b["cities"]), b["lx"], b["ly"], "、".join(b["cities"])))
