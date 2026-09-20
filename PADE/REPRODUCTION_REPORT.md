# PADE 机制级复现报告

## 范围

本阶段复现 PADE 的机制级部分：INT8 Q/K 点积、二补码 bit-plane/bit-serial 累加，以及带保守上界的 BUI-GF 剪枝。该实现不是 RTL、周期精确仿真或 ASIC 综合，不能用于宣称论文中的加速、能效、面积或功耗数字。

## 已验证内容

- `bit_serial_dot` 与密集 INT8 `Q @ K.T` 在随机矩阵上逐元素一致。
- BUI-GF 只剪去上界低于阈值的 pair；保留 pair 的输出与 dense 结果一致。
- 统计剪枝率和处理 bit-plane 数量。
- 测试命令：`python test_pade.py`
- 本机结果：退出码 `0`。
- 固定 seed 实验输出见 `results_mechanism.csv`；keep fraction 1.0/0.75/0.5/0.25 对应观测剪枝率 0/24.93/49.93/74.93%。
- 修正残差上界重复乘 head dimension 和固定工作量计数后，toy 数据的 K-plane pair 工作节省为 2.27%/5.97%/12.38%（keep 0.75/0.5/0.25），且误剪为 0。

## 本地 Qwen 激活实验

使用本机已有 `Qwen3-0.6B`（28 层，HF safetensors），CPU 前向采集第 1/14/28 层 pre-RoPE `q_norm/k_norm` 激活，测试 32/64/128/256 token。完整结果见 `results_qwen3_0.6b_activations.csv`。

| 层 | keep | 32 token 工作节省 | 256 token 工作节省 |
|---:|---:|---:|---:|
| 0 | 0.25 | 0.088% | 0.047% |
| 13 | 0.25 | 6.678% | 7.891% |
| 27 | 0.25 | 0.924% | 0.441% |

全部 36 个配置的 `false_prunes` 均为 0。中间层有可见提前终止，首层和末层很弱；序列增长没有带来跨层一致提升。因此在该模型和代理设置下，无预测器机制的计算节省具有明显层依赖，不能据此声称短序列端侧有稳定加速。

本机另有 `Qwen2.5-7B-Instruct Q4_K_M` 分片 GGUF（约 4.36 GB），但当前没有能暴露其中间 Q/K 的运行器；本次未把 7B 文本生成吞吐冒充 PADE 机制验证。

## 实现文件

- `pade_reference.py`：机制级参考实现。
- `test_pade.py`：最小正确性和统计测试。
- `README.md`：运行方式和边界说明。
- `run_experiment.py`：固定 seed 机制实验。
- `results_mechanism.csv`：实验结果。
- `run_qwen_activation_experiment.py`：本地 Qwen 激活采集与机制实验。
- `results_qwen3_0.6b_activations.csv`：36 个 Qwen 层/长度/keep 配置结果。
- `run_qwen7b_mirror_experiment.py`：服务器 Qwen2.5-7B post-RoPE/causal 采样实验脚本。
- `results_qwen2.5_7b_activations.csv`：7B 3 层 × 3 长度 × 3 keep 配置、5 个采样 Q head 的结果。

## 结果边界

Qwen3-0.6B 实验仍是 pre-RoPE、无 causal mask 的机制代理；新增 Qwen2.5-7B 实验使用 post-RoPE `q_proj/k_proj`、causal valid mask 和逐 query row 阈值，但只采样 5 个 Q head，仍没有模拟 softmax/V、ISTA、BS-OOE、存储访问或真实端侧时延/能耗。当前结果不是作者官方代码结果，也不是论文级完整复现，不能复现或声称 `7.43x` 加速、`31.1x` 能效、4.53 mm2 面积和 591 mW 功耗。

## Qwen2.5-7B 镜像实验

通过 `HF_ENDPOINT=https://hf-mirror.com` 从镜像下载 Qwen2.5-7B-Instruct HF safetensors，服务器 RTX 3090 在线 hook 选定层的 `q_proj/k_proj`，应用模型实际 RoPE，并只统计 causal 下三层和五个采样 Q head。模型配置 `use_sliding_window=false`，因此本实验的下三角 valid mask 与模型注意力可见性一致。

