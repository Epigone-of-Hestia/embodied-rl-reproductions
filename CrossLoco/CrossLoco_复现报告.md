# CrossLoco 复现报告

> **论文：** CrossLoco: Human Motion Driven Control of Legged Robots via Guided Unsupervised Reinforcement Learning
> **会议：** ICLR 2024
> **论文作者：** Tianyu Li, Hyunyoung Jung, Matthew Gombolay, Yong Kwon Cho, Sehoon Ha
> **复现负责人：** 罗馨怡（Aroma）
> **复现日期：** 2026-08-27
> **复现类型：** 核心机制模块复现与受控替代实验
> **当前结论：** 核心模块闭环已验证；论文级端到端复现未完成
> **GitHub 归档：** <https://github.com/Epigone-of-Hestia/embodied-rl-reproductions>
> **归档 commit：** `0acc81cab36d377f8ed5ff91f08d291222fa0bfe`

## 1. 摘要

CrossLoco 的目标是让四足机器人根据人类动作产生具有相似运动语义的机器人控制行为。论文使用 R2H（Robot-to-Human）和 H2R（Human-to-Robot）两个 mapper，并通过 cycle-consistency correspondence reward 同时学习人类动作与机器人状态之间的对应关系和机器人运动技能。

本次复现没有将论文结果直接照搬为“已复现”。我们完成了一个有明确证据边界的核心机制模块复现：根据作者公开 issue 给出的块级说明，实现 `4 × 47 = 188` 维 human feature adapter；完成 R2H/H2R cycle、correspondence reward、policy proxy、checkpoint 读写和 future/no-future 主动改动。另在原服务器 RTX 4090 上验证了官方 Isaac Lab Go2 基础任务可以运行。

本次模块训练使用确定性合成 motion，而不是 LaFAN1；没有运行 Aliengo/Isaac Gym 论文等价训练，也没有运行 Go2 CrossLoco PPO 或真实机器人实验。因此，本报告的结论是：**CrossLoco 的核心张量接口、cycle mapper 优化闭环和 feature-window 机制在替代数据上可运行；不能据此声称论文表格、Go2 locomotion 或 sim-to-real 已复现。**

## 2. 复现范围与完成标准

### 2.1 原论文目标

论文希望同时解决：

- 人类和四足机器人形态、运动学及动力学不一致；
- 没有预先机器人技能数据时，如何学习人-机对应关系；
- 同一人类动作对应多个合理机器人步态的歧义。

论文的主要实验对象是 Unitree Aliengo、Isaac Gym 和 LaFAN1 人类动作数据，报告 walking、running、hopping、dancing 等动作的对应质量、多样性、根轨迹跟踪和用户偏好。

### 2.2 本次实际复现目标

| 层级 | 目标 | 状态 |
|---|---|---|
| Level 1 | feature、mapper、reward、policy shape 和测试闭环 | 已完成 |
| Level 2 | 基于作者公开说明的 4×47×188 adapter | 已完成，但索引级字段仍是实验假设 |
| Level 3 | 合成 motion 上的 mapper/cycle toy training | 已完成 |
| Level 4 | full-future 与 no-future 主动改动 | 已完成 |
| Level 5 | 官方 Go2/Isaac Lab GPU 基础链路 | 已完成 smoke test |
| Level 6 | LaFAN1 真实数据等价预处理 | 未完成 |
| Level 7 | Go2 CrossLoco PPO 与任务成功率 | 未完成 |
| Level 8 | Aliengo/Isaac Gym 论文表格和真实机器人验证 | 未完成 |

## 3. 方法与实现对齐

### 3.1 论文核心模块

```text
human motion feature + robot state
              ↓
        robot policy
              ↓
        robot action
              ↓
        robot pose
        ↙          ↘
      R2H          H2R
        ↓            ↑
    human pose → reconstructed robot pose
              ↓
       cycle-consistency reward
```

论文中明确或由作者公开说明支持的维度：

| 模块 | 维度/设置 | 本次实现 |
|---|---:|---|
| Human pose | 23 | 已实现 |
| Robot pose | 17 | 已实现 |
| Robot state | 47 | 保留论文维度；Go2 语义未等价映射 |
| Human feature | 188 | 4 个 47 维 future block |
| Future offsets | 1、2、10、30 | 严格检查并构造 |
| Robot action | Aliengo 12 | policy proxy 输出 12 维；Go2 环境 smoke 也为 12 维 |
| Mapper | 三层 512 FC，ReLU | 已实现 |
| Policy | 三层 512 FC，ELU | 已实现 policy proxy |
| Correspondence reward | 两个 squared L2 error 后取 exp | 已实现并有回归测试 |
| Reward weights | `[1.0, 1.0, 0.0001, 5.0]` | 已实现组合接口 |

### 3.2 188 维 feature 的实现边界

作者公开 issue 给出每个 47 维 block 的块级组成：

```text
root height              1
root orientation         4
root linear/angular vel  6
joint position          18
joint velocity          18
                          ──
                          47
```

四个 future offset 拼接得到：

