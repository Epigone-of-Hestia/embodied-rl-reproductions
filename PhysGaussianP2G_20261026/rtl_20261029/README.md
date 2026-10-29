# P2G RTL：从设计图走到可仿真、可综合的FP32原型

2026-10-29。本目录沿用本组PhysGaussian复现的P2G接口，提供Verilog源码、独立参考计算、Icarus/ModelSim测试和Quartus工程。最新结果见 `P2G_RTL_仿真与综合报告.md`，原始工具输出在 `results/` 和 `quartus/output_*/`。

## 这次真正实现了什么

粒子仍用FP32，即每个数32位的浮点格式。输入包含位置x、速度v、局部速度矩阵C、应力τ、质量m、体积V，另有网格间距h、1/h、时间步dt和旋转阻尼系数rpic。硬件内部计算粒子落在哪个网格单元、27个邻居各占多少权重，然后计算它们应收到的质量和三维动量。

这份原型只实现P2G。材料步骤先算应力、网格归一化、G2P、渲染仍是完整系统中的其他模块。它也没有包含开发板的DDR控制器、PCIe接口和主机驱动。

```mermaid
flowchart LR
 A[配置口：粒子26个FP32数和4个参数] --> B[P2G engine：定位、权重、梯度、矩阵乘向量]
 B --> C[FIFO：暂存32份节点贡献]
 C --> D[Accumulator：读旧值、浮点加、写新值]
 D <--> E[外部网格存储接口：125000个128位节点]
 F[控制：清零、启动、排空、完成、报错] --> B
 F --> D
```

Engine是计算引擎；FIFO是先进先出队列；Accumulator是累加器。多个粒子写同一节点时，原型一次只保留一笔未完成的网格事务，等前一笔真正写完再读下一笔，因此不会让两笔计算读到同一个旧值并互相覆盖。

## 两种资源配置

- `p2g_serial`：一个网格浮点加法器，依次算质量、x/y/z动量。
- `p2g_parallel`：四个网格浮点加法器，同时算四个分量。它们共享相同的粒子计算引擎、FIFO、存储协议和FP32公式。

粒子计算引擎通过微程序复用一套加法、乘法及整数转换单元。这能先把完整运算链实现出来，便于逐项验算，但不是每周期接收一个粒子的高吞吐流水线。不要根据“已经是RTL”就推断它比GPU快。

## 文件怎样看

| 文件 | 用途 |
| --- | --- |
| `rtl/p2g_top.v` | 顶层接口和模块连接，建议从这里看起。 |
| `rtl/p2g_engine.v` | 粒子计算引擎和微程序控制。 |
| `rtl/program.hex` | 微程序ROM初始化，必须随工程一起保留。 |
| `scripts/assemble.py` | 把P2G运算顺序编成微程序，配有逐条清单。 |
| `rtl/fp_exec.v` | 把开源浮点单元接成请求/响应接口。 |
| `rtl/packet_fifo.v` | 队列满时让上游等待，防止丢包。 |
| `rtl/grid_accumulator.v` | 网格清零、读改写、1/4加法器和异常处理。 |
| `vendor/` | 固定提交的MIT许可FP32实现，保留COPYING和来源SHA。 |
| `scripts/make_vectors.py` | 从数学公式独立计算FP32参考和FP64守恒检查。 |
| `sim/tb_p2g.v` | 完整P2G核心及外部存储响应模型，未把存储模型当硬件。 |
| `sim/tb_stream.v` | 独立压测重复地址、满队列、等待、溢出和恢复。 |
| `sim/tb_arithmetic.v` | 浮点基础运算测试。 |
| `quartus/` | Quartus 20.1 Lite工程，目标EP4CE115F29C7。 |

## 怎样复跑

先运行 `python scripts/assemble.py` 和 `python scripts/make_vectors.py`，再运行 `python scripts/run_sim.py`。脚本使用本机 `D:/iverilog/bin/` 的Icarus，浮点测试和P2G测试通过才写PASSED回执。仿真结果中的周期数来自时钟沿计数，不是程序运行了多少秒。

ModelSim在 `sim/` 下以命令行执行 `vsim -c -do modelsim.do`。本次使用Quartus随附的ModelSim Intel FPGA Starter 2020.1。ModelSim和Icarus均是RTL行为仿真；未宣称完成门级时序仿真。

