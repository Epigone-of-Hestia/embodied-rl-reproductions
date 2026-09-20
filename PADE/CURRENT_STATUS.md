# Current status

Updated: 2026-09-20

## Current goal
完成 PADE 的机制级复现，并保持与论文 ASIC 结果的证据边界。

## Completed
- INT8 dense 与 two's-complement bit-serial dot product 实现。
- BUI-GF 风格保守剪枝和统计实现。
- `python test_pade.py` 通过，退出码 0。
- 已创建 `REPRODUCTION_REPORT.md`。
- 固定 seed 实验已生成 `results_mechanism.csv`，keep fraction 0.75/0.5/0.25 的观测剪枝率约 24.93%/49.93%/74.93%。
- 修正 BUI 残差界和 pair-plane 计数后，toy 工作节省为 2.27%/5.97%/12.38%。
- 完成本地 Qwen3-0.6B 真实 pre-RoPE Q/K 激活实验，36 个配置均无误剪。
- 服务器 RTX 3090 上用最新代码完成 `4 mechanism tests passed` smoke；7B HF 权重下载因服务器无模型且外网不可达而阻塞。

## Current conclusions
- 当前是本组 toy/机制级结果，不是论文级完整复现。
- 未实现 BS-OOE、ISTA、周期/RTL/ASIC 仿真，不能宣称论文硬件数字。
- Qwen 中间层最高观测工作节省 7.89%，首层接近 0，末层低于 1%；长度增长无一致收益。
- 本机 7B Qwen 仅有 GGUF，现有环境不能直接提取中间 Q/K，未用于激活实验。
- 实际交接文档为 `项目管理\paper_study\工作日志_交接.md`。

## Pending
- 已完成 GitHub 归档、远程 commit/tree/manifest 核对及本机/服务器临时目录清理。

## Key files
- `pade_reference.py`
- `test_pade.py`
- `REPRODUCTION_REPORT.md`
- `results_qwen3_0.6b_activations.csv`
- `WORK_LOG.md`

## Handoff notes
- 需要恢复时从 GitHub 或本目录归档获取；不要将本机临时目录删除状态提交到其他项目。
