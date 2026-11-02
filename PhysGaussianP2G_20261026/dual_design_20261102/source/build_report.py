from pathlib import Path
import json,html
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak,KeepTogether
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
H=Path(__file__).resolve().parent;F=json.loads((H/'文档/最终事实.json').read_text());assert F['status']=='PASSED'
O=H.parents[1]/'会议与计划/20261102_MPM双设计/展示文件';O.mkdir(parents=True,exist_ok=True)
pdfmetrics.registerFont(TTFont('Yahei','C:/Windows/Fonts/msyh.ttc',subfontIndex=0))
C=colors.HexColor
styles={k:ParagraphStyle(k,fontName='Yahei',fontSize=s,leading=l,spaceAfter=8,wordWrap='CJK',textColor=C('#183447')) for k,s,l in [('body',10.5,17),('small',9,14),('title',19,27),('h',12.5,20)]}
story=[]
def p(t,k='body'):story.append(Paragraph(t,styles[k]))
def page(title,intro):
 if story:story.append(PageBreak())
 p(title,'title');p(intro);story.append(Spacer(1,6))
def table(rows,widths):
 t=Table([[Paragraph(html.escape(str(v)).replace('\n','<br/>'),styles['small']) for v in r] for r in rows],colWidths=widths,repeatRows=1,hAlign='LEFT')
 t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),C('#eaf2f6')),('GRID',(0,0),(-1,-1),.4,C('#cdd8df')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]));story.extend([t,Spacer(1,9)])
def link(title,url):p(f'<link href="{html.escape(url,quote=True)}" color="#24668c">{html.escape(title)}</link>','small')
def pair(n,k,d):return next(x for x in F['server_pairs'] if x['particles']==n and x['distribution']==k and x['pair']==d)
def rtl(case,mode,lat=17):return next(x for x in F['rtl_rounds'] if x['case']==case and x['mode']==mode and x['latency']==lat and x['round']==1)
num=lambda x:f'{x:,}'
pct=lambda x:'约0%（略慢）' if -.0005<x<0 else f'{x:+.3f}%'

page('MPM-P2G双设计：实验与取舍','2026-11-02｜服务器性能模型、独立RTL仿真、Quartus布局布线。只改硬件执行与存储，保留物理公式和原序FP32。')
a=pair(16384,'uniform','A');b=pair(16384,'uniform','B')
table([['设计','本轮检验的想法','实际结论'],['A：小冲突缓冲','在64槽节点缓存旁增加2槽，少搬回被挤出的节点',f"均匀16384粒的模型系统周期减少率{pct(a['system_reduction_pct'])}，为负；LE增加25.48%。不能报净加速。"],['B：有界原序引用链','两粒一窗，先建链再逐节点累加；全窗提交后释放上下文',f"同负载模型系统周期减少率{pct(b['system_reduction_pct'])}。网格流量未优于强缓存基线，还多出引用搬运；不建议当前实现继续加规模。"]],[82,161,262])
p('表中“减少率=1−候选/基线”；负号表示更慢。服务器模型采用显式服务延迟假设，并非GPU测速。RTL结果另列，未把两类周期混算。')
p('完成了什么','h')
p('11项资料；算法五问；机制与SPEC；服务器72次运行（48次对应最终A/B）；60个RTL配置（48个对应最终版），每配置清零重跑两轮；最终6项边界回归；5配置Quartus（4个最终对照）。全收齐B弃用，负例仍保留。')
p('哪些验收仍未完成','h')
p('没有上板、真实DDR/主机接口测速、真实功耗或完整PhysGaussian长轨迹，应力/C的0.001物理门槛未验。B有脚本化稀疏执行等先例，“完全区别于任何现有机制”未能证明，此项不通过；不能把实现完整与机制首创混为一谈。')
p('组会可讲的结论：在严格逐次FP32合同下，少写网格不一定少搬数据；先把维护成本和强缓存基线算进去，再决定是否值得造更复杂的硬件。')

