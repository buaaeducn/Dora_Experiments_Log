# T5 比例分析与典型样例报告

全量114题、109个样本。固定12类各一道。已记录12/12，已运行样例均分0.601。

运行前固定12类各一道，不按比例抽样，不因失败或低分换题。类别均分不能当作全量T5准确率。

|题型|数量|占比|
|---|---:|---:|
|清障体积与运输需求|27|23.68%|
|灾害暴露与缓冲叠置|14|12.28%|
|路线规划与通行看板|13|11.40%|
|建筑损毁构成与热点|13|11.40%|
|综合灾情与证据报告|12|10.53%|
|POI设施影响报告|9|7.89%|
|无人机多目标态势|6|5.26%|
|水源储量与污染风险|5|4.39%|
|道路状态与连通性|5|4.39%|
|热环境与高程专题|4|3.51%|
|多时相演化报告|3|2.63%|
|OSM分辨率与设施识别|3|2.63%|

## 运行结果

|题型|状态|答案分|工具问题|
|---|---|---:|---:|
|路线规划与通行看板|未交付结构化答案|0.000|0|
|多时相演化报告|已提交结构化答案|1.000|0|
|热环境与高程专题|运行异常|0.000|1|
|无人机多目标态势|已提交结构化答案|0.800|0|
|POI设施影响报告|已提交结构化答案|0.333|3|
|OSM分辨率与设施识别|已提交结构化答案|0.750|0|
|水源储量与污染风险|已提交结构化答案|1.000|0|
|清障体积与运输需求|已提交结构化答案|1.000|0|
|灾害暴露与缓冲叠置|运行异常|0.000|1|
|道路状态与连通性|已提交结构化答案|1.000|0|
|建筑损毁构成与热点|已提交结构化答案|1.000|0|
|综合灾情与证据报告|已提交结构化答案|0.333|0|

执行设置：dora Conda；IF；问题和顶层工具串行；主智能体与摘要均为DeepSeek。摘要仅使用结构化计算证据，不直接读取影像像素。所有新增脚本在DORA仓库外。

详细逐题轨迹、附件、评分规则、工具错误与摘要来源见report.html及逐题report_data.json。

## 逐题复盘

### 路线规划与通行看板

Given the diagonal road layout and clear conditions, determine the shortest intact road route for our hurricane response unit to travel from pixel location (row=132, col=770) to pixel location (row=835, col=592). Then create a report-ready route visualization board based on the rerun shortest-path result.

状态：未交付结构化答案；答案分：0.0；工具调用数：66。

共66次工具调用，其中52次为最短路查询。原始起终点的多次查询没有得到完整道路通路，随后不断改中间点和吸附半径，消耗了迭代预算。最终返回“Sorry, need more steps to process this request.”，没有提交结构化答案；官方5个计分字段均为0。这是未交付答案，并非模型接口报错。

末尾按465.764155 + 49.120261 + 320.707474得到835.591890米，并计算了绕行指标。其中49.120261米来自[504,486]到[553,523]的欧氏直线距离；该段没有经过道路图连通性验证。两段真实路网路径加一段直线桥接，不能证明存在完整、连续的完好道路路线。即使此数值接近842.95米的参考值，也不能用数值容差代替通行可行性。

确实调用过一次DeepSeek摘要，未发生摘要后端错误；生成了两张路线图。但没有调用柱状图或报告页工具，最终答案也没有引用地图、图表或报告页。工具产物存在与最终交付完成是两个不同检查项。

本题启动早于逐调用文件快照。多次最短路调用覆盖了同名GeoJSON，故早期返回值以原始轨迹为准，不把最终同名文件当作每一次历史调用的几何证据。

### 多时相演化报告

Create a one-page building damage evolution report for nepal_flooding_00000584 across phases t1-t4: track the affected building area at each phase, produce a line chart of building damage trends, overlay the worst-phase building damage on the post-disaster image, and summarize the progression.

状态：已提交结构化答案；答案分：1.0；工具调用数：9。

官方满分只来自3个字段：损毁类别数3、地图层数2和透明度0.45。阶段面积、叙述和附件路径均未纳入评分，因此不能把1.0解释为整份时序报告已经过准确性验证。

本轮确实完成了四期分割、两组面积统计、趋势图、最严重阶段损毁图和报告页。工具中的受影响建筑面积依次为25612.80、10033.28、57607.04、42690.56平方米；本次预测峰值为t3，且t4仍高于t1。完全损毁面积为0、266.24、32.64、816.00平方米，其峰值在t4。这两个峰值描述的是不同目标，不能混用。

两次DeepSeek摘要均正常返回。第一次因轨迹未传入阶段数值而明确声明证据不足；第二次补充阶段面积后给出了对应数值与趋势。这说明报告内容依赖实际传入摘要的证据，不能只记录“摘要工具调用成功”。

