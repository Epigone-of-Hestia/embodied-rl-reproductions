"""Create the Chinese presentation-ready summary from verified JSON evidence."""
from pathlib import Path
import json,sys

evidence=Path(sys.argv[1]).resolve();dest=Path(sys.argv[2]).resolve();tag='campaign-v4b-20261026'
s=json.loads((evidence/'SUMMARY.json').read_text(encoding='utf-8'));a=s['primary'];lines=[]
def para(t):lines.extend([t,''])
def table(h,rows):
    lines.append('| '+' | '.join(h)+' |');lines.append('| '+' | '.join(['---']*len(h))+' |')
    lines.extend('| '+' | '.join(map(str,row))+' |' for row in rows);lines.append('')
para('# PhysGaussian：P2G 优化实测报告')
para('实验批次：2026-10-26；单张 RTX 3080 Ti。先看完整流程，再看单个算子。此报告补充原组会方案中的实测结果，不把设计草案当作硬件成果。')
rows=[]
for v,label in [('B0','原版'),('S1','只排序编号'),('C0','CUDA 直接累加对照'),('G1','每步排序＋动量合并'),('G2','16 步复用编号＋动量合并')]:
    t=a['timing'][v];q=a['quality'].get(v);ratio=t.get('paired_speedup')
    rows.append([v+' '+label,f"{t['median_process_mean_ms']:.2f}",'1.000' if not ratio else f"{ratio['median']:.3f}",
        '基线' if not ratio else f"{ratio['bootstrap_95'][0]:.3f}～{ratio['bootstrap_95'][1]:.3f}",
        '参考' if not q else '通过' if q['all_engineering_gates'] else '未全部通过'])
table(['版本','完整时间 ms/帧','速度比','95% 区间','质量门槛'],rows)
para('时间是每个进程 20 个正式帧的均值，再取 5 个进程的中位数；速度比则先计算每轮 B0/候选，再取 5 轮的中位数。速度比大于 1 才更快，二者不是用表中两个时间直接相除得到同一个统计量。区间来自预先规定的 10,000 次配对重采样：重复抽取这 5 轮配对结果，观察速度比怎样波动。只有 5 对进程，仍属于小样本工程实验。')
g2=a['timing']['G2']['paired_speedup']
para(f"**最重要的结论：G2 的时间约少 {(1-1/g2['median'])*100:.1f}%，但未通过全部内部物理状态门槛，当前没有可宣布‘加速且质量全部合格’的版本。** S1 和 C0 更慢；G1 的局部合并抵消了大部分排序成本，完整流程仍没有净提速。这些负结果都保留。")
para('## 1. 我们到底改了什么')
para('MPM（Material Point Method，物质点法）让粒子保存物体状态，再借临时网格计算运动。P2G（Particle-to-Grid，粒子到网格）是其中的汇总步骤：每粒向周围 27 个网格节点贡献质量和三维动量。许多粒子写同一节点时，GPU 原版使用原子加，保证每一份贡献都能加进去。')
table(['版本','具体做法','它要回答的问题'],[
 ['B0','保留原 Warp P2G。Warp 是原程序把粒子计算变成 GPU 内核的工具。','建立同一张卡的基线。'],
 ['S1','在 GPU 上按邻域编号排序粒子 ID；粒子数组本身不搬家，计算公式保持原版。','只把邻近粒子排在一起是否划算？'],
 ['C0','采用和 G1 相同的 CUDA 计算代码，但每粒仍直接写网格；也包含排序。','分清后端代码变化与合并贡献的作用。'],
 ['G1','同一当前邻域内最多 8 粒先合并三维动量，再写全局网格；质量仍逐粒写。','减少全局累加是否足以支付排序和合并成本？'],
 ['G2','每 16 子步更新编号顺序；每步仍根据当前位置划分连续同邻域组。','能否少做排序，同时避免把已经移动的粒子分错组？']])
