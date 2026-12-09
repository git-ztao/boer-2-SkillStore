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
import io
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
    W = float(style.get("width_mm") or (ASSET.get("canvas_mm") or {}).get("width") or 180) * 96 / 25.4
    H = float(style.get("height_mm") or (ASSET.get("canvas_mm") or {}).get("height") or 110) * 96 / 25.4
    fp = float(style.get("font_size_pt") or ASSET.get("font_size_pt") or 8) * 96 / 72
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
    lw = float(style.get("line_width_pt") or ASSET.get("line_width_pt") or 0.75) * 96 / 72
    font = style.get("font_family") or ASSET.get("font_family") or "Arial, Helvetica, sans-serif"
    palette = style.get("palette") or ASSET.get("categorical") or OKABE_ITO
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
    ap = argparse.ArgumentParser(description="gakit: 图形摘要 校验/渲染/导出/检查")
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
    svg = os.path.join(outdir, "graphical_abstract.svg")
    png = os.path.join(outdir, "graphical_abstract.png")
    pdf = os.path.join(outdir, "graphical_abstract.pdf")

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
        print(json.dumps({"stage": "export", "status": r["status"], "png_converter": r.get("png_converter"), "pdf_converter": r.get("pdf_converter")}, ensure_ascii=False))
    if a.cmd in ("check", "all"):
        c = check(svg, png, pdf)
        save_json(c, os.path.join(outdir, "check_report.json"))
        print(json.dumps({"stage": "check", "editable_text": c["svg"].get("editable_text"),
                          "png": c["png"].get("exists"), "pdf": c["pdf"].get("exists")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
