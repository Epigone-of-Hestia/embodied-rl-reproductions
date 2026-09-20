# PADE 机制级复现

该目录实现论文 PADE 的可运行机制级参考模型：INT8 Q/K 点积、二补码 bit-plane/bit-serial 累加，以及 BUI-GF 保守剪枝和 dense 对照统计。

## 运行

```powershell
python test_pade.py
python run_experiment.py
.\.venv\Scripts\python.exe run_qwen_activation_experiment.py
```

`bui_gf_pruned_attention` 只在未处理 bit 平面的保守上界仍低于阈值时提前终止，因此不会剪掉真实分数达到阈值的 pair（在本模型的阈值定义下）。统计包括总 pair、完成/剪枝 pair、处理 bit-plane 数和剪枝率。

这是算法/机制级复现，不包含 BS-OOE、ISTA 的周期精确硬件建模，也不能用于宣称论文中的 ASIC 面积、功耗、7.43x 加速或 31.1x 能效数字。

新增 `pade_cycle_model.py` 是一个论文参数驱动的简化周期模型，覆盖 dense、BUI-GF、BS-OOE 和 ISTA 的相对周期、PE 利用率、SRAM/HBM 流量以及 QK lane、KV SRAM、HBM 带宽敏感性。它使用论文公开的阵列/存储/时钟参数，并将未公开的调度、bank 冲突、softmax 和 tile 更新细节写成显式近似；不能等价于 RTL、Verilator、Ramulator 或 ASIC 结果。运行 `python test_cycle_model.py` 和 `python run_cycle_model.py` 可重建结果。

真实激活实验使用本机已有 `Qwen3-0.6B`，采集第 1/14/28 层的 pre-RoPE `q_norm/k_norm` 输出。它没有模拟 RoPE、causal mask、softmax、V 阶段或硬件执行时间，因此仍属于机制代理实验。

服务器镜像实验脚本 `run_qwen7b_mirror_experiment.py` 使用 Qwen2.5-7B-Instruct HF 权重，在线采集选定层 `q_proj/k_proj`，应用实际 RoPE、causal mask 和逐 row threshold。默认只采样 3 层和 5 个 Q head，结果写入 `results_qwen2.5_7b_activations.csv`；它仍是机制工作量代理，不是端到端加速测试。

实际交接文档为 `D:\ChatGPT工作区\论文下载与阅读\项目管理\paper_study\工作日志_交接.md`。
