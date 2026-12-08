# DORA T3 路径任务精读：飓风后从指定起点到终点的最短可通行路线

> 接续：[T1 道路任务精读与填空练习](DORA_T1道路任务精读与填空练习.md)。  
> 选定任务：Hurricane Michael 灾后的电力抢修通行路线。  
> 数据版本：本地 DORA v1.1；核对日期：2026-12-07。  
> 阅读方法：先读说明、填写每节练习，再展开文末参考答案。

## 0. 从此前会话提取的编写要求

在 2026-12-05 的会话中，你先明确了课题含义：

> 根据多样化的灾后数据进行道路网络损毁评估，构建可通行的路网，根据某一具体的运输需求，设计运输路线的一整条流水线的过程。

随后对 T1 文档提出的原始要求是：

> 那么我们先进行第一步：精读一条完整的DORA 路径任务，选取T1，我希望你写一个文档。详细标注出某一个具体任务的目的/问题，所需要的文件，可以直接引用路径，以及agent的执行流程和最后的评估流程具体是什么样子的。你可以设计类似填空题，让人类根据你的指引一步步了解路径任务。写一个markdown格式。

会话来源：本地记录 `01a24536-9eed-74a2-9164-ec3a1d2e6488`，对应两条消息分别为北京时间 16:22、16:25。以上是原始要求；下面是据此整理的写作清单。

| 原始要求 | 本文对应做法 |
|---|---|
| 精读一道完整的具体任务 | 选一个真实 T3 样本，给出 ID、原题、目标与约束 |
| 详细标注目的／问题 | 说明运输场景、起终点、可通行标准、要求输出的量 |
| 标注所需文件，可以引用路径 | 列出任务 JSON、两张输入影像、模型权重及代码链接 |
| 解释 agent 执行流程 | 说明 agent 能看到什么、每个工具的输入输出、参数与文件传递 |
| 解释最后的评估流程 | 说明字段评分、轨迹评分、单题评估入口及评分局限 |
| 用填空引导逐步学习 | 分节设置练习，文末集中给出参考答案 |
| Markdown 文档 | 与 T1 文档放在同一目录，保留可点击的相对链接 |

延续 T1 成稿的做法，本文额外区分**数据记录、当前代码行为、教学建议**。这属于文档组织方式，不冒充你当时逐字提出的要求。

本次实际完成的是数据、路径、代码和评分算例核对；**没有调用付费 LLM，没有运行道路分割，也没有重新求出本题路线**。历史参考距离不能当作本次预测结果。

## 1. 这一道题到底问什么

### 1.1 与 T1 的衔接

```text
灾前后影像 → 道路损毁分割 → 道路中心线
                              ├→ 长度汇总：上一课 T1
                              └→ 建图 → 起终点吸附 → 最短路：本课 T3
```

T1 问“完整道路总共有多长”；本题问“从指定 A 点到指定 B 点，沿可通行道路最短要走多远”。同一张图上道路总长度很大，也可能 A、B 不连通。

### 1.2 任务身份与原题

| 项目 | 本题内容 |
|---|---|
| 维度 | T3：运营规划，`t3_operational_planning` |
| 灾害与地点 | Hurricane Michael；Florida Panhandle, USA |
| `sample_id` | `hurricane_michael_00000023__xbd_agent_benchv1_road_routine__r002` |
| 样本位置 | T3 JSON 的第 88 个样本，Python 下标 `87` |
| 题目位置 | `tasks[0]` |
| `question_id` | `hurricane_michael_00000023__xbd_agent_benchv1_road_routine__r002_task0` |
| 实际计分字段 | `route_distance_m`、`route_distance_px` |

原题：

> Hurricane Michael's Category 5 winds have toppled trees and utility poles across roadways in the Florida Panhandle; determine the shortest navigable route from pixel location (row=92, col=783) to pixel location (row=834, col=91) so that power-restoration crews can reach the affected substation. Route only along centerlines of intact road pixels (flooded and debris-blocked roads are impassable) and convert pixel lengths to meters at 0.8 m per pixel.

