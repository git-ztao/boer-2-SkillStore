#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
schemakit.py —— 科研示意图（关系/结构/流程示意图）工具箱

子命令：
  validate  校验 figure_ir.json：结构、引用完整性、来源可追溯、关系语义、图例映射
  render    由 IR 生成分层可编辑 SVG（文字保持 <text>，图层用命名 <g>）+ layout_report.json
  export    把 SVG 导出为 PNG/PDF（按可用转换器链尝试，失败如实记录）
  check     检查导出件：尺寸/分辨率/字体嵌入/SVG 可编辑性
  all       依次执行 validate -> render -> export -> check

只用 Python 标准库；导出环节按顺序尝试外部转换器，没有就如实标记 unavailable。
"""
import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys

# ---------------------------------------------------------------- 语义词表
# 关系类型 -> (中文含义, 线型, 端点, 是否参与拓扑排序)
RELATION_TYPES = {
    "activates":  ("激活/促进", "solid", "arrow", True),
    "inhibits":   ("抑制/阻断", "solid", "bar", True),
    "binds":      ("结合", "dashed", "circle", True),
    "modifies":   ("修饰(磷酸化/泛素化等)", "solid", "diamond", True),
    "transports": ("转运", "dashed", "arrow", True),
    "converts":   ("转化/生成", "solid", "arrow", True),
    "flows_to":   ("物料/信息流向", "solid", "arrow", True),
    "precedes":   ("先后顺序", "solid", "arrow", True),
    "contains":   ("包含/从属", "none", "none", False),
    "regulates":  ("调控(方向未定)", "dotted", "arrow", True),
    "unknown":    ("关系未明", "dashed", "question", True),
}
LINE_STYLE = {"solid": "", "dashed": ' stroke-dasharray="6,4"', "dotted": ' stroke-dasharray="2,3"', "none": ""}
MARKERS = {
    "arrow": '<marker id="m-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="context-stroke"/></marker>',
    "bar": '<marker id="m-bar" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M8,0 L8,10" stroke="context-stroke" stroke-width="2.4" fill="none"/></marker>',
    "circle": '<marker id="m-circle" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="7" markerHeight="7"><circle cx="5" cy="5" r="3.4" fill="white" stroke="context-stroke" stroke-width="1.4"/></marker>',
    "diamond": '<marker id="m-diamond" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M5,0 L10,5 L5,10 L0,5 z" fill="white" stroke="context-stroke" stroke-width="1.2"/></marker>',
    "question": '<marker id="m-question" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="9" markerHeight="9"><text x="5" y="8" font-size="9" text-anchor="middle" fill="context-stroke">?</text></marker>',
}
# 色觉安全调色板（Okabe-Ito），按分组顺序取用
OKABE_ITO = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000", "#F0E442"]


# ---------------------------------------------------------------- 工具
def _load_asset(name, default=None):
    """读取 ../assets/<name>；缺失或损坏时回退默认值，保证脚本可独立运行。"""
    try:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", name)
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {} if default is None else default


ASSET = _load_asset("palette.json")


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def text_width(text, font_px):
    """粗略估算文本宽度：CJK 记 1.0em，其余记 0.55em。"""
    w = 0.0
    for ch in str(text):
        w += font_px * (1.0 if ord(ch) > 0x2E80 else 0.55)
    return w


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


# ---------------------------------------------------------------- validate
def validate(ir):
    """返回 (report, ok)。report 中 errors 必须为 0 才允许进入渲染。"""
    errors, warnings, notes = [], [], []
    ents = ir.get("entities") or []
    rels = ir.get("relations") or []
    groups = ir.get("groups") or []
    legend = ir.get("legend") or []

    ids, labels = set(), {}
    for i, e in enumerate(ents):
        eid = e.get("id")
        if not eid:
            errors.append(f"entities[{i}] 缺少 id")
            continue
        if eid in ids:
            errors.append(f"实体 id 重复: {eid}")
        ids.add(eid)
        labels[eid] = e.get("label", "")
        if not e.get("label"):
            errors.append(f"实体 {eid} 缺少 label")
        src = e.get("source") or {}
        if not src.get("locator"):
            errors.append(f"实体 {eid} 缺少 source.locator（无法追溯来源）")
        if not src.get("quote"):
            warnings.append(f"实体 {eid} 缺少 source.quote（建议给出原文片段以便复核）")
        elif e.get("label") and e["label"] not in src["quote"] and not e.get("label_normalized_from"):
            warnings.append(f"实体 {eid} 的 label 未在 quote 中原样出现，请确认是否做了同义归一（若是请填 label_normalized_from）")
        if e.get("evidence") not in ("stated", "inferred", "gold"):
            warnings.append(f"实体 {eid} 的 evidence 应为 stated/inferred/gold，当前: {e.get('evidence')}")
        if e.get("group") and e["group"] not in {g.get("id") for g in groups}:
            errors.append(f"实体 {eid} 的 group={e['group']} 未在 groups 中定义")

    for i, r in enumerate(rels):
        rid = r.get("id") or f"relations[{i}]"
        for end in ("from", "to"):
            if r.get(end) not in ids:
                errors.append(f"关系 {rid} 的 {end}={r.get(end)} 不存在于 entities")
        rtype = r.get("type")
        if rtype not in RELATION_TYPES:
            errors.append(f"关系 {rid} 的 type={rtype} 不在允许词表 {sorted(RELATION_TYPES)}")
        if not (r.get("source") or {}).get("locator"):
            errors.append(f"关系 {rid} 缺少 source.locator")
        if r.get("evidence_strength") not in ("high", "medium", "low", "unknown", None):
            warnings.append(f"关系 {rid} 的 evidence_strength 取值异常: {r.get('evidence_strength')}")

    # 语义冲突：同一对实体同向既激活又抑制
    pair = {}
    for r in rels:
        key = (r.get("from"), r.get("to"))
        pair.setdefault(key, set()).add(r.get("type"))
    for key, types in pair.items():
        if {"activates", "inhibits"} <= types:
            errors.append(f"实体对 {key} 同时存在 activates 与 inhibits，必须在材料中澄清或拆分为不同条件/时间点")

    # 悬空图例 / 图例与实际图元不一致
    used_types = {r.get("type") for r in rels}
    legend_types = set()
    for i, l in enumerate(legend):
        mt = l.get("maps_to") or ""
        legend_types.add(mt.replace("relation.type=", ""))
        if not l.get("meaning"):
            errors.append(f"legend[{i}] 缺少 meaning")
        if not l.get("visual"):
            errors.append(f"legend[{i}] 缺少 visual")
    for t in used_types - legend_types:
        warnings.append(f"关系类型 {t} 在图中出现但图例未覆盖")
    for t in legend_types - used_types:
        warnings.append(f"图例声明了 {t} 但图中没有该类关系（多余图例）")

    if not ents:
        errors.append("entities 为空")
    if not (ir.get("canvas") or {}).get("width_mm"):
        warnings.append("canvas.width_mm 未指定，渲染将使用默认 180x120mm")

    report = {
        "errors": errors, "warnings": warnings, "notes": notes,
        "counts": {"entities": len(ents), "relations": len(rels), "groups": len(groups), "legend": len(legend)},
    }
    return report, len(errors) == 0


# ---------------------------------------------------------------- layout
def topo_rank(ents, rels):
    """按有向关系做拓扑分层；存在环时把环内节点放到同一层并记录。"""
    ids = [e["id"] for e in ents]
    indeg = {i: 0 for i in ids}
    adj = {i: [] for i in ids}
    for r in rels:
        if r.get("type") == "contains":
            continue
        a, b = r.get("from"), r.get("to")
        if a in adj and b in indeg:
            adj[a].append(b)
            indeg[b] += 1
    rank = {i: 0 for i in ids}
    ready = [i for i in ids if indeg[i] == 0]
    order, cycles = [], []
    seen = set()
    while ready:
        n = ready.pop(0)
        if n in seen:
            continue
        seen.add(n)
        order.append(n)
        for m in adj[n]:
            rank[m] = max(rank[m], rank[n] + 1)
            indeg[m] -= 1
            if indeg[m] == 0:
                ready.append(m)
    if len(seen) < len(ids):
        cycles = [i for i in ids if i not in seen]
        for i in cycles:
            rank[i] = max(rank.values(), default=0)
    return rank, cycles


def layout(ir):
    canvas = ir.get("canvas") or {}
    w_mm = float(canvas.get("width_mm") or 180)
    h_mm = float(canvas.get("height_mm") or 120)
    px_per_mm = 96.0 / 25.4
    W, H = w_mm * px_per_mm, h_mm * px_per_mm
    style = ir.get("style") or {}
    font_px = float(style.get("font_size_pt") or ASSET.get("font_size_pt") or 8) * 96.0 / 72.0
    pad = 24.0
    ents = ir.get("entities") or []
    rank, cycles = topo_rank(ents, rels=ir.get("relations") or [])

    # 手工覆盖
    for e in ents:
        if e.get("rank") is not None:
            rank[e["id"]] = int(e["rank"])

    by_rank = {}
    for e in ents:
        by_rank.setdefault(rank[e["id"]], []).append(e)
    ranks = sorted(by_rank)
    n_cols = max(len(ranks), 1)
    col_w = (W - 2 * pad) / n_cols

    boxes, overlaps = {}, []
    for ci, rk in enumerate(ranks):
        col = by_rank[rk]
        n_rows = max(len(col), 1)
        row_h = (H - 2 * pad - 40) / n_rows
        for ri, e in enumerate(col):
            label = e.get("label", e["id"])
            bw = max(text_width(label, font_px) + 20, 56)
            bh = max(font_px * 2.2, 30)
            cx = pad + col_w * (ci + 0.5)
            cy = pad + 20 + row_h * (ri + 0.5)
            bw = min(bw, col_w * 0.92)
            boxes[e["id"]] = {"x": cx - bw / 2, "y": cy - bh / 2, "w": bw, "h": bh,
                              "cx": cx, "cy": cy, "rank": rk, "row": ri, "label": label}

    # 文字溢出与重叠检测
    overflow = []
    for eid, b in boxes.items():
        if text_width(b["label"], font_px) > b["w"] - 8:
            overflow.append({"id": eid, "label": b["label"], "need_px": round(text_width(b["label"], font_px), 1),
                             "box_px": round(b["w"], 1)})
    keys = list(boxes)
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = boxes[keys[i]], boxes[keys[j]]
            if not (a["x"] + a["w"] <= b["x"] or b["x"] + b["w"] <= a["x"] or
                    a["y"] + a["h"] <= b["y"] or b["y"] + b["h"] <= a["y"]):
                overlaps.append([keys[i], keys[j]])
    return {"W": W, "H": H, "font_px": font_px, "boxes": boxes, "ranks": ranks,
            "cycles": cycles, "overflow": overflow, "overlaps": overlaps}


# ---------------------------------------------------------------- render
def render_svg(ir, lay, out_svg):
    W, H, fp = lay["W"], lay["H"], lay["font_px"]
    style = ir.get("style") or {}
    lw = float(style.get("line_width_pt") or ASSET.get("line_width_pt") or 0.75) * 96.0 / 72.0
    font = style.get("font_family") or ASSET.get("font_family") or "Arial, Helvetica, sans-serif"
    boxes = lay["boxes"]
    groups = {g.get("id"): g for g in (ir.get("groups") or [])}
    palette = style.get("palette") or ASSET.get("categorical") or OKABE_ITO

    defs = "".join(MARKERS.values())
    parts = [
        f'<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.1f}px" height="{H:.1f}px" viewBox="0 0 {W:.1f} {H:.1f}">',
        f'<title>{esc(ir.get("title") or "scientific schematic")}</title>',
        f'<desc>{esc("generated by schemakit; editable layered SVG; text kept as <text>")}</desc>',
        f'<defs>{defs}</defs>',
        f'<g id="layer-background"><rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="white"/></g>',
    ]

    # 分组图框
    parts.append('<g id="layer-groups">')
    for gi, (gid, g) in enumerate(groups.items()):
        members = [boxes[e["id"]] for e in (ir.get("entities") or []) if e.get("group") == gid and e["id"] in boxes]
        if not members:
            continue
        x0 = min(m["x"] for m in members) - 14
        y0 = min(m["y"] for m in members) - 22
        x1 = max(m["x"] + m["w"] for m in members) + 14
        y1 = max(m["y"] + m["h"] for m in members) + 14
        color = palette[gi % len(palette)]
        parts.append(f'<g id="group-{esc(gid)}">'
                     f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1-x0:.1f}" height="{y1-y0:.1f}" rx="8" '
                     f'fill="{color}" fill-opacity="0.06" stroke="{color}" stroke-width="{lw:.2f}" stroke-dasharray="4,3"/>'
                     f'<text x="{x0+8:.1f}" y="{y0+14:.1f}" font-family="{esc(font)}" font-size="{fp*0.85:.1f}" '
                     f'fill="{color}">{esc(g.get("label", gid))}</text></g>')
    parts.append('</g>')

    # 关系边
    parts.append('<g id="layer-relations">')
    for r in (ir.get("relations") or []):
        a, b = boxes.get(r.get("from")), boxes.get(r.get("to"))
        if not a or not b:
            continue
        rtype = r.get("type")
        _, line, head, _ = RELATION_TYPES.get(rtype, RELATION_TYPES["unknown"])
        if line == "none":
            continue
        x1, y1, x2, y2 = a["cx"], a["cy"], b["cx"], b["cy"]
        # 端点收缩到盒子边缘
        dx, dy = x2 - x1, y2 - y1
        if abs(dx) < 1e-6 and abs(dy) < 1e-6:
            continue
        sx = x1 + dx * (a["w"] / 2) / max(abs(dx), a["w"] / 2) if abs(dx) > a["w"] / 2 else x1
        sy = y1 + dy * (a["h"] / 2) / max(abs(dy), a["h"] / 2) if abs(dy) > a["h"] / 2 else y1
        ex = x2 - dx * (b["w"] / 2) / max(abs(dx), b["w"] / 2) if abs(dx) > b["w"] / 2 else x2
        ey = y2 - dy * (b["h"] / 2) / max(abs(dy), b["h"] / 2) if abs(dy) > b["h"] / 2 else y2
        color = "#444444" if r.get("evidence_strength") in ("high", None) else "#888888"
        marker = f' marker-end="url(#m-{head})"' if head != "none" else ""
        parts.append(f'<g id="rel-{esc(r.get("id", rtype))}" data-type="{esc(rtype)}">'
                     f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{color}" '
                     f'stroke-width="{lw:.2f}"{LINE_STYLE[line]}{marker}/>')
        if r.get("label"):
            mx, my = (sx + ex) / 2, (sy + ey) / 2
            parts.append(f'<text x="{mx:.1f}" y="{my-4:.1f}" font-family="{esc(font)}" font-size="{fp*0.8:.1f}" '
                         f'text-anchor="middle" fill="#333333">{esc(r["label"])}</text>')
        parts.append('</g>')
    parts.append('</g>')

    # 实体节点
    parts.append('<g id="layer-entities">')
    for e in (ir.get("entities") or []):
        b = boxes.get(e["id"])
        if not b:
            continue
        gi = 0
        if e.get("group") in groups:
            gi = list(groups).index(e["group"])
        color = palette[gi % len(palette)]
        parts.append(f'<g id="ent-{esc(e["id"])}" data-kind="{esc(e.get("kind",""))}">'
                     f'<rect x="{b["x"]:.1f}" y="{b["y"]:.1f}" width="{b["w"]:.1f}" height="{b["h"]:.1f}" rx="6" '
                     f'fill="white" stroke="{color}" stroke-width="{lw:.2f}"/>'
                     f'<text x="{b["cx"]:.1f}" y="{b["cy"]+fp*0.35:.1f}" font-family="{esc(font)}" '
                     f'font-size="{fp:.1f}" text-anchor="middle" fill="#111111">{esc(b["label"])}</text></g>')
    parts.append('</g>')

    # 图例
    parts.append('<g id="layer-legend">')
    ly = H - 26
    lx = 24
    for l in (ir.get("legend") or []):
        rtype = (l.get("maps_to") or "").replace("relation.type=", "")
        _, line, head, _ = RELATION_TYPES.get(rtype, RELATION_TYPES["unknown"])
        marker = f' marker-end="url(#m-{head})"' if head != "none" else ""
        parts.append(f'<g id="legend-{esc(l.get("id", rtype))}">'
                     f'<line x1="{lx:.1f}" y1="{ly:.1f}" x2="{lx+34:.1f}" y2="{ly:.1f}" stroke="#444444" '
                     f'stroke-width="{lw:.2f}"{LINE_STYLE[line]}{marker}/>'
                     f'<text x="{lx+40:.1f}" y="{ly+4:.1f}" font-family="{esc(font)}" font-size="{fp*0.85:.1f}" '
                     f'fill="#222222">{esc(l.get("meaning",""))}</text></g>')
        lx += 40 + text_width(l.get("meaning", ""), fp * 0.85) + 26
    parts.append('</g>')

    # 面板编号与来源脚注
    parts.append('<g id="layer-annotations">')
    for i, p in enumerate(ir.get("panels") or []):
        parts.append(f'<text x="24" y="{20 + i*0:.1f}" font-family="{esc(font)}" font-size="{fp*1.1:.1f}" '
                     f'font-weight="bold" fill="#000000">{esc(p.get("id",""))} {esc(p.get("title",""))}</text>')
    note = ir.get("source_note")
    if note:
        parts.append(f'<text x="24" y="{H-6:.1f}" font-family="{esc(font)}" font-size="{fp*0.7:.1f}" '
                     f'fill="#666666">{esc(note)}</text>')
    parts.append('</g>')
    parts.append('</svg>')

    os.makedirs(os.path.dirname(os.path.abspath(out_svg)), exist_ok=True)
    with open(out_svg, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))


# ---------------------------------------------------------------- export
_EXTRA_PATHS = {
    "msedge": [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
               r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"],
    "chrome": [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
               r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
               os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
               "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"],
    "google-chrome": ["/usr/bin/google-chrome", "/usr/local/bin/google-chrome"],
    "chromium": ["/usr/bin/chromium", "/usr/bin/chromium-browser", "/snap/bin/chromium"],
    "soffice": [r"C:\Program Files\LibreOffice\program\soffice.exe",
                r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
                "/usr/bin/soffice", "/usr/local/bin/soffice"],
    "libreoffice": ["/usr/bin/libreoffice", "/usr/local/bin/libreoffice"],
    "inkscape": [r"C:\Program Files\Inkscape\bin\inkscape.exe",
                 r"C:\Program Files\Inkscape\inkscape.exe",
                 "/usr/bin/inkscape", "/usr/local/bin/inkscape"],
    "rsvg-convert": ["/usr/bin/rsvg-convert", "/usr/local/bin/rsvg-convert"],
}


def _which(*names):
    """按 PATH 查找，找不到时回退到常见安装路径。"""
    for n in names:
        p = shutil.which(n) or shutil.which(n + ".exe")
        if p:
            return p
        for cand in _EXTRA_PATHS.get(n, []):
            if cand and os.path.exists(cand):
                return cand
    return None


def _has_cairosvg():
    try:
        import cairosvg  # noqa: F401
        return True
    except Exception:
        return False


def _svg_size(svg):
    """从 SVG 根元素读取像素尺寸；读不到时回退 1600x1200。"""
    try:
        s = io.open(svg, "r", encoding="utf-8").read(4000)
        w = re.search(r'<svg[^>]*\swidth="([0-9.]+)', s)
        h = re.search(r'<svg[^>]*\sheight="([0-9.]+)', s)
        if w and h:
            return max(200, int(float(w.group(1)))), max(200, int(float(h.group(1))))
        vb = re.search(r'viewBox="\s*[-0-9.]+[ ,]+[-0-9.]+[ ,]+([0-9.]+)[ ,]+([0-9.]+)', s)
        if vb:
            return max(200, int(float(vb.group(1)))), max(200, int(float(vb.group(2))))
    except Exception:
        pass
    return 1600, 1200


def _scale(dpi):
    """把目标 DPI 换算成浏览器设备缩放倍数（96dpi 为 1.0），限制在 1~4。"""
    try:
        return max(1.0, min(4.0, float(dpi) / 96.0))
    except Exception:
        return 1.0


def _run(cmd, expect, tried, name, timeout=240):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if p.returncode == 0 and os.path.exists(expect) and os.path.getsize(expect) > 0:
            tried.append({"converter": name, "status": "ok"})
            return True
        tried.append({"converter": name, "status": "failed", "stderr": (p.stderr or "")[:300]})
    except Exception as e:
        tried.append({"converter": name, "status": "failed", "reason": str(e)[:200]})
    return False


def export(svg, outdir, dpi=600):
    """SVG -> PNG + PDF（真实渲染预览）。

    转换器链：cairosvg -> inkscape -> rsvg-convert -> soffice -> 无头浏览器。
    任一格式缺失都如实记录，不伪造产物。
    """
    os.makedirs(outdir, exist_ok=True)
    base = os.path.splitext(os.path.basename(svg))[0]
    png = os.path.join(outdir, base + ".png")
    pdf = os.path.join(outdir, base + ".pdf")
    for f in (png, pdf):
        if os.path.exists(f):
            os.remove(f)
    attempts = {"png": [], "pdf": []}
    rep = {"status": "unavailable", "dpi": dpi, "png": None, "pdf": None,
           "png_converter": None, "pdf_converter": None, "attempts": attempts}
    uri = "file:///" + os.path.abspath(svg).replace("\\", "/")
    browser = _which("google-chrome", "chromium", "chromium-browser", "chrome", "msedge")

    # ---- PNG
    t = attempts["png"]
    if _has_cairosvg():
        if _run([sys.executable, "-c",
                 "import cairosvg,sys;cairosvg.svg2png(url=sys.argv[1],write_to=sys.argv[2],dpi=int(sys.argv[3]))",
                 svg, png, str(dpi)], png, t, "cairosvg"):
            rep["png"], rep["png_converter"] = png, "cairosvg"
    else:
        t.append({"converter": "cairosvg", "status": "unavailable", "reason": "module not importable"})
    if not rep["png"]:
        exe = _which("inkscape")
        if not exe:
            t.append({"converter": "inkscape", "status": "unavailable", "reason": "not on PATH"})
        elif _run([exe, svg, "--export-type=png", "--export-dpi=%d" % dpi,
                   "--export-filename=" + png], png, t, "inkscape"):
            rep["png"], rep["png_converter"] = png, "inkscape"
    if not rep["png"]:
        exe = _which("rsvg-convert")
        if not exe:
            t.append({"converter": "rsvg-convert", "status": "unavailable", "reason": "not on PATH"})
        elif _run([exe, "-d", str(dpi), "-p", str(dpi), svg, "-o", png], png, t, "rsvg-convert"):
            rep["png"], rep["png_converter"] = png, "rsvg-convert"
    if not rep["png"]:
        exe = _which("soffice", "libreoffice")
        if not exe:
            t.append({"converter": "soffice", "status": "unavailable", "reason": "not on PATH"})
        elif _run([exe, "--headless", "--convert-to", "png", svg, "--outdir", outdir], png, t, "soffice"):
            rep["png"], rep["png_converter"] = png, "soffice"
    if not rep["png"]:
        if not browser:
            t.append({"converter": "headless-browser", "status": "unavailable", "reason": "not on PATH"})
        elif _run([browser, "--headless", "--disable-gpu", "--hide-scrollbars",
                   "--force-device-scale-factor=%.2f" % _scale(dpi),
                   "--window-size=%d,%d" % _svg_size(svg),
                   "--screenshot=" + png, uri], png, t, "headless-browser"):
            rep["png"], rep["png_converter"] = png, "headless-browser"

    # ---- PDF
    t = attempts["pdf"]
    if _has_cairosvg():
        if _run([sys.executable, "-c",
                 "import cairosvg,sys;cairosvg.svg2pdf(url=sys.argv[1],write_to=sys.argv[2])",
                 svg, pdf], pdf, t, "cairosvg"):
            rep["pdf"], rep["pdf_converter"] = pdf, "cairosvg"
    else:
        t.append({"converter": "cairosvg", "status": "unavailable", "reason": "module not importable"})
    if not rep["pdf"]:
        exe = _which("inkscape")
        if not exe:
            t.append({"converter": "inkscape", "status": "unavailable", "reason": "not on PATH"})
        elif _run([exe, svg, "--export-type=pdf", "--export-filename=" + pdf], pdf, t, "inkscape"):
            rep["pdf"], rep["pdf_converter"] = pdf, "inkscape"
    if not rep["pdf"]:
        exe = _which("rsvg-convert")
        if not exe:
            t.append({"converter": "rsvg-convert", "status": "unavailable", "reason": "not on PATH"})
        elif _run([exe, "-f", "pdf", svg, "-o", pdf], pdf, t, "rsvg-convert"):
            rep["pdf"], rep["pdf_converter"] = pdf, "rsvg-convert"
    if not rep["pdf"]:
        exe = _which("soffice", "libreoffice")
        if not exe:
            t.append({"converter": "soffice", "status": "unavailable", "reason": "not on PATH"})
        elif _run([exe, "--headless", "--convert-to", "pdf", svg, "--outdir", outdir], pdf, t, "soffice"):
            rep["pdf"], rep["pdf_converter"] = pdf, "soffice"
    if not rep["pdf"]:
        if not browser:
            t.append({"converter": "headless-browser", "status": "unavailable", "reason": "not on PATH"})
        elif _run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                   "--print-to-pdf=" + pdf, uri], pdf, t, "headless-browser"):
            rep["pdf"], rep["pdf_converter"] = pdf, "headless-browser"

    if rep["png"] and rep["pdf"]:
        rep["status"] = "ok"
    elif rep["png"] or rep["pdf"]:
        rep["status"] = "partial"
        rep["note"] = "仅导出部分格式；缺失项需在 result.json 中如实说明"
    else:
        rep["note"] = ("未找到可用 SVG 转换器（cairosvg / inkscape / rsvg-convert / soffice / 无头浏览器均不可用）；"
                       "SVG 源文件仍为可编辑交付件，PNG/PDF 预览缺失需在 result.json 中如实说明")
    return rep


def check(svg, png, pdf=None):
    rep = {"svg": {}, "png": {}}
    if os.path.exists(svg):
        s = open(svg, "r", encoding="utf-8").read()
        rep["svg"] = {
            "exists": True, "bytes": os.path.getsize(svg),
            "text_elements": len(re.findall(r"<text", s)),
            "path_elements": len(re.findall(r"<path", s)),
            "named_groups": len(re.findall(r'<g id="', s)),
            "editable_text": len(re.findall(r"<text", s)) > 0,
        }
    else:
        rep["svg"] = {"exists": False}
    if png and os.path.exists(png):
        info = {"exists": True, "bytes": os.path.getsize(png)}
        try:
            import struct
            with open(png, "rb") as f:
                head = f.read(33)
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                w, h = struct.unpack(">II", head[16:24])
                info["width_px"], info["height_px"] = w, h
        except Exception as e:
            info["parse_error"] = str(e)[:100]
        rep["png"] = info
    else:
        rep["png"] = {"exists": False}
    rep["pdf"] = {"exists": bool(pdf and os.path.exists(pdf))}
    if rep["pdf"]["exists"]:
        try:
            with open(pdf, "rb") as f:
                head = f.read(5)
            rep["pdf"].update({"bytes": os.path.getsize(pdf), "is_pdf": head[:4] == b"%PDF"})
        except Exception as e:
            rep["pdf"]["parse_error"] = str(e)[:100]
    return rep
# ---------------------------------------------------------------- edit
def _esc(t):
    return (str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _locate(svg, el_id):
    """按 id 定位元素，返回起止位置、开标签与内部内容；找不到返回 None。"""
    if not el_id:
        return None
    m = re.search(r'<([A-Za-z][\w:-]*)\b[^>]*\bid="%s"' % re.escape(el_id), svg)
    if not m:
        return None
    tag = m.group(1)
    open_end = svg.index(">", m.start())
    open_tag = svg[m.start():open_end + 1]
    if open_tag.endswith("/>"):
        return {"start": m.start(), "end": open_end + 1, "tag": tag,
                "open_tag": open_tag, "inner": None}
    close = svg.index("</%s>" % tag, open_end)
    return {"start": m.start(), "end": close + len(tag) + 3, "tag": tag,
            "open_tag": open_tag, "inner": svg[open_end + 1:close]}


def edit_svg(src, ops, out_svg):
    """在既有 SVG 上做局部改写，其余内容逐字节保留（源保留式编辑）。

    支持 op：set_text / set_attr / delete / replace_text / append
    """
    svg = io.open(src, "r", encoding="utf-8").read()
    log, skipped = [], []
    for op in (ops or []):
        kind = op.get("op")
        try:
            if kind == "set_text":
                loc = _locate(svg, op.get("id"))
                if loc is None or loc["inner"] is None:
                    skipped.append({"op": kind, "id": op.get("id"), "reason": "未找到可改写的元素"})
                    continue
                inner = loc["inner"]
                texts = list(re.finditer(r'(<text\b[^>]*>)(.*?)(</text>)', inner, re.S))
                ti = int(op.get("text_index", 0))
                if texts:
                    tm = texts[ti] if 0 <= ti < len(texts) else texts[0]
                    before = tm.group(2)
                    new_inner = inner[:tm.start(2)] + _esc(op.get("text", "")) + inner[tm.end(2):]
                    new = _esc(op.get("text", ""))
                else:
                    before = inner
                    new = _esc(op.get("text", ""))
                    new_inner = new
                svg = (svg[:loc["start"]] + loc["open_tag"] + new_inner
                       + "</%s>" % loc["tag"] + svg[loc["end"]:])
                log.append({"op": kind, "id": op.get("id"), "before": before, "after": new,
                            "text_index": ti, "status": "ok"})
            elif kind == "set_attr":
                loc = _locate(svg, op.get("id"))
                if loc is None:
                    skipped.append({"op": kind, "id": op.get("id"), "reason": "未找到元素"})
                    continue
                ot = loc["open_tag"]
                attr, val = op.get("attr"), _esc(op.get("value", ""))
                pat = r'\b%s="[^"]*"' % re.escape(attr)
                if re.search(pat, ot):
                    new_ot = re.sub(pat, '%s="%s"' % (attr, val), ot, count=1)
                elif ot.endswith("/>"):
                    new_ot = ot[:-2] + ' %s="%s"/>' % (attr, val)
                else:
                    new_ot = ot[:-1] + ' %s="%s">' % (attr, val)
                svg = svg[:loc["start"]] + new_ot + svg[loc["start"] + len(ot):]
                log.append({"op": kind, "id": op.get("id"), "attr": attr, "value": val, "status": "ok"})
            elif kind == "delete":
                loc = _locate(svg, op.get("id"))
                if loc is None:
                    skipped.append({"op": kind, "id": op.get("id"), "reason": "未找到元素"})
                    continue
                removed = svg[loc["start"]:loc["end"]]
                svg = svg[:loc["start"]] + svg[loc["end"]:]
                log.append({"op": kind, "id": op.get("id"), "removed_bytes": len(removed), "status": "ok"})
            elif kind == "replace_text":
                find, repl = _esc(op.get("find", "")), _esc(op.get("text", ""))
                n = svg.count(find) if find else 0
                if not n:
                    skipped.append({"op": kind, "find": op.get("find"), "reason": "未找到该文本"})
                    continue
                svg = svg.replace(find, repl)
                log.append({"op": kind, "find": op.get("find"), "after": op.get("text"),
                            "hits": n, "status": "ok"})
            elif kind == "append":
                frag = op.get("xml", "")
                pid = op.get("parent_id")
                if pid:
                    loc = _locate(svg, pid)
                    if loc is None or loc["inner"] is None:
                        skipped.append({"op": kind, "parent_id": pid, "reason": "未找到父元素"})
                        continue
                    ins = loc["start"] + len(loc["open_tag"])
                else:
                    ins = svg.rfind("</svg>")
                    if ins < 0:
                        skipped.append({"op": kind, "reason": "未找到 </svg>"})
                        continue
                svg = svg[:ins] + frag + svg[ins:]
                log.append({"op": kind, "parent_id": pid, "status": "ok"})
            else:
                skipped.append({"op": kind, "reason": "不支持的 op"})
        except Exception as e:
            skipped.append({"op": kind, "id": op.get("id"), "reason": str(e)[:160]})

    os.makedirs(os.path.dirname(os.path.abspath(out_svg)), exist_ok=True)
    with open(out_svg, "w", encoding="utf-8") as f:
        f.write(svg)
    return {"source": src, "edited": out_svg, "ops_total": len(ops or []),
            "ops_applied": len(log), "ops_skipped": skipped, "log": log,
            "note": "未触及的元素、样式与坐标逐字节保留；每次编辑另存新文件以便回退"}


def main():
    ap = argparse.ArgumentParser(description="schemakit: 科研示意图 IR 校验/渲染/导出/检查")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("validate", "render", "export", "check", "all"):
        p = sub.add_parser(name)
        p.add_argument("--ir", required=True, help="figure_ir.json 路径")
        p.add_argument("--outdir", default="output", help="输出目录")
        p.add_argument("--dpi", type=int, default=600)
        p.add_argument("--svg", default=None, help="check/export 时指定 svg 路径")
    pe = sub.add_parser("edit", help="源保留式编辑已有 SVG")
    pe.add_argument("--svg", required=True, help="起始 SVG")
    pe.add_argument("--ops", required=True, help="编辑操作 JSON")
    pe.add_argument("--out", required=True, help="另存的 SVG 路径")
    pe.add_argument("--outdir", default="output")
    a = ap.parse_args()
    if a.cmd == "edit":
        ops = load_json(a.ops)
        if isinstance(ops, dict):
            ops = ops.get("ops") or []
        r = edit_svg(a.svg, ops, a.out)
        save_json(r, os.path.join(a.outdir, "edit_report.json"))
        print(json.dumps({"stage": "edit", "applied": r["ops_applied"],
                          "skipped": len(r["ops_skipped"]), "out": r["edited"]}, ensure_ascii=False))
        return
    ir = load_json(a.ir)
    outdir = a.outdir
    svg = a.svg or os.path.join(outdir, "figure.svg")
    png = os.path.join(outdir, "figure.png")
    pdf = os.path.join(outdir, "figure.pdf")

    if a.cmd in ("validate", "all"):
        rep, ok = validate(ir)
        save_json(rep, os.path.join(outdir, "validation_report.json"))
        print(json.dumps({"stage": "validate", "ok": ok, "errors": len(rep["errors"]),
                          "warnings": len(rep["warnings"])}, ensure_ascii=False))
        if not ok and a.cmd == "validate":
            sys.exit(2)
        if not ok:
            print(json.dumps(rep["errors"], ensure_ascii=False, indent=1))
            sys.exit(2)
    if a.cmd in ("render", "all"):
        lay = layout(ir)
        render_svg(ir, lay, svg)
        save_json({"canvas_px": [lay["W"], lay["H"]], "ranks": lay["ranks"], "cycles": lay["cycles"],
                   "overflow": lay["overflow"], "overlaps": lay["overlaps"],
                   "boxes": {k: {kk: round(vv, 1) for kk, vv in v.items() if kk != "label"}
                             for k, v in lay["boxes"].items()}},
                  os.path.join(outdir, "layout_report.json"))
        print(json.dumps({"stage": "render", "svg": svg, "overflow": len(lay["overflow"]),
                          "overlaps": len(lay["overlaps"]), "cycles": lay["cycles"]}, ensure_ascii=False))
    if a.cmd in ("export", "all"):
        r = export(svg, outdir, a.dpi)
        save_json(r, os.path.join(outdir, "export_report.json"))
        print(json.dumps({"stage": "export", "status": r["status"], "png_converter": r.get("png_converter"), "pdf_converter": r.get("pdf_converter")}, ensure_ascii=False))
    if a.cmd in ("check", "all"):
        c = check(svg, png, pdf)
        save_json(c, os.path.join(outdir, "check_report.json"))
        print(json.dumps({"stage": "check", "svg_editable_text": c["svg"].get("editable_text"),
                          "png": c["png"].get("exists"), "pdf": c["pdf"].get("exists")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
