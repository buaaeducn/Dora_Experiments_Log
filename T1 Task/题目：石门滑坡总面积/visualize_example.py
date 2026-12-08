"""Visualize the actual Shimen landslide run and independently verify its area.

Run with the dora Python environment. This script makes no API calls.
"""
import csv
import hashlib
import html
import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/dora-landslide-matplotlib")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Patch
import numpy as np
from PIL import Image

from dora import evaluation
from dora.benchmark import load_samples

RUN = Path(__file__).resolve().parent
ROOT = RUN.parent.parent
OUT = RUN / "visualizations"
OUT.mkdir(exist_ok=True)
selection = json.loads((RUN / "selected_question.json").read_text(encoding="utf-8"))
records = [json.loads(line) for line in (
    RUN / "t1_perception_and_assessment/benchmark.jsonl"
).read_text(encoding="utf-8").splitlines() if line.strip()]
record = next(r for r in records if r["question_id"] == selection["question_id"])
assert record["error"] is None, record["error"]
steps = record["trajectory"]
observed = {}
for step in steps:
    obs = step.get("obs")
    assert isinstance(obs, dict) and not obs.get("error") and obs.get("status") != "stub", obs
    observed[obs["tool"]] = step
seg, measured = observed["seg.landslide_bitemporal"], observed["ras.area"]


def local(path):
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


mask_path = local(seg["obs"]["mask_path"])
source_hash = hashlib.sha256(mask_path.read_bytes()).hexdigest()
mask = np.asarray(Image.open(mask_path))
pre, post = [np.asarray(Image.open(selection["input_data"][k]["image_path"]).convert("RGB"))
             for k in ["pre_image", "post_image"]]
assert mask.ndim == 2 and set(np.unique(mask)) <= {0, 255}
assert pre.shape[:2] == post.shape[:2] == mask.shape
assert local(measured["args"]["mask_path"]).resolve() == mask_path.resolve()
assert measured["args"]["classes"] == [255]
px = float(selection["input_data"]["post_image"]["pixel_size_m"])
assert measured["args"]["pixel_size_m"] == px == .59
assert all(local(seg["args"][f"{k}_path"]).resolve() ==
           Path(selection["input_data"][k]["image_path"]).resolve() for k in ["pre_image", "post_image"])
target = mask == 255
count = int(np.count_nonzero(target))
background_count = int(mask.size - count)
area = count * px ** 2
tool_area = measured["obs"]["area_m2"]
answer = record["predicted_answer"]["landslide_area_m2"]
assert count == measured["obs"]["pixel_count"]
assert np.isclose(area, tool_area, rtol=1e-12)
assert np.isclose(area, answer, rtol=1e-9, atol=.01)

font = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
font_manager.fontManager.addfont(font)
plt.rcParams.update({"font.family": font_manager.FontProperties(fname=font).get_name(),
                     "axes.unicode_minus": False})
color = np.array([255, 177, 49], dtype=np.uint8)
colored = np.full_like(post, [12, 18, 26])
colored[target] = color
overlay = post.copy()
overlay[target] = np.rint(post[target] * .45 + color * .55).astype(np.uint8)
for name, rgb in [("02_landslide_mask_color.png", colored), ("03_post_overlay.png", overlay)]:
    Image.fromarray(rgb).save(OUT / name)
    assert np.array_equal(np.asarray(Image.open(OUT / name)), rgb)
assert np.array_equal(np.all(np.asarray(Image.open(OUT / "02_landslide_mask_color.png")) == color, axis=2), target)
assert np.array_equal(overlay[~target], post[~target])


def panel(ax, raster, title, **kwargs):
    ax.imshow(raster, origin="upper", interpolation="nearest", **kwargs)
    ax.axis("off")
    ax.set_title(title, fontsize=13, pad=10)


def calculation(ax):
    ax.set_facecolor("#F1F5F8")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    entries = [(.88, "滑坡总面积 = 目标像素数 × 单像素面积", 14, "#203343"),
               (.72, f"目标类别：255（滑坡）", 15, "#203343"),
               (.60, f"目标像素：{count:,} 个", 16, "#203343"),
               (.48, f"单像素面积：{px}² = {px ** 2:.4f} m²", 16, "#203343"),
               (.30, f"{area:,.2f} m²", 28, "#A55800"),
               (.16, f"= {area / 10000:,.4f} 公顷", 17, "#203343"),
               (.06, "从原尺寸掩膜统计；不做面积筛选或形态学修改", 10, "#566978")]
    for y, text, size, ink in entries:
        ax.text(.5, y, text, ha="center", va="center", fontsize=size, color=ink)