中文理解：飓风造成树木、电线杆倒伏，需要为电力抢修人员寻找从像素位置 **第 92 行、第 783 列**到**第 834 行、第 91 列**的最短可通行路线。只能沿完整道路中心线通行；淹没或被碎屑阻断的道路不可通行；尺度为 **0.8 米／像素单位**。

这里优化的是路程，不是时间、费用或风险。题目没有提供车速、道路容量、车辆高度／载重、时间窗等约束，也没有要求多车调度。

### 1.3 自己提取本题

以下 Python 片段均从项目根目录执行，即 Windows 的 `D:\Shanghai_PJ_LAB\毕设` 或 WSL 的 `/mnt/d/Shanghai_PJ_LAB/毕设`。

```python
import json
from pathlib import Path

sid = "hurricane_michael_00000023__xbd_agent_benchv1_road_routine__r002"
samples = json.loads(Path("DORA/data/tasks/t3_operational_planning.json").read_text(encoding="utf-8"))
sample = next(s for s in samples if s["sample_id"] == sid)
task = sample["tasks"][0]
print(task["question"])
print(json.dumps(sample["input_data"], ensure_ascii=False, indent=2))
print(task["eval_spec"])
```

按 ID 查找比固定数组下标稳妥。这个片段供人类读题；真实评测不能把完整 `task` 中的参考答案和轨迹一起交给 agent。

**练习 A：任务理解**

1. 本题属于 ___T3___ 维度，优化目标是最短 ___可通行路线___。
2. 起点的 `[row, col]` 是 ___[92,783]___；终点是 ___[834,91]___。
3. 本题允许通行的道路类别为 ___完整的道路中心线___；尺度是 ___0.8___ 米／像素单位。
4. 完整道路总长度很大，是否足以证明起终点之间存在路线？___否___，原因是 ______。

## 2. 输入文件与运行产物

### 2.1 本题真正需要的文件

| 角色 | 路径 | 本次核对 |
|---|---|---|
| 任务、参考轨迹与评分配置 | [t3_operational_planning.json](DORA/data/tasks/t3_operational_planning.json) | 已读取本题 |
| 灾前光学影像 | [pre.png](DORA/data/images/xbd_agent_benchv1/road_routine/hurricane_michael_00000023/pre.png) | 存在，1024×1024，RGBA |
| 灾后光学影像 | [post.png](DORA/data/images/xbd_agent_benchv1/road_routine/hurricane_michael_00000023/post.png) | 存在，1024×1024，RGBA |
| 道路损毁模型权重 | [seg_road_damage.safetensors](DORA/data/checkpoints/seg_road_damage.safetensors) | 存在，未加载推理 |
| 版本清单 | [manifest.json](DORA/data/manifest.json) | `version=1.1` |

| 灾前 | 灾后 |
|---|---|
| ![Michael 灾前影像](DORA/data/images/xbd_agent_benchv1/road_routine/hurricane_michael_00000023/pre.png) | ![Michael 灾后影像](DORA/data/images/xbd_agent_benchv1/road_routine/hurricane_michael_00000023/post.png) |

任务里的相对影像路径由 `resolve_paths()` 拼接到 `DORA/data/images/`。例如灾前影像的 WSL 绝对路径为：

```text
/mnt/d/Shanghai_PJ_LAB/毕设/DORA/data/images/xbd_agent_benchv1/road_routine/hurricane_michael_00000023/pre.png
```

本题的 `input_data` 只列出两张影像及 `optical` 模态，**没有 OSM、POI、DEM，也没有在影像元数据中写 `pixel_size_m` 或 CRS**。0.8 的尺度来自题目正文。不要把上一课或其他样本的元数据套进来。

RGBA 文件中的 alpha 不作为道路模型的光谱输入；感知实现取 RGB 三个通道。两张影像尺寸一致不等于已证明配准无误。

### 2.2 历史路径不等于本地输入

参考轨迹保存了 `road_vis.png`、`road_run_20251218_123723/road_centerline.geojson`、`road_graph.graphml` 和 `road_path.geojson`。本次检查的输入子目录只有 `pre.png` 和 `post.png`，没有这些历史中间产物。

因此，实际执行应当调用工具生成文件，并把**本次工具返回的路径**传给下一步。历史文件名可帮助理解轨迹，不是下载缺失的充分证据。

