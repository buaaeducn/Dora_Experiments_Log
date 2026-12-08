"""Visualize and independently verify the actual Florence 384 benchmark artifacts.

Run with the dora environment from the DORA repository root. Does not call an API.
"""
import hashlib
import html
import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/dora-building-matplotlib")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.collections import LineCollection
from matplotlib.patches import Patch
import numpy as np
import pandas as pd
from PIL import Image
from rasterio.features import rasterize
from shapely.geometry import shape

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
by_tool = {}
for step in steps:
    obs = step.get("obs")
    if isinstance(obs, dict) and obs.get("tool"):
        assert not obs.get("error") and obs.get("status") != "stub", obs
        by_tool[obs["tool"]] = step
for name in ["seg.building_damage", "ras.vectorize", "vec.filter_by_area", "vec.perimeter"]:
    assert name in by_tool, f"Actual trajectory is missing {name}"


def local(path):
    path = Path(path)
    return path if path.is_absolute() else ROOT / path


seg, vec, filtered, measured = [by_tool[k] for k in [
    "seg.building_damage", "ras.vectorize", "vec.filter_by_area", "vec.perimeter"
]]
assert set(vec["args"]["classes"]) == {2, 3}
px = float(selection["input_data"]["post_image"]["pixel_size_m"])
assert px == 0.8
for step in [vec, filtered, measured]:
    assert step["args"]["pixel_size_m"] == px
assert filtered["args"]["min_area_m2"] == 20
mask_path = local(seg["obs"]["mask_path"])
source_hash = hashlib.sha256(mask_path.read_bytes()).hexdigest()
mask = np.asarray(Image.open(mask_path))
pre, post = [np.asarray(Image.open(selection["input_data"][k]["image_path"]).convert("RGB"))
             for k in ["pre_image", "post_image"]]
assert mask.ndim == 2 and set(np.unique(mask)) <= {0, 1, 2, 3}
assert pre.shape[:2] == post.shape[:2] == mask.shape
all_features = json.loads(local(vec["obs"]["vector_path"]).read_text())["features"]
kept_features = json.loads(local(filtered["obs"]["vector_path"]).read_text())["features"]
all_geoms = [shape(f["geometry"]) for f in all_features]
kept_geoms = [shape(f["geometry"]) for f in kept_features]
kept_ids = {f["properties"]["id"] for f in kept_features}
removed_geoms = [g for f, g in zip(all_features, all_geoms) if f["properties"]["id"] not in kept_ids]
areas = np.array([g.area * px ** 2 for g in all_geoms])
expected_ids = {f["properties"]["id"] for f, area in zip(all_features, areas) if area > 20}
assert kept_ids == expected_ids
assert not np.isclose(areas, 20, atol=1e-9).any()
target = np.isin(mask, [2, 3])
burned = rasterize([(g, 1) for g in all_geoms], out_shape=mask.shape, fill=0) if all_geoms else np.zeros_like(mask)
assert np.array_equal(burned.astype(bool), target), "Vector polygons do not reconstruct the target mask"
retained = rasterize([(g, 1) for g in kept_geoms], out_shape=mask.shape, fill=0) if kept_geoms else np.zeros_like(mask)
total_area = float(sum(g.area for g in all_geoms) * px ** 2)
assert np.isclose(total_area, int(target.sum()) * px ** 2)
perimeters = np.array([g.length * px for g in kept_geoms])
total_perimeter = float(perimeters.sum())
tool_total = measured["obs"]["total_perimeter_m"]
answer = record["predicted_answer"]["damaged_building_perimeter_m"]
assert np.isclose(total_perimeter, tool_total)
assert np.isclose(answer, tool_total)
table = pd.read_csv(local(measured["obs"]["table_path"]))
assert len(table) == len(kept_features)
assert np.isclose(table["perimeter_m"].sum(), total_perimeter)

font = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
font_manager.fontManager.addfont(font)
plt.rcParams.update({"font.family": font_manager.FontProperties(fname=font).get_name(), "axes.unicode_minus": False})
palette = np.array([[12, 18, 26], [58, 213, 128], [255, 187, 55], [255, 76, 90]], dtype=np.uint8)
colored = palette[mask]
target_rgb = np.full_like(post, palette[0])
target_rgb[target] = [255, 187, 55]
filtered_rgb = np.full_like(post, palette[0])
filtered_rgb[retained.astype(bool)] = [53, 233, 255]
for filename, rgb in [("02_damage_classes.png", colored), ("03_target_damage_mask.png", target_rgb),
                      ("04_filtered_damage_mask.png", filtered_rgb)]:
    Image.fromarray(rgb).save(OUT / filename)
    saved = np.asarray(Image.open(OUT / filename))
    assert np.array_equal(saved, rgb)
assert np.array_equal(np.all(np.asarray(Image.open(OUT / "03_target_damage_mask.png")) == [255, 187, 55], axis=2), target)
assert np.array_equal(np.all(np.asarray(Image.open(OUT / "04_filtered_damage_mask.png")) == [53, 233, 255], axis=2), retained.astype(bool))


