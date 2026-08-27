# CrossLoco 复现报告

> **论文：** CrossLoco: Human Motion Driven Control of Legged Robots via Guided Unsupervised Reinforcement Learning
> **会议：** ICLR 2024
> **作者：** Tianyu Li, Hyunyoung Jung, Matthew Gombolay, Yong Kwon Cho, Sehoon Ha
> **复现日期：** 2026-08-27
> **复现类型：** 核心机制模块复现，不是论文级完整复现
> **当前状态：** 核心模块已验证；真实数据和 Go2 PPO 尚未完成
> **GitHub：** <https://github.com/Epigone-of-Hestia/embodied-rl-reproductions>

## 1. 先用几句话理解论文

CrossLoco 想解决的问题是：**让四足机器人参考人的动作，学会走路、跑步、跳跃或跳舞，同时保留动作的高层含义。**

但人和四足机器人的身体差异很大。人有人的骨骼和关节，机器人有四条腿；人的一个动作也可能对应机器人的多种走法。因此，不能简单地把人的每个关节角度逐个复制给机器人。

论文的核心方法可以理解为一个“翻译循环”：

```text
人类动作 + 机器人状态
          ↓
      机器人策略
          ↓
      机器人动作/姿态
          ↓
机器人姿态 → 人类姿态 → 机器人姿态
          ↓
      循环一致性奖励
```

其中：

- **R2H**：Robot to Human，把机器人姿态翻译成人类姿态；
- **H2R**：Human to Robot，把人类姿态翻译回机器人姿态；
- **cycle consistency**：机器人姿态绕一圈翻译回来后，应该尽量接近原来的机器人姿态；
- **correspondence reward**：根据翻译前后差异给奖励，帮助策略学到人和机器人之间的运动对应关系。

论文使用 Unitree Aliengo、Isaac Gym 和 LaFAN1 人类动作数据，主要结果来自仿真，没有真实机器人实验。

## 2. 本次复现到底做了什么

### 已完成

| 内容 | 结果 |
|---|---|
| Human feature 接口 | 实现 4 个未来时刻的 47 维 block，总计 188 维 |
| R2H/H2R mapper | 实现并完成前向测试 |
| Cycle consistency | 实现机器人姿态 → 人类姿态 → 机器人姿态 |
| Correspondence reward | 按论文 Eq.8 实现两项 squared L2 误差求和后取 exp |
| Policy 接口 | `[47 维 robot state + 188 维 human feature] → 12 维 action` |
| 数据检查 | future offset、四元数、短序列、NaN/Inf 检查 |
| Mapper toy training | 在确定性合成动作上完成训练和 checkpoint 读写 |
| 主动改动 | 对比完整 future feature 和 no-future feature |
| Go2 环境 | RTX 4090 上完成官方 Isaac Lab Go2 smoke test |

### 尚未完成

- LaFAN1 原始动作的论文等价预处理；
- 原论文具体 joint order、坐标系和归一化方式；
- Aliengo/Isaac Gym 论文配置的完整复现；
- Go2 上接入 CrossLoco 并进行 PPO 训练；
- 论文 ACR、DIV、RTR、CR、PR 表格复现；
- 真实机器人和 sim-to-real 验证。

因此，本次工作应称为：

> **CrossLoco 核心机制的可审计模块复现。**

不能称为 CrossLoco 论文的完整复现。

## 3. 我们实现的输入和网络

作者公开说明支持以下 188 维 feature 的块级结构：

```text
每个 future block =
root height 1
+ root orientation 4
+ root velocity 6
+ joint position 18
+ joint velocity 18
= 47 维

4 个 future offsets：[1, 2, 10, 30]
4 × 47 = 188 维
```

本次实现可以检查维度和时间窗口，但仍有几项没有得到作者完整说明：

- 18 个关节的具体名称和排序；
- root orientation 的坐标系；
- 速度的参考坐标系和单位；
- 特征归一化方式；
- LaFAN1 具体使用哪些动作片段。

所以这部分是**作者公开块级说明下的实验实现**，不是原论文的索引级等价输入。

网络接口沿用论文报告的主要结构：mapper 使用三层 512 宽度的全连接网络，policy 使用三层 512 宽度的全连接网络；mapper 使用 ReLU，policy 使用 ELU。

## 4. 本机模块实验

### 4.1 实验设置