| 生成顺序 | 本次运行应生成的产物 | 用途 |
|---|---|---|
| 1 | 道路类别掩膜 | 表示完整、淹没、阻断道路 |
| 2 | 中心线 GeoJSON | 表示道路几何和边损毁属性 |
| 3 | GraphML 路网图 | 保存节点、边、像素序列与边长 |
| 4 | 路线 GeoJSON、路径像素及距离 | 复核路径、读取最终答案 |
| 5 | `benchmark.jsonl` 与轨迹记录 | 供评估器和人工复核使用 |

**练习 B：文件和元数据**

5. 本题原始输入影像共 ___2___ 张；是否自带 OSM 路网？___否___。
6. 0.8 米／像素单位来自本题的 ___题目___，而不是 `input_data` 中的尺度字段。
7. 下一步所需的文件路径，应取自 ______。
8. 本地没有参考轨迹里的 `road_graph.graphml`，是否能直接判定下载失败？______。

## 3. Agent 能看到哪些信息

| 信息 | 自主规划 AP | 指令跟随 IF |
|---|---|---|
| 题面、起终点、题面中的尺度 | 提供 | 提供 |
| 样本元数据与解析后的输入路径 | 提供 | 提供 |
| 最终答案字段与类型 | 提供 | 提供 |
| 可用工具说明 | 提供工具 schema | 默认按参考工具筛选 schema |
| 参考工具名称与调用顺序 | 不提示 | 提示 |
| 参考调用参数、观测结果和参考数值 | 不提供 | 不提供 |

正常提示词通过 [prompts.py](DORA/dora/agent/prompts.py) 构造。当前 runner 将题面和元数据作为文本交给 LLM，图像路径交给专业工具处理；这条流程不是让 LLM 直接目测一条路线长度。

本题虽然在 `final_answer` 中保存了七个字段，但 `answer_fields_hint()` 跳过 `ignore` 字段，实际输出要求只有：

```text
ANSWER_FIELDS:
  - "route_distance_m": float
  - "route_distance_px": float
```

因此，标准答案 JSON 只需包含这两个字段。路线文件可以通过工具轨迹保存和复核，不必擅自给严格的最终 JSON 增加字段。

**练习 C：信息边界**

9. IF 给出参考工具的 ___名称和调用顺序___，但 agent 仍须自行确定具体 ___参数___。
10. 正常提示词是否把历史参考距离告诉 agent？______。
11. 本题最终要求输出的两个字段是 ______ 和 ______；为何不要求七个字段全部输出？______。

## 4. 四步调用：从影像到最短路

```mermaid
flowchart TD
    A[题目：影像、起终点、尺度] --> B[seg.road_damage：道路损毁掩膜]
    B --> C[vec.road_centerline_extraction：中心线及损毁属性]
    C --> D[vec.build_graph：带边长的路网图]
    D --> E[vec.graph_shortest_path：吸附端点、移除受损边、求最短路]
    E --> F[读取距离并输出两个答案字段]
    E --> G[保存路线和诊断信息供复核]
```

这是参考调用链；AP agent 的实际轨迹可能出现重试、检查或错误，必须以运行日志为准。

### 4.1 第一步：道路损毁分割

工具 `seg.road_damage`，实现见 [perception.py](DORA/dora/tools/perception.py) 的 `seg_road_damage()`。

```json
{
  "pre_image_path": "/mnt/d/Shanghai_PJ_LAB/毕设/DORA/data/images/xbd_agent_benchv1/road_routine/hurricane_michael_00000023/pre.png",
  "post_image_path": "/mnt/d/Shanghai_PJ_LAB/毕设/DORA/data/images/xbd_agent_benchv1/road_routine/hurricane_michael_00000023/post.png"
}
```

工具读取灾前后 RGB，调用道路损毁模型，保存掩膜。需要关注的返回字段是 `mask_path` 及类别映射：`1=intact`、`2=flooded`、`3=debris blocked`。

权重由工具内部加载，不需要在上述调用参数中填写。输出后先检查工具是否报错、掩膜文件是否存在、尺寸和类别含义是否正确。

### 4.2 第二步：提取中心线并保留损毁属性

