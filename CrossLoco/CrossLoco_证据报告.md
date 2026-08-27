# CrossLoco 证据报告

> **对象：** CrossLoco: Human Motion Driven Control of Legged Robots via Guided Unsupervised Reinforcement Learning
> **复现目录：** `D:\ChatGPT工作区\论文下载与阅读\复现记录\CrossLoco`
> **GitHub：** <https://github.com/Epigone-of-Hestia/embodied-rl-reproductions>
> **当前归档 commit：** `0acc81cab36d377f8ed5ff91f08d291222fa0bfe`
> **报告日期：** 2026-08-27
> **报告目的：** 明确每个结论由什么证据支持、证据强度如何、哪些结论不能推出

## 1. 结论先行

本次工作支持的最高强度结论是：

> 在作者公开 issue 给出的 4×47=188 block-level 说明下，本地实现了可审计的 feature adapter、R2H/H2R mapper、cycle-consistency reward 和 policy proxy；两组确定性合成 motion 的固定预算模块实验均可运行并收敛；原服务器的官方 Go2/Isaac Lab 基础 smoke test 成功；schema gate 能在输入协议未确认时阻止 CrossLoco PPO。

本次工作不支持以下结论：

- CrossLoco 论文的 LaFAN1 预处理已复现；
- CrossLoco 的 Aliengo/Isaac Gym PPO 已复现；
- CrossLoco 已在 Go2 上完成物理任务训练；
- full-future feature 一定优于 no-future feature；
- cycle-consistency 一定提升真实 locomotion 成功率；
- CrossLoco 已完成 sim-to-real 或真实机器人验证。

## 2. 证据等级定义

| 等级 | 定义 | 可支持的范围 |
|---|---|---|
| A | 原始机器可读结果、命令日志、退出码、可重新计算哈希 | 直接运行事实、文件完整性、数值结果 |
| B | 源码、配置、测试、静态结构可核验 | 实现存在、接口和门禁逻辑 |
| C | README、改动记录、项目归档的人工总结 | 工作过程和解释性记录；需要结合 A/B |
| D | 外部论文、作者 issue、公开代码或网页 | 论文事实和外部来源；本地未保存原始快照时不可独立复核 |

等级不是“论文可信度评分”，而是当前本地资料对某项主张的可审计程度。

## 3. 归档完整性证据

| 主张 | 证据位置 | 等级 | 结果与边界 |
|---|---|---|---|
| 当前本地 Git HEAD 与 GitHub main 一致 | Git `rev-parse HEAD`、`rev-parse origin/main`、GitHub API | A | 均为 `0acc81cab36d377f8ed5ff91f08d291222fa0bfe` |
| CrossLoco 复现目录已提交 | `git status -- CrossLoco`、Git commit tree | A/B | `CrossLoco/` 变更已提交；父仓库同级 `GuidedRL/` 仍未跟踪，但未进入本次 CrossLoco 提交 |
| GitHub 仓库为私有 | GitHub API `repo view` | A | `Epigone-of-Hestia/embodied-rl-reproductions` 为 private |
| 模块结果文件哈希与 manifest 一致 | `results/module_study_manifest.json` 与本地 `sha256sum` | A | metrics/summary 文件哈希一致 |
| 未提交 checkpoint | `.gitignore`、模块脚本 `checkpoint_path.unlink()`、Git tree | A/B | checkpoint 仅临时保存后删除，不进入 Git |
| 未提交 PDF/原始数据/缓存/凭据 | `.gitignore`、远程 Git tree | B | 只能证明当前归档树未包含这些模式，不能证明系统其他位置绝对不存在 |

## 4. 论文事实与外部来源证据