| 项目 | 设置 |
|---|---|
| 数据 | 确定性合成 smooth motion，不是 LaFAN1 |
| 序列 | 96 frames，30 Hz 是本次实验假设 |
| 有效样本 | 66，舍弃末尾不足 30 帧的样本 |
| Seed | 42 |
| 优化步数 | 120 |
| Human feature | `[66, 188]` |
| Human pose | `[66, 23]` |
| Robot pose | `[66, 17]` |
| Policy 输入 | `[66, 235]` |
| Action 输出 | `[66, 12]` |

### 4.2 Full future 与 no-future

| 变体 | 初始 Loss | 最终 Loss | 最终 Correspondence Reward |
|---|---:|---:|---:|
| Full future：使用 4 个 future block | 0.2225382 | 0.0000231541 | 0.9995741 |
| No future：当前 block 重复 4 次 | 0.2219352 | 0.0000240286 | 0.9995741 |

两组实验都完成了：

- Loss 下降；
- 有限值检查；
- R2H/H2R cycle 训练；
- policy proxy 前向；
- checkpoint 保存和读取。

Full future 的最终 Loss 略低，但差异只有约 `8.7×10^-7`。而且这不是 Go2 任务实验，数据是合成动作，只有一个 seed。因此只能得出：

> 两种输入路径在当前 toy 条件下都能运行；本实验不能证明 future feature 会提升真实机器狗运动效果。

## 5. 远程 Go2 Smoke Test

在原 RTX 4090 服务器上运行官方 Isaac Lab 任务：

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

结果：

- 16 个并行环境启动成功；
- Go2 资产加载成功；
- 官方 12 维 action 初始化成功；
- 官方 48 维 observation 初始化成功；
- CUDA、PhysX 和 skrl 链路正常；
- 1 iteration 完成；
- 训练耗时约 2.38 秒；
- 退出码为 `0`。

这只证明官方 Go2 任务可以运行，**不代表 CrossLoco 已经接入 Go2**。

## 6. 复现结论

### 已验证

1. CrossLoco 的 R2H/H2R/cycle 核心接口可以实现。
2. 作者公开说明下的 4×47=188 feature block 可以构造。
3. Correspondence reward 和奖励组合可以完成数值测试。
4. Mapper toy training 可以收敛并完成 checkpoint 读写。
5. Full future 和 no-future 两组模块路径都可以运行。
6. 原服务器的 Isaac Lab/Go2 GPU 基础环境正常。

### 不能推出

1. 没有复现 LaFAN1 原始数据处理。
2. 没有复现 Aliengo/Isaac Gym 的完整论文训练。
3. 没有在 Go2 上运行 CrossLoco PPO。
4. 没有证明人类动作先验提升 Go2 locomotion。
5. 没有证明 cycle consistency 提升真实任务成功率。
6. 没有完成 sim-to-real 或真实机器人验证。

## 7. 当前复现等级

| 等级 | 含义 | 当前状态 |
|---|---|---|
| Level 1 | 接口、维度和数学模块验证 | 已完成 |
| Level 2 | 合成数据上的 mapper/cycle 训练闭环 | 已完成 |
| Level 3 | 真实 LaFAN1 数据和 Go2 物理任务 | 未完成 |
| Level 4 | 论文配置、表格和真实部署等价复现 | 未完成 |

当前最终结论：

> **CrossLoco 核心机制模块复现完成，论文级完整复现未完成。**

## 8. 证据和产物位置

| 内容 | 文件 |
|---|---|
| 核心实现 | `src/crossloco_cpu.py` |
| Human feature adapter | `src/human_feature_adapter.py` |
| Mapper 实验脚本 | `scripts/run_mapper_module_study.py` |
| Schema 说明 | `docs/crossloco/SCHEMA.md` |
| Full future 结果 | `results/module_full_future/` |
| No future 结果 | `results/module_no_future/` |
| 结果 manifest | `results/module_study_manifest.json` |
| Go2 smoke 日志 | `results/go2_smoke.log` |
| 服务器环境 | `results/server_preflight.json` |
| Schema gate 结果 | `results/preflight_crossloco_blocked.json` |
| 改动记录 | `改动记录.md` |
| 详细证据报告 | `CrossLoco_证据报告.md` |

## 9. 下一步

CrossLoco 现在可以先封存，后续作为：

- 人类动作先验方法的参考；
- R2H/H2R 和 cycle reward 的代码模板；
- HIM 对照实验的 baseline；
- 统一 feature schema、测试和结果 manifest 的模板。

如果以后继续 CrossLoco，必须先完成真实 LaFAN1 adapter 和 Go2 task injection，再运行 PPO。