para('可以把它理解成多人给同一本账记账：原版每人分别写；G1 让写同一页的人先合并部分数字；G2 少重新排队。每个人自己的权重、应力和贡献仍然需要计算，绝不是拿一个粒子的结果替代整组。')
para('G2 缓存的是编号顺序，不缓存物理权重或旧邻域。若当前顺序变成 A、B、A，程序按三段处理，不把相隔的两个 A 强行视为同组。没有神经网络需要重新训练，也没有降低粒子数、网格或图片分辨率。')
para('计算位置也很明确：CPU 提交任务和保存图片；粒子状态常驻 GPU，邻域编号、排序和 P2G 数值运算都在 GPU 上。Warp 与 PyTorch 通过同一块显存的视图共享数组，没有把整张粒子表搬回 CPU 排序。G1/G2 在 GPU 的一组执行线程内，通过寄存器交换数据，先加动量；本版没有用共享内存缓存整块网格。G2 每步仍生成当前编号，省去的是多数步骤的重新排序。')
para('## 2. 如何保证这次比较公平')
table(['项目','固定条件'],[
 ['场景与设备','官方 ficus 盆栽；171,553 粒子；50×50×50 网格；单张 RTX 3080 Ti，12 GiB 显存。'],
 ['物理与输出','每子步 0.0001 秒，每帧 400 子步；FP32，即每个数使用 32 位浮点；800×800 图片；种子 42。'],
 ['正式时间','每版本 5 个独立进程，每进程预热 5 帧、测量 20 帧；版本顺序正反交替。'],
 ['计时范围','一帧完成的时间，含编号、排序、合并、模拟、必要同步、渲染和 PNG 输出。启动和首次编译另记，不混入稳定帧。'],
 ['长轨迹','每版本 5 个独立进程，每条 125 帧；固定相机，在第 1、6、32、65、96、125 帧比较状态和浮点图像。'],
 ['诊断分开跑','冻结输入回放、CUPTI 时序采集、分组统计另跑。它们的时间不能充当普通流程时延。']])
para('本次没有同时跑两个 GPU 测量任务。跨工具共享实际 GPU 队列，保留必要同步；先前去掉诊断开销得到的收益不计入本次 P2G 优化。旧 2080 Ti 的时间也没有拿来除以新 3080 Ti 的时间。')
para('N15 是新卡生成的 15 份输入，来自 5 条轨迹的早、中、晚状态；最初 375 次回放通过。H15 是旧实验的 15 份历史输入，46 个输入、参考输出和配置文件直接在服务器间迁移，并与原备份 SHA256 全部一致。本次 H15 每输入、每版本预热 20 次、正式测量 100 次，共 9,000 次回放，通过原有单步容差及恢复检查。')
para('## 3. 快了以后，结果是否还可靠')
table(['检查项','预先规定的要求','实际结果'],[
 ['网格单步输出','质量与动量逐元素满足 abs差 ≤ 1e-6＋1e-4×参考绝对值；恢复所有输入，不应写的字段不变。','N15 初始验证与 H15 正式回放通过。'],
 ['长轨迹位置 / 速度','位置最大差 ≤ 1e-3、RMSE ≤ 1e-4；速度最大差 ≤ 1e-2、RMSE ≤ 1e-3。','四个候选均通过。RMSE 是所有元素差值的平方平均后开方。'],
 ['形变和图像','F 与 F_trial 最大差 ≤ 1e-2、RMSE ≤ 1e-3；图像 PSNR ≥ 40 dB、平均绝对差 ≤ 0.005。','四个候选均通过。PSNR 衡量与原版浮点图像的接近程度，越高越接近。'],
 ['应力与局部运动 C','对独立原版重复的相对 L2 误差，候选额外增加的单侧上界 ≤ 0.001。共 12 个检查，并校正多次比较。','S1、C0 通过；G1、G2 未全部通过。']])