工具 `vec.road_centerline_extraction`，实现见 [analysis.py](DORA/dora/tools/analysis.py)。参考参数结构如下，占位符应替换为真实返回路径：

```json
{
  "mask_path": "<第一步返回的 mask_path>",
  "intact_classes": [1],
  "damaged_classes": [2, 3]
}
```

**问：为什么题目只允许完整道路，提取中心线时却包含受损类别？**

答：参考方案先建立包含完整和受损道路的中心线，给边标注 `damaged`；到最短路阶段再排除受损边。与 T1 直接累计线长不同，本题后续有专门的通行过滤步骤。因此不能机械照搬 T1“先排除受损像素再量长度”的参数。

当前实现先取类别 1、2、3 的道路并集，去除小区域、进行 3×3 闭运算、骨架化，然后建立线段。边长按骨架相邻像素的步进累计：水平／竖直步为 1，对角步约为 √2。

初始边损毁判定要求受损像素比例至少 0.5，且至少含 1 个受损像素。之后 `_postprocess_intersection_damage()` 还会处理交叉口附近的判定：重算时可裁去交叉口端部像素，并可能将连接多个完整支路的短连接边改标为完整。

所以，**`damaged=False` 不保证边上每个原始像素都是类别 1**。题面要求“只沿完整道路像素”，当前参考链采用边级近似，两者存在需要复核的差距。闭运算也可能改变局部连通性。

教学建议：复核最终路径是否跨越类别 2、3，以及是否经过形态学处理补出的区域。若自己建立严格的像素通行协议，应明确处理与容差规则，再重新生成对应真值；不能仅改参数后宣称仍是原始 benchmark 的同一结果。

核心返回字段为 `centerline_path`、`input_mask`、`edge_count`。历史轨迹记录 **199 个线要素**，不是本次生成结果。

### 4.3 第三步：建图

工具 `vec.build_graph`，实现函数名是 `build_road_graph()`。

```json
{
  "centerline_path": "<第二步返回的 centerline_path>"
}
```

图中节点表示线的端点，边表示连接，边属性保存 `pixels`、`length`、`damaged`。内部像素位置采用 **`(row, col)`**，边长单位是像素单位。

当前实现使用无向 `nx.Graph`，不包含单行线方向、车辆限行或时间权重，也不能完整表示同一对节点间的多条平行边。中心线数量与图边数量不一定相同。

历史轨迹记录 `node_count=173`、`edge_count=195`，只用于认识返回结构，不能要求当前代码和模型推理必然复现这些计数。

**坐标特别说明：**当前中心线入口对无地理配准的掩膜传入单位仿射变换，GeoJSON 坐标采用像素中心 `(col+0.5, row+0.5)`，并保存 `pixel_transform`。建图时通过逆变换恢复 `(row, col)`。代码还兼容旧文件的 y 轴翻转布局；不能看到 GeoJSON 的 `[x,y]` 就直接原样传给最短路工具，也不能把像素坐标解释为经纬度。

### 4.4 第四步：吸附端点并求最短路

工具 `vec.graph_shortest_path`：

```json
{
  "graph_path": "<第三步返回的 graph_path>",
  "start": [92, 783],
  "end": [834, 91],
  "pixel_size_m": 0.8
}
```

代码执行逻辑：

1. 读取 GraphML 和各边上的像素采样点。
2. 在起终点附近寻找可吸附的道路像素；默认 `snap_buffer_px=10`，候选搜索最多取最近 64 个采样记录，在范围内优先选完整边上的点。
3. 若没有候选，或只能吸附到受损边，返回无有效路径的结果。
4. 在吸附位置拆分图边，使端点能落在原有边的中间，而非必须落在原有路口节点上。
5. 移除 `damaged=True` 的边，以 `length` 为权重求最短路径。
6. 返回像素距离、米制距离、路径像素、吸附后的端点和路线文件。

这里的默认 10 像素范围对应本题 8 米。距离计算覆盖**吸附后端点之间的图上路径**，没有自动把原始请求点到吸附点的接入距离加入总长。

转换关系为：

```text
route_distance_m = route_distance_px × 0.8
```