```text
4 × 47 = 188
```

本次实现明确记录了以下未验证假设：

- 18 个关节的具体名称和排序；
- 1-DoF 关节保留的旋转轴；
- root orientation 的坐标系和四元数约定；
- root velocity 的参考坐标系；
- joint velocity 的计算和单位；
- 归一化统计量；
- LaFAN1 具体 clips、帧区间和重采样方式。

因此本次 adapter 是“作者公开块级说明支持的实验 adapter”，不是原论文索引级等价 adapter。

## 4. 实验环境

### 4.1 本机 CPU 环境

| 项目 | 设置 |
|---|---|
| 操作系统 | Windows 11，10.0.26200 |
| Python | 3.12.4 |
| PyTorch | 2.3.1+cpu |
| NumPy | 2.4.4 |
| CUDA | 不可用 |
| 测试框架 | Python 标准库 `unittest` |

本机运行时出现 PyTorch 与 NumPy 1.x/2.x 二进制兼容性警告，但测试通过。该环境仅用于 CPU 接口验证，不能作为 GPU 训练环境证明。

### 4.2 远程 GPU 环境

| 项目 | 设置 |
|---|---|
| 平台 | SeetaCloud 原服务器 |
| 系统 | Linux 5.15.0-78-generic，x86_64 |
| GPU | NVIDIA GeForce RTX 4090 |
| 显存 | 24564 MiB |
| 驱动 | 580.76.05 |
| Python | 3.12.13 |
| PyTorch | 2.10.0+cu128 |
| CUDA | 可用 |
| Isaac Lab | `/root/autodl-tmp/IsaacLab` |
| Python 环境 | `/root/miniconda3/envs/isaaclab/bin/python3` |

## 5. 本机模块实现

### 5.1 代码文件

- `src/crossloco_cpu.py`
  - CrossLocoSpec；
  - R2H/H2R mapper；
  - robot policy；
  - future feature shape contract；
  - correspondence/root/total reward。
- `src/human_feature_adapter.py`
  - 4×47 block adapter；
  - future-window 构造；
  - 四元数符号连续性；
  - 有限差分速度；
  - 短序列、NaN/Inf 检查；
  - 确定性 synthetic motion。
- `scripts/run_mapper_module_study.py`
  - R2H/H2R toy training；
  - policy proxy；
  - full-future/no-future 对照；
  - CSV、JSON 和临时 checkpoint。
- `scripts/crossloco_preflight.py`
  - 配置读取；
  - GPU/Python/PyTorch/环境元数据；
  - schema gate。
- `scripts/run_official_go2_smoke.py`
  - 生成服务器官方 Go2 smoke 命令元数据。

### 5.2 测试覆盖

当前测试源码定义 16 个测试，覆盖：

- 188 维 feature shape；
- future offset `[1, 2, 10, 30]`；
- 错误 future 数量和短序列拒绝；
- 四元数符号连续性；
- NaN/Inf 拒绝；
- R2H/H2R/policy 输出 shape；
- correspondence reward 单调性；
- Eq.8 squared L2 sum；
- reward 权重；
- root reward 单调性；
- C/D schema gate；
- 错误 future offsets 拦截。

本次执行结果为 `16/16` 通过；旧的 `cpu_unit_test_summary.md` 仍记录早期版本 `6/6`，不应与当前测试套件混用。

## 6. 合成模块实验

### 6.1 固定条件

| 项目 | 设置 |
|---|---|
| 数据来源 | 确定性 synthetic smooth motion，不是 LaFAN1 |
| 序列长度 | 96 frames |
| 帧率 | 30 Hz 实验假设 |
| 有效样本 | 66（舍弃末尾 30 帧） |
| Seed | 42 |
| 优化步数 | 120 |
| 输入 feature | `[66, 188]` |
| Human pose | `[66, 23]` |
| Robot pose | `[66, 17]` |
| Policy input | `[66, 235]`，即 47+188 |
| Action output | `[66, 12]` |
| Checkpoint | 临时保存并读取，随后删除，不进入 Git |

### 6.2 Full future 与 no-future

| 变体 | 初始 Loss | 最终 Loss | 最终 Correspondence Reward | 有限值 | Checkpoint 读写 |
|---|---:|---:|---:|---|---|
| Full future | 0.2225382 | 0.0000231541 | 0.9995741 | 通过 | 通过 |
| No future：当前 47 维 block 重复 4 次 | 0.2219352 | 0.0000240286 | 0.9995741 | 通过 | 通过 |

Full future 的最终 loss 比 no-future 低约 `8.74×10^-7`。但要特别注意：

- R2H/H2R cycle 分支只使用 pose，不使用 human feature；
- human feature 只进入 policy proxy 分支；
- 两组的 R2H loss、cycle loss 和 correspondence reward 在采样点完全相同；
- 差异主要来自 policy loss；
- 只有一个 seed 和合成 teacher。

因此结果只能说明：**两个输入路径在固定 toy 条件下均可运行，full future 对 policy proxy 总 loss 有极小数值差异。** 不能说明未来动作信息提升真实机器狗 locomotion。

