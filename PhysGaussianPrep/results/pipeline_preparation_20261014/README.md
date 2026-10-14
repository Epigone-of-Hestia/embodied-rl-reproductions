# PhysGaussian 前向流程测量方案与实例运行入口

状态：本机插桩、解析器与CPU测试已准备；新GPU执行和跨运行时归因覆盖率尚待实例pilot验证。范围是已训练ficus模型的前向仿真/渲染，不包含3DGS训练、重建或环境安装。

## 需要回答的问题

先把完整流程的各阶段时间、GPU工作、等待、传输和输出分清，再决定优化位置。不能把单帧CUDA算子占比当成完整流程占比，也不能用不同进程的中位数相减拼预算。

## 阶段与统计项目

| 范围 | 阶段 | 记录与边界 |
|---|---|---|
| 启动 | 包导入、随机种子/驱动初始化、上游导入/Warp/Taichi初始化 | 全新进程，现有编译/驱动缓存保留；不是强制清空缓存的冷编译 |
| 启动 | 参数/输出目录、配置解码、模型加载 | 模型文件读入和模型张量创建；安装、下载、资产哈希预检另列，不塞入帧时延 |
| 启动 | 高斯预处理、粒子填充、体积/协方差、求解器/材料/边界、相机基、时间参数 | 每个官方语句按固定SHA256/AST锚点分区，不改上游源码 |
| 首次调用 | Warp模块首次load及实际build_cuda调用 | 子区间，不重复加到父阶段；首次load可能是缓存加载，不能全部叫JIT编译 |
| 每帧 | 相机与rasterizer配置、400次MPM子步 | GPU kernel名称另按P2G/G2P/本构/网格等累计；CPU提交时间与GPU执行时间分开 |
| 每帧 | MPM依赖等待、cov/R导出、导出依赖等待 | Warp与Torch不同流；导出后的额外Warp kernel必须完成后才能供Torch读取 |
| 每帧 | 坐标/协方差变换、SH颜色、rasterizer | 不能把固定renderer的单独基准代替这几个阶段 |
| 每帧 | 图像D2H、CPU颜色/尺寸处理、PNG输出 | 有/无I/O对照；视频和PLY/H5输出未启用，不宣称覆盖这两条可选支路 |
| 每帧 | 帧末等待、阶段外开销 | 记录总帧壁钟、阶段和、区间并集、重叠和未归因时间；异常不自动填零 |

## 三层测量不能混算

1. async：仅保留帧边界和必要跨流依赖。host阶段是CPU代码/提交/阻塞的经过时间，不等于GPU算子执行时间。13个根阶段与“阶段外时间”对齐总帧时间；嵌套的JIT/等待不重复加。
2. isolated：每个阶段结束再等待设备完成，得到已完成阶段的辅助归因时延。它改变调度，必须与async同输入对照并报告扰动；不能把它的百分比当生产路径比例。
3. trace：用CPU阶段标签与CUPTI correlation/External id关联CUDA活动，不按GPU开始时刻猜它属于哪个CPU阶段。输出GPU活动总和、活动并集、重叠、各阶段工作、传输字节、runtime API主机时长与kernel列表。host、GPU、API等待存在重叠，不能相加成100%。

无法关联的GPU活动保留为UNATTRIBUTED。覆盖率不足99%时pilot失败，不允许宣称完整GPU阶段预算，也不允许直接启动正式批次。旧trace因没有阶段/帧标签，在本机负向验证中正确返回INCOMPLETE_ATTRIBUTION。

启动主机预算同样记录根阶段、区间并集和阶段外时间；进程寿命另列，包含解释器及退出等额外成本。startup CUDA trace从包导入和驱动初始化之后开始，这两个引导阶段只有主机计时；99%覆盖率仅针对已记录的GPU活动，不能称覆盖整个冷启动GPU工作。普通帧按同一批帧的阶段累计/帧累计计算闭合的主机占比，另输出同variant、I/O、trial的isolated/async慢化比，不混合独立中位数。

## 运行矩阵与验收

固定同一源码/gitlink、8个模型资产SHA256、171553粒子、50³网格、400子步、800×800、seed42与Taichi4GB。默认扩展目标CC7.5；若抢到不同架构卡，先核对并重编译扩展、更新计划，再重新pilot，不能照搬旧二进制。