`pixel_size_m` 的函数默认值是 1.0，本题应显式传 0.8。遗漏会产生单位错误。

历史返回值：

```json
{
  "distance_px": 1427.7106781184996,
  "distance_m": 1142.17,
  "path_geojson": "<历史路线文件路径>"
}
```

像素长度乘 0.8 为约 1142.1685 米，四舍五入即 1142.17。当前工具直接返回浮点乘积，不一定恰好只保留两位小数。

**问：`path_geojson` 文件存在，就说明找到路了吗？**

答：不能。当前代码在无路可达或吸附失败时，也会写一个连接两端的占位 LineString，返回 `distance_px=null`、`distance_m=null`、`path_pixels=[]`。必须结合距离、路径像素、`snap_failed`、`snapped_on_damaged` 判断，不能把占位直线当成真实路线。

如果失败，应分辨文件／工具错误、吸附失败、端点位于受损边、完整子图不连通。一次模型输出中的“不通”不能直接证明现实道路绝对不通，也不应通过随意扩大吸附范围或使用参考距离掩盖失败。

### 4.5 映射为最终答案

| 工具返回字段 | 最终答案字段 |
|---|---|
| `distance_m` | `route_distance_m` |
| `distance_px` | `route_distance_px` |

历史参考答案的两个计分值可表示为以下格式，**仅供解释格式，真实 agent 必须填本次实际计算结果**：

```text
<Answer>{"route_distance_m":1142.17,"route_distance_px":1427.7106781184996}</Answer>
```

无法计算时按提示词填 `null`。本题参考值非空，因此填 `null` 会在对应距离字段上得 0 分，但比伪造可达路线更符合实际证据。

**练习 D：工具链**

12. 四步间依次传递的三个文件字段是 ______、______、______。
13. 中心线提取保留类别 2、3，是为了先建立 ______；实际最短路前会移除 ______ 的边。
14. `damaged=False` 是否保证全部原始像素都是完整道路？______，请写一个原因：______。
15. 当前最短路工具的端点顺序是 ______；边权是 ______，不是行驶时间。
16. 默认吸附范围是 ______ 像素，本题对应 ______ 米；总路程是否自动包含原始端点到吸附点的接入段？______。
17. 1500 像素单位的路径对应 ______ 米；遗漏 0.8 而使用默认值 1.0，会得到 ______ 米。
18. 无有效路径时是否仍可能生成 GeoJSON？______；至少还应检查 ______。

## 5. 如何启动 agent 并找到执行记录

标准流程是：`load_questions("t3")` 生成题目 → `sample_context()` 解析输入路径 → `build_prompt()` 组装题面与答案要求 → runner 启动 LLM/MCP 工具循环 → agent 读取工具结果并继续调用 → 提取 `<Answer>` 与轨迹 → 写入运行文件。

下列为后续运行命令，**本次未执行**。需先安装仓库依赖、配置所选模型 API 凭据，并准备推理环境。模型配置仅沿用仓库示例，不表示已验证该外部 API 可用。

```bash
cd '/mnt/d/Shanghai_PJ_LAB/毕设/DORA'
python scripts/run_benchmark.py \
  --model configs/models/gemini-3-flash.json \
  --tasks t3 \
  --question-ids hurricane_michael_00000023__xbd_agent_benchv1_road_routine__r002_task0 \
  --mode ap \
  --workers 1 \
  --run-name t3_michael_reading_ap
```

IF 模式改为 `--mode if`，并更换运行名称。已有同名目录时，脚本要求 `--resume` 或新名称；比较不同配置宜使用新名称。

默认产物位置：

```text
DORA/outputs/t3_michael_reading_ap/t3_operational_planning/
├── benchmark.jsonl
├── trajectories/…_trajectory.json
├── run_stats.json
└── workers/w0/tmp/<question_id>/…工具生成文件
```

`benchmark.jsonl` 中重点查看 `question_id`、`predicted_answer`、`trajectory`、`error`、`elapsed_time`。每次工具调用保存 `call`、`args`、`obs`。`run_stats.json` 的 `success` 表示有预测答案且无记录的运行错误，**不等于答案正确或路线有效**。

## 6. 最后究竟怎么评分

### 6.1 只有两个距离字段参与答案评分

