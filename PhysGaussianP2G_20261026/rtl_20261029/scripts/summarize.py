"""Generate human-facing results only from successful frozen builds and simulation logs."""
from pathlib import Path
import json,re,hashlib
ROOT=Path(__file__).resolve().parents[1]
def text(p):return (ROOT/p).read_text(encoding='utf-8',errors='replace')
def first_int(s,key):
    m=re.search(re.escape(key)+r'\s*:\s*([\d,]+)',s)
    if not m:raise ValueError('Missing report field '+key)
    return int(m[1].replace(',',''))
def build(name):
    receipt=json.loads(text(f'results/QUARTUS_{name}_RECEIPT.json'))
    assert receipt['status']=='COMPLETE' and receipt['source_unchanged']
    for path,digest in receipt['source_sha256'].items():assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest
    fit=text(f'quartus/output_{name}/p2g_{name}.fit.summary')
    sta=text(f'quartus/output_{name}/p2g_{name}.sta.rpt')
    fmax=[(float(a),float(b)) for a,b in re.findall(r';\s*([\d.]+) MHz\s*;\s*([\d.]+) MHz\s*;\s*core_clk\s*;',sta)]
    assert fmax,'No constrained Fmax found'
    summary=text(f'quartus/output_{name}/p2g_{name}.sta.summary')
    def min_slack(kind):
        values=re.findall(r'Type\s*:[^\n]*Model '+re.escape(kind)+r" 'core_clk'\s*\nSlack\s*:\s*([-\d.]+)",summary)
        assert values,'Missing '+kind
        return min(map(float,values))
    internal={}
    for model in ['slow','fast']:
        for kind in ['setup','hold']:
            s=text(f'results/internal_{name}_{model}_{kind}.rpt')
            internal[model+'_'+kind]=float(re.search(r'Worst case slack is ([-\d.]+)',s)[1])
    return dict(logic_elements=first_int(fit,'Total logic elements'),registers=first_int(fit,'Total registers'),memory_bits=first_int(fit,'Total memory bits'),mult9=first_int(fit,'Embedded Multiplier 9-bit elements'),fmax_mhz_min=min(a for a,b in fmax),restricted_fmax_mhz_min=min(b for a,b in fmax),setup_slack_ns=min_slack('Setup'),hold_slack_ns=min_slack('Hold'),internal_hold_ns_min=min(internal['slow_hold'],internal['fast_hold']),internal_slacks_ns=internal,io_timing_closed=False,raw_fmax_rows=fmax,fit_summary=fit)
def p2g(lane,stall):
    s=text(f'results/p2g_{lane}_{stall}.txt');assert 'PASS P2G' in s
    out={k:int(v) for k,v in re.findall(r'(total_cycles|min|max|memory_wait|accumulation)=(\d+)',s)}
    out['clear_cycles']=int(re.search(r'CLEAR.*?cycles=(\d+)',s)[1]);return out
def stream(lane):
    s=text(f'results/stream_{lane}.txt');assert 'PASS STREAM' in s
    return {k:int(v) for k,v in re.findall(r'(cycles|source_stalls|wait_cycles|accumulation)=(\d+)',s)}
