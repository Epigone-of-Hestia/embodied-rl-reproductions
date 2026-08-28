# HIM 官方代码审计记录

## 审计对象

- 仓库：[InternRobotics/HIMLoco](https://github.com/InternRobotics/HIMLoco)
- 固定 commit：`ef289acaa62795009363b7b819c9186690630441`
- 审计日期：2026-08-28
- 代码状态：固定 commit 可通过 GitHub raw/API 查询；服务器直接 clone 因网络超时失败

## 官方环境要求

README 声明的环境：

- Ubuntu 20.04
- NVIDIA driver 525.147.05
- CUDA 12.0
- Python 3.7.16
- PyTorch 1.10.0+cu113
- Isaac Gym Preview 4

训练依赖官方仓库中修改版的 `legged_gym` 和 `rsl_rl`，不能只安装同名的最新 PyPI 包。

## 入口

```text
legged_gym/legged_gym/scripts/train.py
legged_gym/legged_gym/scripts/play.py
```

建议的最小命令：

```bash
cd legged_gym/legged_gym/scripts
python train.py --task aliengo --headless --num_envs 8 --max_iterations 1 --seed 42
```

该命令尚未在本服务器执行，因为 Isaac Gym Preview 4 不存在，不能把当前 Isaac Lab 环境当作等价运行环境。

## 代码实际接口

| 接口 | 当前代码设置 | 备注 |
|---|---:|---|
| one-step actor observation | 45 | commands、IMU、本体状态、previous action |
| history frames | 6 | 对应论文 `o_{t-H:t}` 且 H=5，包含 6 帧 |
| flattened actor observation | 270 | `45 × 6` |
| privileged critic observation | 238 | 包含 base velocity、disturbance 和 terrain height scan 等 privileged information |
| action | 12 | 四足机器人每条腿 3 个执行器 |
| estimator velocity | 3 | 显式速度输出 |
| estimator latent | 16 | 隐式 response embedding |
| actor input after embedding | 64 | 当前单帧 45 + 3 + 16 |

当前代码的单帧 actor observation 顺序为：

```text
[0:3]   command
[3:6]   base angular velocity
[6:9]   projected gravity
[9:21]  joint position
[21:33] joint velocity
[33:45] previous action
```

`HIMEstimator.update()` 的 successor target 取法为：

```text
next_obs = concat(next_critic_obs[:, 3:45], next_critic_obs[:, 45:48])
velocity = next_critic_obs[:, 45:48]
```

也就是丢弃 successor command，保留 successor actor-visible proprioception，再使用 privileged base linear velocity作为速度监督。这个切片是代码实现细节，论文只抽象描述 successor state，不应反写成论文公式。

## 核心调用链

```text
HIMOnPolicyRunner
  → HIMPPO.update()
      → HIMEstimator.update(...)
      → PPO actor/critic update
  → checkpoint
```

论文把这一阶段称为 HIO（Hybrid Internal Optimization），但固定代码中没有独立的 `HIO` 类；实际落地名称是 `HIMEstimator` 和 `HIMPPO`。

### HIMEstimator

- source encoder：历史 6 帧 × 45 维；
- 输出：3 维 velocity + 16 维 latent；
- target encoder：successor one-step observation；
- prototype assignment：SwAV 风格 Sinkhorn/swap loss；
- velocity loss：预测显式 base linear velocity；
- inference 时 estimator 输出 detached，避免 PPO actor 反向更新 estimator；
- 代码默认 encoder 为 `[128, 64, 16]`，prototype 数为 32，temperature 为 3.0。

### HIMActorCritic

- actor 使用当前 one-step observation、估计 velocity 和 latent；
- critic 使用 privileged observation；
- training 时 action 从 Normal 分布采样；
- inference 时使用 action mean；
- 当前 actor/critic MLP 为 `[512, 256, 128]`；
- checkpoint 包含 actor/critic、PPO optimizer 和 estimator optimizer。

### PolicyExporterHIM

`play.py` 可导出 TorchScript `policy.pt`。导出器包含 encoder 推理路径，但不包含：

- Unitree SDK 控制循环；
- 真实传感器采集；
- 传感器坐标和单位转换；
- observation normalization 统计；
- 急停、动作限幅和安全状态机；
- 真实控制时序保证。

因此 JIT 导出只能证明仿真 policy 可导出，不能称为完整真实机器人部署。

## 论文与代码差异

| 项目 | 论文记录 | 固定代码 | 处理方式 |
|---|---|---|---|
| extractor 结构 | 文字为 `[512,256,128]` | estimator 默认 `[128,64,16]` | 分开记录，不混写 |
| prototype count | 附录为 16 | 默认 32 | 主线以固定代码实际值记录，另做 16/32/64 消融 |
| 历史表示 | H=5 的 `o_{t-H:t}` | 6 帧 history | 语义一致 |
| rollout | 论文约 1000 rollouts/1h | 代码 100 steps/env/iteration | 需记录代码实际预算 |
| command resampling | 论文描述较频繁 | 配置默认约 10 s | 作为潜在复现差异 |
| terrain | 论文 20×10、200 terrains | 代码配置有不同 rows/cols | 不直接宣称等价 |
| domain randomization | 论文范围较大 | 代码部分范围/开关不同 | 以配置和日志为准 |

## 当前服务器阻塞

当前原服务器：

- RTX 4090 24564 MiB；
- Python 3.12 环境；
- Isaac Lab/PyTorch 2.10+cu128；
- 没有 Isaac Gym Preview 4；
- 没有 Python 3.7 环境；
- 根盘剩余约 2.2 GB；
- 直接 clone 官方仓库曾因 GitHub 网络超时失败。

在该条件下不进行旧版 HIMLoco 安装，不修改现有 Isaac Lab，不启动 Aliengo 训练。需要独立的大磁盘旧版 Isaac Gym 环境后，才进入官方 smoke。