原始配置如下：

```json
{
  "route_distance_m": "scalar_continuous",
  "route_distance_px": "scalar_continuous",
  "route_start_col": "ignore",
  "route_start_row": "ignore",
  "route_end_col": "ignore",
  "route_end_row": "ignore",
  "route_path": "ignore"
}
```

默认标量规则见 [evaluation.py](DORA/dora/evaluation.py)：

```text
|预测值 − 参考值| ≤ 1.0 + 0.2 × |参考值| → 字段得 1 分
否则 → 字段得 0 分
本题答案分 = 两个计分字段的平均值
```

`scalar_continuous` 是数值类型，字段得分本身仍是 0 或 1。本题得分可为 0、0.5、1。

| 字段 | 参考值 | 默认允许区间，端点包含在内 |
|---|---:|---|
| `route_distance_m` | 1142.17 | [912.736, 1371.604] 米 |
| `route_distance_px` | 1427.7106781184996 | 约 [1141.1685425, 1714.2528137] 像素单位 |

上表像素区间为显示用近似值，程序以完整浮点值判定。两个字段分别使用自身单位下的绝对容差 1.0。

| 教学预测：米 / 像素 | 米字段分 | 像素字段分 | 本题分 |
|---|---:|---:|---:|
| 1142.17 / 1427.7106781184996 | 1 | 1 | 1 |
| 1200 / 1500 | 1 | 1 | 1 |
| 1427.7106781184996 / 1427.7106781184996 | 0 | 1 | 0.5 |
| 1440 / 1800 | 0 | 0 | 0 |
| null / null | 0 | 0 | 0 |

这些是本次实际调用官方评分函数核对过的**人工算例**，不是 agent 实验结果。

评估器分别比较两个数，不额外强制两者满足 0.8 倍关系，也不读取 `route_path` 检查路线连续性、端点或是否经过受损边。因而“答案满分”不等于“路线已被验证有效”。

### 6.2 原始参考答案中有行列字段颠倒

| 端点 | 题面与工具参数 | `final_answer` 中保存的字段 |
|---|---|---|
| 起点 | row=92，col=783 | `route_start_col=92`，`route_start_row=783` |
| 终点 | row=834，col=91 | `route_end_col=834`，`route_end_row=91` |

题面、历史调用参数和当前工具 schema 均采用 `[row,col]`；但参考答案的行列字段与题面相反。应按题面与工具定义调用，不能为迎合这些字段而交换端点。

因为这些字段为 `ignore`，标准答案评分不会发现该问题。这也不证明两个参考距离错误：要判断距离与哪条路线对应，还需重建并核对路线。本次没有完成这一步，不对历史路线正确性作结论。

### 6.3 自己运行一个无需 LLM/GPU 的评分实验

从项目根目录执行：

```python
import json
import sys
from pathlib import Path

repo = Path("DORA").resolve()
sys.path.insert(0, str(repo))
from dora.evaluation import score_task_answer

sid = "hurricane_michael_00000023__xbd_agent_benchv1_road_routine__r002"
samples = json.loads((repo / "data/tasks/t3_operational_planning.json").read_text(encoding="utf-8"))
task = next(s for s in samples if s["sample_id"] == sid)["tasks"][0]
cases = [
    (1142.17, 1427.7106781184996),
    (1200, 1500),
    (1427.7106781184996, 1427.7106781184996),
    (1440, 1800),
    (None, None),
]
for meters, pixels in cases:
    pred = {"route_distance_m": meters, "route_distance_px": pixels}
    score, fields = score_task_answer(pred, task["final_answer"], task["eval_spec"])
    print(pred, "=>", score, fields)
```

### 6.4 轨迹分与答案分分开理解

令 A=分割，B=中心线，C=建图，D=最短路，参考顺序为 A→B→C→D。

| 指标 | 含义 | 教学例子 |
|---|---|---|
| `t_any` | 覆盖了多少参考工具种类 | A→B→D→C 覆盖全部，得 1 |
| `t_ord` | 最长公共子序列长度／参考步数 | 上述顺序得 3/4 |
| `t_em` | 从开头连续匹配的前缀长度／参考步数 | 上述顺序得 2/4，并非只能为 0 或 1 |
| `par_acc` | 同位置工具匹配后比较参考参数 | 端点、类别、尺度、路径等按实现规则比较 |
| `eff` | 参考步数／max(预测步数, 参考步数) | 调用 8 步时为 4/8=0.5 |

