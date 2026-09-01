# HIM Reproduction

## 复现目标

本目录用于复现论文 `Hybrid Internal Model: Learning Agile Legged Locomotion with Simulated Robot Response`（ICLR 2024）的核心机制：机器人只使用关节编码器和 IMU 等 proprioception，通过历史观测估计显式速度和隐式稳定 response，再将这个 embedding 输入 locomotion policy。

本复现分阶段进行：

```text
本机 CPU contract
→ 官方 HIMLoco Aliengo smoke
→ HIMEstimator/HIMPPO 最小更新
→ Baseline 与 Full HIM 消融
→ 必要时迁移 Go2
```

不要把本机模块测试或官方 Go2 smoke 误称为论文完整复现。论文真实实验使用 A1、Go1、Aliengo；当前没有这些实体设备，真实硬件结果只能作为论文结果分析。

## 论文与代码版本

- 论文 PDF：正式资料库 `论文下载/算法类/ICLR/2024/HybridInternalModel.pdf`
- 项目页：<https://junfeng-long.github.io/HIMLoco/>
- 官方代码：<https://github.com/InternRobotics/HIMLoco>
- 固定代码 commit：`ef289acaa62795009363b7b819c9186690630441`
- README 推荐环境：Ubuntu 20.04、Python 3.7.16、PyTorch 1.10.0+cu113、Isaac Gym Preview 4

论文和代码存在已记录差异：论文 extractor 文字为 `[512,256,128]`，代码 HIMEstimator 默认 encoder 为 `[128,64,16]`；论文 prototype 数量为 16，代码默认 32；论文和代码的 rollout、地形、command resampling 和 domain randomization 也不完全一致。实验报告必须说明采用的版本。

## 本机 CPU 阶段

当前状态：CPU contract 已完成，测试 `6/6` 通过，最近一次执行退出码为 0；原始输出保存在 `results/cpu_contract_test.log`。这一步只验证 HIMEstimator 的数学接口，不等于官方 HIMLoco 训练。

运行：

```bash
python -m unittest discover -s tests -v
```

检查内容：

- 单帧 actor observation 45 维；
- 历史 `o_{t-H:t}` 共 6 帧（论文 H=5）；
- actor history 270 维；
- privileged critic observation 238 维；
- HIMEstimator 输出 velocity 3 维 + latent 16 维；
- successor target 切片；
- velocity MSE 和 prototype swap loss；
- NaN/Inf 和错误 shape 拒绝。

## 官方服务器阶段

服务器上使用 HIMLoco 固定 commit 和其依赖环境，不修改 `/root/autodl-tmp/IsaacLab`。

2026-09-01 已在新 SeetaCloud/AutoDL Ubuntu 20.04.4 容器完成官方链路：

- 服务器：RTX 3090 24GB，驱动 595.71.05；
- 仓库：`/root/autodl-tmp/projects/HIMLoco`，commit `ef289acaa62795009363b7b819c9186690630441`；
- conda env：`/root/autodl-tmp/conda/envs/him`，Python 3.7.16；
- 安装：PyTorch 1.10.0+cu113、Isaac Gym Preview 4、`rsl_rl` editable、`legged_gym` editable；
- 运行前需要设置 `LD_LIBRARY_PATH=/root/autodl-tmp/conda/envs/him/lib:/root/autodl-tmp/isaacgym/isaacgym/python/isaacgym/_bindings/linux-x86_64:$LD_LIBRARY_PATH`；
- `setuptools==59.5.0` 用于避免 PyTorch 1.10 的 `distutils.version` 导入问题。

已通过的第一条 smoke：

```bash
cd legged_gym/legged_gym/scripts
python train.py --task aliengo --headless --num_envs 8 --max_iterations 1 --seed 42
```

已记录：

- actor policy 输入为 history 当前帧 45 + velocity 3 + latent 16 = 64；
- history observation `[8,270]`；
- critic observation `[8,238]`；
- HIM velocity `[8,3]`；
- latent `[8,16]`；
- action `[8,12]`；
- estimator update 和 PPO update；
- checkpoint、退出码、显存和耗时。

8 env smoke 已生成 `model_0.pt`、`model_1.pt`；已加载 `model_1.pt` 导出 `policy.pt`，并验证 TorchScript 输入 `[1,270]` 输出 `[1,12]` 且输出有限。JIT 文件只代表 TorchScript policy，不包含 Unitree SDK、传感器采集、归一化统计、安全限幅或完整部署控制循环。

训练校准：

- 1024 env × 10 iteration：约 80 秒，退出码 0；
- 4096 env × 3 iteration：约 59 秒，退出码 0；
- 4096 env × 200 iteration、seed 42 已完成：`model_200.pt` 已保存，81,920,000 timesteps，训练总耗时约 71.8 分钟；最后一轮 mean reward `6.66`、estimation loss `0.0640`、swap loss `0.0934`。完整日志已同步为 `results/baseline_4096env_200it_seed42_20260901.out`。
- 已从 `model_200.pt` 导出最终 `policy.pt`，验证 TorchScript `[1,270] -> [1,12]` 且输出有限；日志 `results/export_policy_model200_seed42_20260901.log`。

## 最小消融

优先完成四组：

```text
A. Baseline：无 HIM
B. Velocity-only：只保留显式速度
C. Latent-only：只保留隐式 response latent
D. Full HIM：速度 + latent + prototype contrastive learning
```

固定 robot、terrain、command、PPO、rollout、训练步数、seed 和 domain randomization。记录 tracking error、terrain level、fall/recovery、estimator velocity loss、swap loss、推理时延、显存和训练时间。

主动改动优先选择 prototype 数量 `16/32/64` 或 history window；不要把社区 issue 的参数建议当作官方配置。

## 结果边界

可以称为：

> HIM 官方代码 Aliengo 核心机制最小复现（若 smoke、update 和至少一项消融通过）。

不能称为：

- HIM 论文全部实验复现；
- A1/Go1/Aliengo 真实结果复现；
- 真实 Go2 部署；
- sim-to-real 已复现；
- 论文 Table 2/3/4 完整复现。

## 归档与清理

结果放在 `results/`，包括 `.log`、`.json`、`.csv` 和 manifest。不要提交论文 PDF、Isaac Gym 缓存、LaFAN1/其他原始数据、完整 checkpoint、TensorBoard 大文件、密钥或服务器密码。

复现阶段完成后：

```text
结果回传本机 D 盘
→ GitHub 私有仓库提交并推送
→ 核对远程 commit/tree/manifest
→ 删除本机复现目录
→ 删除服务器 /root/autodl-tmp/HIM
→ 如无任务则关闭服务器
```
