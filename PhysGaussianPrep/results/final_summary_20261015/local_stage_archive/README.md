# MPM 与 3DGS 首批复现

## 最终实验总结和组内汇报入口

- [最终实验总结](PhysGaussian_最终实验总结_20261015.md)：整合三份阶段报告，讲清流程、主机与GPU分账、已验证结论/边界、算子与硬件优化路线、六页组会提纲，附三张新图。
- [汇报资料包](PhysGaussian_最终实验总结_汇报资料包_20261015.zip)：7项/369513字节，含总结、三图、计算来源、核对回执及绘图代码；逐项回读匹配，不含模型或原始NPZ。[核对回执](PhysGaussian_最终实验总结_配图_20261015/核对回执.json)。新总结本次仅保存在本机，未自动上传外部平台。
- 三份原始报告保持不改供追溯。统计区分旧节点、完整流程批次A和后续验证批次B；主机壁钟与GPU活动不能拼接百分比，预算和后续计划与实测分开。

## 实例释放前全量数据保全（2026-10-15 已完成）

用户已于2026-10-15确认实例释放；以下云端在线/保留描述均为释放前历史。正式本机成果不受影响：优先阅读[完整流程开销与长轨迹报告](PhysGaussian_完整流程开销报告_20261015.md)，再读[后续开销与质量验证报告](PhysGaussian_后续验证_20261015/报告.md)。需要恢复大数据时使用已核验的GitHub Release，不重连旧SSH地址。

- [私有GitHub Release及恢复入口](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/releases/tag/physgaussian-cloud-preservation-20261015)：9466文件/18571638750字节，压缩9卷/8761594509字节，共17附件。含363份NPZ、正式15组P2G冻结输入及参考输出、质量快照、64³现场、此前/本轮结果、模型和源码。
- 载荷服务器直传GitHub、未落本机。AutoDL回读约40KB/s，经用户批准改为一次15分钟上限标准Linux Actions；[核验成功](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/actions/runs/38705241623)，实际约4分54秒，全部分卷及9466文件完整回读通过，不使用Actions大文件附件或持久缓存。
- [Git清单/恢复/回执](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/tree/fa5894176cd1d4d8333a8904cfb0929cf6c810d2/PhysGaussianPrep/results/release_backup_20261015)。回执SHA256 `f6f536312b95481069b16a0f30b5ff96bd9fc9de1509435e357583cd80dd2ca7`；[本机独立复核](云端备份工具_20261015/independent_audit.json)仅查元数据和小回执，17附件/私有权限/散列/Git回执/Actions成功均通过，载荷下载0。
- 新服务器下载Release**全部9卷**及MANIFEST/PARTS/RESTORE/回执，Python3.9+恢复到新空目录。`git clone`不含附件。完整Conda目录和下载缓存未打包，精确环境导出及editable源码已保存；新GPU需重编扩展、preflight及新tag/pilot，不保证跨GPU直接运行。
- 本项目释放前数据已保全，实例由用户自行释放。助手没有关机/重启/释放/删除云端原件；16:38现场GPU0%/0MiB、无计算进程。下文“仅留云端”为实验交付时历史状态，已由本节补齐。

## 后续四项验证结果

2026-10-15后续批次已完成测量扰动、同节点多时刻质量、P2G固定入口恢复重放及规模试跑/重复。主队列98进程97成功1失败，另1个保护诊断；64³固定时间步数值发散/越界已定位，不混入成功性能曲线。此处是11:30新增任务的结果，以下早上50进程是上一轮。