q=a['quality']['G2'];checks=q['checkpoint_comparisons'];end=[r for r in q['stress_C_noninferiority'] if r['frame_one_based']==125 and r['field']=='particle_stress'][0]
para(f"G2 的所有检查点中，最大位置差为 {max(r['state']['particle_x']['max_abs'] for r in checks):.6g}，最低图像 PSNR 为 {min(r['image']['psnr_db'] for r in checks):.2f} dB。但到第 125 帧，应力额外相对 L2 误差上界约为 {end['upper']:.5f}，高于预设 0.001。相对 L2 可以理解成‘整张状态表的差异大小，除以参考状态表的大小’。这里的额外误差还扣除了原版独立重复本身的差异，不是把原版固有波动全部算在优化头上。")
para('应力描述材料内部的拉、压和剪切；C 是局部速度变化矩阵，用于保留旋转和拉伸运动。它们会参与后续演化，所以画面接近不能替代内部状态检查。这些是本项目事先提出的工程门槛，不是论文作者给出的真实世界精度认证；未通过也不等于物体必然出现肉眼可见的失真。')
para('失败的早期方案同样保留：把质量和动量一起合并的组 32、组 8 版本，在后期输入出现约 1.56e-6 的质量差，超出当时逐元素容差。后来保留质量逐粒累加，只合并动量；没有通过放宽门槛把失败改成成功。当前长轨迹应力问题仍未解决，也没有更改门槛。')
para('## 4. 时间具体花在哪里')
para('CUPTI（CUDA Profiling Tools Interface，CUDA 性能分析接口）记录 GPU 活动及其 CPU 提交来源。本次五版本的第 6、65 帧共 10 份采集均通过归因检查；活动归因率 100%，无丢失记录。以下分别列出第 65 帧原版与 G2 的前五项。G2P（Grid-to-Particle，网格到粒子）把更新后的节点速度取回粒子；阻尼则用于减缓运动。')
rows=[]
for v in ['B0','G2']:
    prof=next(x for x in s['profiles'][v] if x['frame']==65)
    for x in prof['top_stages'][:5]:
        name=x['stage'];translations={'WP:p2g_apic_with_stress':'P2G 原版累加','P2G_scatter':'P2G 合并与写入','key_generation_and_sort':'排序相关 GPU 活动','WP:make_keys':'计算当前邻域编号','WP:compute_stress_from_F_trial':'材料和应力计算','WP:g2p':'G2P 取回网格速度','WP:zero_grid':'网格清零','WP:add_damping_via_grid':'网格速度阻尼'}
        rows.append([v,translations.get(name,name),f"{x['ms']:.3f}",f"{x['pct_gpu_activity']:.2f}%"])
table(['版本','GPU 活动','耗时 ms','占本帧 GPU 活动总时长'],rows)
para('这些占比的分母是“GPU 活动时长之和”。采集会影响运行时间；CPU 提交、GPU 计算和等待也可能重叠。因此不能把本表与首页完整时延拼成一个 100% 饼图，也不能把采集帧的时间当作正式加速比。')
rows=[]
for v in ['B0','S1','C0','G1','G2']:
    x=s['micro'][v];rows.append([v,f"{x['median_of_15_input_medians_ms']:.4f}",'未排序' if v=='B0' else f"{x['mean_of_input_mean_keys_sort_ms']:.4f}",f"{x['mean_of_input_mean_scatter_ms']:.4f}"])
table(['版本','H15 入口总时段中位数 ms','平均编号/排序时段 ms','平均散布时段 ms'],rows)
para('上表总时段先对每份输入的 100 次正式测量取中位数，再对 15 份输入取中位数；分段列先取每份输入的均值再平均，不能要求两列相加等于总时段中位数。事件时段包含键生成、排序和调用间隙，排除恢复与检查，属于热缓存下的单步诊断。G2 在冻结输入中仍按 16 步节奏排序，但输入不会像真实轨迹那样移动，所以首页完整时间更重要。')
para('## 5. 开始、中间、最后的画面')
para('下排为 G2，上排为 B0，均取同一固定相机、同一轮的第 1、65、125 帧。它们用于看演化和明显异常；图像误差结论来自浮点渲染数组，不能靠 PNG 肉眼判断应力是否正确。')
for v in ['B0','G2']:
    pictures=sorted((evidence/tag/f'quality_{v}_00').rglob('*.png'))
    if len(pictures)!=3:raise RuntimeError('three selected images required')
    for num,file in zip([1,65,125],pictures):
        lines.append(f'![{v}，第 {num} 帧]({file.relative_to(dest.parent).as_posix()})')
lines.append('')
para('## 6. 对后续算法和硬件设计有什么用')
rows=[]
for v in ['G1','G2']:
    for x in s['groups'][v]:
        if x['frame_one_based']==65:
            rows.append([v+' 子步 '+str(x['substep_zero_based']),f"{x['group_mean']:.2f}",f"{x['fraction_keys_changed_since_sort']*100:.2f}%",f"{x['logical_atomic_count_ratio_not_speedup']:.2f} 倍"])
