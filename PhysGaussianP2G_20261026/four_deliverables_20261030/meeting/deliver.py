from pathlib import Path
import json,hashlib,zipfile,shutil,re,xml.etree.ElementTree as ET,sys
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from pypdf import PdfReader
from PIL import Image

B=Path(__file__).resolve().parent;W=B.parent;OUT=W/'交付';SOURCE=W.parent;ROOT=SOURCE.parent.parent
rev=sys.argv[1] if len(sys.argv)>1 else 'v3'
PPT=B/'staged'/f'deck_{rev}.pptx'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
proof=json.loads((B/f'PPTX_VALIDATION_{rev}.json').read_text(encoding='utf-8'))
assert proof['finalSha256']==sha(PPT)
assert proof['packageIntegrity']['status']=='pass' and proof['presentationLayout']['finding_count']==0 and proof['firstPartyImport']['passed']
ns={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','c':'http://schemas.openxmlformats.org/drawingml/2006/chart'}
texts=[];hidden=[];native_tables=0;native_images=0
with zipfile.ZipFile(PPT) as z:
    assert z.testzip() is None
    for n in range(1,20):
        slide=ET.fromstring(z.read(f'ppt/slides/slide{n}.xml'))
        if slide.get('show') in ['0','false']:hidden.append(n)
        text='\n'.join(x.text or ''for x in slide.findall('.//a:t',ns));texts.append(text)
        native_tables+=len(slide.findall('.//a:tbl',ns))
        native_images+=len(slide.findall('.//{http://schemas.openxmlformats.org/presentationml/2006/main}pic'))
        note=ET.fromstring(z.read(f'ppt/notesSlides/notesSlide{n}.xml'))
        nt='\n'.join(x.text or '' for x in note.findall('.//a:t',ns))
        assert 'https://' in nt and '来源' in nt
        assert not re.search(r'[CD]:[\\/]',nt),'Absolute source link in shared notes'
    assert hidden==[16,17,18,19]
    assert '25.8%' in texts[11] and '31.1%'in texts[11]and 'Low' in texts[11]
    assert '35.1%'in texts[9]and'27.9%'in texts[9]
    assert '-1.577'in texts[10]and'11,837'in texts[10]
    assert 'Particle-to-Grid' in texts[2] and 'Grid-to-Particle' in texts[2]
    assert native_images==3
    charts=[n for n in z.namelist()if re.search(r'chart\d+\.xml$',n)]
    workbooks=[n for n in z.namelist() if n.endswith('.xlsx')]
    assert len(charts)==len(workbooks)==3
    chart_data=[]
    for name in charts:
        doc=ET.fromstring(z.read(name));series=[]
        for ser in doc.findall('.//c:ser',ns):
            cats=[x.text for x in ser.findall('.//c:cat//c:pt/c:v',ns)]
            vals=[float(x.text) for x in ser.findall('.//c:val//c:pt/c:v',ns)]
            series.append({'categories':cats,'values':vals})
        chart_data.append({'file':name,'series':series})
    assert chart_data[0]['series'][0]['values']==[.0491,.0663,.0706,.814]
    assert chart_data[1]['series'][0]['values']==[630164,800723,970815]
    assert chart_data[2]['series'][0]['values']==[881653,1222304]

R=json.loads((SOURCE/'证据/实验汇总.json').read_text(encoding='utf-8'))
assert round((1-R['variants']['P2']['p2g']['1_0']/R['variants']['M0']['p2g']['1_0'])*100,1)==35.1
assert round(R['full_job_reduction_percent'],1)==27.9
coverage={}
for name in ['M0','P2']:
    raw=(SOURCE/f'证据/{name}_pow.rpt').read_text(encoding='utf-8')
    coverage[name]=re.search(r'Number of signals with Toggle Rate from Simulation\s*;\s*([^;]+)',raw).group(1).strip()
assert coverage=={'M0':'5117 (25.8%)','P2':'6173 (31.1%)'}
notes=json.loads((B/'speaker_notes.json').read_text(encoding='utf-8'))
filename='PhysGaussian_MPM组会展示_20261030'
pdf=OUT/(filename+'.pdf')
c=canvas.Canvas(str(pdf),pagesize=(960,540),pageCompression=1,invariant=1)
c.setTitle('PhysGaussian MPM组会展示');c.setAuthor('MPM项目')
for n,record in enumerate(notes,1):
    img=B/f'previews_{rev}'/f'slide-{n:02}.png'
    c.drawImage(ImageReader(str(img)),0,0,960,540,preserveAspectRatio=True,mask='auto')
    c.bookmarkPage('slide'+str(n));c.addOutlineEntry(record['title'],'slide'+str(n),level=0);c.showPage()
c.save()
reader=PdfReader(pdf);assert len(reader.pages)==19
for n,page in enumerate(reader.pages,1):
    assert len(page.images)==1
    got=page.images[0].image.convert('RGB');expected=Image.open(B/f'previews_{rev}'/f'slide-{n:02}.png').convert('RGB')
    assert got.size==expected.size and got.tobytes()==expected.tobytes()
shutil.copyfile(PPT,OUT/(filename+'.pptx'));assert sha(PPT)==sha(OUT/(filename+'.pptx'))

guide=['# 组会逐页讲稿与问答','\n2026-10-30。主汇报15页，建议15–18分钟。第16–19页是隐藏备查；PDF保留全部19页。\n',
'讲解顺序：四项要求与状态 → 两张表和一次往返 → 热点与旧GPU结果 → SPEC和P1/P2 → 正确性、周期、PPA → 同类工作、独特性与下一步。\n']
for r in notes:
    guide+=['\n## 第'+str(r['slide'])+'页 '+r['title'],'\n'+r['spoken']+'\n']
    if r['transition']:guide+=['衔接：'+r['transition']+'\n']
    guide+=['依据：\n']+['- '+url for url in r['sources']]
guide+=['''
## 常见问答

**35.1%是不是GPU整帧加速？** 不是。它只对应24粒子RTL计算与排空。把同一测试的清零和配置算进去，周期减少27.9%。材料、G2P、渲染和真实主机传输没有放进这个硬件计时。

**为什么这次不重新训练？** 当前是MPM前向物理计算，使用材料公式和状态更新，没有本轮待训练的神经网络权重。我们修改计算组织后重新验证。未来如果改成学习模型，应另外定义训练集、损失和训练成本。

**这次具体少算了什么？** 相同粒子、相同小步里，重复出现的乘积只算一次。每粒仍产生27份不同的节点贡献，每个节点仍用自己的权重。没有让相邻粒子共享物理状态，也没有复用上一小步的旧权重。

**P1/P2是新创新点吗？** 它们使用已知的循环不变量外提和公共乘积复用。现有CUDA本来已经做P1。P2目前证明能改善我们的面积优先RTL基线，尚未证明成熟GPU实现还有同样空间。研究创新需要进一步与成熟方案比较。

**为什么不继续堆累加器？** 旧独立160包累加压力测试同频约快3.06倍，但24粒子完整核只少0.074%周期。上游贡献引擎产生数据慢，新增累加器在等输入，所以先处理上游重复计算更合算。这个结论只适用于当前原型，外存和更多粒子的瓶颈仍需实测。

**时序编译成功是不是就能上板？** 不是。Setup检查数据在时钟采样前是否及时到达，Hold检查采样后是否保持稳定。目前接口Hold为-1.577ns，仍有失败路径。Fmax是静态时序估计，不是板上测到的可靠频率。应先明确真实接口预算，再修复短路径。

**191.05mW和能量下降能作为实测PPA吗？** 只能作为工具模型。功耗依赖同粒子活动窗口和默认假设，M0直接活动覆盖25.8%，P2为31.1%，工具均为Low置信度。没有板卡电流、DDR和整机功耗证据。匹配窗口的能量模型下降约37.2%，尚需更完整活动或实际测量确认。

**数值相等是否保证所有场景和长期轨迹？** 当前只对固定24粒子及回压、冲突、异常测试证明相等，正负零按数值相等。没有形式化证明所有FP32输入，也没有把P2接入完整171553粒子125帧验收。原GPU原子加顺序本身也不能直接视为此RTL的固定顺序合同。

**原子归约为什么可能影响长期状态？** FP32有限精度下，改变相加次序可能改变舍入结果。后续非线性演化可能放大差异。原结果只支持“需要维持严格验证”，尚未证明全部偏差都由这一因素造成。

**渲染里不重要的Gaussian可以直接删掉吗？** 像素贡献小不代表物理质量和应力没有作用。删除物理粒子会改变网格与相邻材料的运动，必须重新验证物理状态和守恒。

## 术语在本项目里的含义

| 术语 | 全称与直观含义 |
| --- | --- |
| MPM | Material Point Method，物质点法。粒子保存材料状态，临时网格连接相互作用。 |
| P2G / G2P | Particle-to-Grid / Grid-to-Particle，粒子到网格 / 网格到粒子。一次把贡献送出去，再把节点运动取回来。 |
| C | 3×3局部速度变化矩阵。描述粒子附近速度如何随位置变化。 |
| FP32 | 32-bit Floating Point，32位单精度浮点数。本轮没有改成定点或降低位宽。 |
| RTL | Register Transfer Level，寄存器传输级。描述数据每拍怎样在寄存器和计算单元之间移动。 |
| FIFO | First In, First Out，先进先出队列。临时存贡献包，满时让上游等待。 |
| SPEC | Specification，设计规格。规定接口、计算、等待、错误及完成条件。 |
| PPA | Power、Performance、Area，功耗、性能、面积。当前面积用FPGA资源代理，功耗来自工具模型。 |
| II | Initiation Interval，启动间隔。隔多少周期可以接收下一项，必须说明是粒子还是节点贡献。 |
| bank | 可独立访问的存储分区。多个分区可能并行，同一分区的冲突仍要处理。 |
| warp | GPU中协同执行的一组线程。涉及组内交换或求和时要考虑其硬件组织。 |

## 本次数据订正

原始pow报告与实验汇总JSON的数值一直分别是M0为5117节点、25.8%，P2为6173节点、31.1%。此前文字报告把两者统一写成了P2的覆盖率，寄存器覆盖率也应分别为76.0%和92.2%。本展示稿与讲稿按原始证据分别列示。功耗196.08/191.05mW及匹配窗口周期未改变，两版仍为Low置信度。此次只订正表述，没有新增或重跑功耗实验。
''']
(OUT/'逐页讲稿与问答_20261030.md').write_text('\n'.join(guide),encoding='utf-8')
usage='''# 使用说明

先打开同目录PPTX，按正常放映展示15页主报告。最后4页已设为隐藏备查，提问时再打开。PDF保留全部19页，作为固定版式投屏备份。建议主汇报15–18分钟。

时间只有10分钟时，可讲第1、2、3、5、7、8、10、11、12、14、15页，GPU候选细节和文献表按提问展开。逐页讲稿用完整自然语言解释每步的作用和页间衔接，每页PPT备注也已写入相同讲稿及来源。

图表、表格、数据流图和文字可编辑。三张图表带嵌入工作簿，来自冻结数据的新快照。PDF使用最终PPT的固定渲染，修改内容请先改PPT再导出PDF。

35.1%是24粒子RTL计算与排空的周期下降，27.9%计入同一测试的清零和配置。它们没有证明GPU整帧收益。当前接口Hold未闭合、功耗估计Low置信度、未上板，也没有已证明的论文级创新。

第12页已分别订正M0/P2仿真活动覆盖率为25.8%/31.1%。旧文字报告的统一覆盖率写法不再作为本报告依据。原始功耗、源数据、旧实验和阴性结果保留。此次没有新GPU、训练、板级或性能实验。

共享材料中的论文来源采用官网、作者或arXiv HTTPS链接，见备注和讲稿。完整SPEC、PPA报告、源码及证据包位于上一级项目交付目录，不应把展示页当成完整RTL接口说明。
'''
(OUT/'00_使用说明.md').write_text(usage,encoding='utf-8')
manifest={f.name:{'bytes':f.stat().st_size,'sha256':sha(f)} for f in OUT.iterdir() if f.is_file()}
(W/'交付清单_SHA256.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
checks={'status':'VERIFIED_19_SLIDES_AND_MATCHING_PDF','revision':rev,'main_slides':15,'hidden_slides':hidden,'native_tables':native_tables,'native_charts':len(charts),'embedded_workbooks':len(workbooks),'actual_source_images':native_images,'chart_data':chart_data,'pdf_pages':19,'pdf_all_page_image_pixels_match_final_slide_renders':True,'power_activity_coverage_from_raw_reports':coverage,'powerpoint_application_tested':False,'files':manifest,'visual_review':'PENDING_FINAL_CHANGED_SLIDES'}
(B/'DELIVERY_CHECKS.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in checks.items()if k in ['status','main_slides','hidden_slides','native_tables','native_charts','embedded_workbooks']}))