### 6.3 主动改动

本次主动改动是：

```text
完整 future feature：使用 t+1、t+2、t+10、t+30 四组 block
        对比
no-future：取当前 47 维 block，重复四次保持输入宽度不变
```

改动原因：研究未来动作窗口是否影响 feature 到 policy proxy 的训练接口，同时保证两组输入宽度、优化器、seed、步数和 teacher 一致。

实际结论：两组均收敛；在这个 toy 任务中没有看到足以支撑算法结论的差异。下一步若继续，需要真实 LaFAN1 片段、多 seed、真实 Go2 reward 和物理扰动。

## 7. 远程 Go2 Smoke Test

### 7.1 配置

```bash
/root/miniconda3/envs/isaaclab/bin/python3 \
  scripts/reinforcement_learning/train.py \
  --rl_library skrl \
  --task Isaac-Velocity-Flat-Unitree-Go2-v0 \
  --num_envs 16 \
  --max_iterations 1 \
  --seed 42 \
  --headless
```

### 7.2 结果

- 场景创建成功；
- Go2 资产加载成功；
- 12 维 joint position action 初始化成功；
- 48 维官方 policy observation 初始化成功；
- CUDA/PhysX/skrl 链路正常；
- 1 iteration 完成；
- 训练耗时约 2.38 秒；
- checkpoint 正常写出；
- 退出码为 `0`。

该 smoke 只验证官方 Go2 velocity task 基础链路，**不是 CrossLoco 训练**。

### 7.3 Schema 门禁

在服务器运行 C 配置时：

```text
status: blocked
exit code: 2
reason: CrossLoco training requires schema_status=verified
```

这说明在真实 LaFAN1 预处理、joint order、坐标系和归一化尚未核实时，训练会被主动阻止。

## 8. 论文级复现差距

尚未完成：

- 原论文 LaFAN1 具体数据片段；
- 原始 `human_dataset.py` 或完整 motion tensor；
- joint name/order 和坐标约定；
- 官方 normalization；
- Aliengo/Isaac Gym 等价环境；
- CrossLoco 原始 PPO 训练；
- 原论文 ACR/DIV/RTR/CR/PR 表格复现；
- 多 seed 显著性分析；
- Go2 物理任务接入；
- 外力、延迟、摩擦和个体差异扰动；
- 真实机器人测试；
- sim-to-real 验证。

## 9. 结论

### 9.1 已验证结论

1. CrossLoco 核心维度接口可以在本机 CPU 上构造和检查。
2. 作者公开 issue 支持的 4×47 block-level feature 可以实现为可审计 adapter。
3. R2H/H2R mapper、cycle reconstruction 和 Eq.8 correspondence reward 可以完成 toy 优化闭环。
4. policy proxy 可以接收 `[47+188]` 输入并输出 12 维 action。
5. full-future 与 no-future 两组固定预算合成实验均收敛。
6. 原服务器的 RTX 4090、Isaac Lab 和官方 Go2 任务可以运行。
7. schema gate 能够在输入协议未验证时阻止 CrossLoco 训练。

### 9.2 不能推出的结论

- 不能推出 CrossLoco 已在 LaFAN1 上复现；
- 不能推出已复现论文 Aliengo/Isaac Gym 实验；
- 不能推出 future feature 提升 Go2 locomotion；
- 不能推出 cycle reward 提升真实任务成功率；
- 不能推出 CrossLoco 比 HIM 更适合上设备；
- 不能推出 sim-to-real 有效；
- 不能推出真实机器狗可直接使用该 policy。

## 10. 后续建议

CrossLoco 当前可以暂时封存，作为：

- 人类动作先验方法的机制参考；
- future feature、cycle mapper 和 policy 接口的代码模板；
- 与 HIM 比较外部先验和机器人内部响应模型的基线；
- Go2 复现实验的 schema/preflight/manifest 模板。

如果重新启动 CrossLoco，下一阶段必须先完成真实 LaFAN1 adapter 和 Go2 task injection，再进行短预算 PPO；不能跳过数据协议核验直接长训。

## 11. 产物索引

| 产物 | 路径 |
|---|---|
| CPU 核心模块 | `src/crossloco_cpu.py` |
| Human feature adapter | `src/human_feature_adapter.py` |
| Mapper module study | `scripts/run_mapper_module_study.py` |
| Schema 说明 | `docs/crossloco/SCHEMA.md` |
| CPU/preflight 测试 | `tests/` |
| Full future 结果 | `results/module_full_future/` |
| No future 结果 | `results/module_no_future/` |
| 实验 manifest | `results/module_study_manifest.json` |
| Go2 smoke 日志 | `results/go2_smoke.log` |
| 服务器环境 | `results/server_preflight.json` |
| Schema gate 结果 | `results/preflight_crossloco_blocked.json` |
| 改动和失败记录 | `改动记录.md` |
| GitHub 归档 | <https://github.com/Epigone-of-Hestia/embodied-rl-reproductions> |
