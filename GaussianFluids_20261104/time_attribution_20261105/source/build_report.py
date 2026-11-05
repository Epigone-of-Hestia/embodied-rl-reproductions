import hashlib,json,math,shutil
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.platypus import Paragraph,Table,TableStyle
from reportlab.lib.styles import ParagraphStyle
N=Path(__file__).resolve().parent;W=N.parents[2];O=W/'会议与计划/20261105_GaussianFluids双设计/耗时重审';O.mkdir(parents=True,exist_ok=True)
D=json.loads((N/'results/TIME_ATTRIBUTION.json').read_text('utf8'));assert D['status']=='COMPLETE_ORIGINAL_ALGORITHM_TIMING';rank=D['low_overhead_GPU']['ranking'];by={x['stage']:x for x in rank};wall=D['low_overhead_GPU']['wall_s'];mean=D['diagnostic_mean_ranking']
pdfmetrics.registerFont(TTFont('CN','C:/Windows/Fonts/msyh.ttc',subfontIndex=0));pdfmetrics.registerFont(TTFont('CNB','C:/Windows/Fonts/msyhbd.ttc',subfontIndex=0))
INK='#16374A';BLUE='#245E8A';MUTED='#556B78';ORANGE='#A4541F'
body=ParagraphStyle('body',fontName='CN',fontSize=10.5,leading=17.5,textColor=HexColor(INK),wordWrap='CJK');small=ParagraphStyle('small',parent=body,fontSize=8.7,leading=13.8);heading=ParagraphStyle('head',parent=body,fontName='CNB',fontSize=12.5,leading=20,textColor=HexColor(BLUE))
P=O/'GaussianFluids_完整耗时重审与选题排序.pdf';c=canvas.Canvas(str(P),pagesize=(595.28,841.89));c.setTitle('Gaussian Fluids完整耗时重审与选题排序');pages=[];y=0
def page(title):
 global y
 if pages:c.showPage()
 pages.append(title);y=743;c.setFont('CNB',20);c.setFillColor(HexColor(INK));c.drawString(42,790,title);c.setStrokeColor(HexColor('#CAD8E1'));c.line(42,773,553,773);c.setFont('CN',8);c.setFillColor(HexColor(MUTED));c.drawString(42,30,'2026-11-05 / 原算法完整步实测 / 不扩展旧A/B硬件');c.drawRightString(553,30,str(len(pages)))
def p(text,kind='body'):
 global y
 q=Paragraph(text if '</' in text else escape(text),heading if kind=='head' else small if kind=='small' else body);_,h=q.wrap(511,800);assert y-h>52,(pages[-1],y,h,text[:70]);q.drawOn(c,42,y-h);y-=h+10
def table(headers,rows,widths,size=9):
 global y
 st=ParagraphStyle('cell',parent=small,fontSize=size,leading=size*1.5);data=[[Paragraph(escape(str(v)),st) for v in row] for row in [headers,*rows]];t=Table(data,colWidths=widths,repeatRows=1);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),HexColor('#EAF2F8')),('GRID',(0,0),(-1,-1),.4,HexColor('#CBD8E0')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]));_,h=t.wrap(511,800);assert y-h>52,(pages[-1],y,h);t.drawOn(c,42,y-h);y-=h+13

page('先看排序：RK4很大，但不是最大')
p('这次先测完整时间，再讨论选题。两次无插桩基线、一份低扰动GPU事件记录、两份完整阶段诊断，均执行原算法一个完整物理步；没有缩短迭代或省掉验证输出。')
table(['GPU计算段（含各用途）','实测GPU秒','占该完整步墙钟'],[[x['stage'],f"{x['gpu_seconds']:.3f}",f"{x['percent_of_kernel_profile_wall']:.2f}%"] for x in rank],[265,100,146])
p(f"本表来自低扰动记录：完整步{wall:.3f}秒，Taichi核净执行共{D['low_overhead_GPU']['Taichi_GPU_seconds']:.3f}秒。差额{D['low_overhead_GPU']['other_wall_time_not_pure_CPU']:.3f}秒还含Torch GPU计算、内存操作、Python/驱动与文件输出，不能全叫CPU开销。",'small')
p('结论：参数导数+原子累加是最大的单个核组，RK4紧随其后。上一轮的73.03%只是高斯求值次数，不能支持“RK4占73.03%的时间”。本次排序用的是实际GPU事件。','head')
p('选题建议：先评估RK4中的只读高斯场计算，避免一开始再次陷入全局梯度保序；参数导数核保留为第二候选。时间最大与最适合先做硬件是两个判断，不能只看其中一个。')