page('1 先看MPM在整套流程中的位置','物质点法（Material Point Method，MPM）用粒子保存物体状态，借临时网格让附近粒子相互传力。网格计算完，再把结果带回粒子。')
table([['顺序','输入 → 操作 → 输出','本轮范围'],['1 材料受力','粒子位置/速度/形变 → 材料公式 → 应力（内部受力）','共同上游，未在新后端实现'],['2 P2G','Particle to Grid，粒子到网格：每粒给27节点质量/三维动量','本轮只改贡献生成之后的更新后端'],['3 网格更新','节点动量÷质量 → 速度；加重力、处理边界','共同下游，未计入本轮P2G系统周期'],['4 G2P','Grid to Particle，网格到粒子：读27节点，更新粒子运动和形变','共同下游，未实现'],['5 重复/渲染','一个画面含很多物理小步；按需将Gaussian画成RGB图片','不是本轮RTL输出；RTL输出是更新后的网格']],[80,290,135])
p('历史热点，只用来说明为何选择P2G','h')
table([['2026-10-15独立GPU活动记录','毫秒','占GPU记录活动'],['P2G',285.85,'74.41%'],['G2P',53.07,'13.81%'],['材料受力',28.74,'7.48%'],['其他物理/其他GPU/清零/光栅化合计',16.512,'4.30%']],[290,80,135])
p('这些是旧ficus第65帧、384.172 ms记录的分母，来自保留的最终总结；不是本轮新GPU复测。旧100帧整帧平均394.682 ms中，物理及等待占91.95%；两种分母不能相乘。旧报告的归约/降精度建议不属于本轮许可手段。','small')
link('历史GPU证据入口','https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/tree/main/PhysGaussianPrep/results')

page('2 从一个粒子看27份贡献怎样产生','prepare表示“为本粒子准备公共数据”，consume表示“逐个邻居使用这些数据”。两段共同完成原来一样的算术，没有删物理计算。')
table([['环节','计算内容','作用'],['找邻居','将位置除以格距；确定相邻3×3×3节点','知道给哪27个节点送信息'],['算权重','按三个方向的二次B样条权重相乘；计算其空间梯度','决定每个节点分到多少；梯度用于受力贡献'],['prepare','处理C阻尼、质量/速度/应力中的同粒公共乘积','算一次，多次使用，不在27循环内重算'],['consume ×27','算质量Δm、三个方向动量Δp；组装128bit包','每个节点一份质量和三份动量'],['网格更新','读节点旧值 → 四次独立FP32加 → 写新值','把不同粒子的贡献接到同一节点的累计链上']],[78,270,157])
p('符号解释','h')
p('x是位置，v是速度，m是质量，w是分配权重，Δ表示“本次要增加的量”。C是局部仿射速度矩阵，用来描述粒子附近速度怎样变化；F才是形变梯度，描述材料变形。τ（tau）是应力矩阵。FP32是32位浮点数，每次加法都单独舍入。')
p('先把复杂量置零，看一个可手算的节点','h')
p('设粒子质量2，x方向速度4，C和应力都为0，该节点权重w=1/8。它收到Δm=2×1/8=0.25，Δp_x=0.25×4=1，另外两方向为0。节点原有质量1、x动量2，更新后变成质量1.25、x动量3。其他26节点各用自己的权重执行相同流程。')
p('固定指令统计：prepare 174条；consume 27×47=1269条；结束1条，共1444条。前端每粒769次乘法、631次加/减、6次数制转换保持不变；后端每粒27×4=108次FP32加也保持。')