- [中文报告与四图](PhysGaussian_后续验证_20261015/报告.md)、[统计摘要](PhysGaussian_后续验证_20261015/summary.json)、[量化验收协议](PhysGaussian_后续验证_20261015/protocol.json)。
- 全粒子50³/800²含输出平均389.742ms/帧，MPM及等待占91.83%。400²为376.560ms；25%/50%粒子是负载变化，不称同质量优化。P2G代表GPU活动66.16%/70.22%，不当作壁钟份额或硬件瓶颈机制证明。
- 10条125帧、六时间点质量门槛通过；原版内部末态应力相对L2中位4.6037%，跨组4.5947%；C第96帧相对差高于末态，需看绝对误差及完整分布。P2G5进程×3入口、22数组/19字段逐次恢复检查通过；事件区间不等于纯kernel忙时。
- 本机与云端50项CPU测试、56个Python文件AST与8份Bash语法检查通过，Python文件哈希一致。CPU/静态检查不代替GPU结果。
- [固定Git存档](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/tree/c707e004e79a8d60cbd899053944c72b806c7872/PhysGaussianPrep/results/followup_20261015)：commit`c707e004e79a8d60cbd899053944c72b806c7872`、tree`2e0119385d19e05403890ffd6299d8b52fac04bc`；778文件全验证，379既有immutable blob证据复用、399新文件回读。TLS超时用仅GET重试恢复，未绕过证书校验，未force。
- [正式恢复ZIP](PhysGaussian_后续验证与证据_20261015.zip)：19379215字节、778项独立回读匹配，SHA256`8b27604d9302c71fb1b1818ea1fa8afd98c51068d6e2a3d2461c7ff497a01c27`。远程/恢复包/云端镜像/传输及本机清理JSON回执随本目录保留，不含模型、环境和完整NPZ。
- 双核验后已删除两个本机临时副本，共1940文件/278289862字节，Remaining均False；正式报告/图/摘要/协议/ZIP/回执保留。父Git与其他项目不动，清理D不提交。云端778文件轻量镜像核验通过，runtime输入/raw/环境未覆盖或删除。
- GPU测量和诊断已结束，服务器仍开机；云端模型/完整源码/NPZ/raw和独立环境保留，不自动关机、重启、释放或清理。

早上完整流程阶段（历史）：2026-10-15 新实例已完成完整流程归因修复、8组验收、40次正式测量和两条125帧长轨迹，分析失败项均为零。服务器仍开机，云端输入和原始结果保留，未关机或清理。旧阶段的关机/清理仅为历史记录，不能作为本轮授权。

## 最新完整流程结果

- [完整流程开销与长轨迹报告](PhysGaussian_完整流程开销报告_20261015.md)：主机13阶段及启动分账、10段原始CUPTI记录、传输审计和误差边界。
- 关闭诊断后async无I/O375.986ms、含I/O395.976ms；配对加速比中位数分别1.314×、1.298×。MPM调用加后继等待占同批帧壁钟91.95%；代表帧MPM占GPU活动98.46%–98.59%，P2G占72.25%–74.41%，两种分母不能混算。
- 10段已记录GPU活动均100%归因、无丢记录；125帧位置最大差2.337e-5、图像PSNR75.941dB，通过预声明工程门槛。应力相对L2差4.584%，不称完全物理一致。
- 原始NPZ、模型、上游源码和完整日志保留云端；轻量代码/结果按既定Git核验归档。关机、重启、释放均须用户当次明确指令，不自动执行。
- [固定Git归档](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/tree/016390323960149e46bf752f89bee937415f6d00/PhysGaussianPrep)：commit `016390323960149e46bf752f89bee937415f6d00`，tree `3658c97c2c89735ce375f1a1793d4194039f0194`；381文件核验，213个immutable blob复用既有证据、168变化文件回读。详见`PhysGaussian_完整流程_远程核验回执_0163903.json`。
- [正式恢复ZIP](PhysGaussian_完整流程测量与证据_20261015.zip)：9248404字节，内部根目录`PhysGaussianPrep/`，381文件逐项核验，SHA256 `198894297e5194865b0361f1a0429de8f987d956eb795a44d5b5eacefc1fd982`；不含runtime、模型或GPU环境。完整统计摘要、传输字节审计、40项CPU测试及恢复包核验JSON亦保留本机。

## 完整流程测量准备历史快照

2026-10-14 20:34：本机准备完成，35项CPU测试、固定官方源码两种I/O插桩模式、Bash语法及manifest通过；新GPU执行尚待pilot，不存在本轮阶段占比结果。

- [插桩阶段与统计方案](PhysGaussian_完整流程插桩与统计方案_20261014.md)：启动/每帧13阶段，async/isolated/trace三层、闭合/归因/质量门槛、云端命令与边界。
- [直接上传恢复ZIP](PhysGaussian_流程测量准备包_20261014.zip)：4180192字节，226文件与已核验Git内容逐项匹配，SHA256 `9a2f80793d5d3251207b705f397e969bd76e7560bf397375b55c63f365aaf681`。不含模型、完整上游或GPU环境。
- [最新私有代码归档](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/tree/6951310e81a129ba531444448a99e5d91f941f44/PhysGaussianPrep)：commit `6951310e81a129ba531444448a99e5d91f941f44`，tree `27b51f548b8c5bab08a5d6beeb285e1a9284cb54`。226文件核验，221个相同immutable blob复用证据、5变更回读。
- [静态插桩验证](流程插桩本机验证_20261014.json)、[CPU测试记录](流程插桩CPU测试_20261014.log)、远程核验及清理回执均保留。临时checkout248文件/9985923字节已删除，无失败；不要提交D。
- 官方模型按用户选择只在实例可用后云端下载。旧两项CUDA扩展是editable安装，其.so随旧任务删除，恢复脚本取回源码后只重建这两项再预检；不重装整个独立环境。
- 测量脚本不自动关机；测量仍待补采时保留云端输入/证据，关机/释放须当次确认。pilot8配置通过后才进入formal40进程与两条125帧trace。

