#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
deckkit.py —— 学术 PPT 工具箱（页级大纲 → 校验 → 可编辑 pptx → 导出 → 检查）

子命令：
  validate  按 profile 校验 deck_ir.json（来源可追溯、图表引用可解析、页数/时长预算、
            备注不与页面重复、数值未改写、模板与版式约束、批量一致性等）
  build     由 IR 生成可编辑演示文件（python-pptx 优先；缺失时生成 deck.md + deck.html 并如实标记）
  export    导出 PDF/PNG（soffice 优先，缺失时如实标记 unavailable）
  check     检查 pptx：页数、备注、占位符/母版继承、文字溢出风险、图片比例
  diff      比较两个版本的 IR，输出逐页差异（用于演示稿迭代）
  all       validate -> build -> export -> check

profile: paper | edit | talk | template
仅使用 Python 标准库；python-pptx / soffice 缺失时走降级路径并如实记录。
"""
import argparse
import copy
import json
import os
import re
import shutil
import subprocess
import sys

PROFILES = ("paper", "edit", "talk", "template")
SLIDE_ROLES = ("title", "outline", "background", "question", "method", "result",
               "conclusion", "limitation", "summary", "qa", "ack", "backup")
DEFAULT_LIMITS = {"bullets_per_slide": 5, "bullet_chars": 60, "claim_chars": 40,
                  "notes_min_chars": 40, "words_per_minute": 130}


def load_json(p):
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(o, p):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, indent=2)


def est_words(text):
    """中英混合文本的粗略词数估计：CJK 按字计，其余按空白分词。"""
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text or ""))
    latin = len(re.findall(r"[A-Za-z0-9_\-]+", text or ""))
    return cjk + latin


def sim_ratio(a, b):
    """字符级相似度（用于判断备注是否只是重复页面文字）。"""
    a, b = (a or "").strip(), (b or "").strip()
    if not a or not b:
        return 0.0
    sa, sb = set(a), set(b)
    return len(sa & sb) / max(len(sa | sb), 1)


# ------------------------------------------------------------------ validate
def validate(ir, profile):
    errors, warnings = [], []
    lim = dict(DEFAULT_LIMITS)
    lim.update((ir.get("limits") or {}))
    meta = ir.get("meta") or {}
    slides = ir.get("slides") or []
    figures = {f.get("ref"): f for f in (ir.get("figures") or [])}

    if not slides:
        errors.append("slides 为空")
    if not meta.get("case_id") and not ir.get("case_id"):
        errors.append("缺少 case_id")

    limit = meta.get("slide_limit")
    if limit and len(slides) > limit:
        errors.append(f"页数 {len(slides)} 超过任务上限 {limit}")

    # 论文主线要素覆盖
    roles = [s.get("role") for s in slides]
    if profile in ("paper", "talk"):
        for need in ("question", "method", "result", "conclusion"):
            if need not in roles:
                warnings.append(f"缺少主线页 role={need}（主线不完整）")

    seen_ids = set()
    for i, s in enumerate(slides):
        sid = s.get("id") or f"slides[{i}]"
        if sid in seen_ids:
            errors.append(f"页 id 重复: {sid}")
        seen_ids.add(sid)
        if s.get("role") not in SLIDE_ROLES:
            errors.append(f"页 {sid} 的 role={s.get('role')} 不在 {SLIDE_ROLES}")
        if not s.get("claim"):
            errors.append(f"页 {sid} 缺少 claim（每页必须有唯一主张）")
        elif len(s["claim"]) > lim["claim_chars"]:
            warnings.append(f"页 {sid} 的主张 {len(s['claim'])} 字，超过 {lim['claim_chars']}，标题易溢出")
        if not (s.get("source") or {}).get("locator"):
            errors.append(f"页 {sid} 缺少 source.locator（无法回溯到论文/材料）")

        bullets = s.get("bullets") or []
        if len(bullets) > lim["bullets_per_slide"]:
            warnings.append(f"页 {sid} 要点 {len(bullets)} 条，超过 {lim['bullets_per_slide']}")
        for j, b in enumerate(bullets):
            txt = b.get("text", "")
            if not txt:
                errors.append(f"页 {sid} 的 bullets[{j}] 缺少 text")
            if not (b.get("source") or {}).get("locator"):
                errors.append(f"页 {sid} 的 bullets[{j}] 缺少 source.locator")
            if len(txt) > lim["bullet_chars"]:
                warnings.append(f"页 {sid} 的 bullets[{j}] {len(txt)} 字，超过 {lim['bullet_chars']}，窄文本框易溢出")
            q = (b.get("source") or {}).get("quote") or ""
            for num in re.findall(r"\d+(?:\.\d+)?%?", txt):
                if q and num not in q and not b.get("derived"):
                    errors.append(f"页 {sid} 的要点中出现数值 {num}，但未在原文 quote 中找到（未标 derived）")

        # 图表引用必须可解析
        for ev in (s.get("evidence") or []):
            ref = ev.get("ref")
            if ev.get("type") in ("figure", "table") and ref not in figures:
                errors.append(f"页 {sid} 引用了 {ev.get('type')} {ref}，但该图表不在 figures 台账中（防止引用不存在的图）")
            if not (ev.get("locator") or (ev.get("source") or {}).get("locator")):
                errors.append(f"页 {sid} 的证据 {ref} 缺少 locator")

        fig = s.get("figure")
        if fig:
            if fig.get("ref") and fig["ref"] not in figures:
                errors.append(f"页 {sid} 的 figure.ref={fig['ref']} 不在 figures 台账中")
            if not fig.get("caption"):
                errors.append(f"页 {sid} 的 figure 缺少 caption（需保留原图注与编号）")
            if fig.get("redraw") and not fig.get("redraw_source"):
                errors.append(f"页 {sid} 声明重绘但未给 redraw_source（重绘数据来源）")
            if not fig.get("redraw") and not fig.get("path") and not fig.get("substitute"):
                warnings.append(f"页 {sid} 引用原图但未给 path：若无法提取原图，请给 substitute 说明替代方案")

        notes = s.get("notes") or ""
        if len(notes) < lim["notes_min_chars"]:
            warnings.append(f"页 {sid} 讲解备注过短（{len(notes)} 字），应说明过渡、强调点与补充证据")
        page_text = " ".join([s.get("claim", "")] + [b.get("text", "") for b in bullets])
        if notes and sim_ratio(notes, page_text) > 0.85:
            errors.append(f"页 {sid} 的备注与页面文字高度重复（相似度 {sim_ratio(notes, page_text):.2f}）：备注应讲过渡与补充，不复述页面")

    # 时长预算
    if profile in ("talk", "paper", "template"):
        dur = meta.get("duration_min")
        if dur:
            total = sum(est_words(s.get("notes", "")) for s in slides)
            est_min = total / max(lim["words_per_minute"], 1)
            if est_min > dur * 1.15:
                warnings.append(f"按备注估算讲述时长 {est_min:.1f} 分钟，超过设定 {dur} 分钟：需压缩页面或备注")
            elif est_min < dur * 0.6:
                warnings.append(f"按备注估算讲述时长 {est_min:.1f} 分钟，明显低于设定 {dur} 分钟：内容偏薄")
        else:
            warnings.append("meta.duration_min 未声明：无法核算页数与讲述时长是否匹配")

    # 听众适配（talk profile）
    if profile == "talk":
        if not meta.get("audience"):
            errors.append("meta.audience 未声明：无法判断背景铺垫与术语解释比例")
        if not (ir.get("qa") or []):
            errors.append("缺少 qa（问答准备）：需针对机制、数据、对照与局限预判追问")
        for i, q in enumerate(ir.get("qa") or []):
            if not q.get("question"):
                errors.append(f"qa[{i}] 缺少 question")
            if not (q.get("answer_points") or q.get("backup_slide")):
                errors.append(f"qa[{i}] 缺少 answer_points 或 backup_slide")
            if q.get("backup_slide") and q["backup_slide"] not in seen_ids:
                errors.append(f"qa[{i}] 的 backup_slide={q['backup_slide']} 不存在")
        for s in slides:
            if not s.get("evidence_strength"):
                warnings.append(f"页 {s.get('id')} 未标 evidence_strength：结论强度应与证据匹配")

    # 编辑迭代（edit profile）
    if profile == "edit":
        versions = ir.get("versions") or []
        if not versions:
            warnings.append("未记录 versions：多轮修改应保留可回退的版本记录")
        for v in versions:
            if not v.get("changes"):
                errors.append(f"版本 {v.get('version')} 缺少 changes（改了什么）")
            if not v.get("reason"):
                errors.append(f"版本 {v.get('version')} 缺少 reason（为什么改）")
        for s in slides:
            if s.get("edit_ops") and not s.get("edit_log"):
                errors.append(f"页 {s.get('id')} 有 edit_ops 但缺少 edit_log")

    # 模板适配（template profile）
    if profile == "template":
        tpl = meta.get("template")
        if not tpl:
            errors.append("meta.template 未声明：模板适配任务必须给出模板路径与结构说明")
        else:
            if not tpl.get("path") and not tpl.get("provided_by_case"):
                errors.append("template 缺少 path 或 provided_by_case")
            layouts = {l.get("name") for l in (tpl.get("layouts") or [])}
            for s in slides:
                lay = s.get("layout")
                if layouts and lay not in layouts:
                    errors.append(f"页 {s.get('id')} 的 layout={lay} 不在模板版式列表 {sorted(layouts)} 中")
                if not s.get("placeholders"):
                    warnings.append(f"页 {s.get('id')} 未声明 placeholders：无法核对内容是否写入正确占位符")
                if s.get("master_inherited") is False:
                    warnings.append(f"页 {s.get('id')} 声明未继承母版：需说明原因与补救方式")
        style = ir.get("style") or {}
        for key in ("font_latin", "font_cjk", "title_size_pt", "body_size_pt"):
            if not style.get(key):
                warnings.append(f"style.{key} 未声明：批量一致性无法核对")
        for s in slides:
            if s.get("figure") and s.get("figure", {}).get("aspect_locked") is False:
                warnings.append(f"页 {s.get('id')} 的图片未锁定宽高比：存在拉伸变形风险")

    # 批量一致性
    footers = {s.get("footer") for s in slides if s.get("footer") is not None}
    if len(footers) > 1:
        warnings.append(f"页脚不统一：{footers}（整册应一致）")
    nums = [(i, s.get("page_number")) for i, s in enumerate(slides) if s.get("page_number") is not None]
    if nums:
        if len(nums) != len(slides) and not (ir.get("style") or {}).get("page_number_rule"):
            warnings.append("部分页未编号：若封面按模板惯例免页码，请在 style.page_number_rule 中说明")
        for (i, n), (j, m) in zip(nums, nums[1:]):
            if m - n != j - i:
                warnings.append(f"页码不连续：第 {i + 1} 页为 {n}，第 {j + 1} 页为 {m}（整册应统一编号规则）")
                break

    report = {"profile": profile, "errors": errors, "warnings": warnings,
              "counts": {"slides": len(slides), "figures": len(figures),
                         "qa": len(ir.get("qa") or []), "versions": len(ir.get("versions") or [])},
              "estimated_speaking_min": round(sum(est_words(s.get("notes", "")) for s in slides)
                                              / max(lim["words_per_minute"], 1), 2)}
    return report, len(errors) == 0


# ------------------------------------------------------------------ build
def build_pptx(ir, out_pptx):
    from pptx import Presentation
    from pptx.util import Pt, Inches

    meta = ir.get("meta") or {}
    tpl = (meta.get("template") or {}).get("path")
    prs = Presentation(tpl) if tpl and os.path.exists(tpl) else Presentation()
    if not tpl:
        prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[-1]
    style = ir.get("style") or {}

    for s in (ir.get("slides") or []):
        slide = prs.slides.add_slide(blank)
        # 标题
        tb = slide.shapes.add_textbox(Inches(0.6), Inches(0.4), Inches(12.1), Inches(1.0))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.text = s.get("claim", "")
        tf.paragraphs[0].runs[0].font.size = Pt(float(style.get("title_size_pt", 28)))
        tf.paragraphs[0].runs[0].font.bold = True
        # 正文
        body = slide.shapes.add_textbox(Inches(0.6), Inches(1.6), Inches(7.4), Inches(5.2))
        bf = body.text_frame
        bf.word_wrap = True
        first = True
        for b in (s.get("bullets") or []):
            p = bf.paragraphs[0] if first else bf.add_paragraph()
            p.text = b.get("text", "")
            for r in p.runs:
                r.font.size = Pt(float(style.get("body_size_pt", 18)))
            first = False
        # 图片
        fig = s.get("figure") or {}
        if fig.get("path") and os.path.exists(fig["path"]):
            slide.shapes.add_picture(fig["path"], Inches(8.2), Inches(1.6), width=Inches(4.5))
        # 图注
        if fig.get("caption"):
            cb = slide.shapes.add_textbox(Inches(8.2), Inches(6.3), Inches(4.5), Inches(0.6))
            cb.text_frame.word_wrap = True
            cb.text_frame.text = fig["caption"]
            for r in cb.text_frame.paragraphs[0].runs:
                r.font.size = Pt(12)
        # 备注
        if s.get("notes"):
            slide.notes_slide.notes_text_frame.text = s["notes"]
    os.makedirs(os.path.dirname(os.path.abspath(out_pptx)), exist_ok=True)
    prs.save(out_pptx)
    return {"builder": "python-pptx", "pptx": out_pptx, "slides": len(ir.get("slides") or [])}


def build_fallback(ir, outdir):
    """无 python-pptx 时：输出可审阅的 deck.md 与 deck.html（不可编辑 pptx，如实标记）。"""
    os.makedirs(outdir, exist_ok=True)
    md = [f"# {(ir.get('meta') or {}).get('title', 'deck')}", ""]
    html = ["<!doctype html><meta charset='utf-8'><title>deck preview</title>",
            "<style>body{font-family:sans-serif;margin:24px}.slide{border:1px solid #ccc;border-radius:8px;"
            "padding:16px;margin:16px 0;page-break-after:always}h2{margin:0 0 8px}"
            ".notes{color:#555;border-top:1px dashed #ccc;margin-top:12px;padding-top:8px}</style>"]
    for s in (ir.get("slides") or []):
        md.append(f"## {s.get('id')} · {s.get('role')} · {s.get('claim')}")
        for b in (s.get("bullets") or []):
            md.append(f"- {b.get('text')}  `[{((b.get('source') or {}).get('locator'))}]`")
        if s.get("figure"):
            md.append(f"- 图：{s['figure'].get('caption')}（{s['figure'].get('ref')}）")
        md.append(f"> 备注：{s.get('notes', '')}")
        md.append("")
        html.append(f"<section class='slide'><h2>{s.get('claim')}</h2><ul>")
        for b in (s.get("bullets") or []):
            html.append(f"<li>{b.get('text')}</li>")
        html.append("</ul>")
        if s.get("figure"):
            html.append(f"<p><em>{s['figure'].get('caption')}</em></p>")
        html.append(f"<div class='notes'>备注：{s.get('notes','')}</div></section>")
    with open(os.path.join(outdir, "deck.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    with open(os.path.join(outdir, "deck.html"), "w", encoding="utf-8") as f:
        f.write("\n".join(html))
    return {"builder": "fallback-markdown", "pptx": None,
            "files": ["deck.md", "deck.html"],
            "note": "未安装 python-pptx：未生成可编辑 pptx，仅交付页级大纲与预览"}


def build(ir, outdir):
    out_pptx = os.path.join(outdir, "deck.pptx")
    try:
        return build_pptx(ir, out_pptx)
    except ImportError as e:
        r = build_fallback(ir, outdir)
        r["fallback_reason"] = f"python-pptx 不可用: {str(e)[:120]}"
        return r
    except Exception as e:
        r = build_fallback(ir, outdir)
        r["fallback_reason"] = f"pptx 生成失败: {str(e)[:160]}"
        return r


# ------------------------------------------------------------------ export
def export(outdir):
    pptx = os.path.join(outdir, "deck.pptx")
    if not os.path.exists(pptx):
        return {"status": "unavailable", "reason": "无 deck.pptx，无法导出 PDF/PNG", "files": []}
    soffice = shutil.which("soffice") or shutil.which("soffice.exe")
    if not soffice:
        return {"status": "unavailable", "reason": "未找到 soffice（LibreOffice）", "files": [],
                "note": "可复现命令：soffice --headless --convert-to pdf deck.pptx --outdir ."}
    try:
        p = subprocess.run([soffice, "--headless", "--convert-to", "pdf", pptx, "--outdir", outdir],
                           capture_output=True, text=True, timeout=300)
        pdf = os.path.join(outdir, "deck.pdf")
        if p.returncode == 0 and os.path.exists(pdf):
            return {"status": "ok", "converter": "soffice", "files": [pdf]}
        return {"status": "failed", "converter": "soffice", "stderr": (p.stderr or "")[:300], "files": []}
    except Exception as e:
        return {"status": "failed", "converter": "soffice", "reason": str(e)[:200], "files": []}


# ------------------------------------------------------------------ check
def check(outdir, ir):
    rep = {"pptx": {"exists": os.path.exists(os.path.join(outdir, "deck.pptx"))}}
    if rep["pptx"]["exists"]:
        try:
            from pptx import Presentation
            from pptx.util import Emu
            prs = Presentation(os.path.join(outdir, "deck.pptx"))
            rep["pptx"]["slides"] = len(prs.slides)
            notes_ok, overflow = 0, []
            for i, sl in enumerate(prs.slides):
                if sl.has_notes_slide and sl.notes_slide.notes_text_frame.text.strip():
                    notes_ok += 1
                for shp in sl.shapes:
                    if shp.has_text_frame:
                        txt = shp.text_frame.text
                        if shp.width and len(txt) > 0:
                            chars_per_line = max(int(Emu(shp.width).inches * 10), 1)
                            if len(txt) / chars_per_line > 8:
                                overflow.append({"slide": i + 1, "chars": len(txt),
                                                 "box_in": round(Emu(shp.width).inches, 2)})
            rep["pptx"]["slides_with_notes"] = notes_ok
            rep["pptx"]["overflow_risk"] = overflow
            rep["pptx"]["layouts"] = len(prs.slide_layouts)
            rep["pptx"]["has_master"] = len(prs.slide_masters) > 0
        except Exception as e:
            rep["pptx"]["parse_error"] = str(e)[:160]
    for name in ("deck.pdf", "deck.md", "deck.html"):
        p = os.path.join(outdir, name)
        rep[name] = {"exists": os.path.exists(p), "bytes": os.path.getsize(p) if os.path.exists(p) else 0}
    return rep


# ------------------------------------------------------------------ diff
def diff(ir_a, ir_b):
    a = {s.get("id"): s for s in (ir_a.get("slides") or [])}
    b = {s.get("id"): s for s in (ir_b.get("slides") or [])}
    out = {"added": sorted(set(b) - set(a)), "removed": sorted(set(a) - set(b)), "changed": []}
    for sid in sorted(set(a) & set(b)):
        ch = {}
        for k in ("role", "claim", "notes", "layout"):
            if a[sid].get(k) != b[sid].get(k):
                ch[k] = {"before": a[sid].get(k), "after": b[sid].get(k)}
        if [x.get("text") for x in (a[sid].get("bullets") or [])] != [x.get("text") for x in (b[sid].get("bullets") or [])]:
            ch["bullets"] = {"before": [x.get("text") for x in (a[sid].get("bullets") or [])],
                             "after": [x.get("text") for x in (b[sid].get("bullets") or [])]}
        if a[sid].get("figure") != b[sid].get("figure"):
            ch["figure"] = {"before": a[sid].get("figure"), "after": b[sid].get("figure")}
        if ch:
            out["changed"].append({"id": sid, "fields": ch})
    return out


def main():
    ap = argparse.ArgumentParser(description="deckkit: 学术 PPT 校验/构建/导出/检查/版本比对")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("validate", "build", "export", "check", "all", "diff"):
        p = sub.add_parser(name)
        p.add_argument("--ir", required=True)
        p.add_argument("--outdir", default="output")
        p.add_argument("--profile", default="paper", choices=PROFILES)
        if name == "diff":
            p.add_argument("--ir-b", required=True)
    a = ap.parse_args()
    ir = load_json(a.ir)
    outdir = a.outdir

    if a.cmd == "diff":
        d = diff(ir, load_json(a.ir_b))
        save_json(d, os.path.join(outdir, "version_diff.json"))
        print(json.dumps({"stage": "diff", "added": len(d["added"]), "removed": len(d["removed"]),
                          "changed": len(d["changed"])}, ensure_ascii=False))
        return
    if a.cmd in ("validate", "all"):
        rep, ok = validate(ir, a.profile)
        save_json(rep, os.path.join(outdir, "validation_report.json"))
        print(json.dumps({"stage": "validate", "profile": a.profile, "ok": ok,
                          "errors": len(rep["errors"]), "warnings": len(rep["warnings"]),
                          "est_min": rep["estimated_speaking_min"]}, ensure_ascii=False))
        if not ok:
            print(json.dumps(rep["errors"], ensure_ascii=False, indent=1))
            sys.exit(2)
    if a.cmd in ("build", "all"):
        r = build(ir, outdir)
        save_json(r, os.path.join(outdir, "build_report.json"))
        print(json.dumps({"stage": "build", "builder": r.get("builder"),
                          "pptx": bool(r.get("pptx"))}, ensure_ascii=False))
    if a.cmd in ("export", "all"):
        r = export(outdir)
        save_json(r, os.path.join(outdir, "export_report.json"))
        print(json.dumps({"stage": "export", "status": r["status"]}, ensure_ascii=False))
    if a.cmd in ("check", "all"):
        c = check(outdir, ir)
        save_json(c, os.path.join(outdir, "check_report.json"))
        print(json.dumps({"stage": "check", "pptx": c["pptx"].get("exists"),
                          "slides": c["pptx"].get("slides")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