fig, axes = plt.subplots(1, 2, figsize=(12, 6.6), dpi=170)
panel(axes[0], pre, "输入① 灾前影像")
panel(axes[1], post, "输入② 灾后影像")
fig.suptitle("T1 滑坡面积例题 · 中国石门 Shimen", fontsize=18)
fig.tight_layout(rect=[0, 0, 1, .94])
fig.savefig(OUT / "01_input_comparison.png", facecolor="white")
plt.close(fig)

fig, axes = plt.subplots(2, 3, figsize=(16, 11.8), dpi=180)
panel(axes[0, 0], pre, "① 灾前影像")
panel(axes[0, 1], post, "② 灾后影像")
panel(axes[0, 2], mask, "③ 双时相模型输出：原始 0 / 255 掩膜", cmap="gray", vmin=0, vmax=255)
panel(axes[1, 0], colored, f"④ 选取类别 255：{count:,} 个滑坡像素")
panel(axes[1, 1], overlay, "⑤ 滑坡预测叠加灾后影像")
calculation(axes[1, 2])
axes[1, 2].set_title("⑥ ras.area：统计像素并换算面积", fontsize=13, pad=10)
fig.suptitle("T1 滑坡总面积 · 中国石门 Shimen", fontsize=20, y=.98)
fig.legend(handles=[Patch(color=color / 255, label="模型预测滑坡（255）"),
                    Patch(color="#0C121A", label="非滑坡（0）")],
           loc="lower center", bbox_to_anchor=(.5, .055), ncol=2, frameon=False, fontsize=12)
fig.text(.5, .025, f"原图 {mask.shape[1]} × {mask.shape[0]} 像素 · 0.59 m/px · 面积从原始掩膜计算，展示图缩放不参与测量", ha="center", fontsize=11)
fig.subplots_adjust(left=.015, right=.985, bottom=.12, top=.93, wspace=.045, hspace=.13)
fig.savefig(OUT / "landslide_area_workflow.png", facecolor="white")
plt.close(fig)

fig, ax = plt.subplots(figsize=(8, 6), dpi=170)
calculation(ax)
fig.tight_layout()
fig.savefig(OUT / "04_area_calculation.png", facecolor="white")
plt.close(fig)

sample = next(s for s in load_samples("t1") if s["sample_id"] == record["sample_id"])
gold = sample["tasks"][int(record["question_id"].rsplit("_task", 1)[1])]
reference = gold["final_answer"]["landslide_area_m2"]
score, fields = evaluation.score_task_answer(record["predicted_answer"], gold["final_answer"], gold["eval_spec"])
checks = {"input_shapes_match": True, "mask_labels_are_0_or_255": True,
          "mask_path_chaining_matches": True, "target_class_is_255": True,
          "pixel_count_matches_tool": True, "area_matches_independent_pixel_count": True,
          "final_answer_matches_calculation": True, "saved_mask_pixels_exact": True,
          "overlay_background_pixels_unchanged": True,
          "source_mask_unchanged": hashlib.sha256(mask_path.read_bytes()).hexdigest() == source_hash}
assert all(checks.values())
summary = {"question_id": record["question_id"], "question_zh": selection["question_zh"],
           "execution_mode": "IF", "model_config": selection["model_config"],
           "elapsed_time_s": record["elapsed_time"], "image_size": [mask.shape[1], mask.shape[0]],
           "pixel_size_m": px, "pixel_area_m2": px ** 2,
           "class_pixel_counts": {"0": background_count, "255": count},
           "independent_area_m2": area, "area_hectares": area / 10000,
           "predicted_answer": record["predicted_answer"], "reference_answer": gold["final_answer"],
           "relative_error": abs(answer-reference) / reference,
           "single_question_answer_score": score, "field_scores": fields,
           "trajectory_metrics": evaluation.compute_trajectory_metrics(steps, gold["trajectory"]),
           "source_mask": str(mask_path.relative_to(ROOT)), "source_mask_sha256": source_hash,
           "checks": checks, "actual_trajectory": steps,
           "interpretation": ["掩膜来自本次实际模型推理，不是参考标注。",
                              "按题目给定的0.59米像素尺度计算影像平面面积；未按DEM修正坡面面积。",
                              "只计类别255，未做斑块筛选、孔洞填充或平滑。",
                              "单题得分使用原评估器；eval.json的汇总仍覆盖完整T1，不能作为本题分数。"]}