最终JSON只含3个计分字段，没有图片路径和叙述。这与原提示构造器answer_fields_hint主动排除ignore字段、并要求exactly these keys有关，不应单独归咎于智能体漏交。实际图表和报告页已从工具产物归档为附件，报告同时保留原始最终JSON。

### 热环境与高程专题

Create a one-page urban heat briefing for tile 09LD1823: identify Tmrt hotspots at or above 23.0 degC, compute the hotspot area and overall Tmrt statistics, render a hotspot map on the optical image, and produce a bar chart comparing key thermal metrics.

状态：运行异常；答案分：0.0；工具调用数：0。

首次ras.threshold调用传入true_true_value='255'，正确参数名是true_value。Pydantic在进入阈值函数之前拒绝未知参数，原runner将该异常直接终止为整题失败，智能体没有获得修正参数后再试的机会。

这次失败发生在阈值掩膜生成前，没有产生可用的热点面积、温度统计、地图、图表或报告页。5个计分数值字段均为0；不能将未执行的统计解释为温度或热点面积实测为0。保留了异常前的独立工具日志，未修改工具签名、题目或仓库代码，也未替换样例。

原始运行异常：

1 validation error for call[ras_threshold]
true_true_value
  Unexpected keyword argument [type=unexpected_keyword_argument, input_value='255', input_type=str]
    For further information visit https://errors.pydantic.dev/2.12/v/unexpected_keyword_argument

### 无人机多目标态势

Create a one-page operations brief for patch 10809 summarizing damaged buildings, destroyed buildings, fallen trees, standing water, and usable vehicle clusters for initial field coordination.

状态：已提交结构化答案；答案分：0.8；工具调用数：19。

答案分为0.8，失分字段是倒树面积：本次14.9975平方米，参考9.7062平方米，超出1+20%×参考值的容差。建筑受损、建筑倒塌和积水面积虽然也有偏差，但均在官方容差内；独立像素与面积复算检验的是本轮文件自洽，不是分割精度。

可用车辆预测为0簇，参考为1簇，官方仍给这一项1.0，因为计数同样使用带1个绝对误差的容差。应保留“本轮未检出可用车辆”这一事实；0辆与1辆对现场运力的含义不同，不能仅凭得分认为没有差异。

智能体分别检查了合成掩膜的车辆类别9，以及原始可用车辆二值掩膜，两者面积均为0；两次矢量化也均为0要素。没有把其他车辆类别替代为可用车辆。空矢量的total_area_m2为None是工具的缺失表示，报告不把它误判为算术错误。

本轮完成了六类感知、分类掩膜合成、面积统计、连通簇计数、损毁图、柱状图及报告页。最终JSON的5个数值字段由原提示要求，附件从本轮工具结果另行归档。

### POI设施影响报告

Create a one-page Beirut Port disaster report that summarizes building damage, road disruption, and damaged commercial facilities. Use POI screening and evidence extraction to support the final map board and written report.

状态：已提交结构化答案；答案分：0.3333333333333333；工具调用数：60。

共60次工具调用，答案分1/3。受损建筑305441.75平方米，对比参考212570.75平方米；受损道路21045.25平方米，对比参考16922平方米，两者均超出官方容差。证据条数2与参考一致。独立像素复算与本轮面积输出相符，说明失分不是乘法算术错误，而是本轮掩膜与参考结果的差异。

GeoTIFF实际分辨率为0.5米，智能体面积计算也使用0.5米；不要把POI属性里遗留的pixel_size_m=0.8当作该栅格的真实分辨率。本题面积与真实仿射变换使用的尺度一致。

三次tool.loop失败，分别涉及未解析的字符串行列坐标和缺失row/col参数。之后改为35次独立采样，得出7个受损点、5个商业设施。但世界坐标转换实际得到534个影像内POI（原始1471个，937个在范围外），手动仅覆盖35/534，约6.55%。5个商业设施是这份子集的结果，不能作为全场景受损商业设施总数。

POI输出有234个缺失fclass属性以NaN表示，报告展示层将其转为null，不填0或虚构类别；原始benchmark和逐调用快照保留。最终完成了对比图、建筑与道路损毁图、组合看板、柱状图、DeepSeek摘要及报告页。官方分数未验证POI筛选覆盖率或报告内容完整性。

### OSM分辨率与设施识别

At Planet's 3.46 m resolution, each pixel covers about 12 m². How many OSM-registered buildings in this area have footprints smaller than 48 m² (4 pixels) and are thus likely undetectable? Report the percentage of undetectable buildings.

状态：已提交结构化答案；答案分：0.75；工具调用数：3。

