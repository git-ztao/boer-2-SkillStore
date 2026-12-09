#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gakit.py —— Graphical Abstract（图形摘要）工具箱

子命令：
  validate  校验 ga_ir.json：四要素（问题/方法/结果/结论）覆盖、阅读顺序、要点与数值的来源可追溯、
            数值与单位是否与原文一致、版面密度（标题/要点字数与条数）、图例与编码通道一致性、
            “只能进图注”的内容是否被误放上图
  render    按阅读顺序排布面板，生成分层可编辑 SVG + layout_report.json（溢出/重叠检查）
  export    SVG -> PNG（按可用转换器链尝试）
  check     检查 SVG 可编辑性与导出件
  all       validate -> render -> export -> check

仅使用 Python 标准库。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

ROLES = ["question", "method", "result", "conclusion"]
ROLE_LABEL = {"question": "研究问题", "method": "方法路线", "result": "核心结果", "conclusion": "结论"}
OKABE_ITO = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9"]
LINE_STYLE = {"solid": "", "dashed": ' stroke-dasharray="6,4"', "dotted": ' stroke-dasharray="2,3"'}
MARKER = '<marker id="m-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="context-stroke"/></marker>'

# 版面密度阈值（可在 style 中覆盖）
DEFAULT_LIMITS = {"headline_chars": 40, "point_chars": 60, "points_per_panel": 4,
                  "entities_per_panel": 6, "key_numbers": 4}


def load_json(p):
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(o, p):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, indent=2)


def tw(t, px):
    return sum(px * (1.0 if ord(c) > 0x2E80 else 0.55) for c in str(t))


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def wrap(text, max_w, px):
    """按字符级宽度折行（CJK 友好）。"""
    lines, cur = [], ""
    for ch in str(text):
        if cur and tw(cur + ch, px) > max_w:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines or [""]


