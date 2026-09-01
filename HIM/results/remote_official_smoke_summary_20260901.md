# HIM 远程官方链路 smoke 摘要（2026-09-01）

- 服务器：SeetaCloud/AutoDL Ubuntu 20.04.4，RTX 3090 24GB，driver 595.71.05。
- 仓库：`/root/autodl-tmp/projects/HIMLoco`，commit `ef289acaa62795009363b7b819c9186690630441`。
- 环境：`/root/autodl-tmp/conda/envs/him`，Python 3.7.16，PyTorch 1.10.0+cu113，Isaac Gym Preview 4 (`isaacgym-1.0rc4`)。
- 修复项：运行时设置 `LD_LIBRARY_PATH` 指向 conda lib 和 Isaac Gym binding；`setuptools==59.5.0` 避免 PyTorch 1.10 TensorBoard 的 `distutils.version` 问题。
- import smoke：`isaacgym`、`torch`、`rsl_rl`、`legged_gym` 均通过；CUDA 可用，GPU 为 RTX 3090。
- Aliengo 8 env / 1 iteration / seed 42：退出码 0；actor 输入 64、critic 输入 238、estimator 输入 270 输出 19；日志 `aliengo_8env_1iter_seed42_20260901.log`。
- checkpoint/export：加载 `model_1.pt` 并导出 `policy.pt`；TorchScript 输入 `[1,270]` 输出 `[1,12]`，输出 finite；日志 `export_policy_seed42_20260901.log`。
- 1024 env / 10 iteration / seed 42：退出码 0，约 80 秒；日志 `aliengo_1024env_10iter_seed42_20260901.log`。
- 4096 env / 3 iteration / seed 42：退出码 0，约 59 秒；日志 `aliengo_4096env_3iter_seed42_20260901.log`。
- 4096 env / 200 iteration baseline：已完成，seed 42，`model_200.pt` 已保存；总计 81,920,000 timesteps，训练总耗时 4,309.25 秒（约 71.8 分钟）。最后一轮 mean reward `6.66`、estimation loss `0.0640`、swap loss `0.0934`、mean episode length `608.32`；完整日志 `baseline_4096env_200it_seed42_20260901.out`。
- 最终 export：已加载 `model_200.pt`，导出 `policy.pt`；TorchScript 输入 `[1,270]`、输出 `[1,12]`、输出有限；日志 `export_policy_model200_seed42_20260901.log`。

当前可称为：HIMLoco 官方 Aliengo 最小训练链路、HIMEstimator/HIMPPO 更新链路、checkpoint 加载和 TorchScript 导出均已验证。

当前不可称为：论文完整复现、真实机器人复现、Go2 迁移、完整 Baseline vs Full HIM 消融或 sim-to-real 验证。