def outlines(ax, geometries, color, width=1.0):
    rings = []
    for geometry in geometries:
        polygons = list(geometry.geoms) if geometry.geom_type == "MultiPolygon" else [geometry]
        for polygon in polygons:
            rings.extend([np.asarray(polygon.exterior.coords) - .5] +
                         [np.asarray(r.coords) - .5 for r in polygon.interiors])
    ax.add_collection(LineCollection(rings, colors=color, linewidths=width))


def panel(ax, raster, title=""):
    ax.imshow(raster, origin="upper", interpolation="nearest")
    ax.set_xlim(-.5, mask.shape[1] - .5)
    ax.set_ylim(mask.shape[0] - .5, -.5)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(title, fontsize=13, pad=8)


fig, axes = plt.subplots(2, 3, figsize=(16, 11.8), dpi=180)
panels = [
    (pre, "① 灾前影像"), (post, "② 灾后影像"), (colored, "③ 建筑损伤分割：类别 0 / 1 / 2 / 3"),
    (target_rgb, f"④ 提取类别 2、3 → {len(all_features)} 个多边形"),
    (post, f"⑤ 面积 > 20 m²：保留 {len(kept_features)}，剔除 {len(removed_geoms)}"),
    (post, f"⑥ 周长累计：{total_perimeter:,.2f} m"),
]
for ax, (raster, title) in zip(axes.flat, panels):
    panel(ax, raster, title)
outlines(axes[1, 1], removed_geoms, "#AD77FF", .9)
outlines(axes[1, 1], kept_geoms, "#35E9FF", .9)
outlines(axes[1, 2], kept_geoms, "#35E9FF", 1.0)
fig.suptitle("T1 建筑评估例题 · Florence 飓风 00000384", fontsize=20, y=.98)
fig.legend(handles=[Patch(color=palette[1] / 255, label="完好（1）"),
                    Patch(color=palette[2] / 255, label="部分受损（2）"),
                    Patch(color=palette[3] / 255, label="完全摧毁（3）"),
                    Patch(color="#35E9FF", label="计入周长的边界"),
                    Patch(color="#AD77FF", label="被面积筛选剔除")],
           loc="lower center", bbox_to_anchor=(.5, .055), ncol=5, frameon=False, fontsize=11)
fig.text(.5, .025, "像素尺度 0.8 m/px · 类别2、3按原工具分别矢量化 · 周长按像素边界测量 · 全部图层来自本次实际推理", ha="center", fontsize=11)
fig.subplots_adjust(left=.015, right=.985, bottom=.12, top=.93, wspace=.035, hspace=.12)
fig.savefig(OUT / "building_assessment_workflow.png", facecolor="white")
plt.close(fig)

fig, axes = plt.subplots(1, 2, figsize=(12, 6.7), dpi=180)
panel(axes[0], post, f"筛选前：{len(all_features)} 个受损多边形")
outlines(axes[0], all_geoms, "#FFBB37", .9)
panel(axes[1], post, f"筛选后：{len(kept_features)} 个，边界总长 {total_perimeter:,.2f} m")
outlines(axes[1], kept_geoms, "#35E9FF", .9)
outlines(axes[1], removed_geoms, "#AD77FF", .9)
fig.suptitle("面积筛选与周长测量", fontsize=18)
fig.text(.5, .025, "左：类别2、3全部斑块；右：青色保留，紫色剔除。多边形数量不等同于独立建筑栋数。", ha="center", fontsize=11)
fig.tight_layout(rect=[0,.04,1,.94])
fig.savefig(OUT / "05_filtering_comparison.png", facecolor="white")
plt.close(fig)

fig = plt.figure(figsize=(6.4, 6.4), dpi=160)
ax = fig.add_axes([0, 0, 1, 1])
panel(ax, post)
outlines(ax, kept_geoms, "#35E9FF", 1)
fig.savefig(OUT / "06_perimeter_overlay.png", dpi=160)
plt.close(fig)