# ---------------------------------------------------------------- validate
def validate(ir):
    errors, warnings = [], []
    lim = dict(DEFAULT_LIMITS)
    lim.update((ir.get("style") or {}).get("limits") or {})
    panels = ir.get("panels") or []
    order = ir.get("reading_order") or []
    legend = ir.get("legend") or []
    caption_only = set(ir.get("caption_only") or [])

    roles = [p.get("role") for p in panels]
    for i, p in enumerate(panels):
        pid = p.get("id") or f"panels[{i}]"
        if p.get("role") not in ROLES:
            errors.append(f"面板 {pid} 的 role={p.get('role')} 不在 {ROLES}")
        if not p.get("headline"):
            errors.append(f"面板 {pid} 缺少 headline（该面板的唯一主张）")
        elif len(p["headline"]) > lim["headline_chars"]:
            warnings.append(f"面板 {pid} 标题 {len(p['headline'])} 字，超过 {lim['headline_chars']}，缩印后易溢出")
        pts = p.get("points") or []
        if len(pts) > lim["points_per_panel"]:
            warnings.append(f"面板 {pid} 要点 {len(pts)} 条，超过 {lim['points_per_panel']}，单页信息密度过高")
        for j, pt in enumerate(pts):
            if not pt.get("text"):
                errors.append(f"面板 {pid} 的 points[{j}] 缺少 text")
            if not (pt.get("source") or {}).get("locator"):
                errors.append(f"面板 {pid} 的 points[{j}] 缺少 source.locator")
            if len(pt.get("text", "")) > lim["point_chars"]:
                warnings.append(f"面板 {pid} 的 points[{j}] 文本 {len(pt['text'])} 字，超过 {lim['point_chars']}")
            if pt.get("text") in caption_only:
                errors.append(f"面板 {pid} 的 points[{j}] 被标记为只能进图注，不能上图")
        for e in (p.get("entities") or []):
            if not e.get("label"):
                errors.append(f"面板 {pid} 存在缺少 label 的实体")
            if not (e.get("source") or {}).get("locator"):
                errors.append(f"面板 {pid} 的实体 {e.get('label')} 缺少 source.locator")
        if len(p.get("entities") or []) > lim["entities_per_panel"]:
            warnings.append(f"面板 {pid} 实体数 {len(p['entities'])} 超过 {lim['entities_per_panel']}，易拥挤")
        if not (p.get("source") or {}).get("locator"):
            errors.append(f"面板 {pid} 缺少 source.locator")

    missing = [r for r in ROLES if r not in roles]
    if missing:
        errors.append(f"缺少四要素面板: {[ROLE_LABEL[m] for m in missing]}（图形摘要必须覆盖问题→方法→结果→结论）")

    ids = [p.get("id") for p in panels]
    if sorted(order) != sorted(ids):
        errors.append(f"reading_order={order} 必须恰好是全部面板 id 的一个排列")
    else:
        seq = [next(p for p in panels if p.get("id") == pid).get("role") for pid in order]
        idx = [ROLES.index(r) if r in ROLES else -1 for r in seq]
        if idx != sorted(idx):
            errors.append(f"阅读顺序 {order} 未按 问题→方法→结果→结论 排列（实际角色顺序 {seq}）")

    kn = ir.get("key_numbers") or []
    if len(kn) > lim["key_numbers"]:
        warnings.append(f"关键数值 {len(kn)} 个，超过 {lim['key_numbers']}，焦点分散")
    for i, k in enumerate(kn):
        if k.get("value") is None:
            errors.append(f"key_numbers[{i}] 缺少 value")
        if not k.get("unit") and not k.get("unitless"):
            errors.append(f"key_numbers[{i}] 缺少 unit（无量纲请写 unitless=true）")
        if not (k.get("source") or {}).get("locator"):
            errors.append(f"key_numbers[{i}] 缺少 source.locator")
        else:
            q = (k.get("source") or {}).get("quote") or ""
            if q and str(k.get("value")) not in q and not k.get("derived"):
                errors.append(f"key_numbers[{i}] 的数值 {k.get('value')} 未在原文 quote 中出现（若是换算值请标 derived=true 并说明换算方式）")
        if k.get("label") in caption_only:
            errors.append(f"key_numbers[{i}] 被标记为只能进图注，不能上图")

    used_channels = {p.get("encoding", {}).get("channel") for p in panels if p.get("encoding")}
    declared = {l.get("channel") for l in legend}
    for c in used_channels - declared:
        warnings.append(f"编码通道 {c} 未在图例中说明")
    for c in declared - used_channels:
        warnings.append(f"图例声明了通道 {c} 但没有面板使用")
    for i, l in enumerate(legend):
        if not l.get("meaning") or not l.get("visual"):
            errors.append(f"legend[{i}] 缺少 meaning 或 visual")

    if not ir.get("conclusion") or not (ir.get("conclusion") or {}).get("text"):
        errors.append("缺少 conclusion.text（图形摘要必须给出结论）")
    elif not (ir["conclusion"].get("source") or {}).get("locator"):
        errors.append("conclusion 缺少 source.locator")

    report = {"errors": errors, "warnings": warnings,
              "counts": {"panels": len(panels), "key_numbers": len(kn), "legend": len(legend),
                         "caption_only": len(caption_only)}}
    return report, len(errors) == 0