| 主张 | 来源 | 等级 | 可支持结论 | 不能推出 |
|---|---|---|---|---|
| CrossLoco 是 ICLR 2024 论文 | ICLR 最终 PDF、ICLR poster 页面 | D | 会议归属和论文标题 | 不证明本次实现等价 |
| 作者和论文标题 | ICLR 最终 PDF第一页/ICLR页面 | D | Tianyu Li、Hyunyoung Jung、Matthew Gombolay、Yong Kwon Cho、Sehoon Ha | 不证明作者代码完整公开 |
| 论文使用人类动作驱动四足机器人控制 | 论文摘要、Figure 1/2 图注 | D | 方法目标 | 不证明真实机器人部署 |
| human pose=23、robot pose=17、robot state=47、human feature=188 | 论文方法章节 | D | 论文报告的维度 | 不证明每个索引的字段顺序 |
| future offsets 为 1/2/10/30 | 论文方法章节、作者公开 issue 说明 | D | 时间窗口设计 | 不证明帧率、边界和归一化 |
| 每个 47 维 block 的块级组成 | 作者公开 issue/comment | D | root height 1、orientation 4、velocity 6、joint position 18、joint velocity 18 的实验依据 | 不证明 joint name/order、坐标和单位 |
| 奖励包含 correspondence、root、torque、joint-limit | 论文 Eq.8及奖励章节 | D | 奖励分解和方向 | 不证明本地 Go2 reward 已等价 |
| policy/critic/mapper 使用三层 512 FC，policy/critic ELU，mapper ReLU | 论文方法章节 | D | 网络结构参考 | 不证明 toy training 等价于作者训练 |
| 训练顺序为 rollout→PPO→mapper supervised update→clear buffer | 论文 Algorithm 1 | D | 实现流程参考 | 不证明本地 toy loop 包含完整 PPO |
| 论文使用 Aliengo、Isaac Gym、LaFAN1、1024 env、RTX 3080 Ti约3天 | 论文实验章节 | D | 原论文实验设置 | 不证明本地实验复刻该设置 |
| 论文没有真实机器人实验 | 论文实验/讨论章节 | D | 本报告不把 CrossLoco 说成 sim-to-real | 不排除论文之外的后续工作 |
| 后退急转180°、高频 hopping较弱 | 论文正文失败案例 | D | 论文报告的失效现象 | 不证明本地 adapter 重现了该失败 |
| 作者公开 lite/migration 仓库缺少关键数据处理 | 公开 GitHub 仓库及 issue | D | 解释为何未做论文级数据复现 | 不证明仓库未来没有更新 |

**外部证据原始链接：**