page('3 五问分析：开销、切入点、现有方法与空白','第一问的完整步骤见前两页。本页逐项回答第二至第五问；未知占比写明未知，不用猜测填满表格。')
table([['环节 / 可攻击工作量','已知开销与边界','切入点、成熟方法、剩余问题'],['材料/G2P/渲染','旧GPU比例见第1节；本轮未单独测它们','不在A/B范围；不能将本轮速度写成整帧速度'],['prepare：174指令','旧24粒阶段均值3604.04拍；占该两阶段13.75%','公共子式外提已做。后续可压RF/ROM、流水化；本轮不改算术'],['consume：1269指令','旧均值22606.79拍；占两阶段86.25%','贡献生成仍是大工作量。双上下文/共享执行器已有本项目旧对照，不把收益叠到A/B'],['节点108次加/粒','朴素读改写864B/粒；实际取决于缓存','A减少冲突重复搬运；B把同节点原序链集中执行。加法本身不可删'],['清零125000节点','每步2MB；新模型和RTL均计入','懒清零需代次/活动表；本轮未采用，不能当免费收益'],['索引与搬运','A比较/交换；B建链/读链/清头均有代价','B真正要解决的是元数据总成本，而非单独降低grid字节']],[115,160,230])
p('现有路径','h')
p('RF（Register File，寄存器组）保存正在计算的中间数；ROM（Read-Only Memory，只读存储器）在此保存指令。压缩它们的容量或改善供数，是硬件改动，不是改物理公式。','small')
p('GPU-MPM采用映射、分块、局部归约和融合；可借局部性思想，但预归约不符合本次合同。FPGA PIC/MD已有局部缓冲、交错存储与多管线。A直接沿用经典victim cache（保存被替换缓存行的小缓冲）；B需对照稀疏矩阵脚本与确定性原子操作缓冲。')
p('留给我们的硬件问题','h')
p('A：少量冲突槽能否以更低资源代价胜过更大主缓存？本轮用128槽作强容量对照。B：能否在不改原加法链的条件下降低在线建索引和引用读写成本？本轮外存链是一个完整但负收益的可行性原型，不能因此宣称该问题已解决。')

page('4 A：保存被挤出的当前累计值','主缓存像64个固定格子：某节点只能进由低6位确定的格子。节点号0和64会争同一格；即使别的格子空着，也会互相挤出。')
table([['请求路径','硬件做什么','数值为何不变'],['主缓存命中','直接取当前累计值，按原包序加，写回片上','使用的仍是最新那一个累计值'],['小缓冲命中','把所需节点与主槽中的节点交换','不把两份数据求和，只交换所有权'],['都没命中','空槽优先；满时轮转；必要时脏回写，再读新节点','脏表示比外存更新，必须写确认后才能丢'],['任务结束','先扫主64槽，再扫副2槽，脏行逐笔写回并等确认','done晚于最后一笔写入完成']],[98,205,202])
p('增量资源与实际限制','h')
p('两个槽保存2×128bit数据、2×17bit节点号、valid/dirty和替换状态。valid表示槽里有有效数据；dirty表示它比外存新。除了存储，还需要查找比较器、交换多路选择器与flush状态机，所以代价不止256bit寄存器。')
p('任一时刻，同节点最多只有一个有效副本；主/副交换不能留下两份dirty。miss（未命中）时也不能先覆盖主数据再发旧值回写。请求或响应受阻时，数据保持不变。当前采用单在途阻塞方式，牺牲并行性换取明确的先后可见性。')
p('理论收益与落地收益','h')
p('理论上，每避免一次脏节点被踢出再装入，可少一次16B写与16B读。但只有“刚被挤出、很快再次用到”的工作集才有收益。2槽装不下交替的两组27节点。本轮真实P2G分布没有系统净收益；微型别名压力测试单列，不能冒充完整MPM收益。')