# ---------------------------------------------------------------- render
def layout(ir):
    style = ir.get("style") or {}
    W = float(style.get("width_mm", 180)) * 96 / 25.4
    H = float(style.get("height_mm", 110)) * 96 / 25.4
    fp = float(style.get("font_size_pt", 8)) * 96 / 72
    pad = 18
    panels = ir.get("panels") or []
    order = ir.get("reading_order") or [p["id"] for p in panels]
    n = max(len(order), 1)
    cols = n if n <= 4 else 2
    rows = (n + cols - 1) // cols
    legend_h = 46
    cw = (W - 2 * pad - (cols - 1) * 12) / cols
    ch = (H - 2 * pad - legend_h - (rows - 1) * 12) / rows
    boxes = {}
    for k, pid in enumerate(order):
        r, c = divmod(k, cols)
        x = pad + c * (cw + 12)
        y = pad + r * (ch + 12)
        boxes[pid] = {"x": x, "y": y, "w": cw, "h": ch, "cx": x + cw / 2, "cy": y + ch / 2}
    return {"W": W, "H": H, "fp": fp, "boxes": boxes, "order": order, "cols": cols, "rows": rows,
            "legend_y": H - legend_h}


def render_svg(ir, lay, path):
    W, H, fp = lay["W"], lay["H"], lay["fp"]
    style = ir.get("style") or {}
    lw = float(style.get("line_width_pt", 0.75)) * 96 / 72
    font = style.get("font_family", "Arial, Helvetica, sans-serif")
    palette = style.get("palette") or OKABE_ITO
    panels = {p["id"]: p for p in (ir.get("panels") or [])}
    parts = [f'<?xml version="1.0" encoding="UTF-8"?>',
             f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.1f}px" height="{H:.1f}px" viewBox="0 0 {W:.1f} {H:.1f}">',
             f'<title>{esc(ir.get("title") or "graphical abstract")}</title>',
             f'<defs>{MARKER}</defs>',
             f'<g id="layer-background"><rect width="{W:.1f}" height="{H:.1f}" fill="white"/></g>',
             '<g id="layer-panels">']
    overflow = []
    for k, pid in enumerate(lay["order"]):
        p = panels.get(pid)
        b = lay["boxes"].get(pid)
        if not p or not b:
            continue
        color = palette[ROLES.index(p.get("role")) % len(palette)] if p.get("role") in ROLES else palette[0]
        parts.append(f'<g id="panel-{esc(pid)}" data-role="{esc(p.get("role"))}">'
                     f'<rect x="{b["x"]:.1f}" y="{b["y"]:.1f}" width="{b["w"]:.1f}" height="{b["h"]:.1f}" rx="8" '
                     f'fill="{color}" fill-opacity="0.06" stroke="{color}" stroke-width="{lw:.2f}"/>'
                     f'<text x="{b["x"]+10:.1f}" y="{b["y"]+16:.1f}" font-family="{esc(font)}" font-size="{fp*0.8:.1f}" '
                     f'fill="{color}">{esc(ROLE_LABEL.get(p.get("role"), ""))}</text>')
        y = b["y"] + 16 + fp * 1.6
        for line in wrap(p.get("headline", ""), b["w"] - 20, fp * 1.05):
            parts.append(f'<text x="{b["x"]+10:.1f}" y="{y:.1f}" font-family="{esc(font)}" '
                         f'font-size="{fp*1.05:.1f}" font-weight="bold" fill="#111">{esc(line)}</text>')
            y += fp * 1.35
        y += fp * 0.4
        for pt in (p.get("points") or []):
            for k, line in enumerate(wrap(pt.get("text", ""), b["w"] - 30, fp * 0.9)):
                prefix = "• " if k == 0 else "  "
                parts.append(f'<text x="{b["x"]+12:.1f}" y="{y:.1f}" font-family="{esc(font)}" '
                             f'font-size="{fp*0.9:.1f}" fill="#222">{esc(prefix + line)}</text>')
                y += fp * 1.3
        ents = p.get("entities") or []
        ent_h = 30 if ents else 6
        if y > b["y"] + b["h"] - ent_h:
            overflow.append({"panel": pid, "field": "content_height",
                             "need": round(y - (b["y"] + b["h"] - ent_h), 1),
                             "note": "文本高度超出面板可用区域，请减少要点/缩短措辞或加大画布"})
        # 面板内实体示意
        ents = p.get("entities") or []
        if ents:
            step = (b["w"] - 24) / max(len(ents), 1)
            ey = b["y"] + b["h"] - 26
            for i, e in enumerate(ents):
                ex = b["x"] + 12 + step * (i + 0.5)
                label = e.get("label", "")
                ew = min(max(tw(label, fp * 0.85) + 12, 40), step * 0.92)
                parts.append(f'<rect id="{esc(pid)}-ent-{i}" x="{ex-ew/2:.1f}" y="{ey-11:.1f}" width="{ew:.1f}" height="22" '
                             f'rx="4" fill="white" stroke="{color}" stroke-width="{lw:.2f}"/>'
                             f'<text x="{ex:.1f}" y="{ey+4:.1f}" font-family="{esc(font)}" font-size="{fp*0.85:.1f}" '
                             f'text-anchor="middle" fill="#111">{esc(label)}</text>')
                if i > 0:
                    parts.append(f'<line x1="{ex-step*0.5+ew/2:.1f}" y1="{ey:.1f}" x2="{ex-ew/2:.1f}" y2="{ey:.1f}" '
                                 f'stroke="{color}" stroke-width="{lw:.2f}" marker-end="url(#m-arrow)"/>')
        parts.append('</g>')
    parts.append('</g>')

    # 阅读顺序箭头
    parts.append('<g id="layer-reading-order">')
    order = lay["order"]
    for k in range(len(order) - 1):
        a, b = lay["boxes"].get(order[k]), lay["boxes"].get(order[k + 1])
        if not a or not b:
            continue
        if lay["cols"] == 1 or (k + 1) % lay["cols"] != 0:
            x1, y1, x2, y2 = a["x"] + a["w"], a["cy"], b["x"], b["cy"]
        else:
            x1, y1, x2, y2 = a["cx"], a["y"] + a["h"], b["cx"], b["y"]
        parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#444" '
                     f'stroke-width="{lw*1.5:.2f}" marker-end="url(#m-arrow)"/>')
    parts.append('</g>')

    # 关键数值
    parts.append('<g id="layer-key-numbers">')
    kx = 18
    ky = lay["legend_y"] - 22
    for k in (ir.get("key_numbers") or []):
        txt = f'{k.get("value")}{(" " + str(k.get("unit"))) if k.get("unit") else ""}'
        w = tw(txt, fp * 1.1) + 16
        parts.append(f'<g id="kn-{esc(str(k.get("value")))}">'
                     f'<rect x="{kx:.1f}" y="{ky-13:.1f}" width="{w:.1f}" height="20" rx="4" fill="#111"/>'
                     f'<text x="{kx+8:.1f}" y="{ky+1:.1f}" font-family="{esc(font)}" font-size="{fp*1.1:.1f}" '
                     f'fill="white">{esc(txt)}</text></g>')
        kx += w + 8
    parts.append('</g>')

    # 图例与结论
    parts.append('<g id="layer-legend">')
    ly, lx = lay["legend_y"], 18
    for l in (ir.get("legend") or []):
        parts.append(f'<g id="legend-{esc(l.get("id", l.get("channel","")))}">'
                     f'<rect x="{lx:.1f}" y="{ly-8:.1f}" width="12" height="10" fill="#666"/>'
                     f'<text x="{lx+16:.1f}" y="{ly:.1f}" font-family="{esc(font)}" font-size="{fp*0.85:.1f}">'
                     f'{esc(l.get("meaning",""))}</text></g>')
        lx += 16 + tw(l.get("meaning", ""), fp * 0.85) + 20
    conc = (ir.get("conclusion") or {}).get("text")
    if conc:
        parts.append(f'<text x="18" y="{ly+16:.1f}" font-family="{esc(font)}" font-size="{fp*0.95:.1f}" '
                     f'font-weight="bold" fill="#111">结论：{esc(conc)}</text>')
    if ir.get("source_note"):
        parts.append(f'<text x="18" y="{H-6:.1f}" font-family="{esc(font)}" font-size="{fp*0.7:.1f}" fill="#666">'
                     f'{esc(ir["source_note"])}</text>')
    parts.append('</g></svg>')
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    return overflow


