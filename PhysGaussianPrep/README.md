# PhysGaussian：MPM + 3DGS 云 GPU 复现准备包

阶段更新（2026-10-14）：**RTX 2080 Ti 独立环境和官方三帧 GPU 功能验收已通过**，并运行了固定输入渲染计时和同步 MPM 诊断。详细版本、命令、数值和证据边界见 [云端阶段记录](results/cloud_20261014/README.md)。正式无 I/O 端到端基线、主动改动和论文级完整复现仍未完成。

## 已准备什么

- 固定 PhysGaussian 和必需子模块的完整 SHA；核对 6 个官方小文件及模型下载 ID。
- CPU 标准库参考算例：二次 B-spline 的 27 点插值、PIC P2G/G2P、协方差变换、前向透明度混合。不是完整 MPM/APIC 求解器或 3DGS rasterizer。
- 18 个 CPU 单元测试（详见实际日志），覆盖数值性质、异常输入、ZIP 路径安全、计时同步顺序及配置边界。
- 云端下载、独立环境安装、预检、三帧功能检查、阶段诊断及固定状态渲染计时入口。
- 轻量测试证据和 SHA256 manifest；不归档论文、模型、上游完整源码、密码或令牌。

## 选定环境与资源边界

用户候选为 AutoDL RTX 3080 Ti 12 GB、10 核 CPU、30 GB RAM、30 GB 系统盘和 50 GB 数据盘。实例暂时不能开机，尚未连接。

优先选择 CUDA 11.8 开发镜像（有 nvcc）；Ubuntu 20.04 或 22.04 均可。预装 Python 3.8 没关系，项目独立环境使用 Python 3.9。Python/PyTorch/CUDA 不要求与镜像默认环境完全相同，但必须检查实际环境。GPU 是 Ampere / sm_86。

项目环境：Torch 2.0.0+cu118、torchvision 0.15.1+cu118、Warp 0.10.1、Taichi 1.5.0、NumPy 1.24.1；其余依赖读取固定上游 requirements。Ubuntu 20.04 可用 GCC 9，22.04 可用 GCC 11，不强制升级系统编译器。不要修改宿主驱动。

这些是旧研究依赖，隔离使用，不作为公网服务环境。3080 Ti 的 12 GB 尚未验收：上游 Taichi 参数是 8 GB，Torch/Warp 也需显存。不能承诺默认完整场景一定能跑。程序允许显式记录 `--taichi-gb` 分配参数调整；这不是降低实际物理场景内存需求的保证。

## 云端恢复与执行

等待用户明确说实例已启动后再连接，不轮询、不自动开机。只在云端执行下列安装/下载/运行命令。仓库私有，使用已有的安全认证，不把 token 放入 URL、脚本或日志。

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
- `config/experiment_template.json` 的 A/B/C 正式指标保持 null。后续 GPU 阶段要预热到稳定、重复相同初态的轨迹，单独建立无写图的组合基线，记录中位数/P95、粒子/网格/分辨率和整个进程显存，再通过 Nsight（需平台权限）细分 kernel。

2026-10-14 已在 RTX 2080 Ti 上运行 smoke、diagnostic 和 fixed-render 三种入口；添加渲染输入/输出和最终 MPM 状态的有限性检查。诊断计时不代替上述正式端到端实验。

## 本机验证与证据

```bash
python scripts/validate_local.py
python scripts/preflight.py --output results/cpu_preflight.json
python scripts/make_manifest.py
python scripts/make_manifest.py --verify
```

本次本机 Python 3.12 只用于标准库准备工具，既不代表官方支持 Python 3.12，也没有安装 Torch/CUDA/模型。上游小文件审计可运行 `python scripts/audit_upstream.py`（需要已认证 gh；只读公开上游）。测试结果在 `results/`。

## 下一阶段验收和失败记录

顺序：恢复并验 manifest → 环境预检 → 编译扩展 → 官方三帧 smoke → 检查画面/状态/内存 → 完整功能基线 → 计时与 Nsight → 选择一个热点主动改动 → 同输入同精度比较误差、速度和存储 → 归档。

不能用 CPU PIC toy、随机图或短时启动替代论文级复现。已有本阶段 GPU 诊断耗时，但尚无论文物理精度、图像 PSNR、正式端到端性能、硬件面积或加速比。后续每个失败记录命令、版本、run-id、完整错误、原因假设与修复，未知指标保持 null。

本机已知失败：Git HTTPS 的 Schannel 报不可信根证书，OpenSSL 报自签名证书链；未关闭 TLS。GitHub CLI 使用现有认证可访问，必要时通过 Git Data API 发布与本机一致的 Git 对象并核验远程。此为传输替代，不省略 commit/tree/manifest 核验。

## 归档和清理规则

私有总仓库为 `Epigone-of-Hestia/embodied-rl-reproductions`。只暂存 `PhysGaussianPrep/`，不得加入其他项目或旧 CrossLoco 的删除。推送/发布后验证远程分支 SHA、完整树、manifest 及每个文件散列，再删除本机本阶段目录。不得提交清理造成的 D 状态。正式 PDF、笔记、算法报告、管理日志保留。

后续 GPU runtime 里的模型、大日志、上游源码不要直接提交。只整理有价值的轻量配置、代码改动和结果证据后更新 manifest，再归档；执行任何服务器删除前确认结果同步、无运行任务。本轮没有服务器连接或服务器清理。

来源：[PhysGaussian](https://github.com/XPandora/PhysGaussian/tree/8339ed6aa2cd5d50e1001a254a3d95aea678a956)、[PyTorch 安装版本](https://pytorch.org/get-started/previous-versions/#v200)、[CUDA 11.8 平台支持](https://docs.nvidia.com/cuda/archive/11.8.0/cuda-installation-guide-linux/)。