page('完整流程：每一块究竟做什么')
p('先分清两个对象：高斯是一组描述速度场的参数；查询点是每轮随机采样的空间位置。这里它们的数目同为64000，但不是一对一绑定的物质粒子。主训练生成器忽略形参n，实际用rand_like(positions)取点，不能按默认batch_size=8192估算。','small')
items=[('步首准备','载入同一第0帧检查点，克隆高斯状态并推进位置。已有初始化拟合不重复计入。'),('参考场RK4','RK4是四阶龙格—库塔积分。沿旧速度场回溯查询位置；四个积分阶段加终点求值，得到参考物理量。'),('当前场与J','第一遍扫描附近高斯，算速度和J。J是速度随位置变化的矩阵。每个查询访问最多27个空间桶，候选高斯数由分布决定，不是固定27个。'),('参数导数与累加','第二遍计算中心、尺度、旋转和速度各参数应怎样调整，并把贡献累加到梯度。原子加保证并发加法不丢失，但不自动保证它们的先后顺序。'),('误差与更新','组装物理误差、处理冲突与正则项，用Adam（自适应矩估计优化器）按梯度调整参数，然后清梯度、重建空间桶。'),('验证和输出','按原频率验证、按原停止条件继续迭代；输出VTI场、曲线与检查点。')]
for a,b in items:p(a,'head');p(b)
p('参考场后处理还会算旋度、螺度和小矩阵逆：分别表示局部旋转、速度与旋转的关系、以及坐标变换。它们由Torch执行，在时间表中单列，不混入RK4的Taichi核净时间。','small')

page('完整阶段时间表：前半部分')
p('以下两页按两次诊断的平均墙钟占比降序排列。每次诊断都用互斥时间段，父子调用不重复相加；各行加总为完整诊断时间。这里先将“验证”和“输出”整体归类，因此与前页按核种类统计的口径不同。','small')
def stage_rows(rows):return [[x['stage'],f"{x['mean_seconds']:.3f}",f"{x['mean_percent']:.2f}%",f"{x['min_percent']:.2f}–{x['max_percent']:.2f}%"] for x in rows]
table(['环节','平均秒','平均占比','两次占比范围'],stage_rows(mean[:11]),[255,73,73,110],8.8)
p('范围只是两次实测的最小值与最大值，不是统计置信区间。不同进程的原子调度会影响收敛轮数，所以平均秒不能拿来替代同工作量的加速比较。','small')

page('完整阶段时间表：后半部分')
table(['环节','平均秒','平均占比','两次占比范围'],stage_rows(mean[11:]),[255,73,73,110],8.8)
p('“混合”行包含核调用周围的缓冲创建、Torch操作、CPU发射及等待；本轮没有把它进一步硬拆成计算与搬运。“标签范围外”包括未单列的初始化和收尾。明确保留这些项，避免给出一张伪精确的100%算术分解表。')
p('“显式计时器读数/清表开销”只统计我们读GPU记录和清记录所花的时间，不代表同步诊断的全部扰动。额外同步也会改变CPU/GPU重叠，下一页给出对照。','small')

page('计时是否可信：基线、扰动与重复')
table(['运行','墙钟秒','投影轮数','稳定100轮中位秒'],[[x['name'],f"{x['wall_s']:.3f}",x['projection_epochs'],f"{x['steady_100_epoch_median_s']:.3f}"] for x in D['runs']],[160,95,88,168],8.8)
p('同一RTX3090、同一初始检查点、dt=0.02、相同原停止条件与输出。baseline是无插桩；kernel只记录Taichi原生GPU事件；attribution额外做阶段同步与标签归因。驱动导入和Taichi初始化在计时前；advance内的对象载入、首次核调用、验证和文件输出在计时内。','small')
table(['记录','参数导数+累加占Ti核时间','RK4占Ti核时间'],[[name.replace('attribution_','诊断'),f"{row.get('参数导数与原子累加',0):.2f}%",f"{row.get('RK4参考/位置推进',0):.2f}%"] for name,row in [('低扰动', {x['stage']:x['percent_of_Taichi_GPU'] for x in rank})]+[(x['name'],x['role_percent']) for x in D['concordance']]],[145,183,183],8.8)
p('稳定100轮时间去掉最前两段，用来观察扰动；它仍不能完全消除不同物理状态、分支和验证的影响。不能把两次整步时长差都归因于profiler，也不能把一次较快的原生运行称为算法加速。','small')
ratios={x['name']:x['steady_100_epoch_time_ratio_to_baseline_mean'] for x in D['runs']}
p(f"稳定100轮时间相对两次基线均值：kernel记录高{100*(ratios['kernel_rep0']-1):.2f}%，两次阶段诊断高{100*(ratios['attribution_rep0']-1):.2f}%和{100*(ratios['attribution_rep1']-1):.2f}%。这只是观测差异；三份GPU记录各核组占比相差不到0.16个百分点，热点顺序一致。",'small')