参数评分包含路径专门匹配逻辑和数值容差，并非完整验证参数物理含义。它只遍历参考参数键；例如参考轨迹没写 `snap_buffer_px`，不能期待这一指标审查所有新增吸附设置。调用顺序得分高，也不能证明分割与路径正确。

### 6.5 跑完后仅评价这一题

以下代码需要第 5 节的真实运行文件，**本次未执行**。用一个样本的 gold 对应一个预测，避免把其他未运行题目的分数混进单题分数。

```python
import json
import sys
from pathlib import Path

repo = Path("DORA").resolve()
sys.path.insert(0, str(repo))
from dora.evaluation import evaluate_dimension

sid = "hurricane_michael_00000023__xbd_agent_benchv1_road_routine__r002"
samples = json.loads((repo / "data/tasks/t3_operational_planning.json").read_text(encoding="utf-8"))
sample = next(s for s in samples if s["sample_id"] == sid)
run_file = repo / "outputs/t3_michael_reading_ap/t3_operational_planning/benchmark.jsonl"
records = [json.loads(line) for line in run_file.read_text(encoding="utf-8").splitlines() if line.strip()]
record = next(r for r in reversed(records) if r["question_id"] == sid + "_task0")
prediction = record.get("predicted_answer")
if not isinstance(prediction, dict):
    raise ValueError("答案不是 JSON 对象，请先查看运行错误和原始输出。")
pred_sample = {
    "sample_id": sid,
    "tasks": [{"final_answer": prediction, "trajectory": record.get("trajectory", [])}],
}
result = evaluate_dimension([sample], [pred_sample])
print(json.dumps(result, ensure_ascii=False, indent=2))
```

查看 `tasks[0]` 的 `task_score`、`field_scores` 与轨迹指标；此时 `dim_score` 只是这个单题子集的聚合值，不是完整 T3 分数。官方 CLI 默认使用整维度参考集合时，其他未作答题会影响均分，不能把那个均分当作本题成绩。gold 对 gold 的 sanity 自检也不证明工具链能重放。

**练习 E：评估**

19. 本题实际计分字段数量是 ______；答案总分可能为 ______。
20. 预测 1200 米、1500 像素单位得 ______ 分；把像素距离原样填入米字段的表中算例得 ______ 分。
21. `route_path` 的评分类型是 ______；官方是否逐段检查路线经过完整道路？______。
22. 参考答案的行列字段存在 ______ 问题；正确调用的 `start` 应是 ______。
23. 预测 A→B→D→C 时，`t_any=______`、`t_ord=______`、`t_em=______`。
24. 只跑本题后为何要筛选对应 gold 再评估？______。

## 7. 人类复核：能否把这条流水线讲清楚

请先不看参考答案，用自己的语言填写：

| 检查项 | 你的观察 |
|---|---|
| 任务场景、起点、终点和优化目标 | ______ |
| 两张输入影像的实际路径 | ______ |
| 尺度来源、像素坐标顺序 | ______ |
| 从分割结果到可通行图的转换方式 | ______ |
| 本次掩膜、中心线、图和路线文件；未运行就填“未运行” | ______ |
| 原始端点与实际吸附端点的偏移 | ______ |
| 路线是否连续，有无跨越受损区域 | ______ |
| 两个实际预测距离是否满足 0.8 倍关系 | ______ |
| 历史参考值与本次预测值，分别记录 | ______ / ______ |
| 答案分与轨迹分，分别记录 | ______ / ______ |
| 哪些结论目前没有经过实际运行验证 | ______ |

**练习 F：面向自己的交通 benchmark**

25. 一个系统距离得满分但路线穿过被阻断道路，说明当前评分遗漏了 ______。
26. 为避免将占位直线误判为可达，应同时记录路线状态、______ 和 ______ 等信息。
27. 如果要评估实际运输总路程，除吸附后的图上路径，还可能需要计算 ______。
28. 若进一步要求“重型救援车最快到达”，本题还缺哪些数据或约束？至少写两项：______。