答案分0.75。智能体报告1396栋OSM建筑，其中50栋低于48平方米、1346栋达到阈值，不可检出占比3.58%；参考为31栋、1365栋和2.22%。失分来自不可检出数量与占比，其他6个字段在官方容差内。

独立投影复算发现：EPSG:3857的多边形面积可复现参考的31栋与2.22%，当地UTM EPSG:32615可复现当前工具的50栋与3.58%。当前vec.filter_by_area通过_metric_frame按米制量测，与UTM复算一致。这里存在参考答案与当前量测口径的不一致，不能仅按失分判定为智能体算术错误。原分数和答案保持不变。

本题明确以48平方米为阈值；原题3.46米标称分辨率给出约11.97平方米/像素，元数据分辨率又为3.0072米。带地理参考的OSM几何面积应按CRS量测，不能直接再乘像素分辨率平方；本次投影诊断并未改变题面48平方米阈值。

这是T5文件中少量不要求一页式地图报告的分析题，原参考工具链只有OSM加载和面积筛选。本轮未强行补造地图或报告页，统一外部实验报告仍记录了完整答案、轨迹和投影复核。

### 水源储量与污染风险

Prepare an emergency water-supply briefing for swimming pools visible in this wildfire scene. Rank the three largest pools by area, chart them, estimate the tanker-load equivalent of the largest pool assuming 1.5 meters average depth and 10 cubic meters per tanker, summarize the findings, and render a one-page report.

状态：已提交结构化答案；答案分：1.0；工具调用数：10。

两个计分字段均与参考一致：最大泳池89.6平方米，按假定平均水深1.5米得到134.4立方米，以10立方米水罐车换算为向上取整14车。像素面积、几何面积、体积和趟次的本轮独立复核通过。该数值是水量当量，不代表车辆数量或实际调度工时。

感知模型只检出1个、140像素的泳池多边形。虽然max_polygon和chart_data均请求前三大目标，实际只返回并绘制了1个，没有补造另外两个。满分只验证最大目标与水罐车当量，不能证明已穷尽场景中全部泳池或完整实现前三名比较。

本轮生成了泳池地图、柱状图、DeepSeek摘要和报告页。历史参考narrative_summary却写着自动检出失败、无法定量，与同一参考答案中的89.6和14不一致；该叙述为ignore字段，报告不将它复制为本次结论。

### 清障体积与运输需求

Create a lava-clearing hotspot briefing for this volcanic-impact scene. Chart the three largest lava lobes (i.e., newly formed volcanic lava detected by comparing pre- and post-disaster imagery), estimate the clearance volume of the largest lobe assuming 1.5 meters average depth, convert that to 12-cubic-meter truck trips, summarize the evidence, and render a one-page report.

状态：已提交结构化答案；答案分：1.0；工具调用数：10。

4个计分字段均获得1.0。本轮最大熔岩斑块34128.64平方米，参考34135.68平方米；按假定1.5米厚度得51192.96立方米，参考51203.52立方米；两者按12立方米容量向上取整均为4267趟。独立像素/几何面积、体积和趟次检查通过。

实际检出3个斑块，面积依次为34128.64、1009.92、220.16平方米，均真实进入前三大图表。参考斑块总数为4，官方计数容差接受3与4的差异；满分不意味着检出斑块集合完全一致。

本轮完整生成熔岩地图、面积柱状图、DeepSeek摘要与报告页。运输数值只覆盖最大斑块及题面给定厚度/容量假设，没有计入其他斑块、道路接入、装卸时间或车队工时。

### 灾害暴露与缓冲叠置

Create a one-page flood exposure report for hurricane_florence_00000120 that summarizes flooded area, building footprint inside a 30 m flood influence zone, and structured evidence extracted from the hazard masks.

状态：运行异常；答案分：0.0；工具调用数：0。

题目因vis.add_map_elements异常结束，官方答案为空并计0分，原runner也没有返回部分轨迹。独立日志保留了11次工具尝试和异常前产物；这些是诊断证据，不替换官方最终答案或轨迹分数。

异常前已完成洪水与建筑分割、矢量化、30米缓冲及叠置。缓冲工具将30米换算为37.5像素；相交工具返回22个建筑要素参与相交、交集面积9735.9135平方米。这些前置输出不等于已完成一页式报告，也不能将整题0分解释为场景没有洪水或建筑暴露。

触发失败的legend_items颜色是'#1f77b4'和'#ff7f0e'，而内部绘图代码逐项int转换，预期RGB数值序列，故在'#'处抛ValueError。嵌套图例项使用开放字典，未通过字段类型提前约束颜色格式；该运行时错误又直接中断整题，体现参数契约与异常恢复边界的缺陷。未修改工具实现、题目或参数后重新跑。

