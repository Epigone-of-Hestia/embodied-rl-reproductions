# PhysGaussian：MPM + 3DGS 云 GPU 复现准备包

最新阶段（2026-10-15后续四项）：[开销扰动 多时刻质量 P2G与规模报告](results/followup_20261015/report.zh-CN.md)。40个开销进程、10条125帧质量轨迹、5进程×3入口P2G恢复基准完成；规模7个pilot中64³数值发散/越界失败，另6组各5正式进程完成。主队列98进程97成功1失败，完成5067轨迹帧；另1个保护诊断在子步索引13拦截危险P2G。两代表CUPTI均100%归因、无丢记录。基准389.742ms/帧、MPM及等待91.83%；没有实施新算子或硬件优化。

本轮安全full/minimal帧窗口比0.9911–1.0055，不称零开销；原版组内末态stress相对L2中位4.6037%，跨组4.5947%。C第96帧相对误差高于末态，须同时看绝对误差与多时点。验收规则见`configs/followup_protocol.json`，所有配对、输入清单/哈希、失败和云端raw索引在`results/followup_20261015`。模型与完整NPZ不在本机或Git，云端输入/raw、源码/独立环境保留，禁止自动关机、重启、释放或清理。

以下早上流程和10月14日记录是历史阶段，不能代替上述新增任务。

阶段更新（2026-10-14）：RTX 2080 Ti 独立环境和官方三帧 GPU 功能验收已通过；进一步完成独立进程重复基准、诊断同步开销改动和 CUDA kernel profiling。正式结果与质量边界见 `results/baseline_20261014/README.md`；早期环境/验收见 [云端阶段记录](results/cloud_20261014/README.md)。本阶段是官方 ficus 前向实验，不是完整论文复现。

最新结果（2026-10-15）：[完整流程开销与长轨迹报告](results/pipeline_20261015/README.md)。直接CUPTI归因修复已通过，8组pilot、40次正式进程测量、两条125帧长轨迹均完成且分析无失败；10段启动/代表帧活动100%归因，无丢记录/无效时间戳。关闭诊断后async无I/O375.986ms、含I/O395.976ms；同批帧MPM调用和依赖等待占壁钟91.95%。长轨迹应力相对L2差4.584%，不称完全物理一致。服务器与原始结果保留，不自动关机。

方法与恢复：[测量方案](results/pipeline_preparation_20261014/README.md)。该准备文档的CPU-only状态是10月14日历史快照，不是当前执行状态。当前入口为`run_pipeline_campaign_cloud.sh <新tag>`，先pilot再正式/长轨迹；旧Kineto/ATen marker探针保留作失败记录，不用于正式归因。字节数读取结果中的`transfer_audit.json`：冻结原分析`transfer_bytes`还包含memset，不能把设备清零当数据传输；时长和归因不受此命名修正影响。

## 已准备什么

- 固定 PhysGaussian 和必需子模块的完整 SHA；核对 6 个官方小文件及模型下载 ID。
- CPU 标准库参考算例：二次 B-spline 的 27 点插值、PIC P2G/G2P、协方差变换、前向透明度混合。不是完整 MPM/APIC 求解器或 3DGS rasterizer。
- 50 个 CPU 单元测试（早上40项，新增AST/相机、恢复控制和profile边界10项），覆盖数值性质、异常输入、ZIP路径安全、计时同步顺序、配置边界、受保护AST插桩、区间并集、GPU归因、编号碰撞负向检查和同步扰动配对。CPU模拟不替代真实GPU pilot。
- 云端下载、独立环境安装、预检、三帧功能检查、阶段诊断及固定状态渲染计时入口。
- 轻量测试证据和 SHA256 manifest；不归档论文、模型、上游完整源码、密码或令牌。

## 选定环境与资源边界

实际已连接 AutoDL RTX 2080 Ti，11264 MiB 显存、CC7.5、12 核 CPU、约 40 GB RAM、30 GB 系统盘和 50 GB 数据盘。系统为 Ubuntu 20.04.5；10月15日流程测量节点驱动580.105.08、GCC9.4、nvcc11.8.89；10月14日旧基线驱动595.71.05，两节点结果不得混算。早期3080 Ti只是候选，不能当作本次硬件。

项目独立环境 Python3.9.25，前缀 `/root/autodl-tmp/conda-envs/physgaussian`。不要覆盖 base。实际 GPU 是 Turing / sm_75，扩展编译目标为 `TORCH_CUDA_ARCH_LIST=7.5`。