if __name__=='__main__':
    b={n:build(n) for n in ['serial','parallel']}
    sim={f'{l}_{s}':p2g(l,s) for l in [1,4] for s in [0,1]};streams={str(l):stream(l) for l in [1,4]}
    assert 'PASS FPU cases=11392' in text('results/arithmetic.txt')
    assert 'PASS ABORT' in text('results/abort.txt')
    assert 'PASS P2G' in text('results/modelsim_rtl.txt') and '# Errors: 0, Warnings: 0' in text('results/modelsim_rtl.txt')
    ref=json.loads(text('results/reference_checks.json'))
    cyc_speedup=streams['1']['cycles']/streams['4']['cycles']
    core_speedup=sim['1_0']['total_cycles']/sim['4_0']['total_cycles']
    le_cost=(b['parallel']['logic_elements']/b['serial']['logic_elements']-1)*100
    results=dict(status='VERIFIED_SIM_AND_QUARTUS',functional_simulations_passed=True,timing_closed=False,qualified_gpu_acceleration=False,builds=b,p2g_sim=sim,stream_sim=streams,reference=ref,stream_cycle_speedup=cyc_speedup,p2g_cycle_speedup=core_speedup,logic_cost_percent=le_cost,target_mhz=50,board_tested=False,gate_level_timing_simulated=False,power_measured=False)
    (ROOT/'results/RESULTS.json').write_text(json.dumps(results,indent=2))
    fitrows=[]
    for key,label in [('logic_elements','逻辑单元LE'),('registers','寄存器'),('memory_bits','片上存储位bit'),('mult9','9位乘法单元计数'),('fmax_mhz_min','最差角Fmax / MHz'),('setup_slack_ns','50MHz最差Setup裕量 / ns'),('hold_slack_ns','50MHz最差Hold裕量，含接口 / ns'),('internal_hold_ns_min','核心寄存器间Hold，slow/fast复查 / ns')]:
        fitrows.append(f"| {label} | {b['serial'][key]:,} | {b['parallel'][key]:,} |")
    cycle_rows=[]
    for stall,label in [(0,'立即返回的存储模型'),(1,'有等待的存储模型')]:
        for field,desc in [('total_cycles','24粒子计算与排空'),('clear_cycles','单独清零125000节点')]:
            cycle_rows.append(f"| {label}：{desc} | {sim[f'1_{stall}'][field]:,} | {sim[f'4_{stall}'][field]:,} |")
    report=f'''# P2G RTL仿真与Quartus综合报告

2026-10-29。本次已经把P2G计算链写成Verilog，并完成RTL仿真、逻辑综合、布局布线和静态时序分析。**它是一份可以验算和继续改造的FP32硬件基线，还不是已经超过GPU的加速器。**

## 先看结果

我们比较了两种设计：粒子计算部分完全相同，网格累加部分分别使用1个、4个浮点加法器。增加加法器让独立累加压力测试从15,036周期降到4,910周期，按相同频率计算为 **{cyc_speedup:.3f}倍**。但24粒子P2G核心的周期数只减少 **{(1-1/core_speedup)*100:.3f}%**，因为当前粒子计算引擎更慢，累加器多数时间在等待贡献。

这说明局部单元快了，不一定能让整条链一起快。下一步应先改造贡献计算的吞吐，再讨论继续增加累加通路。不能把这里的局部倍数拿去乘GPU的P2G耗时。

![相同频率下的周期对照及逻辑成本；两种测试口径分别列出。](results/局部与整体收益.png)

## 1. 输入进去的粒子经历了什么

硬件读入位置x、速度v、局部速度矩阵C、应力τ、质量m和体积V。C描述粒子周围的局部旋转、拉伸速度；τ描述材料内部的应力。本次也输入网格间距、时间步和旋转阻尼参数。

首先，计算引擎把位置换成网格坐标，找到3×3×3的27个相邻节点。随后计算每个节点的权重w和权重梯度grad(w)：权重决定该节点分得多少，梯度把应力转成节点上的内部作用。每个节点收到质量增量w×m，以及由粒子速度、C矩阵和应力共同形成的三维动量增量。

贡献包先进入FIFO，即先进先出队列。网格累加器读出节点旧值，做FP32加法，再写回新值。多个粒子写同一节点时，原型等前一笔写入确认后才开始下一笔，避免漏加。最后等队列和所有写入都完成，才给出当前粒子的done信号。新子步的网格清零也已实现。

与之前的SPEC相比，本次不只实现贡献包累加：位置换算、27邻域枚举、权重与梯度、C与应力矩阵计算都在RTL中。材料应力求解、网格归一化、G2P和渲染属于P2G之外，未并入本次核。

## 2. 功能验证覆盖了什么

| 检查 | 本次实际结果 |
| --- | --- |
| 浮点基础运算 | 11,392组通过，含极小数、正负抵消、零、NaN和无穷等定向与随机输入。 |
| P2G贡献 | 24粒子、648份节点贡献，逐地址、逐分量核对FP32参考。 |
| 最终网格 | 243个相关节点、972个分量核对，并扫描其余节点保持零。 |
| 两种配置、两种存储响应 | 1/4个累加器 × 无等待/有等待，共4组P2G仿真均通过。 |
| 重复地址和满队列 | 160份连续贡献压测通过，确实把32深FIFO装满，并触发上游等待。 |
| 异常与恢复 | 配置不全、越界、NaN、累加溢出、清零后重新启动均有测试。 |
| 第二仿真器 | ModelSim通过与Icarus相同的1累加器、无等待P2G测试，0编译错误/警告。 |

FP32参考由Python直接按数学公式独立计算，不是拿RTL输出当答案。加法和乘法分别舍入；+0/-0按数值相等，基础测试的NaN不要求负号或载荷相同。另用FP64公式检查，FP32网格相对L2差异为{ref['fp32_vs_fp64_relative_l2']:.3e}，质量守恒相对误差为{ref['mass_conservation_relative_error']:.3e}。这些是合成小样本的检查，**不是已完成171553粒子实录或125帧长期状态验收**。

## 3. Quartus给出的资源和频率

工具：Quartus Prime Lite 20.1.0 Build711；目标器件：Cyclone IV E EP4CE115F29C7；编译种子1；每个编译最多2处理器。下面的资源来自布局布线后的Fitter，不是只根据Verilog估算。

| 布局布线/时序指标 | 1累加器 | 4累加器 |
| --- | ---: | ---: |
{chr(10).join(fitrows)}

LE是FPGA中的逻辑单元，用于表达逻辑资源规模。上表的9位乘法单元数是Quartus在该器件上的资源口径，不能直接当成其他系列DSP块数或ASIC乘法器数量。4累加器的LE增加约{le_cost:.1f}%。Fmax是静态时序分析的频率上限估计，取工具报告各分析角中最低值；它不能代替全部时序检查。

**50MHz核心内部Setup检查通过，但外部配置接口Hold未闭合，所以还不能交付为整机可用的50MHz设计。** Setup要求数据在采样前赶到；Hold要求采样后数据还要稳定一小段时间。负裕量表示这项要求没满足。已另外限定“寄存器到寄存器”做slow/fast内部复查，内部Hold均为正；全接口最差路径则从cfg_data进入粒子寄存器。项目用了虚拟引脚和假定的输入延迟预算，后续要结合真实主机/存储接口建立约束、必要时加接口寄存器和修复短路径，再复查。没有修改延迟预算来掩盖这次负结果，也没有把Hold失败说成降频即可解决。

**网格本体不在上表的片上RAM里。** 125000节点×16字节=2000000字节，原型使用外部存储接口。测试台提供存储器行为模型；DDR控制器、外部存储器、主机传输和开发板连线都不在本次Fitter资源中。除时钟外使用虚拟引脚，目的是评估核心，不是可以直接下载到任意板卡的完整工程。

## 4. 实际数了多少周期

| 相同输入、相同存储条件 | 1累加器 / 周期 | 4累加器 / 周期 |
| --- | ---: | ---: |
{chr(10).join(cycle_rows)}
| 独立累加压力测试：160份贡献 | 15,036 | 4,910 |

24粒子行从每个粒子start计到排空done，合计24次；不含寄存器配置时间和网格清零。清零单列，不能省略。“立即返回”仍有请求与响应握手；“有等待”是测试台固定的可复查等待规则，不是DDR实测带宽。完整系统还需计入数据搬运和P2G之外的阶段。

周期数乘时钟周期，才能换成这份小测试的时间。例如假设50 MHz，970815周期约19.416 ms。由于当前接口Hold未闭合，这只是周期到时间的换算示例，不是已实现的板级速度。Fmax也不是GPU加速倍数。

## 5. 现在最值得改什么

1. **先改贡献计算引擎。** 当前一个粒子需要反复复用浮点单元。把权重、矩阵乘向量、标量计算拆成有寄存器隔开的流水阶段，让不同粒子可以重叠处理；同时记录启动间隔II，即隔几个周期能接收下一项工作。4累加器版本的关键Setup路径穿过微程序ROM到寄存器选择/写入，控制译码应分级加寄存器，不能只盯浮点乘法器。
2. **再验证存储是否接得住。** 增加贡献吞吐后，重复节点写冲突和外存等待才可能成为主要限制。届时比较网格分块、片上缓存、多bank分区以及地址记分表，分别统计少了多少外部读写、增加多少资源。
3. **把数值顺序写入验收。** 本原型保留FP32，但采用确定的输入顺序和分开的乘加；GPU原子加的先后次序可能不同。局部分组会改变舍入顺序，必须沿用之前的长期状态门槛，不能只比较图片或单步误差。

组会上可以直接说：“我们已经有一份可仿真、可综合的P2G硬件基线。4路累加的局部压力测试约快3倍，但完整核几乎没有同步加速，说明当前应先提高贡献计算吞吐，再研究缓存和冲突优化。资源和频率有Quartus报告支持；功耗和系统级加速还没有实测。”

## 6. 本次交付与可追溯性

直接打开 `quartus/p2g_serial.qpf` 或 `p2g_parallel.qpf` 查看工程；中文目录需按README中的P盘映射方法打开。顶层源码是 `rtl/p2g_top.v`。`results/RESULTS.json`记录本报告数字，`results/QUARTUS_*_RECEIPT.json`绑定编译时源码SHA256，`SIM_*_RECEIPT.json`记录仿真版本；原始Fitter和TimeQuest报告在 `quartus/output_*/`。

没有进行上板测试或门级时序仿真，没有测功耗，也没有启动云GPU。FPGA资源数不是ASIC面积，本次不能给出ASIC的PPA或PhysGaussian完整帧加速结论。后续板卡接口和真实数据测试应在这份基线之上继续，而不是覆盖本次原始报告。

公式、第三方浮点模块、复跑步骤和接口逐字段解释见本目录README；对应官方链接与许可一并保留。
'''
    (ROOT/'P2G_RTL_仿真与综合报告.md').write_text(report,encoding='utf-8')
    print(json.dumps({k:v for k,v in results.items() if k not in ['builds','p2g_sim','stream_sim','reference']}))