保留了对比图、叠加图、缓冲和交集GeoJSON等原始产物，但本轮没有完成饼图、DeepSeek摘要和最终报告页。外部实验报告明确呈现这一失败位置，不把中间图片当作已完成交付。

原始运行异常：

Error calling tool 'vis.add_map_elements': invalid literal for int() with base 10: '#'

### 道路状态与连通性

Create a roadway continuity briefing page for this tornado-impact scene. Quantify the number of disconnected intact-road components, estimate the surviving intact-road length, summarize the evidence, and render a one-page report.

状态：已提交结构化答案；答案分：1.0；工具调用数：10。

官方答案分1.0：本次报告972个完好道路分量、9285.2米完好道路，参考989个和9360.796米；证据条数1与参考0也被计数容差接受。单看分数会漏掉连通性语义错误。

vec.connected_components对矢量输入直接返回len(gdf)，所以972实际是中心线要素/边的数量，而不是路网连通分量。独立按同一GeoJSON的u/v端点重建得到860个节点、972条边、5个连通分量；按全部坐标邻接重建也得到5个；类别1掩膜的8连通分量同样为5。三条证据一致，不能把972解释为972个相互隔绝的路段网络。

几何长度独立求和乘0.8米/像素为9285.203981米，与长度工具一致。因此本题是连通分量工具语义问题，并非长度算错或单位换算错误。诊断不替换原始最终答案和官方分数，也不修改共享工具。

DeepSeek摘要注意到了边数等于分量数，并提醒验证拓扑，但主体叙述仍沿用了972并将其解释为高度碎片化。模型的谨慎措辞不能代替实际连通图检查。历史参考叙述另写18.45公里、1701个分量，与其结构化参考字段不一致；该叙述为ignore，未用作本次结论。

### 建筑损毁构成与热点

Create a hotspot briefing page for the largest destroyed-building footprints in this tornado-impact scene. Ignore destroyed polygons smaller than 40 square meters, chart the top three destroyed footprints, summarize the supporting evidence, and render a one-page field report.

状态：已提交结构化答案；答案分：1.0；工具调用数：10。

3个字段官方满分。本轮最大损毁斑块5777.28平方米，参考6360.96平方米；筛选后7块，参考5块。面积差约9.18%，数量差2刚好被1+20%×5=2的计数容差接受，因此满分不等于斑块集合或面积完全相同。

本轮完全损毁类别3矢量化产生8块，按40平方米下限筛选后留下7块；前三大面积为5777.28、3448.96、2900.48平方米，真实进入柱状图。它们是语义掩膜的连通多边形，不应直接当作已经逐栋确认的独立建筑实例。

本轮完成了地图、面积筛选与排名、证据抽取、DeepSeek摘要及报告页，没有工具错误。图表标签使用通用名称并自动追加(2)/(3)消歧，图中排名编号不能当作原始矢量ID；原始前三大ID为1、6、8，已在工具轨迹中保留。

### 综合灾情与证据报告

Create a one-page infrastructure report for Ian hurricane box4 that summarizes building damage, road disruption, and structured evidence extraction.

状态：已提交结构化答案；答案分：0.3333333333333333；工具调用数：22。

答案分1/3。本轮受损建筑58980.48平方米、受损道路5692.5平方米，参考分别为25479.25和1750.25平方米，均超出官方容差；证据条数2匹配参考。虽完成22次工具调用、完整地图/图表/看板、DeepSeek摘要和报告页，流程结束不等于定量正确。

同一灾后GeoTIFF及两类掩膜均为0.5米分辨率。建筑的4次面积调用却使用0.8米，造成2.56倍面积放大；道路的4次调用使用0.5米。独立像素乘法检查可以全部通过，但无法仅凭自洽发现尺度绑定错误，因此另附仿射变换复核。

本轮受损建筑共92157像素，按真实0.5米尺度得到23039.25平方米；这在参考25479.25平方米的容差内。该值仅是诊断，不回填或重计官方分数。道路共22770个受损像素，按0.5米仍为5692.5平方米，与参考的差异不能靠修正尺度消除，还涉及感知结果差异。

摘要和图表从工具证据继承了混合尺度下的面积。比较建筑与道路负担时尤其要避免将它们当成统一校准的量；报告同时保留真实工具产物和独立复核，未编辑原始图表来掩盖错误。


## 源文件完整性

{"passed": true, "checked_files": 78, "changed": []}

原提示排除ignore字段，因此最终JSON未列出附件路径不必然违反原指令；实际工具产物及SHA256另行检查。官方字段得分、文件自洽检查和操作可行性是三个独立判断。

## 官方评估分母

官方全量T5口径：114题、113题可计分，分数0.063864；本轮12例均分0.601。未运行题进入官方分母，因此两个分数不能混用。