page('收益上限：快一个核，整步能快多少')
p('f是某核组占完整步的时间份额，S是这个核组的加速倍数。忽略新增传输和维护时，整步理想倍数为1÷(1−f+f÷S)。这是乐观边界，不是FPGA能达到的收益。')
rs=[]
for k in ['参数导数与原子累加','RK4参考/位置推进','场与空间导数J']:
 x=by[k];rs.append([k,f"{x['percent_of_kernel_profile_wall']:.2f}%",f"{x['ideal_stage_2x_system_speedup']:.3f}×",f"{x['ideal_stage_4x_system_speedup']:.3f}×",f"{x['ideal_max_system_speedup']:.3f}×"])
f=(by['RK4参考/位置推进']['gpu_seconds']+by['场与空间导数J']['gpu_seconds'])/wall
rs.append(['两个只读核组合',f'{100*f:.2f}%',f'{1/(1-f+f/2):.3f}×',f'{1/(1-f+f/4):.3f}×',f'{1/(1-f):.3f}×'])
table(['假设加速对象','份额f','该段2倍','该段4倍','该段无限快'],rs,[180,77,80,80,94],8.7)
p('最后一行只是把两个不重叠核组的测得时间相加：能否共用硬件，仍要逐位核对各自表达式。不能为了共用引擎改写原数学运算。')
p('真正落地还要扣除：查询输入与输出搬运、参数/空间桶缓存维护、DDR访问、配置和异常恢复。若这笔新增时间大于省下的时间，局部核变快仍可能让整步更慢。')
p('旧A/B只试图减少第二遍里的一部分重复求值，并未消除整个参数导数核，更未消除RK4。高拒绝率不是该核等比例提速的证据；必须独立测出被省掉的那部分时间。','head')

page('落地门槛：硬件必须打败哪份预算')
batches=[]
for k in ['训练参数导数主核','训练RK4主核','训练场/J主核']:
 xs=[x for x in D['training_batches'] if x['stage']==k];batches.append([k,f"{min(x['mean_GPU_ms_per_batch'] for x in xs):.3f}–{max(x['mean_GPU_ms_per_batch'] for x in xs):.3f}",str(xs[0]['Q_per_batch'])])
table(['原GPU主核','每批GPU平均毫秒范围','每批查询点'],batches,[201,170,140],9)
p('例如只把RK4移到FPGA：计算、查询输入、结果返回和接口维护加起来，必须低于上表原GPU的约16毫秒预算，才有整步净收益。不能只比较FPGA内部计算拍数。')
ib=D['interface_budget']
table(['从源码复算的载荷','字节数','含义'],[['旧高斯参数',f"{ib['FP32_Gaussian_parameter_bytes']:,}",'64000×13个FP32；不含空间桶'],['一批RK4查询输入',f"{ib['RK4_query_payload_bytes']:,}",'64000×3个FP32'],['一批RK4完整返回',f"{ib['RK4_full_return_payload_bytes']:,}",'位置3+形变9+速度3+J9，各FP32']],[153,100,258],8.8)
p('这是接口逻辑载荷，不是测得的PCIe或DDR流量。经CPU中转还会多出GPU↔CPU搬运；对候选高斯的重复DDR读取也远大于接口载荷。旧小FPGA是否容纳参数、缓存能否命中，必须先核算。','small')
table(['数据','何时改变'],[['旧高斯/旧桶','一个物理步内只读；跨步换版本'],['当前高斯/当前桶','每次Adam更新后改变'],['查询点/RK4中间点','每轮重新采样；积分阶段之间有依赖']],[175,336],8.8)
p('只读旧参数适合驻留，但参考结果不能跨轮直接复用，因为查询点变了。缓存参数子式也要匹配原指令的浮点舍入；上一轮形状预计算曾失败，不能直接重用。','small')