| 层 | keep | 128 token 工作节省 | 512 token 工作节省 |
|---:|---:|---:|---:|
| 0 | 0.75/0.50/0.25 | 0.00%/0.01%/0.09% | 0.00%/0.03%/0.18% |
| 15 | 0.75/0.50/0.25 | 1.12%/3.48%/7.77% | 1.18%/3.70%/8.27% |
| 27 | 0.75/0.50/0.25 | 1.18%/3.64%/8.34% | 1.01%/3.67%/8.36% |

27 个配置的 `false_prunes` 全为 0。7B 的中后层提前终止比本机 0.6B 的首/末层结果更稳定，但仍是机制工作量代理，不等于端到端 attention 加速。

## 交接与归档状态

实际交接文件为 `D:\ChatGPT工作区\论文下载与阅读\项目管理\paper_study\工作日志_交接.md`。GitHub 归档、远程 commit/tree 核对及本机临时目录清理尚未执行；完成前不得删除本机复现目录。

## 服务器复核与本阶段终点

2026-09-20 复核了 AutoDL 服务器：RTX 3090 24 GB，Miniconda 环境中的 PyTorch 2.5.1+cu124、Transformers 4.51.3 可用；镜像下载完成 Qwen2.5-7B-Instruct 后，7B 采样实验完成且 `false_prunes=0`。

此前阶段终点是“机制级复现完成”：现在额外加入了一个论文参数驱动的简化周期模型扩展，但它仍不构成周期精确、RTL 或 ASIC 复现。

## 论文参数驱动的简化周期模型扩展

为增加一个可审计的小阶段，新增 `pade_cycle_model.py`、`test_cycle_model.py`、`run_cycle_model.py` 和 `results_cycle_model.csv`。该模型采用论文公开的 128 条 QK bit-wise PE lanes、64-dim/lane、8 个 K bit-plane、32-entry scoreboard、8 个 BUI-GF 模块、8x16 V-PU、320 KB KV SRAM、32 KB Q SRAM、16x64-bit HBM2 pseudo-channels、2 Gbps/channel、50 ns tRC 和 800 MHz 等参数。

由于论文没有公开完整 RTL、banking、调度 trace、softmax 时序或 ISTA 实现细节，模型明确采用以下近似：QK 工作按 pair-plane 数除以 lane 数计周期；BUI-GF 使用 Qwen2.5-7B 第 27 层、512 token、keep=0.25 观测到的 8.36% pair-plane 工作节省作为示例输入；BS-OOE 以 `max(QK, V+softmax)` 表示阶段重叠并去除中间 score 流量；ISTA 以 active tile 比例和 tile-local softmax/update 工作表示。SRAM/HBM 流量是容量和流式访问的模型估计，不是实测 trace。

在 512x512、head/value dim=128、keep=0.25、ISTA active tile=0.50 的示例场景中：

| 模式 | 总周期 | QK 周期 | HBM bytes | SRAM stream bytes | PE 利用率 |
|---|---:|---:|---:|---:|---:|
| dense | 559,184 | 32,768 | 524,288 | 34,209,792 | 1.000 |
| BUI-GF | 161,653 | 30,029 | 131,072 | 8,650,752 | 1.000 |
| BS-OOE | 131,072 | 30,029 | 0 | 8,519,680 | 1.000 |
| ISTA | 73,832 | 16,384 | 16,384 | 4,341,760 | 1.000 |

这些数字只表示本模型内的相对趋势，不是论文 ASIC 结果。敏感性扫描显示：dense 在 HBM 1/2/4 Gbps 时为 561,232/559,184/558,160 cycles；BUI-GF 在 QK lanes 64/128/256 时为 191,682/161,653/146,639 cycles；KV SRAM 64 KB/320 KB/1 MB 时 dense 为 559,888/559,184/559,144 cycles。结果支持“阶段融合和 QK 并行度值得进一步研究”的方向，但不能反推出 `7.43x`、`31.1x`、面积或功耗。

扩展测试：`python test_cycle_model.py` 输出 `3 cycle-model tests passed`；原机制测试 `python test_pade.py` 输出 `4 mechanism tests passed`。