- pilot：original/diagnostics-off × async/isolated × 有/无I/O，共8个新进程；各3帧、1帧预热。其中一条带startup及帧索引1的trace。任何进程、归因、host闭合或质量失败即停止，先修正。
- formal：同样8配置，各5独立进程，每次5帧预热+20测量，交替运行顺序。主统计为进程均值中位数；合并帧P95只是演进状态的描述分布。
- trace：原始与关闭诊断两条125帧轨迹，记录startup及帧索引5/64/124（第6/65/125帧）。profile帧不进入普通时延统计。
- 质量：初态逐数组身份一致；初末态11数组/末图有限；x/v/F/图像门槛沿用上一阶段，应力/C误差单列复核，不称逐位/物理真值等价。
- 闭合：阶段重叠≤1e-5ms、阶段外主机时间≤1%（超过必须解释并修正），GPU归因≥99%。另审阅隔离同步的慢化比例，不隐去插桩成本。

代码/计划/输入锁变化后，旧pilot回执失效。正式/trace入口要求同版本PASS_PILOT_ACCOUNTING_AND_QUALITY；这个回执只能由实例pilot的实际输出生成，CPU检查不能替代。

## 上实例前的恢复

本机准备包不含GPU环境、上游完整checkout或约377MiB官方模型。上轮已清理源码/模型，但原实例的独立环境保留。需恢复准备包、固定源码和官方模型；新实例没有该环境时须另行安装，不能把脚本指向base。

源码：使用scripts/fetch_source.sh，已有目录只核对而不覆盖。若网络报证书/下载错误，使用平台官方网络加速与可信CA或传输已验证源码，不关闭TLS。

旧环境的diff-gaussian-rasterization和simple-knn是editable安装，其源码目录和.so已随上轮任务目录删除。prepare_pipeline_cloud.sh先恢复固定源码，再只重建这两个CUDA扩展（no-deps，目标取计划CC，默认2编译并行），之后GPU预检；不会重建整个环境。编译属于部署恢复，单独存日志，不计入算法启动或帧时延。

用户已选择模型等实例可用后在云端下载，不在本机暂存。先尝试`python scripts/fetch_model.py --download`并核对既有身份锁；云端直连Drive此前超时，若仍失败，停在资产恢复步骤再决定可信传输方案，不能使用不同模型替代。

若取得此前官方ZIP但尚未解压，可运行`python scripts/ingest_verified_model.py /root/autodl-tmp/ficus_whitebg-trained.zip`；检查ZIP身份、CRC、路径及所有8资产散列，不自动删除ZIP。下载/恢复等待单独计入部署准备，不算入算法帧时延。

```bash
cd /root/autodl-tmp/PhysGaussianPrep
source /root/miniconda3/etc/profile.d/conda.sh
conda activate /root/autodl-tmp/conda-envs/physgaussian
python scripts/make_manifest.py --verify
bash scripts/prepare_pipeline_cloud.sh
python scripts/run_pipeline_suite.py --campaign pilot --run-id pipeline-pilot-001
python scripts/analyze_pipeline.py runtime/runs/pipeline-pilot-001
# 只有analysis.json为PASS，下面才会获准执行。
python scripts/run_pipeline_suite.py --campaign formal --run-id pipeline-formal-001 --accepted-pilot runtime/runs/pipeline-pilot-001/analysis.json
python scripts/analyze_pipeline.py runtime/runs/pipeline-formal-001
python scripts/run_pipeline_suite.py --campaign trace --run-id pipeline-trace-001 --accepted-pilot runtime/runs/pipeline-pilot-001/analysis.json
python scripts/analyze_pipeline.py runtime/runs/pipeline-trace-001
```

每次新run-id，禁止覆盖结果。脚本绝不自动关机：用户反馈关机后难以抢回空闲GPU，测量期间的关机/释放需先取得当次确认。原始NPZ/trace留云端直到质量/归因核验、价值证据导出和Git远程核验完成；不要像上一轮那样在仍需补采完整流程时提前清理输入。

CPU准备验证：`python scripts/validate_local.py`（本机不安装Torch/Warp），随后`python scripts/validate_pipeline_local.py`检查已审计的固定源码。依据：[固定PhysGaussian主脚本](https://github.com/XPandora/PhysGaussian/blob/8339ed6aa2cd5d50e1001a254a3d95aea678a956/gs_simulation.py)、本仓库既有原始Chrome trace与`config/pipeline_plan.json`。