page('5 B：两粒子窗口内的原序引用链','B与A独立。引用链就是“下一份该用哪一个包”的编号清单。每窗最多54包，等本窗网格更新完成后，才复用那两个prepare上下文。')
table([['原输入包号','节点','构建后的引用关系'],['0','7','head[7]=0；link[0]=2'],['1','8','head[8]=1；link[1]=END'],['2','7','tail[7]=2；link[2]=END']],[105,70,330])
p('执行时可先处理节点7：旧值 + 包0，再 + 包2，最后写一次；然后处理节点8：旧值 + 包1。节点7仍是0→2，没有把0和2先合成部分和。END是链结束标记0xffffffff。')
table([['阶段','完整硬件行为','不能漏算的代价'],['在线建链','读头；写贡献/END；补旧尾next；更新头尾；首次节点进入列表','每包随机读写头、写临时数据；不是免费预处理'],['节点执行','按本窗节点列表，读头/grid，沿链逐包加4分量','至多54项列表；每包贡献与引用都要读'],['提交 / 换窗','写grid、清本节点头；全部确认后window_done，再收下一窗','每窗清活动头；108加法/粒保持；不预归约']],[83,238,184])
p('grid与header各16B/节点，delta/link各16B/包。scratch容量32×54=1728B，总读写仍随P增长；节点列表需918bit，当前用寄存器。不同窗按原粒子序串行，累计grid保留，同节点跨窗仍保序。')
p('原全收齐B在3粒/2上下文下死锁：两个上下文等grid提交，后端却等第3粒才开始。已跑反例；最终window_script_backend增加window_done，检查最多54包活跃、写确认后才放下一窗。旧script_backend留作负例。')

page('6 先把流量和周期的分母写清','G=125000节点，P=27N包，V=所有窗口活动节点数之和；同节点在不同窗重复计数。每请求16B，写也必须有完成响应。')
table([['路径','读/写与字节','计算'],['64槽基线 / A','读R次、写W次（含flush）；16(R+W)B；公共清零另加16G','4P次FP32加；前端共同769N乘、631N加/减、6N转换'],['最终B构建+执行','读3P+2V；写4P+V；另清头G。总112P+48V+16G字节','同样4P次FP32加；新增整数索引/列表/头尾维护'],['B仅grid数据','32V字节；这是总流量的一部分','不得把它单独称作DDR总收益']],[92,273,140])
p('读：建链读头P，执行读头V、delta/link各P、grid V。写：delta P、新link P、补旧link P−V、header P、grid V、清header V，总4P+V。初始清头G另算。原全收齐版32U看似更小，但不兼容固定双上下文，不能当最终设计。')
p('服务器模型参数','h')
p('读200拍、写200拍、每分量加18拍、主查找2拍、B控制项2(7P+3V)拍、50MHz。前端26211拍/粒取旧24粒阶段均值校准，非本轮端到端测量。共同清网格25,000,000拍；配置/搬运每拍16B估算。不对未测重叠给折扣。')
p('系统周期 = 共同前端 + 后端（含维护/flush）+ 清网格 + 配置/搬运。B清头已放后端。所谓系统在此仅指这一P2G子系统；真实PCIe/DDR控制器、材料/G2P和渲染未测，不冒充整机时间。')
p('理想全任务常驻时grid可近32U，但B分窗后为32V，还多出112P级别贡献/引用访问。容量、生存期与保序都限制复用。单在途服务时间模型不能当真实DDR带宽实测。')

page('7 步骤4：服务器上实际运行了什么','实际服务器环境：x86_64、Python3.8.10、NumPy1.24.2、2080Ti 11264MiB。本轮CPU执行硬件性能模型，不调用GPU计算。')
table([['项目','执行与核验'],['12个数据集','24 / 2048 / 16384粒 × 密集 / 簇集 / 均匀 / 近邻交替；固定种子20261102'],['72次运行','初版48次；B修正后追加独立baseline+B_window 24次。最终48次对应A/B，输入SHA一致'],['共同贡献','固定原24模板648包与冻结P2G包核对；更大输入只改位置并保留相同公式'],['正确性','全部125000节点FP32逐位一致；最终B按54包窗原序推进'],['保存','远端源码/输入SHA校验；退出码0；小结果JSON和日志回取后再比SHA'],['计时口径','CPU墙钟是程序执行成本，单次不作GPU或统计性能结论；比较用显式硬件模型周期']],[105,400])
p('分布边界','h')
p('密集=全部同位置；簇集=中心附近正态分布；均匀=有效域内均匀采样；文件中conflict实际上是相邻z位置交替，应在展示中称“近邻交替”，不能把名字当成已制造64槽别名。另在RTL中增加真正低6位相同的别名压力输入。')
p('来源身份','h')
p('共同server_model.py SHA256：fcaf986e28e81a42c1f3e1c4c9b2138a5f4e7cf18ed0d822d5b64ebda0ad2416。最终B为server_window_model.py，独立部署回执记录其SHA。MODEL_STARTED防重复；未调用GPU算子，密码/token未写项目。','small')
p('本轮尚未完成物理长轨迹。合成单步状态即便逐位正确，也不能替代应力/C的0.001长期验收或真实场景分布覆盖。')