恢复ZIP上传数据盘后解压，其顶层目录为PhysGaussianPrep。进入目录，激活保留环境、验manifest，云端下载并核对官方模型，再按方案执行prepare_pipeline_cloud.sh及pilot/analyze；不自行开机或轮询。不同GPU架构须先核对计划及重建目标。完整源码及模型下载/编译等待属于部署成本，不纳入算法帧时延。

## 正式基线与优化阶段

- [本机实验报告](PhysGaussian_基线与优化报告_20261014.md)：方法、时延、质量门槛、应力误差、原始重复波动、跨流修正和硬件方向。
- [私有GitHub代码与证据](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/tree/882ebeabb4fe84099675232b22153afc4b5cb2a4/PhysGaussianPrep/results/baseline_20261014)。commit `882ebeabb4fe84099675232b22153afc4b5cb2a4`，canonical tree `6666277ab5a8cf541cf3dc5868231b40083e2f69`。
- 214个文件与远程内容/manifest匹配：52个未变immutable blob复用已验证证据，162个变化文件重新下载比对；manifest覆盖213文件（不含自身）。云端同步同一Git快照也通过manifest检查。
- 正式A/C各5进程，每次5帧预热、20帧测量；B复用同一冻结输入，每进程5次预热、100次测量，共5进程。初始粒子数组完全一致。
- C约489.97→352.31ms，配对加速比中位1.391×；A约473.47→341.97ms，1.388×；B固定rasterizer约1.296ms。P2G占单帧CUDA活动耗时73.14%，不是整帧壁钟占比。
- 官方完整125帧：末态位置最大差3.326e-5、末帧图像PSNR79.966dB，通过预声明工程门槛。应力相对L2约4.55%，原实现重复约4.57%；不能称物理结果完全一致。
- 54个GPU独立进程退出0，包含被替代的初版组合对照；最终C/I/O、profile、long采用002版本。24项CPU测试在本机与服务器通过。500ms设备采样2763条，峰值5300MiB，非精确短时峰值。
- 核验回执：`PhysGaussian_基线_远程核验回执_882ebeab.json`。本机229文件、22433964字节；云端任务2651文件、5470792810字节已清理。大模型及原始浮点快照未入Git；有身份散列，可按固定输入重跑但不保证逐位相同。正式论文/报告不动，删除D未提交。
- 清理回执：`基线阶段本机清理回执_20261014.json`、`基线阶段云端清理回执_20261014.json`；另移除云端精确任务传输TAR/回执。独立环境保留，`/usr/bin/shutdown`返回0，随后SSH被远程关闭；没有释放实例，控制台计费状态未读取。
- 下一次由用户开机后，恢复最新准备包→验manifest→激活完整前缀环境→恢复官方源码/模型→核对source/assets。先在同次运行内补齐冷启动/稳态阶段、CPU提交/等待、GPU活动、数据拷贝和I/O，并解释重叠与未归因时间；再选固定输入算子微基准及原型。当前基准未包含3DGS训练/重建。不要把已有环境当作全新环境重装。

## 环境验收阶段与历史恢复入口（2026-10-14）