table(['观测位置','实际平均每组粒子数','排序后邻域编号变化比例','逻辑累加：原次数/新次数'],rows)
para('质量仍有每粒 27 次累加，三维动量才按组合并，所以逻辑标量累加次数从 4×27×N 变成 27×N＋3×27×组数。即使每组恰好 8 粒，减少比也只有约 2.91 倍；这还不是实际显存事务数，更不是速度比。分组观测另跑，未混入普通计时。')
x=next(r for r in s['groups']['G2'] if r['p2g_call']==25600)
para(f"第 65 帧这个观测子步实际触及 {x['active_grid_nodes']} 个节点，占 125,000 节点的 {x['active_grid_fraction']*100:.2f}%。这提示片上局部缓冲值得研究，但不能只凭覆盖率低就断言稀疏网格更快：还要付出寻址、维护和冲突处理成本，而且网格清零本身并非当前最大时间项。")
table(['优先级','下一步可做的工作','必须拿出的证据'],[
 ['先解决数值问题','在同一 CUDA 后端下，比较直接累加、不同组大小、补偿求和或更高精度局部累加；逐步定位应力偏差。','保留原门槛；重跑相同输入与长轨迹。高精度可能更慢，必须同时报时间与误差。'],
 ['再降低组织成本','测试更便宜的分桶、按位排序、排序频率和局部更新；不要假定每步排序值得。','完整流程净收益，并检查移动后重新分组是否正确；不能只报散布内核。'],
 ['落实硬件 SPEC','把邻域相同的贡献先在片上合并，再经分银行网格存储写回；记录冲突、队列和回压。','逐周期仿真、真实读写次数、缓冲容量、合成后频率和面积；验证累加顺序与精度。'],
 ['扩展后再谈泛化','加入其他模型、材料和运动强度，测试分组利用率及稳定性。','至少新的独立场景与多次重复。不能把一个盆栽推广成所有 MPM 或所有 3DGS。']])
para('实际 sm86 二进制声明：直接累加 CUDA 内核每线程 96 个寄存器，合并版本 80 个；两者声明的共享与局部存储均为 0。这些是编译器资源信息，不是运行时占用率或芯片面积。容器未找到 ncu/nsys；宿主性能计数器设置受限且当前进程缺少相关管理能力，因此本次没有声称测得显存带宽、原子冲突停顿或硬件 PPA。PPA 是功耗、性能、面积；板卡整卡功率采样不能替代新加速器的 PPA。')
clock=s.get('clock_summary',{})
if clock:
    para('正式时间阶段另有每秒一次的频率与温度观察。它包含进程启动；下表只对 GPU 利用率至少 50% 的样本计算频率中位数，没有锁频，也不据此计算每帧能耗。')
    table(['版本','繁忙样本数','SM 频率中位数 MHz','整段温度范围 ℃'],[[v,str(clock[v]['samples_util_at_least_50pct']),str(clock[v]['busy_median_sm_mhz']),str(clock[v]['temperature_c_range'])] for v in ['B0','S1','C0','G1','G2']])
para('## 7. 复查入口、保存范围与交付边界')
para('源码：PhysGaussian 固定提交 `8339ed6aa2cd5d50e1001a254a3d95aea678a956`；准备工程固定提交 `dc28e1a0b505cc95e7cc0bec87b4516e053638e2`。Python 3.9.25、PyTorch 2.0.0＋cu118、Warp 0.10.1、Taichi 1.5.0、CUDA 工具链 11.8.89；CUDA 扩展按 sm86 重新编译。官方物理代码不改，优化在独立适配层中实现。')
para('主要证据：`SUMMARY.json` 为阅读入口；`analysis.json`、`protocol.json`、`code_identity.json` 为正式统计、事先门槛和代码身份；`H15_formal/result.json` 保存全部 9,000 条回放；各 `profile-summary.json` 保存时序归因；`group-statistics.json` 保存分组观测；边界检查包含 15 种情况、4 个候选，共 60 项通过。')
para('小证据包包含代码、配置、日志、结果 JSON 和 6 张选帧。本机不保存模型、NPZ 或完整时序轨迹；这些仍在当前服务器，云端文件大小与 SHA256 另有清单。本轮 GPU 实验尚未上传 GitHub，因此不能因有本机小证据包就认为释放实例后可完整恢复。旧源只迁移需要的 H15，并未恢复旧备份的全部 9,466 个文件。')
para('指定旧无卡源已经按单独授权关闭；当前 GPU 保持开机，仍会按量计费。本次没有执行当前 GPU 的关机、释放或初始化。')
para('论文原文：[PhysGaussian PDF](https://arxiv.org/pdf/2311.12198)。代码：[官方 PhysGaussian 仓库](https://github.com/XPandora/PhysGaussian)。计数器权限说明：[NVIDIA 官方说明](https://developer.nvidia.com/nvidia-development-tools-solutions-err_nvgpuctrperm-permission-issue-performance-counters)。本报告的时间与误差均来自本次实验，而不是上述网页的性能结论。')
dest.write_text('\n'.join(lines),encoding='utf-8')
print(dest)
