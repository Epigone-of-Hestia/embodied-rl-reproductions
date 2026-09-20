# Current status

Updated: 2026-09-20

## Current goal
完成 PADE 的机制级复现，并增加一个论文参数驱动的简化周期模型，同时保持与论文 ASIC 结果的证据边界。

## Completed
- INT8 dense 与 two's-complement bit-serial dot product 实现。
- BUI-GF 风格保守剪枝和统计实现。
- `python test_pade.py` 通过，退出码 0。
- 已创建 `REPRODUCTION_REPORT.md`。
- 固定 seed 实验已生成 `results_mechanism.csv`，keep fraction 0.75/0.5/0.25 的观测剪枝率约 24.93%/49.93%/74.93%。
- 修正 BUI 残差界和 pair-plane 计数后，toy 工作节省为 2.27%/5.97%/12.38%。
- 完成本地 Qwen3-0.6B 真实 pre-RoPE Q/K 激活实验，36 个配置均无误剪。
- 服务器 RTX 3090 上用镜像下载 Qwen2.5-7B HF 权重并完成 post-RoPE/causal 采样实验，27 个配置均无误剪。
- 新增 `pade_cycle_model.py`：dense/BUI-GF/BS-OOE/ISTA 相对周期、PE 利用率、SRAM/HBM 流量和参数敏感性。
- `python test_cycle_model.py` 通过；`results_cycle_model.csv` 已生成。

## Current conclusions
- 当前是本组 toy/机制级结果，不是论文级完整复现。
- 新周期模型是显式近似，不是 RTL/Verilator/Ramulator/ASIC 仿真，不能宣称论文硬件数字。
- Qwen3-0.6B 中间层最高观测工作节省 7.89%，首层接近 0，末层低于 1%。
- Qwen2.5-7B post-RoPE/causal 采样中，第 15/27 层 keep=0.25 的工作节省约 7.8%/8.3%，第 0 层低于 0.2%；仍不是端到端加速。
- 实际交接文档为 `项目管理\paper_study\工作日志_交接.md`。

## Pending
- 无。机制级复现、7B 实验、简化周期模型、GitHub 归档、远程核对和服务器临时资源清理均已完成。

## Key files
- `pade_reference.py`
- `test_pade.py`
- `REPRODUCTION_REPORT.md`
- `results_qwen3_0.6b_activations.csv`
- `WORK_LOG.md`
- `pade_cycle_model.py`
- `test_cycle_model.py`
- `run_cycle_model.py`
- `results_cycle_model.csv`

## Handoff notes
- 7B 模型和服务器临时文件已按交接要求删除；需要恢复时从 GitHub commit `3aa82da` 或本目录归档获取。
- 不要将 CrossLoco 删除状态或 GuidedRL 未跟踪目录提交到本项目；简化周期模型不得外推为论文 ASIC 结果。