(RUN / "single_question_report.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
with (RUN / "area_statistics.csv").open("w", encoding="utf-8-sig", newline="") as file:
    writer = csv.writer(file)
    writer.writerow(["class", "description", "pixel_count", "pixel_size_m", "pixel_area_m2", "area_m2"])
    for label, description, n in [(0, "non-landslide", background_count), (255, "landslide", count)]:
        writer.writerow([label, description, n, px, px ** 2, n * px ** 2])

rows = [("题目", selection["question_zh"]), ("影像", f"中国石门；{mask.shape[1]} × {mask.shape[0]} 像素"),
        ("运行", f"DeepSeek V4.1 Flash Max · IF · {record['elapsed_time']:.1f} 秒"),
        ("计算链", "seg.landslide_bitemporal → ras.area"),
        ("滑坡像素数", f"{count:,}（类别255）"), ("单像素面积", f"0.59² = {px**2:.4f} m²"),
        ("实测滑坡总面积", f"{area:,.2f} m²（{area/10000:.4f} 公顷）"),
        ("参考答案", f"{reference:,.2f} m²"), ("相对误差", f"{100*abs(answer-reference)/reference:.2f}%"),
        ("单题答案得分", f"{score:.3f}（原评估器默认20%相对容差 + 1.0绝对容差）")]
table_html = "".join(f"<tr><th>{html.escape(k)}</th><td>{html.escape(str(v))}</td></tr>" for k,v in rows)
trace_html = "".join(f"<li><b>{html.escape(s['call'])}</b><pre>{html.escape(json.dumps(s,ensure_ascii=False,indent=2))}</pre></li>" for s in steps)
notes_html = "".join(f"<li>{html.escape(s)}</li>" for s in summary["interpretation"])
mask_link = os.path.relpath(mask_path, RUN)
document = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>T1 石门滑坡总面积</title>
<style>body{{max-width:1250px;margin:40px auto;padding:0 24px;font-family:system-ui,'Microsoft YaHei',sans-serif;color:#172634;line-height:1.7}}h1{{font-size:30px}}img{{width:100%;height:auto}}table{{border-collapse:collapse;width:100%}}th,td{{text-align:left;border-bottom:1px solid #dce3e9;padding:10px}}th{{width:220px}}pre{{overflow:auto;background:#f2f5f8;padding:16px;font-size:12px}}a{{color:#006b9c}}</style>
<h1>T1 滑坡总面积：中国石门</h1><p>沿用道路与建筑例题的 DeepSeek API 和 IF 流程，先选题，再执行真实模型推理与工具调用。面积直接从原尺寸掩膜统计。</p>
<table>{table_html}</table><h2>中间流程总览</h2><a href="visualizations/landslide_area_workflow.png"><img src="visualizations/landslide_area_workflow.png"></a>
<h2>面积怎样计算</h2><ol><li>输入配准的灾前、灾后光学影像。</li><li>seg.landslide_bitemporal：输出0=非滑坡、255=滑坡的单通道掩膜。</li>
<li>ras.area：选择classes=[255]，统计 {count:,} 个滑坡像素。</li><li>面积 = {count:,} × 0.59 × 0.59 = {area:,.4f} m²。</li></ol>
<h2>灾后影像叠加</h2><a href="visualizations/03_post_overlay.png"><img src="visualizations/03_post_overlay.png"></a>
<h2>独立验证</h2><p>已检查输入与掩膜尺寸、类别、工具路径串接、像素计数、面积复算、最终答案、保存后的彩色掩膜像素位置、叠加图背景，以及原始掩膜SHA256。全部检查通过。</p>
<h2>结果的含义</h2><ul>{notes_html}</ul><h2>实际工具调用</h2><ol>{trace_html}</ol>
<p><a href="{html.escape(mask_link)}">原始0/255掩膜</a> · <a href="area_statistics.csv">类别面积统计CSV</a> · <a href="single_question_report.json">结果与验证JSON</a> · <a href="selected_question.json">题目记录</a> · <a href="visualize_example.py">绘图与复核脚本</a> · <a href="run_example.sh">运行入口</a></p></html>"""
(RUN / "report.html").write_text(document, encoding="utf-8")
for path in OUT.glob("*.png"):
    with Image.open(path) as image:
        image.verify()
print(json.dumps({k:v for k,v in summary.items() if k != "actual_trajectory"}, ensure_ascii=False, indent=2))
print("Verified PNGs and report:", RUN / "report.html")