page('8 模型结果：负号代表没有净加速','同一行内A/B各自有独立重跑的强64槽缓存基线，基线周期相同。数字为P2G子系统模型周期；包含公共前端、清零、输入搬运，以及B自身建链。')
rows=[['粒子数 / 分布','基线周期','A减少率','B减少率']]
labels={'dense':'密集','clustered':'簇集','uniform':'均匀','conflict':'近邻交替'}
for n in [24,2048,16384]:
 for k in labels:
  a=pair(n,k,'A');b=pair(n,k,'B');rows.append([f'{n} / {labels[k]}',num(a['baseline_cycles']),pct(a['system_reduction_pct']),pct(b['system_reduction_pct'])])
table(rows,[135,130,120,120])
p('A的两槽缓冲只在少数地方省请求，检查反而覆盖收益。B受54包窗口限制，不能全局复用同节点，还多出贡献和元数据搬运。这些数据否定当前参数和实现，不证明所有保序缓存或节点组织方法都无用。')
p('完整48行同时保留backend_cycles、system_cycles、FP加次数、读写请求、grid/metadata/scratch字节、CPU墙钟和输入SHA。不能只摘一个好看的百分比。')

page('9 从流量看B为什么变慢','取16384粒均匀分布：P=442368包，V=442331次窗口节点访问。原顺序不能任意重排，两粒窗口内几乎每份贡献都指向不同节点。')
b=pair(16384,'uniform','B');base=b['baseline'];cand=b['candidate']
table([['流量项目','64槽基线','B引用链'],['网格数据（含flush，不含公共清零）',num(base['grid_bytes'])+' B',num(cand['grid_bytes'])+' B'],['贡献临时数据读写','0',num(cand['scratch_data_bytes'])+' B'],['头表/引用及清头','0',num(cand['metadata_bytes'])+' B'],['合计（不含两版共同清网格）',num(b['baseline_bytes'])+' B',num(b['candidate_total_bytes'])+' B']],[245,130,130])
p(f"B的grid流量略高于基线，总流量变为{b['candidate_total_bytes']/b['baseline_bytes']:.2f}倍。旧全收齐版的grid减少不能跨越上下文寿命约束照搬；片上存储少不等于外存免费。")
p('同一负载的模型阶段占比','h')
def parts(x,isB):
 back=x['backend_cycles'];front=x['front_cycles'];clear=x['clear_cycles'];io=x['configuration_and_transfer_cycles'];return [front,back,clear,io]
rows=[['阶段','基线周期 / 占系统','B周期 / 占系统']]
for label,va,vb in zip(['共同P2G前端','后端含维护','清网格','配置与输入搬运'],parts(base,False),parts(cand,True)):
 rows.append([label,f'{num(va)} / {100*va/base["system_cycles"]:.2f}%',f'{num(vb)} / {100*vb/cand["system_cycles"]:.2f}%'])
table(rows,[165,170,170])
p('这些占比只属于该模型、该规模。未把旧GPU活动占比和新模型周期相乘，也未将服务时间模型当真实DDR测量。')

page('10 步骤5：RTL运行与容量消融','RTL是逐时钟执行的真实状态机仿真，与步骤4的CPU性能模型分开。相同FP32加法器；全125000节点校验；每配置清零后再跑一遍，防残留头表和dirty状态。')
rows=[['输入','基线64槽','A：64+2槽','128槽容量对照','B引用链']]
for k,label in [('frozen','冻结24粒'),('dense','密集48粒'),('alias','别名48粒'),('uniform_tail','分散23粒尾批'),('micro_alias','16包微压力'),('empty','零包')]:
 rows.append([label]+[num(rtl(k,m)['backend_cycles']) for m in [0,1,3,2]])