Quartus 20.1不能直接使用此项目的中文路径。本次通过Windows `subst P: <本项目绝对路径>` 临时映射同一批文件，未复制项目；然后运行 `python scripts/run_quartus.py serial` 或 `parallel`。P盘已被其他用途占用时应换一个空闲盘符，并同步脚本路径，不能覆盖现有映射。编译完成可解除本次映射；解除映射不删除源文件。GUI打开 `quartus/p2g_serial.qpf` 或 `p2g_parallel.qpf`，也需先做好上述映射并从P盘打开。

## 接口约定

`cfg_we`在空闲时写一个32位字；`cfg_addr`编号依次为：0–2位置、3–5速度、6–14行优先C矩阵、15–23行优先τ矩阵、24质量、25体积、26 h、27 1/h、28 dt、29 rpic。全部写完后将 `start` 拉高一周期。`skip_particle=1`对应跳过该粒子，不产生贡献。忙碌时配置写和新启动被忽略，外部调用方必须等空闲。

每个新P2G子步先拉高一次 `clear_start`，等待 `clear_done`，再依次送入所有选中粒子。`done`表示**当前粒子**的所有贡献已排空并得到写入确认，不代表整套MPM或一帧渲染完成。该接口不自带CPU/GPU传输驱动，也不自动遍历171553粒子。运行中不能同时启动清零和粒子。

网格接口每笔请求包含读/写标记、17位节点编号和128位数据。数据从低到高依次是质量、x/y/z动量。节点编号不是字节地址，接存储器时应乘16字节。请求 `valid` 和 `ready` 在同一上升沿为1才算接收；随后每笔读、每笔写都必须收到响应。写响应必须表示该值已对后续读取可见，不能只表示写进了尚未提交的缓冲。

SPEC用32位节点编号核算20字节贡献包；本原型针对50³节点，在核内只保留足够寻址的17位编号。因此FIFO实际载荷为32×(17+128)=4640 bit，即580字节，不是原SPEC逻辑包的640字节。四个数值分量仍各为FP32，未降低数值精度；实际外部总线对齐成本另计。

原型不支持乱序响应，一次只有一笔网格事务。所有时钟同域，不含跨时钟桥。存储器可以任意等待，但接口没有超时定时器；无响应时硬件会继续等待。仿真脚本设有超时，防止测试挂起。

报错码：1为输入非有限或非正h/1h、负dt；2为配置不全；3为27邻域越界；4为粒子运算产生非有限值；5为网格累加产生非有限值。中途报错可能已有其他节点被更新，不提供回滚；重新开始子步前必须清零。复位也不自动清空外部网格。

## 结果边界

浮点单元采用Round-to-nearest, ties-to-even，即就近舍入、正好中间时选末位为偶数，支持次正规数。乘法与加法分别舍入，没有FMA（融合乘加）。这不等于复现GPU的原子加执行顺序，也不等于已通过本组125帧长期物理状态门槛。

目标器件是用于本机资源/时序评估的Cyclone IV E型号，未推断你手里有这块板。除时钟脚外，核心端口是virtual pin（虚拟引脚），没有实际开发板连线。125000节点网格的2000000字节不计入本次片上RAM资源，因为它在外部接口后面；该存储器、控制器和系统传输的资源、功耗、带宽都需要后续另计。

时序结果是工具在指定器件、电压温度模型和约束下的分析值，不是上板实测频率；FPGA逻辑单元数也不是ASIC面积。没有根据仿真通过或逻辑综合成功填造功耗、实际帧率、GPU加速倍数。

## 依据

[本组使用的官方P2G源码固定版本](https://github.com/XPandora/PhysGaussian/blob/8339ed6aa2cd5d50e1001a254a3d95aea678a956/mpm_solver_warp/mpm_utils.py)；[开源浮点实现固定版本及MIT许可](https://github.com/dawsonjon/fpu/tree/c45d5e0a9f1b7e945e2be6770dbc1203825a05c4)；[Quartus官方命令行编译说明](https://docs.altera.com/r/docs/683325/18.1/intel-quartus-prime-standard-edition-user-guide-scripting/compilation-with-quartus_sh-flow?contentId=5PSudC70CmCwbRYIflapDg)。第三方浮点代码保持原样，其公开测试数量不是本次测试数量；本次以results中的日志和散列回执为准。