- 论文：[ICLR final PDF](https://proceedings.iclr.cc/paper_files/paper/2024/file/cce0df2e85795d81e417fc74c9cc29ec-Paper-Conference.pdf)
- 论文：[arXiv](https://arxiv.org/abs/2309.17046)
- 会议：[ICLR poster](https://iclr.cc/virtual/2024/poster/18530)
- 会议：[OpenReview](https://openreview.net/forum?id=UCfz492fM8)
- 作者公开仓库：[EasyPaperSniper/CrossLoco](https://github.com/EasyPaperSniper/CrossLoco)
- LaFAN1：[Ubisoft LaForge dataset](https://github.com/ubisoft/ubisoft-laforge-animation-dataset)

当前本地没有保存外部网页快照，因此以上论文和作者 issue 证据标记为 D 级。

## 5. 本机实现证据

| 主张 | 证据位置 | 等级 | 可支持结论 | 不能推出 |
|---|---|---|---|---|
| 实现了 4×47=188 adapter | `src/human_feature_adapter.py`、`tests/test_human_feature_adapter.py` | B | 源码包含五个字段、47维 block、四个 offset和188维输出 | 不证明 field order 是论文原始 order |
| future offset 严格为 `[1,2,10,30]` | `human_feature_adapter.py`、`crossloco_cpu.py`、对应测试 | B | 错误 offset 会被拒绝 | 不证明原始数据采样率或未来信息可在线获得 |
| 尾部不足 future frame 时不 padding | `build_feature_windows()` docstring和实现 | B | 有效样本为 `T-max_offset` | 不证明论文作者采用同样边界策略 |
| 四元数符号连续性已实现 | `enforce_quaternion_continuity()`及测试 | B | 相邻 quaternion 负内积时翻转符号 | 不证明 LaFAN1 原始 orientation 预处理等价 |
| finite-difference velocity 已实现 | `finite_difference()` | B | 一阶差分和首帧复制边界 | 不证明论文速度计算方式相同 |
| NaN/Inf和单位四元数被检查 | `HumanMotionSequence.validate()`及测试 | B | 非有限值/非单位 quaternion会拒绝 | 不证明真实数据没有其他异常 |
| R2H/H2R mapper为三层512 MLP | `src/crossloco_cpu.py` | B | 当前代码结构符合声明配置 | 不证明参数初始化、训练超参和作者权重一致 |
| policy proxy输入为235维、输出为12维 | `RobotPolicy`和module summary | A/B | `[47+188]→12`接口已运行 | 不证明Go2 policy的完整 observation接线 |
| Eq.8 reward使用 squared L2 sum | `correspondence_reward()`及回归测试 | B | 本地实现使用两项平方L2求和后exp | 不证明归一化/权重和论文实现其他细节一致 |
| checkpoint可保存并读取 | `run_mapper_module_study.py` | B | 临时 checkpoint 键集合可读，随后删除 | 不证明跨环境参数等价、推理恢复等价 |

## 6. 本机测试证据

### 6.1 当前测试集合

当前源码定义的测试方法数量为：

| 文件 | 测试数量 |
|---|---:|
| `tests/test_crossloco_cpu.py` | 8 |
| `tests/test_human_feature_adapter.py` | 4 |
| `tests/test_preflight.py` | 4 |
| **合计** | **16** |

### 6.2 测试运行状态

当前 `改动记录.md` 记录本机运行 `python -m unittest discover -s tests -v` 通过 `16/16`。但本次归档没有保留该次完整原始 stdout 日志；旧的 `results/cpu_unit_test_summary.md` 只对应早期 6/6 测试版本。

因此证据分级为：

- **B 级：** 当前源码确实定义了 16 个测试，测试逻辑可静态核验；
- **C 级：** 16/16 通过来自改动记录；
- **不能写成 A 级：** 当前没有独立保存的完整测试运行日志。

## 7. 合成模块实验证据

### 7.1 固定条件

| 字段 | 证据位置 | 等级 |
|---|---|---|
| seed=42 | 两份 summary、manifest | A |
| 96 frames synthetic motion | manifest、`make_synthetic_motion()` | A/B |
| 30 Hz实验假设 | adapter/schema | B/C |
| 120 optimization steps | 两份 summary、manifest | A |
| feature `[66,188]` | 两份 summary | A |
| pose `[66,23]`、robot pose `[66,17]` | 两份 summary | A |
| policy input `[66,235]`、action `[66,12]` | 两份 summary | A |
| 数据不是 LaFAN1 | summary、manifest、README | A/C |

### 7.2 数值证据

| 变体 | 初始 loss | 最终 loss | 最终 correspondence reward | elapsed |
|---|---:|---:|---:|---:|
| Full future | 0.2225382179 | 0.0000231541 | 0.9995741248 | 62.75 s |
| No future | 0.2219351530 | 0.0000240286 | 0.9995741248 | 70.54 s |

对应文件：

- `results/module_full_future/summary.json`
- `results/module_full_future/metrics.csv`
- `results/module_no_future/summary.json`
- `results/module_no_future/metrics.csv`
- `results/module_study_manifest.json`

### 7.3 哈希证据

| 文件 | SHA256 |
|---|---|
| `module_full_future/metrics.csv` | `b73dfdee089713604813d4fed5e2d916ee4ac35f845121004b582e1bb8392f60` |
| `module_full_future/summary.json` | `96c60f5ff85f9e39c143360e104122c71ab6a0d310f63b609bb8d27f247d6e75` |
| `module_no_future/metrics.csv` | `b3fbca40335da3d8586e1d22e91b5bb067d8f74d0b398a13839c8f6ea0a250b5` |
| `module_no_future/summary.json` | `b519fe3bd571da77f8d144818e88da8d740dbcb5d4ef2af06e3c3298c42b7e14` |

manifest 中记录的哈希与本地重新计算结果一致。该证据证明结果文件完整性，不证明实验没有代码缺陷，也不证明合成结果具有真实机器人外推性。

### 7.4 结果解释边界

Full future 和 no future 的 R2H loss、cycle loss、correspondence reward在采样点完全相同，差异主要出现在 policy loss。这是因为当前脚本中的 human feature只进入 policy proxy 分支，R2H/H2R循环只使用 human pose和robot pose。

因此正确表述是：

> 两种输入路径在确定性合成 teacher 条件下均可完成优化；full future 的最终总 loss略低，但本实验不能证明 future feature改善真实 Go2 locomotion。

错误表述包括：

- “CrossLoco未来帧使Go2性能提升”；
- “CrossLoco在真实任务中收敛”；
- “本实验复现了论文 Table 1”；
- “cycle-consistency已被证明提升机器人成功率”。

## 8. 服务器环境与 Go2 Smoke 证据

| 主张 | 证据位置 | 等级 | 可支持结论 | 不能推出 |
|---|---|---|---|---|
| RTX 4090可用 | `server_preflight.json`、`go2_smoke.log` | A | 服务器CUDA设备可见 | 不证明CrossLoco训练完成 |
| Python/PyTorch/CUDA版本 | `server_preflight.json` | A | Python3.12.13、PyTorch2.10.0+cu128、CUDA可用 | 不证明本机代码与服务器环境完全一致 |
| Go2官方任务启动 | `go2_smoke.log` | A | Isaac Lab官方任务可创建环境 | 不证明CrossLoco任务接入 |
| 16 env、1 iteration、seed42 | smoke命令和日志 | A | 官方Go2最小smoke完成 | 不代表论文级训练预算 |
| action shape=12、policy obs=48 | smoke日志中的manager表 | A | 官方Go2接口形状 | 不证明CrossLoco 235维输入已接入 |
| 训练耗时约2.38秒 | smoke日志 | A | 本次smoke耗时 | 不可与论文3天训练直接比较 |
| checkpoint产生 | smoke日志 | A | 官方Go2 agent checkpoint写出 | 不证明CrossLoco checkpoint |
| CrossLoco PPO没有启动 | `preflight_crossloco_blocked.json`、exit code2 | A | C配置被schema gate阻塞 | 不排除服务器其他目录可能存在其他进程 |

服务器日志中的弃用字段、无显示器和 `libXt.so.6` 警告没有阻断本次官方 smoke，但需要在正式 GPU 训练前重新评估。

## 9. Schema 门禁证据

| 主张 | 证据 | 等级 |
|---|---|---|
| C/D在schema未验证时应阻塞 | C/D YAML、`validate_config()` | B |
| C配置实际返回exit code 2 | `preflight_crossloco_blocked.json`和服务器命令输出 | A |
| 阻塞原因是 `schema_status=verified`要求 | JSON `validation_errors` | A |
| 因此未运行CrossLoco PPO | schema gate流程和远程过程记录 | A/C |

该门禁是本次复现的重要负向证据：它证明当前没有把未确认的 human feature 当成论文等价输入进行长训。

## 10. 未验证项清单

### 数据与输入

- LaFAN1 原始 clips、subject split、帧区间和重采样；
- 18 个 human joint 的具体名称、顺序和轴；
- root quaternion 坐标系、顺序和符号约定；
- velocity 的参考坐标系、差分方式和单位；
- feature normalization 与统计量；
- 在线场景如何获得 future `t+30`。

### 算法与训练

- 作者完整 `human_dataset.py`；
- 完整官方 motion tensor；
- Aliengo Isaac Gym 训练环境；
- PPO 的全部超参数和随机种子；
- mapper 更新频率和数据批次细节；
- 原论文 Table 1 的独立复现。

### 机器人与部署

- Go2 的 CrossLoco policy 接线；
- Aliengo→Go2 pose/state/action mapping；
- 真实 torque/joint-limit reward；
- Go2 物理任务成功率；
- 外力、延迟、摩擦和硬件个体扰动；
- 推理延迟、显存、功耗和真实机器人验证；
- sim-to-real。

## 11. 审计建议

若要把证据等级继续提高，下一轮应优先保留：

1. 完整 `unittest -v` 原始日志；
2. Git commit 对应的环境版本和依赖清单；
3. 作者 issue/代码网页快照或固定 commit；
4. 真实 LaFAN1 小样本的来源、license、文件哈希和 adapter 输出统计；
5. Go2 CrossLoco 任务的原始命令、训练日志、checkpoint manifest 和多 seed 结果；
6. 独立 clone GitHub 后的 tree/hash 核验记录。

在这些证据出现前，当前报告应保持“核心模块已验证、论文级复现未完成”的结论。