- [GPU阶段记录与原始证据](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/tree/d6b2e59a7fee0da77e66a2b91b6da4befc85990d/PhysGaussianPrep/results/cloud_20261014)。完整 commit：`d6b2e59a7fee0da77e66a2b91b6da4befc85990d`；canonical tree：`1c5da9d77a6e5fdc365d9b1d50bd7650e6925331`。
- 已核对远程分支、真实 Git commit.tree、57 个文件内容与 manifest；第一次完整回读，最终小修提交复用 55 个相同 immutable blob 的验证证据，并回读 2 个变化文件。
- 实际卡是 RTX 2080 Ti 11 GB，非普通 2080。项目环境 Python 3.9.25 / Torch 2.0.0+cu118 / CUDA Toolkit 11.8 / GCC 9.4 / Warp 0.10.1 / Taichi 1.5.0，目标 sm_75，GPU preflight 通过。
- 官方 ficus 171553 粒子、网格 50、每帧 400 子步，三帧 800×800 正常；输入/输出及最终粒子状态无 NaN/Inf。Taichi 分配参数为 4 GB，修改已记录，未改官方算法源码。
- 固定输入渲染：5 次预热、20 次测量，中位数 1.270756 ms、P95 1.322813 ms。MPM 同步诊断排除首调用后 1199 子步，中位数 1.173179 ms、P95 1.527555 ms；来自演进状态且有同步扰动，不是正式帧时延。
- 设备显存每 500 ms 采样最高 5298 MiB，约 5.17 GiB；粗采样可能漏短峰值，不是最低显存承诺。首帧已人工查看，原始图像保存在私有 GitHub。
- 本机核验回执：`PhysGaussian_GPU_远程核验回执_d6b2e59.json`；清理回执：`GPU阶段清理回执_20261014.json`。本阶段临时 checkout 和下载目录共 191 文件、401425143 字节已删除，未提交删除 D；原论文/笔记/算法报告不动。
- 云端：`/root/autodl-tmp/PhysGaussianPrep`，环境 `/root/autodl-tmp/conda-envs/physgaussian`。已同步最新归档版本并验 manifest，Pip/Conda 下载缓存及重复 ZIP/TAR 清理完毕，保留运行环境、源码和解压官方模型供下一步正式基线使用；数据盘约剩 44 GB。实例仍开机，无当前 GPU 任务。

```bash
source /root/miniconda3/etc/profile.d/conda.sh
conda activate /root/autodl-tmp/conda-envs/physgaussian
cd /root/autodl-tmp/PhysGaussianPrep
export TORCH_CUDA_ARCH_LIST=7.5
```

再次运行须使用新 run-id，原结果目录不覆盖。GitHub 恢复先固定最新 commit 并验 manifest。不要把旧 setup_cloud.sh 的“创建新环境”流程重复套到已有同名环境。

下方 2026-10-12 的归档/清理文字保留为历史记录；当时阻碍后来已解除，当前以本节及 CURRENT_STATUS 为准。

## 当前归档与恢复入口（2026-10-12 15:30）

- 私有仓库：[PhysGaussianPrep 准备包](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/tree/11869008bdb6d6a692fd7910ab90718878cf2b21/PhysGaussianPrep)。
- 完整 commit：`11869008bdb6d6a692fd7910ab90718878cf2b21`；根 tree：`16e9789b91d3c9662eb4e123fa3fb67e0cecc697`。
- 本地 Git commit 已完成。Git HTTPS 因不可信证书链失败，未关闭 TLS；改由已有认证的 GitHub CLI / Git Data API 发布同一 commit，未使用 force 更新。
- 远程 main 与本机 commit 完全一致；23 个远程文件逐一下载比对本机 Git blob，并核对 manifest 中 22 个文件的 SHA256/大小。模型、大型数据、论文和凭据不在提交中。
- 原始核验回执：`PhysGaussianPrep_远程核验回执_1186900.json`。其中 `local_cleanup=NOT_YET_DONE` 是核验时快照；本次确实未完成删除。
- 待清理唯一目录：`D:\ChatGPT工作区\论文下载与阅读\复现记录\PhysGaussianPrep`。已获用户清理授权，但递归删除命令被执行环境策略拒绝，未重试绕过；正式论文/笔记/算法报告未动。
- 若用户手动删除该目录，不要暂存/提交其 D 状态。父 Git 仓库、其他复现项目以及本文件/工作日志/回执都保留。
- 用户说实例开机后再继续；不主动连接、轮询或启动云实例。候选为 AutoDL RTX 3080 Ti 12 GB、10 核、30 GB RAM、30 GB 系统盘、50 GB 数据盘；上机尚未确认。
- 镜像可选 Ubuntu 20.04 + CUDA 11.8 + 预装 Python 3.8，再建 Python 3.9 项目环境；22.04、GCC 11 不是硬性要求。Ubuntu 20.04 可使用兼容的 GCC 9。下方原 3090 配置是最初建议，不是实际租机记录。

云端恢复：在持久化数据盘安全认证后克隆私有仓库，checkout 上述 commit，进入 `PhysGaussianPrep`，先执行 `python scripts/make_manifest.py --verify`，再按仓库 README 的下载→安装→GPU preflight→三帧 smoke 顺序操作。