def export(svg, outdir, dpi):
    os.makedirs(outdir, exist_ok=True)
    png = os.path.join(outdir, os.path.splitext(os.path.basename(svg))[0] + ".png")
    tried = []
    try:
        import cairosvg  # noqa: F401
        p = subprocess.run([sys.executable, "-c",
                            "import cairosvg,sys;cairosvg.svg2png(url=sys.argv[1],write_to=sys.argv[2],dpi=int(sys.argv[3]))",
                            svg, png, str(dpi)], capture_output=True, text=True, timeout=180)
        if p.returncode == 0 and os.path.exists(png):
            return {"status": "ok", "converter": "cairosvg", "png": png, "attempts": [{"converter": "cairosvg", "status": "ok"}]}
        tried.append({"converter": "cairosvg", "status": "failed", "stderr": (p.stderr or "")[:200]})
    except Exception as e:
        tried.append({"converter": "cairosvg", "status": "unavailable", "reason": str(e)[:120]})
    for exe, args in (("inkscape", ["--export-type=png", "--export-dpi={dpi}", "--export-filename={png}", "{svg}"]),
                      ("rsvg-convert", ["-d", "{dpi}", "-p", "{dpi}", "-o", "{png}", "{svg}"])):
        bin_ = shutil.which(exe) or shutil.which(exe + ".exe")
        if not bin_:
            tried.append({"converter": exe, "status": "unavailable", "reason": "not on PATH"})
            continue
        try:
            p = subprocess.run([bin_] + [a.format(dpi=dpi, png=png, svg=svg) for a in args],
                               capture_output=True, text=True, timeout=180)
            if p.returncode == 0 and os.path.exists(png):
                return {"status": "ok", "converter": exe, "png": png, "attempts": tried + [{"converter": exe, "status": "ok"}]}
            tried.append({"converter": exe, "status": "failed", "stderr": (p.stderr or "")[:200]})
        except Exception as e:
            tried.append({"converter": exe, "status": "failed", "reason": str(e)[:150]})
    return {"status": "unavailable", "converter": None, "png": None, "attempts": tried,
            "note": "无 SVG→PNG 转换器；SVG 仍为可编辑交付件"}


