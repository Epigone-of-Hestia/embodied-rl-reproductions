from pathlib import Path
import json,hashlib,zipfile,shutil,re,xml.etree.ElementTree as E
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from pypdf import PdfReader
from PIL import Image
B=Path(__file__).resolve().parent;W=B.parent;OUT=W/'交付';SRC=W.parent;ROOT=SRC.parent.parent
rev='a3';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
PPT=B/'staged/deck_a3.pptx';qa=json.loads((B/'PPTX_VALIDATION_a3.json').read_text(encoding='utf-8'))
assert qa['finalSha256']==sha(PPT) and qa['packageIntegrity']['status']=='pass' and qa['presentationLayout']['finding_count']==0 and qa['firstPartyImport']['passed']
assert sha(B/'source.pptx')=='00e1c07de2b71664d3021f3b247eb5ac7d6fba110e81b5ced11de45514cda30a'
ns={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main'}
hidden=[];tables=0;images=0;texts=[]
with zipfile.ZipFile(PPT) as z,zipfile.ZipFile(B/'source.pptx')as old:
 assert z.testzip() is None
 for i in range(1,24):
  d=E.fromstring(z.read(f'ppt/slides/slide{i}.xml'));texts.append('\n'.join(t.text or ''for t in d.findall('.//a:t',ns)))
  if d.get('show')in['0','false']:hidden.append(i)
  tables+=len(d.findall('.//a:tbl',ns));images+=len(d.findall('.//p:pic',ns))
  nt='\n'.join(t.text or '' for t in E.fromstring(z.read(f'ppt/notesSlides/notesSlide{i}.xml')).findall('.//a:t',ns))
  assert 'https://' in nt and not re.search(r'[CD]:[\\/]',nt)
 assert hidden==list(range(17,24)) and images==3
 charts=[n for n in z.namelist()if re.search(r'chart\d+\.xml$',n)]
 books=[n for n in z.namelist()if n.endswith('.xlsx')]
 assert len(charts)==len(books)==3
 preservation=json.loads((B/'preservation_a3.json').read_text())
 for row in preservation['charts']:assert z.read(row['target'])==old.read(row['source'])
 for n,digest in preservation['workbooks'].items():assert hashlib.sha256(z.read(n)).hexdigest()==digest
 assert '769' in texts[10]and'361'in texts[10]and'1444'in texts[10]
 assert '35.1%'in texts[12]and'27.9%'in texts[12]
 assert '25.8%'in texts[13]and'31.1%'in texts[13]and'Low'in texts[13]
review={}
for i in range(1,24):
 f=B/'previews_a3'/f'slide-{i:02}.png';assert f.is_file()
 if i in [3,4,7,9,10,14]:version='a3'
 else:
  assert f.read_bytes()==(B/'previews_a2'/f.name).read_bytes(),i
  version='a2'
 review[str(i)]={'sha256':sha(f),'individually_reviewed_version':version}
notes=json.loads((B/'notes.json').read_text(encoding='utf-8'));assert len(notes)==23
name='PhysGaussian_MPM组会展示_20261030';pdf=B/'staged'/f'{name}.pdf'
c=canvas.Canvas(str(pdf),pagesize=(960,540),pageCompression=1,invariant=1);c.setTitle('P2G加速设计拆解：从重复乘法到寄存器复用')
for i,n in enumerate(notes,1):
 c.drawImage(ImageReader(str(B/'previews_a3'/f'slide-{i:02}.png')),0,0,960,540)
 c.bookmarkPage(str(i));c.addOutlineEntry(n['title'],str(i),level=0);c.showPage()
c.save();r=PdfReader(pdf);assert len(r.pages)==23
for i,page in enumerate(r.pages,1):
 assert len(page.images)==1
 got=page.images[0].image.convert('RGB');expected=Image.open(B/'previews_a3'/f'slide-{i:02}.png').convert('RGB')
 assert got.size==expected.size and got.tobytes()==expected.tobytes()
intro='''# P2G加速设计：逐页讲稿与追问准备

2026-10-30，加速设计拆解版。16页主汇报，17–23页隐藏备查，PDF保留全部23页。建议讲20分钟；时间紧时重点讲第3–14页。

## 先把我们到底改了什么讲清楚

PhysGaussian先算材料应力，再做P2G（Particle-to-Grid，粒子到网格），随后更新网格、做G2P（Grid-to-Particle，网格到粒子）并推进粒子。我们的原型只覆盖P2G这一段。它读一粒子的质量、速度、C矩阵、体积、应力和位置，依次给周围27节点计算质量与三维动量增量，再累加到网格。

本轮加速是在FPGA（Field-Programmable Gate Array，现场可编程门阵列）的RTL原型上进行的。RTL（Register Transfer Level，寄存器传输级）规定数据怎样在寄存器、计算单元和队列之间流动。贡献引擎用共享FP32运算单元执行微程序；微程序是控制这些单元依次执行读数、乘法、加法、写回等动作的指令序列。本轮保持同一硬件数据通路，改微程序，减少重复执行的乘法和减法。

设计选择来自一次负结果：把后端累加器由1个增到4个，独立累加测试快约3倍，但完整24粒子核仅少0.074%周期。当前上游计算来不及供数据，因此先让上游少做重复工作。

第一处是P1：同一粒子体积V与应力τ在27节点循环中相同。例如0.5×2先得到1，再用0减它得到−1。原来每个节点重算这个−1，现在在进入循环前算好、存入寄存器。节点仍取自己的梯度去乘它。9个系数原来各算27次，现在各算1次。

第二处是P2的方向复用：27节点是3×3×3的组合。同一x平面内9节点的dx相同，Cxx也相同，所以Cxx×dx的输入完全相同。原来乘27次，现在按3个x位置算3次再读取。推广到C的3行、3方向和每方向3位置，保存27个乘积；原来逐节点共做243次乘法。节点按照自己的位置取出三个乘积，仍先加前两个、再加第三个，接着加中心速度。这不会让27节点得到同一速度。

第三处是P2的权重复用：wx×wy先得到t，最终权重用t×wz，z方向梯度也用同一个t。x/y各3位置，共9个t；原来两条支路为27节点各重算一次，共54次，现在只算9次。

三类缓存共45个FP32字，放在已有128×32bit寄存器文件中。C乘积备好后，原C矩阵9个槽位不再被读取，改存9个t。换粒子时全部重新计算。共享的是同一粒子内完全相同的中间乘积，不能把状态相似的不同粒子混用，也不能沿用上一小步的旧值。

原来一粒微程序2317条有效指令，现在1444条。实际24粒子计算与排空周期少35.1%；把同一任务的清零、配置也算上，少27.9%。这不是GPU整帧加速证据。P1是已有CUDA已采用的经典外提；P2也基于已知复用方法，目前价值是建立更强的RTL基线，研究独特性尚未证明。

## 按幻灯片顺序讲
'''
guide=[intro]
for n in notes:
 guide+=['\n## 第%d页 %s\n'%(n['slide'],n['title']),n['spoken'],'\n**可能被问：** '+n['question'],'\n**回答：** '+str(n.get('answer',''))]
 if n.get('transition'):guide+=['\n**衔接：** '+n['transition']]
 guide+=['\n**依据：**\n']+['- '+u for u in n['sources']]
guide+=['''
## 追问时容易混淆的地方

**为什么45个数没有增加资源？** 它们占用已有寄存器容量；部分槽位在旧内容用完后换用途。当前固定RF/ROM和同一数据通路综合资源相同，不能据此说其他架构或GPU缓存一定零代价。GPU可能因寄存器增多而降低并发，尚需检查。

**缓存读取本身是否有开销？** 有。当前指令读已有RF，再用共享浮点单元执行后续操作。不能仅按省掉的乘法数估算收益；周期对照已经包含该原型的调度、读写和排空。

**减少网格带宽或原子冲突了吗？** 本轮27个贡献包仍逐个产生，正常网格读改写次数没有减少。主要减少贡献引擎里的重复算术。旧GPU排序归约属于另一条路线，不能把它的收益合并进P1/P2。

**数据路径中的“乘加单元”是否用了FMA？** 没有。这里表示乘法单元和加法单元，二者分别舍入；FP32为32-bit Floating Point，32位单精度浮点。本轮没有改成融合乘加或低精度。

**为何保留相加顺序？** 有限精度下，先加哪两个数可能改变舍入。当前只把相同乘法的已舍入结果保存后再读，保留节点内加法树与同节点累计次序。固定24粒子测试通过不等于所有输入或整段物理轨迹已证明。

**是不是已经做成多粒子流水？** 没有。当前一粒子结束并排空后再接下一粒子。部分生产和消费可以重叠，但没有实现多粒子每拍启动。II（Initiation Interval，启动间隔）应说明对象，不能把浮点单元吞吐直接当粒子吞吐。

**接收端满了怎么办？** FIFO（First In, First Out，先进先出队列）暂存贡献；队列满时上游等待，不能丢包。异常时已有写入不会自动回滚，恢复前必须按SPEC（Specification，设计规格）清零。

**Hold未闭合是什么意思？** Setup检查采样前是否及时到达；Hold检查采样后是否保持稳定。当前Hold裕量−1.577ns，尚未通过真实接口时序验收。Fmax50.42MHz是工具估计，不是板上可靠运行实测。

**PPA够完整吗？** 现阶段是FPGA核心资源、周期和低置信功耗模型。DDR（Double Data Rate，双倍数据率外存）、外部网格、主机接口和整机功耗均未完整计入。不能拿191.05mW直接宣称整机低功耗。

**为什么没训练？** 当前MPM（Material Point Method，物质点法）前向计算没有要训练的神经网络权重。改实现后要重做正确性与性能对照；只有以后更换为学习模型时才另列训练。

## 本轮核对与边界

静态指令来自冻结的program_listing.txt逐项计数：M0乘1336/减361/加576/其他44；P1乘1102/减127/加576/其他44；P2乘769/减55/加576/其他44。“其他”包含转换、检查、地址、发送和结束指令。不是GPU机器指令计数。教学小数仅说明运算依赖，显示值经过十进制简写，不是新测量、精度证据或完整物理算例。

功耗活动覆盖分别按原报告保留：M0直接25.8%、寄存器76.0%、vectorless74.2%；P2直接31.1%、寄存器92.2%、vectorless68.9%，两版Low置信度。没有重跑实验。本次只改展示与做静态核对，没有新GPU、训练、RTL仿真综合或板级实验。既有负结果全部保留。
''']
(OUT/'逐页讲稿与问答_20261030.md').write_text('\n'.join(guide),encoding='utf-8')
(OUT/'00_使用说明.md').write_text('''# 使用说明

本目录已替换为“加速设计拆解版”，不再沿用原19页稿。PPT正常放映16页，17–23页隐藏备查；PDF固定版式共23页。建议讲20分钟，重点是第3–14页。

先读逐页讲稿开头的完整设计说明，再对照第6–10页的算例和缓存图；每页备注包含解释、追问回答、衔接和HTTPS来源。第11页把完整指令改动列出来，第13–14页才给周期与资源证据。六篇文献的比较和旧GPU阴性结果在备查。

P1/P2在同一数据通路上改微程序。当前已证明的是固定24粒子RTL对照中的局部改善；已有CUDA本来已做P1，P2不是已证明的GPU收益或论文创新。接口Hold未闭合、功耗模型Low、未上板等边界不变。没有本轮新增实验。

PPT图形、文字、表格可编辑，三张原生图表和原始嵌入工作簿保留。PDF来自最终PPT渲染，修改后需重新生成。已做第一方重新导入和页面核验，未声称PowerPoint应用实际编辑测试。
''',encoding='utf-8')
shutil.copyfile(PPT,OUT/(name+'.pptx'));shutil.copyfile(pdf,OUT/(name+'.pdf'))
files={p.name:{'bytes':p.stat().st_size,'sha256':sha(p)}for p in OUT.iterdir()if p.is_file()}
(W/'交付清单_SHA256.json').write_text(json.dumps(files,ensure_ascii=False,indent=2),encoding='utf-8')
checks={'status':'VERIFIED_ACCEL_DESIGN_23_SLIDES','main_slides':16,'hidden_slides':hidden,'native_tables':tables,'native_charts':3,'embedded_workbooks':3,'images':3,'original_chart_xml_workbooks_byte_preserved':True,'all_pdf_embedded_page_pixels_match':True,'visual_review':review,'files':files,'powerpoint_application_tested':False,'renderer_cli_note':'exit 1 after all PNG outputs; independently verified 23 outputs, package and image pixels','new_experiments':False}
(B/'DELIVERY_CHECKS.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'status':checks['status'],'files':files},ensure_ascii=False))
