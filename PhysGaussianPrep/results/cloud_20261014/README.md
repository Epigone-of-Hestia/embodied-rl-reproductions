# 2026-10-14：RTX 2080 Ti 云端配置与首次 GPU 验收

已完成独立环境、两项 CUDA 扩展编译、官方 ficus 三帧功能检查和计时入口验收。阶段证据不包含完整论文训练、长期稳定性测试、主动算法改动、正式无 I/O 端到端基准或 FPGA/ASIC 结果。

## 实际环境

| 项目 | 实测/安装结果 |
|---|---|
| GPU | NVIDIA GeForce RTX 2080 Ti，11264 MiB，计算能力 7.5 |
| 驱动 | 595.71.05 |
| 系统/CPU架构 | Ubuntu 20.04.5 LTS / x86_64 |
| CPU/内存 | 实例登录页显示 12 核 / 40 GB |
| 项目 Python | 3.9.25；镜像 base Python 3.8 保留 |
| Torch / torchvision | 2.0.0+cu118 / 0.15.1+cu118 |
| CUDA 编译器 | nvcc 11.8.89；扩展编译目标 sm_75 |
| GCC | 9.4.0 |
| Warp / Taichi / NumPy | 0.10.1 / 1.5.0 / 1.24.1 |
| cuDNN | Torch 检测为 8700，即 8.7.0 |
| 数据盘 | 50 GB；代码、模型、Conda 环境和下载缓存均在数据盘 |

详细版本见 `environment/preflight.json`、`pip-freeze.txt` 和 `conda-explicit.txt`。Warp 自带二进制报告其 CUDA Toolkit 为 11.5；这是该 wheel 的构建版本，与 nvcc 11.8 和 Torch cu118 是不同字段，不需要把它们改成同一字符串。

服务器准备包位置：`/root/autodl-tmp/PhysGaussianPrep`。环境位置：`/root/autodl-tmp/conda-envs/physgaussian`。安全认证方式另由用户管理，本仓库不保存口令/私钥。

```bash
source /root/miniconda3/etc/profile.d/conda.sh
conda activate /root/autodl-tmp/conda-envs/physgaussian
cd /root/autodl-tmp/PhysGaussianPrep
export TORCH_CUDA_ARCH_LIST=7.5
```

## 源码和资产

上游主 commit 和 4 个 gitlink 仍与 `config/source_lock.json` 一致，未改动官方算法源码。原准备包 manifest 在部署前通过；本阶段只增强准备包 `gpu_entry.py` 的渲染和最终状态有限性检查。

官方模型 ZIP 从已核对的 Google Drive ID `1zic8PNxUsYESyrVZ8Ywy-FxpmQ01PGpe` 下载，因服务器连接超时，改用本机临时下载后 SCP 上传。ZIP SHA256：`18b46f94f03eb915b6839d9c9a7cc0d8695fcd2707240e452c82dcf1c958e557`。两端字节一致，ZIP CRC 和提取路径检查通过。官方没有提供发布者 SHA256；此为本次观察到的身份散列。逐文件散列见 `assets/asset_manifest.json`，大型模型/训练 checkpoint 不在 Git 中。

程序选择 `iteration_60000/point_cloud.ply`（最高迭代目录）。运行时按原配置剔除低 opacity 高斯后参与仿真的粒子数为 171553。仅把帧数缩短为 3；网格 50、substep_dt=1e-4、frame_dt=0.04，每帧 400 子步，材料 jelly。Taichi 分配参数显式从原 8 GB 改为 4 GB，此变化在每次 run.json 中记录。

## 通过的检查

- GPU preflight：Torch GPU 运算、Warp CUDA 可用性、Taichi CUDA 后端、两个已编译扩展导入通过；无错误。
- 服务器 Python 3.9 的 18 项 CPU 工具测试通过。
- `smoke-2080ti-001`：退出码 0，3 帧 800×800；3 次渲染输出与输入均有限，最终位置、速度、形变矩阵、协方差、质量均有限。
- 第一帧人工查看：白背景的盆栽 ficus 正常呈现，非空白/全黑图。其余帧与状态证据在 runs 中。此为功能验收，不等于论文精度复现。
- 设备级 nvidia-smi 每 500 ms 采样，1304 条样本中最高 5298 MiB（约 5.17 GiB）；覆盖安装后的预检及三组运行。粗采样可能漏掉短峰值，且是整张卡的占用，不能称为所有场景最低显存。

## 初步计时结果与边界

| 测量 | 样本/预热 | 中位数 | P95 |
|---|---:|---:|---:|
| 第一模拟帧固定输入的 rasterizer forward | 5 次预热，20 次重复 | 1.270756 ms | 1.322813 ms |
| 随状态演进的 MPM p2g2p 同步主机调用，排除首调用 | 1199 子步 | 1.173179 ms | 1.527555 ms |

P95 用 nearest-rank。MPM 首调用 6.446816 ms；诊断样本来自同一演进轨迹，不是同一输入的 1199 次独立重复。渲染结果不含相机/颜色前处理和前置 MPM。每次调用的同步会扰动调度；不是逐 kernel CUDA event 或无 I/O 端到端数字。官方每帧 400 子步，提示 MPM 应继续优先 profiling，但不能直接把这些中位数相乘当作正式总帧时延。

smoke 冷进程总时间 48.083 s，其中日志记录首次 `mpm_utils` JIT 约 39.862 s。这不是稳态帧时延。Torch 记录的峰值分配 403852800 字节，远小于设备采样峰值；其统计不包含全部 Warp/Taichi 及驱动分配。

下一步：保留无插桩基线，分离写图和 CPU 拷贝，在固定初始状态下重复相同轨迹，做稳定预热和小/中/大负载；再使用 Nsight 细分 MPM 本构/P2G/G2P 等实际 kernel。得到占比后选择一个主动改动，统一质量误差与端到端时间评估。

## 实际遇到的问题与处理

1. 首次 SSH 登录在认证前后连接关闭，重试密码认证后成功；无凭据写入文件。
2. 沙箱内主机名解析失败，经授权的网络执行成功。
3. 云端直连 GitHub 超时；使用 AutoDL 官方 `/etc/network_turbo` 配置，并保留 TLS 验证。GLM 完整历史下载 EOF，改为固定提交的 shallow 子模块获取，最终 gitlink 检查通过。
4. PyTorch 官方源下载普通依赖较慢：已完成的 CUDA wheel 使用缓存以 no-deps 安装，再由 HTTPS 镜像补齐依赖；最终 pip check 通过。
5. 自动权限审查曾超时，SSH 连接随后重置。nohup 后台安装继续；重连后确认实际状态。
6. 服务器到 Google Drive/Drive usercontent 连接超时；本机 Python 默认可信 CA 可下载，上传后比较 SHA256。未关闭 TLS 校验。
7. GPU 监控日志首行是 nohup 提示；统计时按时间戳筛选有效 CSV 行，未把该提示当表头。

本阶段原始证据保留在 environment、deploy、runs；无官方大模型、缓存和密钥。服务器环境与官方模型仍用于下一步已计划的基线实验，不是 Git 归档资产。本机临时准备目录与下载件按远程核验完成后清理。