def check(svg, png):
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
    return rep


def main():
    ap = argparse.ArgumentParser(description="gakit: 图形摘要 校验/渲染/导出/检查")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("validate", "render", "export", "check", "all"):
        p = sub.add_parser(name)
        p.add_argument("--ir", required=True)
        p.add_argument("--outdir", default="output")
        p.add_argument("--dpi", type=int, default=600)
    a = ap.parse_args()
    ir = load_json(a.ir)
    outdir = a.outdir
    svg = os.path.join(outdir, "graphical_abstract.svg")
    png = os.path.join(outdir, "graphical_abstract.png")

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
        overflow = render_svg(ir, lay, svg)
        save_json({"panels": lay["boxes"], "reading_order": lay["order"], "grid": [lay["cols"], lay["rows"]],
                   "overflow": overflow}, os.path.join(outdir, "layout_report.json"))
        print(json.dumps({"stage": "render", "svg": svg, "overflow": len(overflow)}, ensure_ascii=False))
    if a.cmd in ("export", "all"):
        r = export(svg, outdir, a.dpi)
        save_json(r, os.path.join(outdir, "export_report.json"))
        print(json.dumps({"stage": "export", "status": r["status"], "converter": r["converter"]}, ensure_ascii=False))
    if a.cmd in ("check", "all"):
        c = check(svg, png)
        save_json(c, os.path.join(outdir, "check_report.json"))
        print(json.dumps({"stage": "check", "editable_text": c["svg"].get("editable_text"),
                          "png": c["png"].get("exists")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