gold_sample = next(s for s in load_samples("t1") if s["sample_id"] == record["sample_id"])
task_idx = int(record["question_id"].rsplit("_task", 1)[1])
gold = gold_sample["tasks"][task_idx]
score, field_scores = evaluation.score_task_answer(record["predicted_answer"], gold["final_answer"], gold["eval_spec"])
reference = gold["final_answer"]["damaged_building_perimeter_m"]
summary = {
    "question_id": record["question_id"], "question_zh": selection["question_zh"],
    "execution_mode": "IF", "model_config": selection["model_config"],
    "elapsed_time_s": record["elapsed_time"], "pixel_size_m": px,
    "class_pixel_counts": {str(k): int((mask == k).sum()) for k in range(4)},
    "damaged_pixel_count": int(target.sum()), "all_damaged_area_m2": total_area,
    "all_damaged_polygon_count": len(all_features), "kept_polygon_count": len(kept_features),
    "removed_polygon_count": len(removed_geoms),
    "kept_polygon_area_m2": float(sum(g.area for g in kept_geoms) * px ** 2),
    "predicted_answer": record["predicted_answer"], "independent_perimeter_m": total_perimeter,
    "reference_answer": gold["final_answer"], "relative_error": abs(answer-reference) / reference,
    "single_question_answer_score": score, "field_scores": field_scores,
    "trajectory_metrics": evaluation.compute_trajectory_metrics(steps, gold["trajectory"]),
    "source_mask_sha256": source_hash,
    "checks": {"vector_raster_roundtrip_exact": True, "area_from_pixel_count_matches": True,
               "area_filter_matches_strict_question_threshold": True, "csv_perimeter_matches_geometry": True,
               "answer_matches_tool_and_independent_geometry": True, "saved_mask_pixels_exact": True,
               "source_mask_unchanged": hashlib.sha256(mask_path.read_bytes()).hexdigest() == source_hash},
    "actual_trajectory": steps,
    "interpretation": ["分割类别和指标是模型预测。", "多边形数量是类别连通斑块数，不代表独立建筑栋数。",
                       "周长是各多边形全部环边界之和，含孔洞；像素阶梯边界未平滑。类别2、3相邻处可能分别计入。",
                       "原筛选工具用>=20；0.64平方米/像素下恰好20平方米不可能出现，本题与>20一致。",
                       "评分只对应本题；原eval.json对完整T1汇总，不能作为本题分数。"]
}
assert all(summary["checks"].values())
(RUN / "single_question_report.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

rows = [("题目", selection["question_zh"]), ("输入", "灾前 / 灾后影像，1024 × 1024；0.8 m/px"),
        ("运行", f"DeepSeek V4.1 Flash Max · IF · {record['elapsed_time']:.1f} 秒"),
        ("受损面积（筛选前）", f"{total_area:,.2f} m²"),
        ("面积筛选", f"{len(all_features)} → {len(kept_features)} 个多边形；剔除 {len(removed_geoms)} 个"),
        ("总周长（实测）", f"{total_perimeter:,.2f} m"), ("参考答案", f"{reference:,.2f} m"),
        ("相对误差", f"{100 * abs(answer-reference) / reference:.2f}%"),
        ("单题答案得分", f"{score:.3f}（原评估器默认20%相对容差 / 1.0绝对容差）")]
table_html = "".join(f"<tr><th>{html.escape(k)}</th><td>{html.escape(str(v))}</td></tr>" for k,v in rows)
steps_html = "".join(f"<li><b>{html.escape(s['call'])}</b><pre>{html.escape(json.dumps(s,ensure_ascii=False,indent=2))}</pre></li>" for s in steps)
notes_html = "".join(f"<li>{html.escape(s)}</li>" for s in summary["interpretation"])
document = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>T1 建筑周长评估例题</title>
<style>body{{max-width:1250px;margin:40px auto;padding:0 24px;font-family:system-ui,'Microsoft YaHei',sans-serif;color:#172634;line-height:1.7}}h1{{font-size:30px}}img{{width:100%;height:auto}}table{{border-collapse:collapse;width:100%}}th,td{{text-align:left;border-bottom:1px solid #dce3e9;padding:10px}}th{{width:210px}}pre{{overflow:auto;background:#f2f5f8;padding:16px;font-size:12px}}a{{color:#006b9c}}</style>
<h1>T1 建筑评估：受损建筑总周长</h1><p>按道路中心线例题的方式，完成一次真实的“感知 → 分析 → 回答”运行。先选题，再推理；保留原始工具轨迹与中间产物。</p>
<table>{table_html}</table><h2>中间流程总览</h2><a href="visualizations/building_assessment_workflow.png"><img src="visualizations/building_assessment_workflow.png"></a>
<h2>怎样从影像得到周长</h2><ol><li>seg.building_damage：输入灾前、灾后影像，生成0背景、1完好、2部分受损、3完全摧毁的类别掩膜。</li>
<li>ras.vectorize：只提取类别2、3，得到像素坐标下的多边形。面积 = 像素数 × 0.8²。</li>
<li>vec.filter_by_area：保留面积大于20平方米的多边形，减少小斑块影响。</li>
<li>vec.perimeter：逐多边形计算像素边界长度 × 0.8，累计得到 {total_perimeter:,.2f} 米。</li></ol>
<a href="visualizations/05_filtering_comparison.png"><img src="visualizations/05_filtering_comparison.png"></a>
<h2>独立验证</h2><p>已检查：多边形栅格化与受损掩膜逐像素一致；面积与像素数一致；面积筛选条件一致；CSV、几何复算、工具返回值和最终答案一致；原始掩膜未修改。</p>
<h2>结果的含义</h2><ul>{notes_html}</ul><h2>实际工具调用</h2><ol>{steps_html}</ol>
<p><a href="selected_question.json">题目与输入记录</a> · <a href="single_question_report.json">结果与验证 JSON</a> · <a href="visualize_example.py">本地绘图与复核脚本</a></p></html>"""
(RUN / "report.html").write_text(document, encoding="utf-8")
for path in OUT.glob("*.png"):
    with Image.open(path) as image:
        image.verify()
print(json.dumps({k:v for k,v in summary.items() if k != "actual_trajectory"}, ensure_ascii=False, indent=2))
print("Verified PNGs and report:", RUN / "report.html")