项目环境：Torch 2.0.0+cu118、torchvision 0.15.1+cu118、Warp 0.10.1、Taichi 1.5.0、NumPy 1.24.1；其余依赖读取固定上游 requirements。Ubuntu 20.04 可用 GCC 9，22.04 可用 GCC 11，不强制升级系统编译器。不要修改宿主驱动。

这些是旧研究依赖，隔离使用，不作为公网服务环境。本次固定 Taichi 分配4GB（上游8GB），未改变粒子数/网格/时间步/材料；Torch/Warp也占显存。2080 Ti通过本场景验收，不意味着默认8GB分配或其他大场景均可运行。

## 云端恢复与执行

只有用户授权并提供已启动实例后再连接，不轮询、不自动开机。只在云端执行下列安装/下载/运行命令。仓库私有，使用已有的安全认证，不把 token 放入 URL、脚本或日志。已有独立环境先激活完整前缀，再恢复代码/模型；不要重复运行会拒绝同名环境的安装脚本。

1. 将本仓库克隆到持久化数据盘（例如 `/root/autodl-tmp/embodied-rl-reproductions`），进入 `PhysGaussianPrep`。恢复时以本机保留的归档回执所记 commit 为准；可用 `git checkout --detach <归档commit>` 固定版本。
2. 先 `python scripts/make_manifest.py --verify`。Shell 脚本必须为 LF；本包属性保留其他文件原始字节以便 SHA256 校验。推荐正常 git clone，不用网页复制脚本。
3. `bash scripts/fetch_source.sh`。只初始化计算必需子模块；SIBR viewer 不用于本轮。simple-knn 来自官方 gitlink 指向的 GitLab，无法访问时停止，不擅自替换非官方镜像。
4. `bash scripts/setup_cloud.sh`。脚本要求全新 `physgaussian` 环境，拒绝覆盖已有同名环境；编译并行默认 2。不使用 sudo、不重装驱动、不关闭 TLS 校验。安装日志可由终端保留；安装失败后检查部分环境，勿盲目重跑或删除。
5. `conda activate physgaussian`，运行 `python scripts/fetch_model.py --download`。仅下载 ficus 单场景，保存在 runtime/assets。官方无 SHA256，首次记录的散列是下载后身份记录，不等于发布者校验。
6. `python scripts/run_cloud.py --mode smoke --frames 3 --run-id smoke-001`。默认保留上游内存分配，只缩短时间长度，不改时间步、网格或材料。需要降低 Taichi 分配时显式加 `--taichi-gb 4`，这是待测试选项，不保证解决 OOM；换新 run-id 保存对照。
7. 检查 console.log、3 帧 PNG、配置、版本、NaN/异常和实际 GPU 内存；进程退出 0 不等于画面/物理正确。先跑过完整官方功能检查，再进行下面的诊断。

若缺少 libGL/libglib 等系统库或 ffmpeg，由云镜像包管理器安装所需系统依赖；当前脚本没有自动提权安装。smoke 不编译视频，不需要 ffmpeg。不在本机安装 GPU 库。

## 性能测试入口与明确限制

```bash
python scripts/run_cloud.py --mode diagnostic --frames 3 --run-id diag-001
python scripts/run_cloud.py --mode fixed-render --frames 1 --run-id render-001
```

- diagnostic：通过包装官方 `p2g2p` 和 `GaussianRasterizer.forward`，测同步后的主机调用耗时，保留每次样本，首调用单列。MPM 数据是随状态演进的子步，不是同一输入的独立重复实验。仍含官方写图流程，不能称为无 I/O 端到端基线。
- fixed-render：先仿真到第一帧，再固定该帧的 rasterizer 参数；5 次预热、20 次重复，检查输出有限性并记录形状。前置仿真不计入渲染计时。仅 forward/no_grad；不是完整相机/投影准备或总帧耗时。
- 同步同时调用 Warp 和 Torch 的设备同步；细粒度同步改变调度。诊断结果不是吞吐优化后的性能，也不是逐 kernel CUDA event 数字。
- `cold_process_wall_seconds` 包含启动、导入、可能的 JIT、I/O 和退出，不能冒充 GPU 帧时延。Torch 峰值统计不覆盖所有 Warp/Taichi 分配。
- `config/experiment_template.json` 保留为未填写模板；已测结果另见 `results/baseline_20261014`，不要把模板null误读为当前未测。

2026-10-14 已在 RTX 2080 Ti 上运行 smoke、diagnostic 和 fixed-render 三种入口；添加渲染输入/输出和最终 MPM 状态的有限性检查。诊断计时不代替上述正式端到端实验。

