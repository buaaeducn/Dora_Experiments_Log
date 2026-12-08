"""Audit the original/corrected T3 routes and create the offline HTML report.

No API calls. The independent Dijkstra implementation does not call DORA's
shortest-path or edge-splitting helpers.
"""
import csv
import hashlib
import html
import json
import math
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/dora-t3-mpl")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib import font_manager
from matplotlib.collections import LineCollection
import networkx as nx
import numpy as np
from PIL import Image
from affine import Affine

from dora import evaluation
from dora.benchmark import load_samples

RUN = Path(__file__).resolve().parent
ROOT = RUN.parent.parent
OUT = RUN / "visualizations"
Q = json.loads((RUN / "selected_question.json").read_text(encoding="utf-8"))
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
font_manager.fontManager.addfont(FONT)
plt.rcParams.update({"font.family": font_manager.FontProperties(fname=FONT).get_name(),
                     "axes.unicode_minus": False})
GREEN, GOLD, RED = "#18AE83", "#EAA72B", "#C94E64"


def local(path):
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def step(record, name):
    return next(s for s in record["trajectory"] if isinstance(s.get("obs"), dict) and s["obs"].get("tool") == name)


def read_record(base):
    records = [json.loads(line) for line in (base / "t3_operational_planning/benchmark.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    return next(r for r in reversed(records) if r["question_id"] == Q["question_id"])


def as_bool(value):
    return value.lower() == "true" if isinstance(value, str) else bool(value)


def independent_route(graph, start, end):
    """Split oriented original polylines at the returned snaps, then run Dijkstra."""
    start, end = tuple(start), tuple(end)
    coords = {n: tuple(json.loads(a["xy_json"])) for n, a in graph.nodes(data=True)}
    expanded = nx.Graph()
    reversed_count = 0

    def node_key(n):
        return "S" if coords[n] == start else "T" if coords[n] == end else "n" + str(n)

    for u, v, attrs in graph.edges(data=True):
        if as_bool(attrs["damaged"]):
            continue
        pixels = [tuple(p) for p in json.loads(attrs["pixels_json"])]
        if pixels[0] != coords[u]:
            assert pixels[-1] == coords[u]
            pixels.reverse()
            reversed_count += 1
        assert pixels[-1] == coords[v]
        cuts = {0: node_key(u), len(pixels)-1: node_key(v)}
        for i, point in enumerate(pixels):
            if point == start:
                cuts[i] = "S"
            if point == end:
                cuts[i] = "T"
        indices = sorted(cuts)
        for i, j in zip(indices[:-1], indices[1:]):
            a, b = cuts[i], cuts[j]
            segment = pixels[i:j+1]
            length = float(np.linalg.norm(np.diff(segment, axis=0), axis=1).sum())
            if not expanded.has_edge(a, b) or length < expanded[a][b]["weight"]:
                expanded.add_edge(a, b, weight=length, pixels=segment, origin=a)
    node_path = nx.dijkstra_path(expanded, "S", "T", weight="weight")
    pixels = []
    for u, v in zip(node_path[:-1], node_path[1:]):
        attrs = expanded[u][v]
        part = attrs["pixels"] if attrs["origin"] == u else list(reversed(attrs["pixels"]))
        if pixels:
            assert pixels[-1] == part[0]
            pixels.extend(part[1:])
        else:
            pixels.extend(part)
    return {"distance_px": float(nx.dijkstra_path_length(expanded, "S", "T", weight="weight")),
            "path_pixels": [list(p) for p in pixels], "node_path": node_path,
            "reversed_stored_edges": reversed_count}


def audit(record):
    assert record["error"] is None, record["error"]
    for s in record["trajectory"]:
        assert not s["obs"].get("error") and s["obs"].get("status") != "stub", s
    segmentation = step(record, "seg.road_damage")
    mask_path = local(segmentation["obs"]["mask_path"])
    mask = np.asarray(Image.open(mask_path))
    source_hash = hashlib.sha256(mask_path.read_bytes()).hexdigest()
    assert mask.ndim == 2 and set(np.unique(mask)) <= {0,1,2,3}
    center = step(record, "vec.road_centerline_extraction")
    graph_step = step(record, "vec.build_graph")
    route_step = step(record, "vec.graph_shortest_path")
    obs, args = route_step["obs"], route_step["args"]
    assert args["start"] == Q["requested_start"] and args["end"] == Q["requested_end"]
    assert args["pixel_size_m"] == Q["pixel_size_m"] == .8
    assert center["args"]["intact_classes"] == [1] and center["args"]["damaged_classes"] == [2,3]
    assert local(center["args"]["mask_path"]).resolve() == mask_path.resolve()
    assert local(graph_step["args"]["centerline_path"]).resolve() == local(center["obs"]["centerline_path"]).resolve()
    assert local(args["graph_path"]).resolve() == local(graph_step["obs"]["graph_path"]).resolve()
    graph = nx.read_graphml(local(graph_step["obs"]["graph_path"]))
    features = json.loads(local(center["obs"]["centerline_path"]).read_text())["features"]
    route = np.asarray(obs["path_pixels"], dtype=int)
    assert obs["distance_px"] is not None and len(route) > 1
    assert ((route >= 0) & (route < mask.shape)).all()
    delta = np.diff(route, axis=0)
    lengths = np.linalg.norm(delta, axis=1)
    jump_indices = np.flatnonzero(np.max(np.abs(delta), axis=1) > 1)
    classes = mask[route[:,0], route[:,1]]
    snapped_start, snapped_end = obs["snapped_start"], obs["snapped_end"]
    offset_start = float(np.linalg.norm(np.asarray(Q["requested_start"])-snapped_start))
    offset_end = float(np.linalg.norm(np.asarray(Q["requested_end"])-snapped_end))
    independent = independent_route(graph, snapped_start, snapped_end)
    path_file = json.loads(local(obs["path_geojson"]).read_text())
    transform = json.loads(graph.graph["pixel_transform"])
    inverse = ~Affine(*transform)
    file_pixels = [[round((inverse*(x,y))[1]-.5), round((inverse*(x,y))[0]-.5)]
                   for x,y in path_file["features"][0]["geometry"]["coordinates"]]
    checks = {
        "four_expected_tools_executed": len(record["trajectory"]) == 4,
        "input_paths_and_units_match_question": True,
        "source_to_output_path_chaining_valid": True,
        "valid_route_flags": not obs["snap_failed"] and not obs["snapped_on_damaged"],
        "snap_distances_within_default_10px": offset_start <= 10 and offset_end <= 10,
        "route_starts_at_reported_snap": route[0].tolist() == list(snapped_start),
        "route_ends_at_reported_snap": route[-1].tolist() == list(snapped_end),
        "all_steps_are_8_neighbor_continuous": len(jump_indices) == 0,
        "all_sampled_pixels_are_original_intact_class_1": bool(np.all(classes == 1)),
        "no_sampled_flooded_or_blocked_pixels": bool(not np.isin(classes,[2,3]).any()),
        "geometry_length_matches_tool_distance": bool(np.isclose(lengths.sum(),obs["distance_px"],atol=1e-6)),
        "meters_equal_pixels_times_point8": bool(np.isclose(obs["distance_m"],obs["distance_px"]*.8)),
        "distance_matches_independent_dijkstra": bool(np.isclose(independent["distance_px"],obs["distance_px"],atol=1e-6)),
        "geojson_matches_returned_path_pixels": file_pixels == route.tolist(),
        "final_answer_matches_tool_distances": all(np.isclose(record["predicted_answer"][f"route_distance_{unit}"],obs[f"distance_{unit}"]) for unit in ["m","px"]),
        "source_mask_unchanged": hashlib.sha256(mask_path.read_bytes()).hexdigest() == source_hash,
    }
    damaged_edges = sum(as_bool(a["damaged"]) for _,_,a in graph.edges(data=True))
    intact_graph = graph.copy()
    intact_graph.remove_edges_from([(u,v) for u,v,a in intact_graph.edges(data=True) if as_bool(a["damaged"])])
    result = {"predicted_answer":record["predicted_answer"],"elapsed_time_s":record["elapsed_time"],
              "mask_class_counts":{str(i):int((mask==i).sum()) for i in range(4)},
              "source_mask_sha256":source_hash,"centerline_count":len(features),
              "graph_nodes":graph.number_of_nodes(),"graph_edges":graph.number_of_edges(),
              "damaged_edges":damaged_edges,"intact_graph_components":nx.number_connected_components(intact_graph),
              "requested_start":Q["requested_start"],"requested_end":Q["requested_end"],
              "snapped_start":list(snapped_start),"snapped_end":list(snapped_end),
              "snap_start_offset_px":offset_start,"snap_end_offset_px":offset_end,
              "path_point_count":len(route),"sampled_class_counts":{str(i):int((classes==i).sum()) for i in range(4)},
              "geometry_length_px":float(lengths.sum()),"geometry_length_m":float(lengths.sum()*.8),
              "actual_route_start":route[0].tolist(),"actual_route_end":route[-1].tolist(),
              "end_error_from_reported_snap_px":float(np.linalg.norm(route[-1]-snapped_end)),
              "jump_count":len(jump_indices),"jumps":[{"index":int(i),"from":route[i].tolist(),"to":route[i+1].tolist(),"length_px":float(lengths[i])} for i in jump_indices],
              "independent_distance_px":independent["distance_px"],"checks":checks,
              "all_checks_pass":all(checks.values())}
    return result, {"record":record,"mask":mask,"mask_path":mask_path,"features":features,
                    "graph":graph,"route":route,"independent":independent,"route_obs":obs}


def draw(ax, image, title):
    ax.imshow(image, origin="upper", interpolation="nearest")
    ax.set_title(title, fontsize=12, pad=8)
    ax.axis("off")


def route_line(ax, points, color=GOLD, width=2):
    ax.plot(points[:,1],points[:,0],color=color,linewidth=width,
            path_effects=[pe.Stroke(linewidth=width+1.5,foreground="#172C40"),pe.Normal()])


def markers(ax, labels=True):
    for tag,point,color in [("A",Q["requested_start"],GREEN),("B",Q["requested_end"],RED)]:
        ax.scatter(point[1],point[0],s=50,c=color,edgecolors="white",linewidths=1,zorder=6)
        if labels:
            ax.text(point[1]+12,point[0]-10,tag,color="white",fontsize=13,weight="bold",
                    path_effects=[pe.Stroke(linewidth=3,foreground="#172C40"),pe.Normal()])


def make_visuals(data, old_data, stats):
    OUT.mkdir(exist_ok=True)
    pre,post=[np.asarray(Image.open(Q["input_data"][k]["image_path"]).convert("RGB")) for k in ["pre_image","post_image"]]
    mask=data["mask"]
    assert pre.shape[:2] == post.shape[:2] == mask.shape
    Image.fromarray(pre).save(OUT/"pre.png")
    Image.fromarray(post).save(OUT/"post.png")
    palette=np.array([[15,27,38],[24,174,131],[55,137,231],[201,78,100]],dtype=np.uint8)
    colored=palette[mask]
    Image.fromarray(colored).save(OUT/"road_mask.png")
    assert np.array_equal(np.asarray(Image.open(OUT/"road_mask.png")),colored)
    overlay=np.zeros((*mask.shape,4),dtype=np.uint8)
    overlay[:,:,:3]=colored
    overlay[:,:,3]=np.where(mask>0,145,0).astype(np.uint8)
    Image.fromarray(overlay).save(OUT/"road_mask_overlay.png")
    segments=[]
    for feature in data["features"]:
        props=feature["properties"]
        inv=~Affine(*json.loads(props["pixel_transform"]))
        segments.append(np.array([inv*tuple(xy) for xy in feature["geometry"]["coordinates"]])-.5)
    data["centerline_segments"]=segments
    fig,axes=plt.subplots(2,3,figsize=(15.5,11.1),dpi=170)
    draw(axes[0,0],pre,"① 灾前影像")
    draw(axes[0,1],post,"② 灾后影像与请求起终点")
    markers(axes[0,1])
    draw(axes[0,2],colored,"③ 道路损伤掩膜（1完好 / 2淹没 / 3阻断）")
    draw(axes[1,0],post,f"④ 中心线：{stats['centerline_count']}条")
    axes[1,0].add_collection(LineCollection(segments,colors=GREEN,linewidths=.85))
    draw(axes[1,1],post,f"⑤ 图：{stats['graph_nodes']}节点 / {stats['graph_edges']}边")
    axes[1,1].add_collection(LineCollection(segments,colors=GREEN,linewidths=.7))
    xy=np.array([json.loads(a["xy_json"]) for _,a in data["graph"].nodes(data=True)])
    axes[1,1].scatter(xy[:,1],xy[:,0],s=6,c="white",edgecolors=GREEN,linewidths=.3)
    draw(axes[1,2],post,f"⑥ 修正后最短路线：{stats['predicted_answer']['route_distance_m']:,.2f} m")
    route_line(axes[1,2],data["route"]);markers(axes[1,2])
    fig.suptitle("T3 抢修通行路线 · Hurricane Michael 00000023",fontsize=19,y=.98)
    fig.text(.5,.025,"绿色：模型预测的完好道路中心线；金色：最短路；A/B：请求端点。距离仅覆盖吸附点之间的图上路程。",ha="center",fontsize=10)
    fig.subplots_adjust(left=.015,right=.985,bottom=.08,top=.93,wspace=.04,hspace=.12)
    fig.savefig(OUT/"workflow.png",facecolor="white");plt.close(fig)
    fig=plt.figure(figsize=(6.4,6.4),dpi=160)
    ax=fig.add_axes([0,0,1,1]);draw(ax,post,"")
    route_line(ax,data["route"],width=1.7);markers(ax)
    fig.savefig(OUT/"route_overlay.png",dpi=160);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(12,5.5),dpi=170)
    for ax,which,title in [(axes[0],old_data,"修正前：跳跃，且终点落到错误位置"),(axes[1],data,"修正后：连续到达吸附终点")]:
        draw(ax,post,title)
        route_line(ax,which["route"],RED if which is old_data else GOLD,width=2)
        ax.scatter([91],[834],s=75,c=RED,edgecolors="white",zorder=5,label="请求终点 [834,91]")
        ax.scatter([91],[839],s=70,marker="x",c="#172C40",zorder=6,label="吸附终点 [839,91]")
        actual=which["route"][-1]
        ax.scatter([actual[1]],[actual[0]],s=45,c=GOLD,edgecolors="#172C40",zorder=7,label="实际路线终点")
        ax.set_xlim(30,125);ax.set_ylim(868,810);ax.axis("on")
        ax.set_xlabel("列 col");ax.set_ylabel("行 row")
    axes[1].legend(loc="upper right",fontsize=8)
    fig.suptitle("终点附近的路线几何复核",fontsize=17)
    fig.tight_layout(rect=[0,0,1,.94]);fig.savefig(OUT/"endpoint_comparison.png",facecolor="white");plt.close(fig)
    return pre,post


def polyline(points, **attrs):
    coordinates=" ".join(f"{float(x):.2f},{float(y):.2f}" for x,y in points)
    attributes=" ".join(f'{k.replace("_","-")}="{html.escape(str(v))}"' for k,v in attrs.items())
    return f'<polyline points="{coordinates}" {attributes}/>'


def map_svg(data, old_data):
    lines="".join(polyline(seg,fill="none",stroke=GREEN,stroke_width=1.6,vector_effect="non-scaling-stroke") for seg in data["centerline_segments"])
    nodes="".join(f'<circle cx="{json.loads(a["xy_json"])[1]}" cy="{json.loads(a["xy_json"])[0]}" r="2.7" fill="#FFFFFF" stroke="{GREEN}" stroke-width="1"/>' for _,a in data["graph"].nodes(data=True))
    new_route=polyline(data["route"][:,::-1],fill="none",stroke=GOLD,stroke_width=4,vector_effect="non-scaling-stroke",stroke_linejoin="round",stroke_linecap="round")
    old_route=polyline(old_data["route"][:,::-1],fill="none",stroke=RED,stroke_width=3,stroke_dasharray="7 4",vector_effect="non-scaling-stroke")
    marks=[]
    for tag,requested,snapped,color in [("A",Q["requested_start"],data["route_obs"]["snapped_start"],GREEN),
                                         ("B",Q["requested_end"],data["route_obs"]["snapped_end"],RED)]:
        row,col=requested;sr,sc=snapped
        marks.append(f'<line x1="{col}" y1="{row}" x2="{sc}" y2="{sr}" stroke="white" stroke-width="2" stroke-dasharray="2 2"/>')
        marks.append(f'<circle cx="{col}" cy="{row}" r="7.5" fill="{color}" stroke="white" stroke-width="2"/>')
        marks.append(f'<circle cx="{sc}" cy="{sr}" r="4" fill="{GOLD}" stroke="#172C40" stroke-width="1.5"/>')
        marks.append(f'<text x="{col+12}" y="{row-12}" font-size="19" font-weight="700" fill="white" stroke="#172C40" stroke-width="4" paint-order="stroke">{tag}</text>')
    return f'''<svg id="route-map" viewBox="-0.5 -0.5 1024 1024" role="img" aria-label="Hurricane Michael 灾后影像、道路中心线与修正后的最短路线">
<image id="map-base" href="visualizations/post.png" x="-.5" y="-.5" width="1024" height="1024"/>
<g id="layer-mask" style="display:none"><image href="visualizations/road_mask_overlay.png" x="-.5" y="-.5" width="1024" height="1024"/></g>
<g id="layer-centerlines" opacity=".55">{lines}</g><g id="layer-nodes" style="display:none">{nodes}</g>
<g id="layer-before" style="display:none">{old_route}</g><g id="layer-route">{new_route}</g><g id="layer-points">{''.join(marks)}</g></svg>'''


def table_row(name, before, after):
    return f'<tr><th>{html.escape(name)}</th><td>{html.escape(str(before))}</td><td>{html.escape(str(after))}</td></tr>'


def main():
    before_record=read_record(RUN)
    corrected_record=read_record(RUN/"corrected_run")
    before,before_data=audit(before_record)
    current,data=audit(corrected_record)
    assert current["all_checks_pass"],current["checks"]
    gold_sample=next(s for s in load_samples("t3") if s["sample_id"]==Q["sample_id"])
    gold=gold_sample["tasks"][0]
    for stats,rec in [(before,before_record),(current,corrected_record)]:
        score,fields=evaluation.score_task_answer(rec["predicted_answer"],gold["final_answer"],gold["eval_spec"])
        stats.update(answer_score=score,field_scores=fields,
                     trajectory_metrics=evaluation.compute_trajectory_metrics(rec["trajectory"],gold["trajectory"]))
    summary={"question_id":Q["question_id"],"sample_id":Q["sample_id"],"mode":"IF",
             "model_config":Q["model_config"],"question_zh":Q["question_zh"],
             "pixel_size_m":.8,"reference_answer":gold["final_answer"],
             "original_run":before,"corrected_run":current,
             "relative_distance_error":abs(current["predicted_answer"]["route_distance_m"]-gold["final_answer"]["route_distance_m"])/gold["final_answer"]["route_distance_m"],
             "same_mask_before_after_fix":before["source_mask_sha256"]==current["source_mask_sha256"],
             "code_fix":{"function":"_split_edge_at_pixel","file":"dora/tools/analysis.py",
                         "cause":"Stored edge pixels can run from v to u; splitting assumed u to v and attached the two halves to the wrong endpoints.",
                         "change":"Orient the pixel sequence from u to v before both locating the split index and splitting the edge.",
                         "regression_suite_passed":17},
             "interpretation":["图上距离仅覆盖吸附点之间，未加入请求端点到吸附点的接入距离。",
                               "完好/淹没/阻断均是模型预测，本次掩膜没有类别2、3。",
                               "本题的官方答案分只比较两个距离，不检查路径文件；原始错误路线也可得满分。",
                               "修正后使用同一题面、输入、模型与IF模式，单独保留原始运行。",
                               "原始参考答案的起终点行列字段颠倒，但这些字段标记为ignore；实际调用按题面[row,col]。"]}
    dump(RUN/"report_data.json",summary)
    dump(RUN/"independent_dijkstra.json",data["independent"])
    pre,post=make_visuals(data,before_data,current)
    with (RUN/"route_points.csv").open("w",encoding="utf-8-sig",newline="") as file:
        writer=csv.writer(file);writer.writerow(["index","row","col","original_mask_class","cumulative_distance_px","cumulative_distance_m"])
        distance=0.
        for i,(row,col) in enumerate(data["route"]):
            if i:distance+=float(np.linalg.norm(data["route"][i]-data["route"][i-1]))
            writer.writerow([i,int(row),int(col),int(data["mask"][row,col]),distance,distance*.8])
    comparison="".join([
        table_row("工具返回距离（米）",f"{before['predicted_answer']['route_distance_m']:.2f}",f"{current['predicted_answer']['route_distance_m']:.2f}"),
        table_row("由路线几何累计的长度（米）",f"{before['geometry_length_m']:.2f}",f"{current['geometry_length_m']:.2f}"),
        table_row("非8邻域的跳跃段",before["jump_count"],current["jump_count"]),
        table_row("实际路线终点 [row,col]",before["actual_route_end"],current["actual_route_end"]),
        table_row("工具报告的吸附终点",before["snapped_end"],current["snapped_end"]),
        table_row("实际终点与吸附点的差距",f"{before['end_error_from_reported_snap_px']:.0f} px",f"{current['end_error_from_reported_snap_px']:.0f} px"),
        table_row("独立Dijkstra距离一致",before["checks"]["distance_matches_independent_dijkstra"],current["checks"]["distance_matches_independent_dijkstra"]),
        table_row("官方单题答案分",before["answer_score"],current["answer_score"]),
    ])
    labels={"four_expected_tools_executed":"四步工具均实际执行","input_paths_and_units_match_question":"起终点、类别、0.8米尺度与题面一致",
            "source_to_output_path_chaining_valid":"掩膜 → 中心线 → GraphML 文件传递正确","valid_route_flags":"吸附成功，且未吸附到受损边",
            "snap_distances_within_default_10px":"两端吸附均在默认10像素范围内","route_starts_at_reported_snap":"实际路线从吸附起点出发",
            "route_ends_at_reported_snap":"实际路线到达吸附终点","all_steps_are_8_neighbor_continuous":"每一步均为8邻域连续步进",
            "all_sampled_pixels_are_original_intact_class_1":"全部路线采样点均落在原掩膜类别1","no_sampled_flooded_or_blocked_pixels":"路线采样点不含淹没或阻断类别",
            "geometry_length_matches_tool_distance":"路线几何累计长度与工具返回值一致","meters_equal_pixels_times_point8":"米数 = 像素距离 × 0.8",
            "distance_matches_independent_dijkstra":"独立重建拆边图的Dijkstra距离一致","geojson_matches_returned_path_pixels":"GeoJSON坐标与返回像素序列一致",
            "final_answer_matches_tool_distances":"最终两个答案字段来自实际工具返回值","source_mask_unchanged":"绘图前后原始掩膜SHA256不变"}
    check_rows="".join(f'<tr><td>{labels[k]}</td><td><span class="pass">通过</span></td></tr>' for k,v in current["checks"].items())
    actual_files=[]
    for name,key in [("seg.road_damage","mask_path"),("vec.road_centerline_extraction","centerline_path"),
                     ("vec.build_graph","graph_path"),("vec.graph_shortest_path","path_geojson")]:
        path=local(step(corrected_record,name)["obs"][key])
        actual_files.append(f'<a href="{html.escape(os.path.relpath(path,RUN))}"><strong>{html.escape(name)}</strong><span>{html.escape(path.name)}</span></a>')
    trajectory_html="".join(f'<details><summary>{html.escape(s["call"])}</summary><h4>实际参数</h4><pre>{html.escape(json.dumps(s["args"],ensure_ascii=False,indent=2))}</pre><h4>返回摘要</h4><pre>{html.escape(json.dumps({k:v for k,v in s["obs"].items() if k!="path_pixels"},ensure_ascii=False,indent=2))}</pre></details>' for s in corrected_record["trajectory"])
    values={"MAP_SVG":map_svg(data,before_data),"DIST_M":f"{current['predicted_answer']['route_distance_m']:,.2f}",
            "DIST_PX":f"{current['predicted_answer']['route_distance_px']:,.4f}","REF_M":f"{gold['final_answer']['route_distance_m']:,.2f}",
            "ERROR_PCT":f"{summary['relative_distance_error']*100:.3f}","SCORE":f"{current['answer_score']:.1f}",
            "EDGE_COUNT":str(current["centerline_count"]),"NODE_COUNT":str(current["graph_nodes"]),
            "GRAPH_EDGES":str(current["graph_edges"]),"COMPONENTS":str(current["intact_graph_components"]),
            "DAMAGED_EDGES":str(current["damaged_edges"]),"POINTS":str(current["path_point_count"]),
            "INTACT_PIXELS":f"{current['mask_class_counts']['1']:,}","ELAPSED":f"{current['elapsed_time_s']:.1f}",
            "CHECK_COUNT":str(len(current["checks"])),"COMPARISON_ROWS":comparison,"CHECK_ROWS":check_rows,
            "ACTUAL_FILES":"".join(actual_files),"ACTUAL_TRAJECTORY":trajectory_html,
            "REPORT_JSON":json.dumps({"width":1024,"height":1024,"distance_m":current["predicted_answer"]["route_distance_m"],"check_count":len(current["checks"])}),
            "ORIGINAL_JSON":html.escape(json.dumps(before_record["predicted_answer"],ensure_ascii=False,indent=2)),
            "FINAL_JSON":html.escape(json.dumps(corrected_record["predicted_answer"],ensure_ascii=False,indent=2))}
    document=(RUN/"report_template.html").read_text(encoding="utf-8")
    for name,value in values.items():document=document.replace("__"+name+"__",value)
    assert "__MAP_SVG__" not in document and "__DIST_M__" not in document
    (RUN/"report.html").write_text(document,encoding="utf-8")
    for file in OUT.glob("*.png"):
        with Image.open(file) as image:image.verify()
    print(json.dumps({"before":before["predicted_answer"],"corrected":current["predicted_answer"],
                      "corrected_all_checks_pass":current["all_checks_pass"],"checks":len(current["checks"]),
                      "single_question_score":current["answer_score"],"relative_error_pct":100*summary["relative_distance_error"],
                      "same_mask":summary["same_mask_before_after_fix"]},ensure_ascii=False,indent=2))
    print("Report:",RUN/"report.html")


if __name__=="__main__":main()
