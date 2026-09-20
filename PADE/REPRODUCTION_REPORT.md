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

## 结果边界

Qwen 实验仍是 pre-RoPE、无 causal mask 的机制代理，没有模拟 softmax/V、ISTA、BS-OOE、存储访问或真实端侧时延/能耗。当前结果不是作者官方代码结果，也不是论文级完整复现，不能复现或声称 `7.43x` 加速、`31.1x` 能效、4.53 mm2 面积和 591 mW 功耗。

## 交接与归档状态

实际交接文件为 `D:\ChatGPT工作区\论文下载与阅读\项目管理\paper_study\工作日志_交接.md`。GitHub 归档、远程 commit/tree 核对及本机临时目录清理尚未执行；完成前不得删除本机复现目录。

## 服务器复核与本阶段终点

2026-09-20 复核了 AutoDL 服务器：RTX 3090 24 GB 空闲，Miniconda 环境中的 PyTorch 2.5.1+cu124、Transformers 4.51.3 可用；上传最新 `pade_reference.py` 和 `test_pade.py` 后，服务器测试输出为 `4 mechanism tests passed`。服务器没有 Qwen 7B 权重，`/root/autodl-tmp/huggingface` 为空，访问 `huggingface.co:443` 超时/不可达，因此没有伪造 7B 激活结果。

本阶段终点定为“机制级复现完成”：已覆盖 dense 对照、INT8 bit-serial、BUI-GF 保守剪枝、正确性、剪枝率、bit-plane 工作量和 Qwen3-0.6B 真实激活代理实验。BS-OOE/ISTA 的周期级扩展暂不作为完成条件，因为当前没有足够的硬件时序/存储参数支撑可审计的周期模型。后续若继续，须先获得可读取中间 Q/K 的 7B HF 权重或明确的硬件参数。