边界：本轮只下载了 6 个固定版本官方小文件做审计；没有完整 clone、下载模型或运行官方 GPU 程序。计时包装器仅经过静态/CPU 工具测试，不能声称 GPU hook 已验证；正式 A/B/C 指标保持 null。

## 代码与资产

- 主仓库：https://github.com/XPandora/PhysGaussian 。获取时递归初始化其固定版本的子模块，保留提交号；不要直接混用最新版 3DGS。
- 官方 README 给出的环境起点：Python 3.9、PyTorch 2.0.0+cu118、requirements 和两个 CUDA 扩展。实际安装前检查目标机器的驱动、编译器和包兼容性，创建项目独立环境。
- 首个功能场景：官方 ficus 示例，模型目录 `model/ficus_whitebg-trained`，配置 `config/ficus_config.json`。该示例用于验证完整链路；单材料微基准另固定配置。
- 模型入口由官方 README 和 `download_sample_model.sh` 提供；尚未下载、验证完整性或确认实际容量。

官方功能检查命令，供环境和资产齐备后执行：

```text
python gs_simulation.py --model_path ./model/ficus_whitebg-trained/ --output_path output/smoke --config ./config/ficus_config.json --render_img --white_bg
```

该命令会保存图像，不能直接作为纯仿真加渲染的性能数字。

## 插桩入口

已在线核对 `gs_simulation.py`：每帧调用多次 `mpm_solver.p2g2p`，之后导出粒子状态、更新坐标/协方差、计算颜色、调用 rasterizer，随后拷贝到 CPU 并写图。为以上边界分别记录时间。关闭 `--render_img` 并不自动消除所有相机及 rasterizer 设置，因此不能把其总耗时直接当作纯 MPM kernel 时间。

`mpm_solver_warp/mpm_solver_warp.py` 定义 `MPM_Simulator_WARP` 和 `p2g2p`。获取固定提交后核对具体 kernel，再拆出网格清空、本构/应力、P2G、边界/网格更新、G2P 及形变更新；不能仅凭算法名称假定原实现有某个独立 kernel。

3DGS 的细分计时需要进入固定版本的 rasterizer CUDA 源码或使用 GPU profiler；Python 层的一次调用只能得到整体时间。插桩副本与未插桩基线同时保留，确认输出误差和计时扰动。

## 执行顺序

1. 确定复现机器和后续硬件约束；修复代码下载所需的正常证书信任配置，或使用用户已有可信本地副本。不关闭 TLS 验证。
2. 获取官方仓库及子模块，记录各自提交和许可证；获取单场景资产，记录校验和。
3. 创建独立环境，运行官方示例，保存配置、图像和日志，核对结果。
4. 复制测试驱动，分离纯仿真、固定状态渲染及组合路径，单独统计 I/O。先冻结浮点基线，再做性能扫参。
5. 每个配置预热至耗时稳定；从同一初始状态重复轨迹，报告中位数/P95和样本数。不要在同一轨迹中混用不同状态负载，却当作同一输入重复实验。
6. 使用实测占比筛选一个硬件热点；待设备明确后建立资源与带宽预算，再做综合和布局布线。

## 结果记录字段

每次记录源码及子模块提交、资产哈希、配置、机器/GPU/驱动、依赖版本、精度、粒子数/高斯数、网格、时间步和每帧子步数、相机/分辨率、重复和预热次数、时间分布、峰值存储、流量来源、误差指标及日志路径。

硬件记录另包含器件或工艺、工具版本、时钟约束、并行度、位宽、缓存、资源、实现后时序、片外传输和端到端收益。未知字段保持未测，不填零或推测数字。

完整选择依据及验收口径见 `../算法分析/00_复现优先级与首批实验.md`。

## 云 GPU 租机配置（2026-10-12）

用户决定不占用本机计算资源，改用云 GPU。以下是首批 PhysGaussian MPM + 3DGS 前向复现的推荐起点，不是已部署或已实测配置，也不保证覆盖后续全部训练任务。平台尚未指定；未创建实例或产生租赁费用。