table(rows,[117,97,97,97,97])
p('上表取等待条件：存储每请求额外17拍及0-4拍扰动，上游包间隔3拍，第二轮；是收包、执行、维护、flush阶段周期，不含共同贡献生成和清零。128槽数据量比A更大，属于强容量对照，不能称严格等容量消融。')
r0=rtl('frozen',0);ra=rtl('frozen',1);rb=rtl('frozen',2)
table([['冻结24粒 / 同一接口条件','基线','A','B'],['清零周期',num(r0['clear_cycles']),num(ra['clear_cycles']),num(rb['clear_cycles'])],['清零+后端任务周期',num(r0['task_cycles']),num(ra['task_cycles']),num(rb['task_cycles'])],['后端读 / 写请求',f"{r0['read_requests']} / {r0['write_requests']}",f"{ra['read_requests']} / {ra['write_requests']}",f"{rb['read_requests']} / {rb['write_requests']}"]],[205,100,100,100])
p('B初始多清一张头表，但最终版只遍历窗内活动列表；零包start直接完成，此前清零照常计入。访问次数独立复算与RTL一致；模型固定18拍浮点不是逐周期拟合，不能将两套周期直接相等。')

page('11 Quartus：性能收益必须与资源对价','目标固定：Quartus20.1 Lite、Cyclone IV E EP4CE115F29C7、seed1、BALANCED、50MHz。边界统一为包输入到外存请求的后端，不含共同P2G前端和真实DDR控制器。')
rows=[['配置','LE','寄存器','RAM bit','Fmax MHz','Setup / Hold ns']]
for r in F['ppa']['runs']:
 rows.append([{'baseline':'基线64','A_victim2':'A 64+2','capacity128':'容量128','B_window':'B两粒窗'}[r['name']],num(r['LE']),num(r['registers']),num(r['memory_bits']),min(r['fmax_MHz']),f"{r['min_setup_ns']:+.3f} / {r['min_hold_ns']:+.3f}"])
table(rows,[85,65,70,80,85,120])
p('LE是可编程逻辑单元，可粗看逻辑面积；RAM是片上存储；Fmax是工具估计的最高时钟频率；Setup/Hold裕量为正在50MHz约束下的建立/保持余量，正值表示所分析路径满足。各版均无9bit乘法资源，因为共同乘法前端不在本表。')
p('A相对基线：LE多1073（25.48%），寄存器多321（14.96%），主数据RAM不变，最差Fmax由62.51降到61.01MHz。片上2槽少量数据引入的控制代价不小，当前大多数P2G测试不支持继续扩大此版本。')
p('最终B为4092 LE、2298寄存器、0片上RAM。918bit节点列表用寄存器，头/链/贡献在外存，不能以0 RAM声称总存储或能耗更优。旧全收齐B为2991 LE，但生存期不兼容，不能只选它的小面积。')
p('基线/A/容量对照各479虚拟引脚，B加window_done为480；均1时钟引脚，所有分析角落最小裕量已核对。虚拟引脚不等于板卡DDR时序。未做带延迟门级仿真、真实上板或功耗测量。')