## 本机验证与证据

```bash
python scripts/validate_local.py
python scripts/preflight.py --output results/cpu_preflight.json
python scripts/make_manifest.py
python scripts/make_manifest.py --verify
```

本机 Python3.12只用于准备、CPU控制逻辑测试及轻量后处理，不代表官方支持该Python版本。本轮使用已有NumPy2.4.4／Matplotlib；未在本机安装GPU依赖、下载模型或执行GPU计算。新增AST测试需要固定官方小源码，可先运行 `python scripts/audit_upstream.py`（已认证gh，只读公开上游，不下载模型），测试会读取`runtime/upstream-reference/gs_simulation.py`；云端也可直接读取已恢复的官方树。测试结果在`results/`。

后续四项的控制器是本次campaign的冻结版本，保留历史run-id依赖，不应原样重跑或覆盖既有目录。新一轮须明确新tag、恢复基准配置及源/资产、重新pilot再冻结身份。若是全新恢复目录，可将已归档的`results/followup_20261015/raw/overhead-1255-v1/external_bare_025_00_config.json`恢复为控制器所读取的`runtime/runs/pipeline-formal-cupti-20261015-001/config.json`；这只是冻结输入配置，不表示旧GPU进程在运行。不要为此重装已有独立环境。

## 下一阶段验收和失败记录

顺序：恢复并验 manifest → 环境预检 → 编译扩展 → 官方三帧 smoke → 检查画面/状态/内存 → 重复无I/O基线 → CUDA profiler → 主动改动 → 同输入同精度比较误差、速度和存储 → 归档。现有GPU基准入口如下（新run-id，禁止覆盖）：

```bash
python scripts/run_benchmark_suite.py --run-id baseline-new
python scripts/run_benchmark_suite.py --run-id profile-new --profile --warmup 5 --measured 1
python scripts/run_benchmark_suite.py --run-id long-new --long-validation --warmup 5 --measured 120
python scripts/analyze_benchmark.py runtime/runs/baseline-new
```

基准每个进程重建同一初态，5帧预热、20帧测量、5个进程；固定渲染另复用同一份输入，5次预热、100次测量、5个进程。主结果是5个进程平均时延的中位数；帧P95只作为演进轨迹分布。AST先核对上游文件SHA256和结构，去除PNG/CPU转换尾段或相机/渲染，未修改上游文件。关闭逐kernel诊断后仍保留帧同步，以及MPM结果和cov/R导出后的Warp→Torch跨流同步。

不能用 CPU PIC toy、随机图或短时启动替代论文级复现。本阶段有软件时延和对原实现的浮点状态/图像误差；它们不等于真实物理精度、完整论文评测、训练结果或硬件面积/加速比。后续每个失败记录命令、版本、run-id、完整错误、原因假设与修复，未知指标保持 null。

本机已知失败：Git HTTPS 的 Schannel 报不可信根证书，OpenSSL 报自签名证书链；未关闭 TLS。GitHub CLI 使用现有认证可访问，必要时通过 Git Data API 发布与本机一致的 Git 对象并核验远程。此为传输替代，不省略 commit/tree/manifest 核验。

## 归档和清理规则

私有总仓库为 `Epigone-of-Hestia/embodied-rl-reproductions`。只暂存 `PhysGaussianPrep/`，不得加入其他项目或旧 CrossLoco 的删除。推送/发布后验证远程分支 SHA、完整树、manifest 及每个文件散列，再删除本机本阶段目录。不得提交清理造成的 D 状态。正式 PDF、笔记、算法报告、管理日志保留。

GPU runtime里的模型、原始浮点快照、上游源码不进Git。只导出配置、代码、误差/时延、日志、代表图像和原始profiler trace；快照大小/SHA256另记录。云端输入和原始结果保留至所有质量/归因复核及价值证据归档完成，不提前清理。关机、重启、释放实例必须取得用户当次明确指令；归档/清理授权不包含这些操作，任何脚本均不得自动关机。独立Conda环境和镜像base保留；清理是否实际完成以工作区回执为准。

来源：[PhysGaussian](https://github.com/XPandora/PhysGaussian/tree/8339ed6aa2cd5d50e1001a254a3d95aea678a956)、[PyTorch 安装版本](https://pytorch.org/get-started/previous-versions/#v200)、[CUDA 11.8 平台支持](https://docs.nvidia.com/cuda/archive/11.8.0/cuda-installation-guide-linux/)。