这道题可直接提示后续 benchmark 的设计：将原始请求端点、吸附端点、吸附距离、路径状态、路径几何、通行约束与距离一起保留；在评分时检查端点匹配、拓扑连续性、阻断边、单位换算和最短性。区分“工具失败”和“给定图上不可达”，也区分“给定图上不可达”和“现实世界不可达”。这些是扩展建议，不是 DORA 本题已经具备的评分功能。

## 8. 填空参考答案

<details>
<summary>完成练习后展开参考答案</summary>

| 题号 | 参考答案 |
|---|---|
| 1 | T3；路径长度／路程 |
| 2 | `[92,783]`；`[834,91]` |
| 3 | 完整道路 intact；0.8 |
| 4 | 否；起终点可能属于不同连通分量 |
| 5 | 2；否 |
| 6 | 题目正文 |
| 7 | 上一步工具本次实际返回值 |
| 8 | 不能；它可能是历史运行产物，不是本题原始输入 |
| 9 | 名称与顺序；调用参数 |
| 10 | 不告诉 |
| 11 | `route_distance_m`、`route_distance_px`；其余字段为 ignore，提示词跳过 |
| 12 | `mask_path`、`centerline_path`、`graph_path` |
| 13 | 带损毁属性的道路网络；`damaged=True` |
| 14 | 不保证；例如边级比例阈值容许局部受损像素，或交叉口后处理改变损毁标记 |
| 15 | `[row,col]`；像素单位的边长 |
| 16 | 10；8；否 |
| 17 | 1200；1500 |
| 18 | 可能；检查距离是否 null、`path_pixels` 是否为空、吸附状态等 |
| 19 | 2；0、0.5、1 |
| 20 | 1；0.5 |
| 21 | ignore；不检查 |
| 22 | 行列值颠倒；`[92,783]` |
| 23 | 1；0.75；0.5 |
| 24 | 避免完整 T3 中其他未作答题影响均分，保持 gold 与预测子集一致 |
| 25 | 路线通行有效性／阻断边检查 |
| 26 | 例如非空路径像素、有效距离、吸附状态；应结合判断 |
| 27 | 原始起终点到路网吸附点的接入段及其可通行性 |
| 28 | 例如车辆尺寸与载重、道路限高限重、道路速度、积水深度、桥梁承载能力、转弯约束等 |

</details>

## 9. 源码阅读入口与核对边界

| 内容 | 文件及函数 |
|---|---|
| 原始题面、参考参数、参考答案 | [T3 JSON](DORA/data/tasks/t3_operational_planning.json)，搜索本题 sample_id |
| 题目加载与输入路径解析 | [benchmark.py](DORA/dora/benchmark.py)：`load_questions`、`sample_context`、`resolve_paths` |
| AP/IF 提示与答案字段 | [prompts.py](DORA/dora/agent/prompts.py)：`build_prompt`、`answer_fields_hint` |
| 分割模型调用 | [perception.py](DORA/dora/tools/perception.py)：`seg_road_damage` |
| 中心线、建图、吸附与最短路 | [analysis.py](DORA/dora/tools/analysis.py)：`road_centerline_extraction`、`build_road_graph`、`shortest_path_on_intact_roads`、`graph_shortest_path` |
| 边损毁与交叉口处理 | [analysis.py](DORA/dora/tools/analysis.py)：`_build_road_graph`、`_postprocess_intersection_damage` |
| Agent 执行及保存 | [runner.py](DORA/dora/agent/runner.py) |
| 启动命令 | [run_benchmark.py](DORA/scripts/run_benchmark.py) |
| 答案与轨迹评分 | [evaluation.py](DORA/dora/evaluation.py)：`score_task_answer`、`compute_trajectory_metrics`、`evaluate_dimension` |

已核对：本题身份与两张影像、权重存在性、实际提示中的两个答案字段、五组官方评分算例和轨迹顺序算例。未完成：分割推理、真实 agent 调用、路径重建及逐像素通行性验证。本文没有修改原始任务、代码、参考答案或已填写的 T1 练习。