page('12 隐藏bug与代价：逐项防守','以下同时包括已执行回归与尚需验证的系统场景，避免把有限小测试说成无条件正确。')
table([['容易漏掉的场景','本轮处理与证据','仍有边界'],['主/副同节点双副本','交换只留一个valid；2384随机事务、3次flush对完整外存','未做形式化全输入证明'],['写响应只是排队','协议要求写确认后对读可见；回压时请求稳定','真实DDR适配器尚未实现'],['done早于脏写回','主/副flush及B最后grid写均等确认；bench查pending','不允许外部旁路同时改grid'],['下一任务残留旧链','每配置清零后完整重跑两轮','不支持不清头直接start'],['引用环/错误头/包超限','5项B定向回归含正常小网格、超限、非法节点、环、损坏头','任意位翻转纠错未实现'],['跨节点重排改变同节点序','B链严格ID递增；全节点FP32 golden；访问次数独立复核','新RTL不包含任意空间无序输入'],['128槽更快只因容量','作为独立强对照报告资源和周期','严格等66槽及组相联对照未做'],['清零/零包代价被隐藏','空任务仍清零；最终B零包start仅1拍','代次懒清零未实现'],['故障后继续跑不一致','fault锁存，须复位+重清零','不承诺回滚或无损恢复'],['单步正确冒充长期物理','本轮明确未做完整轨迹','应力/C≤0.001未验']],[128,235,142])
p('prepare临时值必须等全部27份网格更新提交后才可复用。B最终window_done为双上下文释放点，ready只表示一个包被接收。已验证54包活跃上限及确认后放行；旧前端完整接线仍待集成验收，不冒充全P2G核。')

page('13 前人对照与可迁移边界','同一目的可能有不同机制；不同命名也可能是同一成熟思想。本页不以“检索没找到”证明首创。')
table([['代表工作','原理 / 目的 / 实现','本轮对齐与区别'],['GPU-MPM 2018 / Principles 2021','粒子网格映射、分块/归约/融合；提高GPU利用率','只借局部性和维护成本分析；禁止更改原FP32求和树'],['FPGA PIC 2024','局部网格缓冲、行调度/流水；减少访存与冲突','二维PIC不等于3D27邻域；不直接借重排权限'],['FPGA MD SC19','粒子网格映射、多流水、交错片上存储；系统驻留','64邻域电荷映射不同；不挪用其吞吐数字'],['Jouppi victim cache 1990','小全相联保留被替换行；减少直接映射冲突','A就是成熟思想的MPM当前累计值实例化'],['DAB MICRO2020','缓冲并确定性安排原子操作可见顺序','B需守原ID链，确定性顺序不自动等于原顺序'],['FPGA SpMV 2005','compute memory脚本/队列组织稀疏浮点执行','B脚本化/按目标执行有明确先例；不可包装成全新机制'],['DSP更新队列2020 / 精确累加2013','tag匹配/转发；或用更准确总和改进浮点累加','可借危害检查；正确舍入总和不等于原逐次结果，归约不迁移']],[125,200,180])
p('已验证差异只到“MPM原序合同、双上下文提交窗口、具体ABI、完整建链成本与同边界RTL/PPA对照”。它们是工程研究证据，不足以满足B的全球机制首创要求。B作为合法但负收益的探索原型归档，不是新颖性合格设计。')

refs=json.loads((H/'文档/参考资料笔记.json').read_text())
# Keep the original note fields intact and include official clickable sources.
if isinstance(refs,dict):refs=refs.get('references',refs.get('items',[]))
for part,(lo,hi) in enumerate([(0,3),(3,6),(6,9),(9,11)],1):
 page(f'14.{part} 参考资料笔记','每项给出做法、边界、对本任务的意义和能否迁移。原文链接为官网/作者页面，不使用本机绝对路径。')
 for i,r in enumerate(refs[lo:hi],lo+1):
  title=r.get('title',r.get('标题',''));p(f'{i}. {html.escape(title)}','h')
  # The source draft stores Chinese labels; values are deliberately not paraphrased into speed claims.
  for key in ['做了什么','边界','意义','迁移']:
   val=r.get(key,r.get({'做了什么':'what','边界':'boundary','意义':'meaning','迁移':'transfer'}[key],''))
   if val:p(f'{key}：{html.escape(str(val))}','small')
  u=r.get('url',r.get('官网',''));link('原文 / 官方来源',u) if u else None