page('重新选题：先做什么，暂缓什么')
table(['开展顺序','时间证据与理由','下一道门槛'],[['1 评估RK4只读场计算','耗时第二大；旧场在同一步中保持不变，不需要跨查询写同一梯度。适合研究参数驻留、精确数据复用和多查询流水。','保留各积分阶段依赖、每次查询的候选累加顺序与FP32语义；先算DDR和接口代价。'],['2 参数导数核继续细分','最大核组，但求导、阈值判定和原子累加混在一起。不能再只看到原子操作就做一个通用散射器。','分清算术和冲突等待；全局原序合同未解决之前不扩充并行引擎。'],['3 检查Torch与封装开销','诊断已单列正则项、误差组装、缓冲、Adam及等待，有真实时间证据。','需要更细时间线才能区分CPU发射、GPU Torch核与拷贝；不能把墙钟差额全当CPU。'],['暂缓单做分桶/清零小模块','在本配置中占比小；即使单项明显提速，整体上限也很低。','只有进入大模块整体驻留的数据流后再评估融合收益。']],[106,247,158],8.6)
p('这是候选开展顺序，不是已经开做新设计。当前只完成时间归因与选题门槛修正；B机制创新、完整FP32/DDR硬件及全局保序仍没有因此获得验收。','small')

page('证据、边界与下一步验收')
p('能直接确认的内容','head')
p('原get_losses_ti先执行一遍Q循环计算场/J，再执行第二遍Q循环求参数导数。原生PTX的kernel_1与kernel_3分别对应这两遍；前者无浮点原子指令，后者包含原子加。本次直接分别读它们的GPU事件，没有删除运算后相减估算。')
p('仍不能确认的内容','head')
p('参数导数核内部，纯算术、数据读取与原子冲突各花多少时间还没有独立量出。宿主限制性能计数器，容器无相应管理能力；本轮没有改驱动，也没有伪造核内停顿/带宽占比。热点已定位，不等于“计算受限还是访存受限”已判断。')
p('下一步设计的通过条件','head')
p('先给候选完整数据流和工作量边界，再给同精度吞吐/存储/接口模型，最后用同工作量与完整步复核净收益。只读场计算也必须逐位保持原表达式与候选求和顺序；不能减少RK4阶段、改物理模型或降精度。')
table(['可追溯证据','相对任务目录'],[['五个完整步与各自轮数','各运行RUN.json与原始日志'],['原生GPU事件和互斥墙钟','TIME_ATTRIBUTION.json；attribution_rep*/RUN.json'],['kernel角色和权限边界','KERNEL_ROLE_AUDIT.json；SOURCE_CHECK.json'],['原输入、输出与源码身份','OUTPUT_SANITY.json；SOURCE_MANIFEST.json；DRIVER_MANIFEST.json']],[145,366],8.8)
p('论文 PDF：<link href="https://xjr01.github.io/files/GaussianFluids.pdf" color="#245E8A">Gaussian Fluids 官方论文</link>；代码固定提交：<link href="https://github.com/xjr01/Gaussian-Fluids-Code/tree/1aaa0e9656d95f1d34730c12fb46f2b72df66e65" color="#245E8A">1aaa0e9 官方源码</link>。','small')
c.save()
shutil.copyfile(N/'results/TIME_ATTRIBUTION.json',O/'完整耗时原始汇总.json')
lines=['Gaussian Fluids完整耗时排序（2026-11-05）','以下是GPU真实事件时间，不是求值次数。分母为该次完整步墙钟。']
for x in rank:lines.append(f"{x['stage']}：{x['gpu_seconds']:.3f}秒，占{ x['percent_of_kernel_profile_wall']:.2f}%。")
lines+=['','完整阶段互斥墙钟排序（两次同步诊断平均，包含验证/输出，不重复计父子调用）']
for x in mean:lines.append(f"{x['stage']}：{x['mean_seconds']:.3f}秒，平均{x['mean_percent']:.2f}%，两次范围{x['min_percent']:.2f}–{x['max_percent']:.2f}%。")
lines+=['','结论：参数导数+累加时间最大，RK4第二；按硬件可落地性先评估只读RK4路径，再细分导数核。73.03%是旧求值次数，不能当时间占比。','同核原子耗时、真实DDR瓶颈尚未隔离；完整五步双设计验收仍未通过。']
(O/'组会可复制的耗时排序.txt').write_text('\n'.join(lines)+'\n',encoding='utf8');(N/'REPORT_MANIFEST.json').write_text(json.dumps(dict(pages=pages,file=P.name,sha256=hashlib.sha256(P.read_bytes()).hexdigest()),ensure_ascii=False,indent=2),encoding='utf8');print('Built',len(pages),'pages:',P)