| 项目 | 推荐选择 |
|---|---|
| GPU | 1 张 NVIDIA RTX 3090，24 GB 显存，独占整卡；供应情况和价格需在选定平台核实 |
| GPU 架构 | Ampere，CUDA Compute Capability 8.6；3090 的扩展编译目标可设 `TORCH_CUDA_ARCH_LIST=8.6` |
| CPU/容器架构 | x86_64 / amd64，容器平台 `linux/amd64`；本方案不选 ARM64 |
| CPU / RAM | 建议 8 vCPU / 32 GB RAM 起；编译并行度按实际内存限制 |
| 磁盘 | 建议系统盘 30 GB + 可持久化数据盘 100 GB 起；输出逐帧粒子时需另估容量 |
| 系统 | Ubuntu 22.04 LTS |
| 平台预装环境 | Python 3.9、PyTorch 2.0.0、CUDA 11.8，并确认有 nvcc；名字相似不代表版本准确 |
| 可选基础容器 | `nvidia/cuda:11.8.0-devel-ubuntu22.04`；仅是 CUDA 开发基础镜像，需另装 Python 3.9、PyTorch 和项目依赖，不含开箱即用的 SSH/Jupyter 服务 |
| 编译工具 | CUDA Toolkit 11.8（nvcc 11.8）、GCC/G++ 11.x、make、Ninja |
| PyTorch / torchvision | `torch==2.0.0+cu118` / `torchvision==0.15.1+cu118`；使用 PyTorch 官方 cu118 wheel 源 |
| 项目关键依赖 | `warp_lang==0.10.1`、`taichi==1.5.0`、`numpy==1.24.1`、`setuptools==68.0.0`；其余遵循固定源码提交的 requirements |
| cuDNN | 使用上述 PyTorch 安装配套的 cuDNN 8.x；安装后记录真实补丁版本，不手工混装 cuDNN 9 |
| 宿主驱动 | 使用平台维护且支持该卡及 CUDA 11.8 的驱动；本方案按 >=520.61.05 筛选，不要求降级到旧版；容器里不重装宿主驱动 |
| 网络/权限 | SSH；可下载 GitHub 子模块、PyTorch wheel、官方模型（Google Drive）；可安装依赖；profiling 前确认 Nsight 性能计数器权限 |

CPU、RAM、磁盘和显存余量是工程建议，不是官方最低需求。CUDA 11.x 的 minor-version compatibility 另有较低驱动门槛和限制；本方案不依赖该降级兼容路径。`nvidia-smi` 顶部 CUDA Version 不是已安装 Toolkit 版本，分别用 `nvcc --version`、`torch.version.cuda` 验证。驱动显示支持 CUDA 12/13 不代表必须将项目 Toolkit 升级。

项目主程序使用 `ti.init(arch=ti.cuda, device_memory_GB=8.0)`，还同时使用 Torch/Warp；此参数不是整条链路峰值显存测量。优先租单卡做短时验收，不能据此承诺所有配置均可装入 24 GB。

租前优先确认平台有旧版开发镜像或允许自建环境；只有 runtime 的镜像缺少扩展编译所需工具。首次使用较新 GPU 或不同 GPU 型号应重新核验旧版 Warp/Taichi 和 CUDA 扩展，不能沿用 3090 的 `sm_86`。不把本配置直接推广到 SoMA/GWM 的训练环境。

上机验收：记录镜像 digest、源码和子模块 SHA；检查 GPU/驱动、Python、nvcc、Torch CUDA 与关键包；编译两个 3DGS 扩展；确认 Warp/Taichi CUDA 后端；运行官方 ficus，核对图像、NaN 和峰值显存。通过后固定依赖清单，再按本文件的三组实验做 profiling。旧依赖仅用于隔离研究环境，不部署到公网服务或加载不可信模型。

核对来源：

- [PhysGaussian README](https://github.com/XPandora/PhysGaussian#setup) 与 [requirements](https://github.com/XPandora/PhysGaussian/blob/main/requirements.txt)。
- [PyTorch 历史版本安装](https://pytorch.org/get-started/previous-versions/#v200)。
- [NVIDIA CUDA 镜像标签](https://gitlab.com/nvidia/container-images/cuda/-/blob/master/doc/supported-tags.md)。
- [CUDA 11.8 Linux 安装兼容表](https://docs.nvidia.com/cuda/archive/11.8.0/cuda-installation-guide-linux/) 与 [驱动版本表](https://docs.nvidia.com/cuda/archive/11.8.0/cuda-toolkit-release-notes/index.html)。
- [NVIDIA GPU 计算能力](https://developer.nvidia.com/cuda/gpus)、[3090 官方规格](https://www.nvidia.com/en-eu/geforce/graphics-cards/30-series/rtx-3090/)。