page('15 验收状态与下一步','两条执行与硬件验证链均已形成，但当前结果不支持把它们宣布为可部署净加速方案。')
table([['要求','当前状态'],['步骤1 资料与迁移边界','完成11项；GPU/FPGA/ASIC/软件/跨领域均覆盖'],['步骤2 算法五问','完成；旧GPU、旧阶段、当前模型/RTL分母分开；未知不补猜测值'],['步骤3 A/B独立硬件说明','完成；各自与强基线比较，A/B未堆叠'],['步骤4 服务器模型','48运行通过；周期/计算量/访问/清零/配置与流量完整'],['步骤5 SPEC/算法展示/前人/RTL-PPA','文档和PPT配套；48配置×双轮、6边界回归、4Quartus'],['B完全机制创新','未通过：与稀疏脚本及有序更新先例有重合，不能宣称全新'],['板级/功耗/长轨迹0.001','未完成；无相应实测数据']],[165,340])
p('建议后续从哪里继续','h')
p('① 暂停扩大当前2槽A。先看真实粒子访问序列中冲突重复出现的距离，再比较固定相同存储预算的组相联/不同索引；同时统计逻辑代价，避免只加容量。')
p('② 暂停扩大外存链B。先证明元数据能显著低于112P主项，不能靠跨越两上下文寿命获得大窗口。整数引用压缩须无损、FP32不变；增大窗口须报告活跃状态容量和维护成本。')
p('③ 共同前端consume仍有1269条/粒，优先评估寄存器/ROM访问、执行器发射空隙和流水结构。按相同资源预算比较，不把旧P1/P2收益再叠加一次。')
p('④ 先拿真实冻结小步与更大访问序列扩覆盖，再接完整物理长轨迹；最后接真实DDR和主机链路，测功耗。当前MPM没有网络要重训，本轮也没有以算法或精度修改交换速度。')
link('配套工程、原始结果与复跑说明','https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/tree/main/PhysGaussianP2G_20261026/dual_design_20261102')

def footer(c,d):
 c.setFont('Yahei',8);c.setFillColor(C('#5b6d79'));c.drawString(44,24,'MPM双设计 | 2026-11-02 | 模型 / RTL / 板级证据分开');c.drawRightString(551,24,str(d.page))
def save(path,content):SimpleDocTemplate(str(path),pagesize=(595.28,841.89),leftMargin=45,rightMargin=45,topMargin=37,bottomMargin=42).build(content,onFirstPage=footer,onLaterPages=footer)
save(O/'MPM双设计_实验与评审报告_20261102.pdf',story)
story=[]
p('MPM-P2G 双设计硬件SPEC','title')
p('v0.3 / 2026-11-02｜以已验证源码为准。接口与边界需在真实DDR适配时重新核查。')
styles['body']=ParagraphStyle('spec_body',parent=styles['body'],fontSize=10,leading=15.5,spaceAfter=5)
styles['spec_h']=ParagraphStyle('spec_h',parent=styles['h'],keepWithNext=True,spaceBefore=7,spaceAfter=7)
text=(H/'文档/04_SPEC.txt').read_text()
for block in text.split('\n\n'):
 for j,line in enumerate(block.splitlines()):
  if line.startswith('MPM-P2G 双设计 SPEC'):continue
  heading=j==0 and line.startswith(('共同数据合同','共同接口','A：','B：','时序与验证合同','独特性边界'))
  if heading:p(html.escape(line),'spec_h')
  else:story.append(KeepTogether([Paragraph(html.escape(line),styles['body'])]))
p('实现参数与证据补充','h')
p('B实现MAX_PACKETS=1048576、WINDOW_PACKETS=54。先清零后运行，0包start直接done；window_done在本窗grid/header写确认后才释放双上下文。输入错后fault不接包，仅复位可恢复。无自动重试、AXI错误传播或掉电恢复。')
p('基线/A/容量对照479虚拟引脚，B加window_done为480；均1时钟引脚。功能RTL仿真不是带延迟门级仿真；时序来自Quartus多角落检查。物理长轨迹、真实DDR、旧前端完整集成和功耗未验证。')
save(O/'MPM双设计_硬件SPEC_20261102.pdf',story)
print('CREATED_REPORT_AND_SPEC',O)
