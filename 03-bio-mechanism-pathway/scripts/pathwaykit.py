#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pathwaykit.py —— 生物机制图 / 通路图工具箱

子命令：
  validate  校验 pathway_ir.json：实体命名与类别、别名与 ID、区室与跨膜位置、相互作用语义、
            通路方向与反馈环、数据编码与图例一致性、来源可追溯
  render    按区室带（胞外/膜/胞质/核 等）布局，生成分层可编辑 SVG + layout_report.json
  export    SVG -> PNG/PDF（按可用转换器链尝试）
  check     检查导出件与 SVG 可编辑性
  all       validate -> render -> export -> check

仅使用 Python 标准库。
"""
import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys

# ---------------------------------------------------------------- 词表
ENTITY_KINDS = {
    "gene": "基因（转录本/位点）", "protein": "蛋白", "complex": "蛋白复合物",
    "receptor": "受体（跨膜）", "ligand": "配体", "metabolite": "代谢物",
    "small_molecule": "小分子/药物", "rna": "RNA", "cell_type": "细胞类型",
    "compartment": "亚细胞区室", "process": "过程（如转录、凋亡）", "phenotype": "表型/结局",
}
RELATION_TYPES = {
    "activates":     ("激活", "solid", "arrow"),
    "inhibits":      ("抑制", "solid", "bar"),
    "binds":         ("结合", "dashed", "circle"),
    "phosphorylates":("磷酸化", "solid", "diamond"),
    "ubiquitinates": ("泛素化", "solid", "diamond"),
    "acetylates":    ("乙酰化", "solid", "diamond"),
    "cleaves":       ("切割", "solid", "arrow"),
    "degrades":      ("降解", "dotted", "bar"),
    "recruits":      ("募集", "dashed", "arrow"),
    "transports":    ("转运", "dashed", "arrow"),
    "transcribes":   ("转录", "solid", "arrow"),
    "translates":    ("翻译", "solid", "arrow"),
    "regulates":     ("调控（方向未定）", "dotted", "arrow"),
    "unknown":       ("关系未明", "dashed", "question"),
}
# 典型的区室纵向顺序（自上而下）；未列出的区室按声明顺序排在后面
COMPARTMENT_ORDER = ["extracellular", "membrane", "cytoplasm", "organelle", "nucleus", "secretion", "tissue"]
LINE_STYLE = {"solid": "", "dashed": ' stroke-dasharray="6,4"', "dotted": ' stroke-dasharray="2,3"'}
MARKERS = {
    "arrow": '<marker id="m-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="context-stroke"/></marker>',
    "bar": '<marker id="m-bar" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M8,0 L8,10" stroke="context-stroke" stroke-width="2.4" fill="none"/></marker>',
    "circle": '<marker id="m-circle" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="7" markerHeight="7"><circle cx="5" cy="5" r="3.4" fill="white" stroke="context-stroke" stroke-width="1.4"/></marker>',
    "diamond": '<marker id="m-diamond" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M5,0 L10,5 L5,10 L0,5 z" fill="white" stroke="context-stroke" stroke-width="1.2"/></marker>',
    "question": '<marker id="m-question" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="9" markerHeight="9"><text x="5" y="8" font-size="9" text-anchor="middle" fill="context-stroke">?</text></marker>',
}
OKABE_ITO = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000", "#F0E442"]
# 单色渐变（用于表达量等连续编码）
SEQ_BLUE = ["#DEEBF7", "#9ECAE1", "#4292C6", "#08519C"]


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


def load_json(p):
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(o, p):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, indent=2)


def tw(text, px):
    return sum(px * (1.0 if ord(c) > 0x2E80 else 0.55) for c in str(text))


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------------------------------------------------------- validate
def validate(ir):
    errors, warnings = [], []
    ents = ir.get("entities") or []
    rels = ir.get("relations") or []
    comps = ir.get("compartments") or []
    legend = ir.get("legend") or []
    enc = ir.get("encoding") or {}
    comp_ids = {c.get("id") for c in comps}

    symbols, kinds = {}, {}
    for i, e in enumerate(ents):
        eid = e.get("id") or f"entities[{i}]"
        if not e.get("id"):
            errors.append(f"entities[{i}] 缺少 id")
        sym = e.get("symbol") or e.get("label")
        if not sym:
            errors.append(f"实体 {eid} 缺少 symbol/label")
        kind = e.get("kind")
        if kind not in ENTITY_KINDS:
            errors.append(f"实体 {eid} 的 kind={kind} 不在词表 {sorted(ENTITY_KINDS)}")
        if not (e.get("source") or {}).get("locator"):
            errors.append(f"实体 {eid} 缺少 source.locator")
        if e.get("evidence") not in ("stated", "inferred", "gold", None):
            warnings.append(f"实体 {eid} 的 evidence 取值异常: {e.get('evidence')}")
        c = e.get("compartment")
        if c and c not in comp_ids:
            errors.append(f"实体 {eid} 的 compartment={c} 未在 compartments 中声明")
        if kind == "receptor" and c and not _is_membrane(comps, c):
            errors.append(f"受体 {eid} 被放在非膜区室 {c}：跨膜受体必须位于膜上")
        if e.get("transmembrane") and c and not _is_membrane(comps, c):
            errors.append(f"实体 {eid} 标注 transmembrane 但位于 {c}")
        # 命名规范
        if kind == "gene" and sym and re.match(r"^[A-Z0-9-]+$", sym) is None:
            warnings.append(f"基因 {eid} 的 symbol={sym} 不符合大写惯例，请确认物种与命名规则")
        if kind == "protein" and sym and re.match(r"^[A-Z0-9-]+$", sym) is None:
            warnings.append(f"蛋白 {eid} 的 symbol={sym} 不符合大写惯例（若是小鼠/果蝇等请注明物种前缀）")
        if not e.get("species"):
            warnings.append(f"实体 {eid} 未注明 species，跨物种同名符号容易误画")
        if e.get("aliases"):
            for a in e["aliases"]:
                if not (a.get("name") and a.get("source")):
                    errors.append(f"实体 {eid} 的别名条目缺少 name 或 source")
        # 同名不同类
        key = (sym, kind)
        symbols.setdefault(sym, []).append(eid)
        kinds.setdefault(key, []).append(eid)

    for sym, ids in symbols.items():
        ks = {ents[[x.get("id") for x in ents].index(i)].get("kind") for i in ids if i in [x.get("id") for x in ents]}
        if len(ks) > 1:
            errors.append(f"符号 {sym} 同时被用作 {sorted(ks)}（{ids}）：基因与蛋白必须区分命名或明确标注")

    for i, r in enumerate(rels):
        rid = r.get("id") or f"relations[{i}]"
        if r.get("from") not in {e.get("id") for e in ents} or r.get("to") not in {e.get("id") for e in ents}:
            errors.append(f"关系 {rid} 的端点不存在")
        if r.get("type") not in RELATION_TYPES:
            errors.append(f"关系 {rid} 的 type={r.get('type')} 不在词表 {sorted(RELATION_TYPES)}")
        if not (r.get("source") or {}).get("locator"):
            errors.append(f"关系 {rid} 缺少 source.locator")
        if r.get("feedback") and not r.get("feedback_note"):
            warnings.append(f"关系 {rid} 标为反馈环但缺少 feedback_note（说明反馈条件）")

    # 通路方向：非反馈关系不应成环
    adj, nodes = {}, {e.get("id") for e in ents}
    for r in rels:
        if r.get("feedback") or r.get("type") in ("binds", "unknown"):
            continue
        a, b = r.get("from"), r.get("to")
        if a in nodes and b in nodes:
            adj.setdefault(a, []).append(b)
    color, cycles = {}, []

    def dfs(u, stack):
        color[u] = 1
        stack.append(u)
        for v in adj.get(u, []):
            if color.get(v, 0) == 1:
                cycles.append(stack[stack.index(v):] + [v])
            elif color.get(v, 0) == 0:
                dfs(v, stack)
        stack.pop()
        color[u] = 2

    for n in nodes:
        if color.get(n, 0) == 0:
            dfs(n, [])
    for cyc in cycles:
        errors.append(f"检测到未标注 feedback 的环路: {cyc}（若确为反馈环请设 feedback=true 并写 feedback_note）")

    # 数据编码与图例
    if enc:
        ch = enc.get("channel")
        if ch not in ("color", "linewidth", "size", "shape", None):
            errors.append(f"encoding.channel={ch} 非法")
        if not enc.get("meaning"):
            errors.append("encoding 缺少 meaning（这个通道编码什么数据）")
        if enc.get("source") is None:
            warnings.append("encoding 未声明 source（编码依据哪张表/哪次实验）")
        bins = enc.get("bins") or []
        vals = [e.get("data_value") for e in ents if e.get("data_value") is not None]
        if enc.get("type") == "continuous" and bins:
            if len(bins) < 2:
                errors.append("连续编码至少需要 2 个分箱")
            lo, hi = bins[0], bins[-1]
            for e in ents:
                v = e.get("data_value")
                if v is not None and not (lo <= v <= hi):
                    errors.append(f"实体 {e.get('id')} 的 data_value={v} 超出编码范围 [{lo},{hi}]")
        if enc.get("type") == "categorical" and bins:
            for e in ents:
                v = e.get("data_value")
                if v is not None and v not in bins:
                    errors.append(f"实体 {e.get('id')} 的 data_value={v} 不在分类取值 {bins} 中")
        if not vals:
            warnings.append("声明了 encoding 但没有任何实体带 data_value")
    else:
        if any(e.get("data_value") is not None for e in ents):
            errors.append("实体带 data_value 但未声明 encoding：颜色/大小的含义无法核对")

    used = {r.get("type") for r in rels}
    declared = {(l.get("maps_to") or "").replace("relation.type=", "") for l in legend}
    for t in used - declared:
        warnings.append(f"关系类型 {t} 未在图例中说明")
    for t in declared - used:
        warnings.append(f"图例声明了 {t} 但图中没有该类关系")
    for i, l in enumerate(legend):
        if not l.get("meaning") or not l.get("visual"):
            errors.append(f"legend[{i}] 缺少 meaning 或 visual")

    report = {"errors": errors, "warnings": warnings,
              "counts": {"entities": len(ents), "relations": len(rels), "compartments": len(comps),
                         "legend": len(legend), "cycles": len(cycles)}}
    return report, len(errors) == 0


def _is_membrane(comps, cid):
    for c in comps:
        if c.get("id") == cid:
            return bool(c.get("membrane")) or c.get("kind") == "membrane"
    return False


# ---------------------------------------------------------------- render
def layout(ir):
    style = ir.get("style") or {}
    W = float(style.get("width_mm") or (ASSET.get("canvas_mm") or {}).get("width") or 180) * 96 / 25.4
    H = float(style.get("height_mm") or (ASSET.get("canvas_mm") or {}).get("height") or 130) * 96 / 25.4
    fp = float(style.get("font_size_pt") or ASSET.get("font_size_pt") or 8) * 96 / 72
    pad = 20
    comps = ir.get("compartments") or []
    ents = ir.get("entities") or []

    def order_key(c):
        k = c.get("kind") or c.get("id")
        return (COMPARTMENT_ORDER.index(k) if k in COMPARTMENT_ORDER else 99, c.get("id", ""))

    comps_sorted = sorted(comps, key=order_key)
    n = max(len(comps_sorted), 1)
    band_h = (H - 2 * pad - 46) / n
    bands = {}
    for i, c in enumerate(comps_sorted):
        bands[c["id"]] = {"y": pad + 22 + band_h * i, "h": band_h, "label": c.get("label", c["id"]),
                          "membrane": bool(c.get("membrane")) or c.get("kind") == "membrane",
                          "color": (style.get("palette") or ASSET.get("categorical") or OKABE_ITO)[i % len(OKABE_ITO)]}

    # 区室内按拓扑秩排 x
    rank = {e["id"]: 0 for e in ents}
    for _ in range(len(ents)):
        for r in (ir.get("relations") or []):
            if r.get("feedback") or r.get("type") in ("binds", "unknown"):
                continue
            a, b = r.get("from"), r.get("to")
            if a in rank and b in rank and rank[b] < rank[a] + 1:
                rank[b] = rank[a] + 1
    for e in ents:
        if e.get("rank") is not None:
            rank[e["id"]] = int(e["rank"])

    boxes = {}
    by_comp = {}
    for e in ents:
        by_comp.setdefault(e.get("compartment"), []).append(e)
    for cid, members in by_comp.items():
        band = bands.get(cid) or {"y": pad, "h": band_h}
        members = sorted(members, key=lambda e: (rank.get(e["id"], 0), e.get("id")))
        cols = max(len(members), 1)
        step = (W - 2 * pad - 20) / cols
        for i, e in enumerate(members):
            label = e.get("label") or e.get("symbol") or e["id"]
            bw = min(max(tw(label, fp) + 18, 52), step * 0.9)
            bh = max(fp * 2.2, 28)
            cx = pad + 10 + step * (i + 0.5)
            cy = band["y"] + band["h"] * 0.55
            boxes[e["id"]] = {"x": cx - bw / 2, "y": cy - bh / 2, "w": bw, "h": bh, "cx": cx, "cy": cy,
                              "label": label, "band": cid}
    overflow = [{"id": k, "label": b["label"], "need": round(tw(b["label"], fp), 1), "box": round(b["w"], 1)}
                for k, b in boxes.items() if tw(b["label"], fp) > b["w"] - 8]
    keys = list(boxes)
    overlaps = []
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = boxes[keys[i]], boxes[keys[j]]
            if not (a["x"] + a["w"] <= b["x"] or b["x"] + b["w"] <= a["x"] or
                    a["y"] + a["h"] <= b["y"] or b["y"] + b["h"] <= a["y"]):
                overlaps.append([keys[i], keys[j]])
    return {"W": W, "H": H, "fp": fp, "bands": bands, "boxes": boxes, "rank": rank,
            "overflow": overflow, "overlaps": overlaps}


def encode_color(ir, e):
    enc = ir.get("encoding") or {}
    v = e.get("data_value")
    if v is None or not enc:
        return "#FFFFFF"
    bins = enc.get("bins") or []
    if enc.get("type") == "continuous" and bins:
        lo, hi = bins[0], bins[-1]
        t = 0.0 if hi == lo else (v - lo) / (hi - lo)
        idx = min(int(t * len(SEQ_BLUE)), len(SEQ_BLUE) - 1)
        return SEQ_BLUE[idx]
    if enc.get("type") == "categorical" and bins:
        return (ir.get("style") or {}).get("palette", OKABE_ITO)[bins.index(v) % len(OKABE_ITO)]
    return "#FFFFFF"


def render_svg(ir, lay, path):
    W, H, fp = lay["W"], lay["H"], lay["fp"]
    style = ir.get("style") or {}
    lw = float(style.get("line_width_pt") or ASSET.get("line_width_pt") or 0.75) * 96 / 72
    font = style.get("font_family") or ASSET.get("font_family") or "Arial, Helvetica, sans-serif"
    boxes, bands = lay["boxes"], lay["bands"]
    parts = [f'<?xml version="1.0" encoding="UTF-8"?>',
             f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.1f}px" height="{H:.1f}px" viewBox="0 0 {W:.1f} {H:.1f}">',
             f'<title>{esc(ir.get("title") or "pathway")}</title>',
             f'<defs>{"".join(MARKERS.values())}</defs>',
             f'<g id="layer-background"><rect width="{W:.1f}" height="{H:.1f}" fill="white"/></g>',
             '<g id="layer-compartments">']
    for cid, b in bands.items():
        if b["membrane"]:
            parts.append(f'<g id="comp-{esc(cid)}"><rect x="10" y="{b["y"]:.1f}" width="{W-20:.1f}" '
                         f'height="{b["h"]:.1f}" fill="{b["color"]}" fill-opacity="0.10"/>'
                         f'<line x1="10" y1="{b["y"]:.1f}" x2="{W-10:.1f}" y2="{b["y"]:.1f}" stroke="{b["color"]}" stroke-width="{lw*2:.2f}"/>'
                         f'<line x1="10" y1="{b["y"]+b["h"]:.1f}" x2="{W-10:.1f}" y2="{b["y"]+b["h"]:.1f}" stroke="{b["color"]}" stroke-width="{lw*2:.2f}"/>'
                         f'<text x="16" y="{b["y"]+14:.1f}" font-family="{esc(font)}" font-size="{fp*0.85:.1f}" fill="{b["color"]}">{esc(b["label"])}（膜）</text></g>')
        else:
            parts.append(f'<g id="comp-{esc(cid)}"><rect x="10" y="{b["y"]:.1f}" width="{W-20:.1f}" '
                         f'height="{b["h"]:.1f}" rx="10" fill="{b["color"]}" fill-opacity="0.05" '
                         f'stroke="{b["color"]}" stroke-width="{lw:.2f}" stroke-dasharray="4,3"/>'
                         f'<text x="16" y="{b["y"]+14:.1f}" font-family="{esc(font)}" font-size="{fp*0.85:.1f}" fill="{b["color"]}">{esc(b["label"])}</text></g>')
    parts.append('</g>')

    parts.append('<g id="layer-relations">')
    for r in (ir.get("relations") or []):
        a, b = boxes.get(r.get("from")), boxes.get(r.get("to"))
        if not a or not b:
            continue
        _, line, head = RELATION_TYPES.get(r.get("type"), RELATION_TYPES["unknown"])
        color = "#888888" if r.get("evidence_strength") in ("low", "unknown") else "#333333"
        dash = LINE_STYLE[line] + (' stroke-dasharray="2,2"' if r.get("feedback") else "")
        parts.append(f'<g id="rel-{esc(r.get("id", r.get("type")))}" data-type="{esc(r.get("type"))}">'
                     f'<line x1="{a["cx"]:.1f}" y1="{a["cy"]:.1f}" x2="{b["cx"]:.1f}" y2="{b["cy"]:.1f}" '
                     f'stroke="{color}" stroke-width="{lw:.2f}"{dash} marker-end="url(#m-{head})"/>')
        if r.get("label"):
            mx, my = (a["cx"] + b["cx"]) / 2, (a["cy"] + b["cy"]) / 2
            parts.append(f'<text x="{mx:.1f}" y="{my-4:.1f}" font-family="{esc(font)}" font-size="{fp*0.8:.1f}" '
                         f'text-anchor="middle" fill="#333">{esc(r["label"])}</text>')
        parts.append('</g>')
    parts.append('</g>')

    parts.append('<g id="layer-entities">')
    for e in (ir.get("entities") or []):
        b = boxes.get(e["id"])
        if not b:
            continue
        fill = encode_color(ir, e)
        parts.append(f'<g id="ent-{esc(e["id"])}" data-kind="{esc(e.get("kind",""))}" '
                     f'data-compartment="{esc(e.get("compartment",""))}">'
                     f'<rect x="{b["x"]:.1f}" y="{b["y"]:.1f}" width="{b["w"]:.1f}" height="{b["h"]:.1f}" rx="6" '
                     f'fill="{fill}" stroke="#333333" stroke-width="{lw:.2f}"/>'
                     f'<text x="{b["cx"]:.1f}" y="{b["cy"]+fp*0.35:.1f}" font-family="{esc(font)}" '
                     f'font-size="{fp:.1f}" text-anchor="middle" fill="#111">{esc(b["label"])}</text></g>')
    parts.append('</g>')

    parts.append('<g id="layer-legend">')
    ly, lx = H - 40, 24
    for l in (ir.get("legend") or []):
        rt = (l.get("maps_to") or "").replace("relation.type=", "")
        _, line, head = RELATION_TYPES.get(rt, RELATION_TYPES["unknown"])
        parts.append(f'<g id="legend-{esc(l.get("id", rt))}">'
                     f'<line x1="{lx:.1f}" y1="{ly:.1f}" x2="{lx+32:.1f}" y2="{ly:.1f}" stroke="#333" '
                     f'stroke-width="{lw:.2f}"{LINE_STYLE[line]} marker-end="url(#m-{head})"/>'
                     f'<text x="{lx+38:.1f}" y="{ly+4:.1f}" font-family="{esc(font)}" font-size="{fp*0.85:.1f}">{esc(l.get("meaning",""))}</text></g>')
        lx += 38 + tw(l.get("meaning", ""), fp * 0.85) + 24
    enc = ir.get("encoding") or {}
    if enc:
        parts.append(f'<text x="24" y="{H-16:.1f}" font-family="{esc(font)}" font-size="{fp*0.8:.1f}" fill="#444">'
                     f'编码：{esc(enc.get("meaning",""))}（通道：{esc(str(enc.get("channel")))}，来源：{esc(str(enc.get("source")))}）</text>')
        for i, c in enumerate(SEQ_BLUE):
            parts.append(f'<rect x="{24+i*26:.1f}" y="{H-12:.1f}" width="24" height="8" fill="{c}"/>')
    parts.append('</g></svg>')
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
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
    rep = {"svg": {"exists": os.path.exists(svg)}, "png": {"exists": bool(png and os.path.exists(png))}}
    if rep["svg"]["exists"]:
        s = open(svg, "r", encoding="utf-8").read()
        rep["svg"].update({"bytes": os.path.getsize(svg), "text_elements": len(re.findall(r"<text", s)),
                           "named_groups": len(re.findall(r'<g id="', s)),
                           "editable_text": len(re.findall(r"<text", s)) > 0})
    if rep["png"]["exists"]:
        try:
            import struct
            with open(png, "rb") as f:
                head = f.read(33)
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                w, h = struct.unpack(">II", head[16:24])
                rep["png"].update({"width_px": w, "height_px": h, "bytes": os.path.getsize(png)})
        except Exception as e:
            rep["png"]["parse_error"] = str(e)[:100]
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
    ap = argparse.ArgumentParser(description="pathwaykit: 机制图/通路图 校验/渲染/导出/检查")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("validate", "render", "export", "check", "all"):
        p = sub.add_parser(name)
        p.add_argument("--ir", required=True)
        p.add_argument("--outdir", default="output")
        p.add_argument("--dpi", type=int, default=600)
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
    svg = os.path.join(outdir, "pathway.svg")
    png = os.path.join(outdir, "pathway.png")
    pdf = os.path.join(outdir, "pathway.pdf")

    if a.cmd in ("validate", "all"):
        rep, ok = validate(ir)
        save_json(rep, os.path.join(outdir, "validation_report.json"))
        print(json.dumps({"stage": "validate", "ok": ok, "errors": len(rep["errors"]),
                          "warnings": len(rep["warnings"])}, ensure_ascii=False))
        if not ok:
            print(json.dumps(rep["errors"], ensure_ascii=False, indent=1))
            sys.exit(2)
    if a.cmd in ("render", "all"):
        lay = layout(ir)
        render_svg(ir, lay, svg)
        save_json({"bands": {k: {kk: (round(vv, 1) if isinstance(vv, float) else vv) for kk, vv in v.items()}
                             for k, v in lay["bands"].items()},
                   "boxes": {k: {kk: (round(vv, 1) if isinstance(vv, float) else vv) for kk, vv in v.items()}
                             for k, v in lay["boxes"].items()},
                   "overflow": lay["overflow"], "overlaps": lay["overlaps"], "rank": lay["rank"]},
                  os.path.join(outdir, "layout_report.json"))
        print(json.dumps({"stage": "render", "svg": svg, "overflow": len(lay["overflow"]),
                          "overlaps": len(lay["overlaps"])}, ensure_ascii=False))
    if a.cmd in ("export", "all"):
        r = export(svg, outdir, a.dpi)
        save_json(r, os.path.join(outdir, "export_report.json"))
        print(json.dumps({"stage": "export", "status": r["status"], "png_converter": r.get("png_converter"), "pdf_converter": r.get("pdf_converter")}, ensure_ascii=False))
    if a.cmd in ("check", "all"):
        c = check(svg, png, pdf)
        save_json(c, os.path.join(outdir, "check_report.json"))
        print(json.dumps({"stage": "check", "editable_text": c["svg"].get("editable_text"),
                          "png": c["png"].get("exists"), "pdf": c["pdf"].get("exists")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
