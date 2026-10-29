import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {PresentationFile,FileBlob} from '@oai/artifact-tool';
const PROJECT=String.raw`D:\ChatGPT工作区\论文下载与阅读\3DGS+VLA`;
const WORK=path.join(PROJECT,'会议与计划','20261029_MPM组会实测汇报');
const BUILD=path.join(WORK,'.build_rtl'),OUT=path.join(BUILD,'staged');
const SKILL=String.raw`C:\Users\Aroma\.codex\plugins\cache\openai-primary-runtime\presentations\26.1026.10807\skills\presentations`;
const PY=String.raw`C:\Users\Aroma\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe`;
process.env.RUNTIME_NODE_MODULES=String.raw`C:\Users\Aroma\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules`;
process.env.RUNTIME_NODE=process.execPath;
const {applyPresentationChartFont,finalizePresentation}=await import(pathToFileURL(path.join(SKILL,'container_tools/artifact_tool_utils.mjs')).href);
const C={ink:'#173447',blue:'#386F94',teal:'#277C72',orange:'#BA654D',muted:'#5F717D',pale:'#EAF2F6',line:'#D3DFE5',white:'#FFFFFF'};
const FONT='Microsoft YaHei';
const src=path.join(BUILD,'source.pptx'),sourceBytes=await fs.readFile(src);
const p=await PresentationFile.importPptx(await FileBlob.load(src));
const scan=await p.inspect({kind:'slide,textbox,image,table,chart,layout',maxChars:250000});
const rec=scan.ndjson.trim().split('\n').map(JSON.parse),oldSlides=rec.filter(r=>r.kind==='slide');
if(oldSlides.length!==9)throw Error('Expected original 9 slides');
const R=JSON.parse(await fs.readFile(path.join(PROJECT,'复现与代码','P2G_RTL_20261029','results','RESULTS.json'),'utf8'));
if(!R.functional_simulations_passed || R.timing_closed || R.builds.serial.logic_elements!==11837)throw Error('Wrong hardware evidence');
const notes=JSON.parse(await fs.readFile(path.join(WORK,'.build','speaker_notes.json'),'utf8'));
const oldNotes=structuredClone(notes);
const git='https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/blob/acf975613ebb4ef6cce7d2458123df92d25320e6/PhysGaussianP2G_20261026/rtl_20261029/';
const sources=[git+'results/RESULTS.json',encodeURI(git+'P2G_RTL_仿真与综合报告.md'),git+'rtl/p2g_top.v'];
function change(index,prefix,value){const r=rec.find(r=>r.kind==='textbox'&&r.slideIndex===index&&r.text.startsWith(prefix));if(!r)throw Error('No text '+prefix);const sh=p.resolve(r.id);sh.text=value;return sh;}
function text(s,value,x,y,w,h,size=28,{bold=false,color=C.ink,align='left'}={}){
 const sh=s.shapes.add({geometry:'textbox',name:value.slice(0,35),position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
 sh.text=value;sh.text.style={typeface:FONT,fontSize:size,bold,color,alignment:align,verticalAlignment:'top',wrap:'square',autoFit:'none',insets:0};return sh;
}
function table(s,values,x,y,width,height,widths,size=24){
 const t=s.tables.add({rows:values.length,columns:values[0].length,left:x,top:y,width,height,columnWidths:widths,values});
 t.borders.assign({fill:C.line,width:1,style:'solid'});
 for(let r=0;r<values.length;r++){
  t.rows[r].height=r===0?52:(height-52)/(values.length-1);
  for(let c=0;c<values[0].length;c++){
   const cell=t.getCell(r,c);cell.fill=r===0?C.pale:C.white;
   cell.text.style={typeface:FONT,fontSize:size,bold:r===0,color:C.ink,verticalAlignment:'middle',insets:{left:14,right:14,top:8,bottom:8},autoFit:'none',wrap:'square'};
  }
 }return t;
}
function setNote(index,spoken,transition='',extra=true){notes[index]={...notes[index],spoken,transition,sources:[...new Set([...notes[index].sources,...(extra?sources:[])])]};}
// Preserve imported layout and original scientific evidence, edit only requested status/copy.
change(0,'已完成复现','已完成 GPU 复现与候选验收，并新增 FP32 RTL 仿真和 Quartus 综合。');
setNote(0,'这次汇报包含两条相连的工作线。第一条是在GPU上跑通PhysGaussian并分析热点，验证软件候选的速度与长期状态。第二条是根据P2G规格写出FP32硬件原型，做功能仿真和Quartus资源、时序分析。输入仍是已重建的Gaussian集合和物理参数，图中是原版同一固定相机的第1、65、125帧。软件候选仍未通过全部长期状态门槛。硬件原型通过了合成小样本功能测试，但外部接口Hold还没闭合，也没有上板或功耗结果。两条工作线的验收范围会分别说明。','先看每个物理小步中，粒子通过网格怎样互相影响。');
const s4=p.resolve(oldSlides[3].id);
change(3,'P2G 加速器 SPEC','P2G 的 FP32 RTL 已实现并通过功能仿真');
change(3,'SPEC（','定位、权重、27节点贡献与网格累加，都已写成可综合的 Verilog。');
change(3,'当前是 M0','当前通过外部接口访问网格。DDR、主机传输和其他 MPM 阶段仍需后续集成。');
p.delete(rec.filter(r=>r.kind==='image'&&r.slideIndex===3).map(r=>r.id));
function box(label,x,y,fill){const a=s4.shapes.add({geometry:'rect',position:{left:x,top:y,width:310,height:122},fill,line:{fill:C.blue,width:1}});a.text=label;a.text.style={typeface:FONT,fontSize:25,color:C.ink,alignment:'center',verticalAlignment:'middle',insets:10,wrap:'square'};return a;}
const input=box('粒子状态与参数\nx、v、C、τ、m、V',64,212,C.pale);
const compute=box('定位、权重与贡献\n复用 FP32 运算单元',474,212,'#FDF0E6');
const fifo=box('32项 FIFO\n暂存节点编号与4个增量',884,212,C.pale);
const acc=box('网格累加器\n1 / 4 个浮点加法器',884,441,'#FDF0E6');
const mem=box('外部网格存储接口\n质量与三维动量',474,441,'#E7F3EE');
box('控制与完成\n清零、排空、报错',64,441,'#EEF0F3');
for(const [a,b,fromSide,toSide]of [[input,compute,'right','left'],[compute,fifo,'right','left'],[fifo,acc,'bottom','top'],[acc,mem,'left','right']])s4.shapes.connect(a,b,{kind:'straight',fromSide,toSide,line:{fill:C.blue,width:2},tail:{type:'triangle',width:'sm',length:'sm'}});
text(s4,'同一节点的上一笔写入确认后，才开始下一笔读改写。',492,585,708,36,22,{color:C.muted});
setNote(3,'RTL是Register Transfer Level，寄存器传输级，描述寄存器与运算单元怎样在时钟推动下工作。本轮已经实现位置换算、27邻域、权重与梯度、C与应力贡献、FIFO、网格累加、清零、排空和错误恢复。粒子记录含26个FP32数，另外配置h、1/h、时间步和旋转阻尼。FP32仍是32位浮点数，没有换成定点。贡献引擎用微程序复用一套浮点单元，2317条指令，尚不是每周期接收一个粒子的流水线。FIFO是先进先出队列，满时让上游等待。多个粒子写同一节点时，一次只保留一笔未完成事务，先确认上一笔写入可见，再读下一笔。图中的外存只是接口，测试台提供存储行为，不包含真实DDR控制器。done表示当前粒子的贡献全部写完，不代表整帧或整个MPM完成。','先回顾GPU软件对照，再看RTL测试发现的瓶颈。');
// Keep GPU result tables and charts unchanged; update transition into the new hardware evidence.
setNote(5,notes[5].spoken,'GPU长期一致性问题仍保留。接下来单独看RTL合成小样本的功能和周期结果。',false);
// New slide 7: editable native chart, identical-clock cycle comparison with distinct scopes.
const s7=p.slides.add({layout:'Blank'});s7.background.fill=C.white;
text(s7,'局部累加变快，完整核仍受上游限制',64,40,1152,64,44,{bold:true});
text(s7,'RTL功能测试通过：24个粒子、648份贡献逐项核对。\n下面按相同频率比较周期数，两个测试的工作范围不同。',64,124,1152,80,27);
const ch=s7.charts.add('bar',{type:'bar',position:{left:70,top:233,width:790,height:346},categories:['P2G核心：24粒子','独立累加：160份贡献'],series:[{name:'1个累加器',values:[100,100],fill:C.blue},{name:'4个累加器',values:[100/R.p2g_cycle_speedup,100/R.stream_cycle_speedup],fill:C.teal}],barOptions:{direction:'bar',grouping:'clustered',gapWidth:75},hasLegend:true,legend:{position:'bottom',textStyle:{fontSize:21}},xAxis:{textStyle:{fontSize:23,fill:C.ink},majorGridlines:null},yAxis:{min:0,max:110,majorUnit:25,textStyle:{fontSize:21,fill:C.muted},majorGridlines:{fill:C.line,width:1}},dataLabels:{showValue:true,position:'outEnd',numberFormatCode:'0.00"%"',textStyle:{fontSize:21,fill:C.ink}},chartFill:C.white,chartLine:{fill:'none',width:0}});applyPresentationChartFont(ch,{fontFamily:FONT});
text(s7,'独立累加快3.06倍\n完整核仅少0.074%',905,249,311,110,28,{bold:true,color:C.teal});
text(s7,'贡献引擎复用浮点单元，\n累加器多数时间在等输入。\n增加通路暂未改善主瓶颈。',905,402,311,143,25);
text(s7,'横轴为相对1累加器的周期比例，越低越好。完整核行不含配置和清零，未做125帧长期验收。',64,614,1152,66,23,{color:C.muted});
const n7={title:'局部累加变快，完整核仍受上游限制',spoken:'我们用独立Python公式生成合成输入，验证24个粒子产生的648份贡献和243个相关节点的最终结果。Icarus的1路与4路、有等待与无等待四种组合均通过，ModelSim也重复通过1路无等待测试。另有11392组浮点运算、满队列同地址冲突和溢出恢复测试。这里比较两个不同范围的周期数：独立累加压力测试的160份贡献，从15036周期降到4910周期，同频约3.062倍；完整24粒子的贡献计算及写回，从970815降到970095周期，只少约0.074%。完整核计时不含配置和网格清零，清零单独需要250001个无额外等待周期。上游贡献引擎复用浮点单元，来不及连续提供贡献，新增累加器多数时间在等待。这里的同频周期收益不能当成GPU完整帧加速，也不证明125帧数值一致性。',transition:'局部收益有限，还需要看新增硬件资源与时序是否合算。',sources};
// New slide 8: editable resource/timing table with the actual failure visible.
const s8=p.slides.add({layout:'Blank'});s8.background.fill=C.white;
text(s8,'Quartus 给出资源规模，也暴露接口时序问题',64,40,1152,64,42,{bold:true});
text(s8,'Quartus Lite 20.1，Cyclone IV E EP4CE115F29C7，目标时钟50MHz。',64,119,1152,46,24);
const a=R.builds.serial,b=R.builds.parallel;
table(s8,[['布局布线与时序指标','1累加器','4累加器'],['逻辑单元 LE',a.logic_elements.toLocaleString('en-US'),b.logic_elements.toLocaleString('en-US')],['寄存器',String(a.registers),String(b.registers)],['片上存储 / bit',a.memory_bits.toLocaleString('en-US'),b.memory_bits.toLocaleString('en-US')],['9位乘法资源',String(a.mult9),String(b.mult9)],['静态分析 Fmax / MHz',String(a.fmax_mhz_min),String(b.fmax_mhz_min)],['50MHz Setup裕量 / ns',`+${a.setup_slack_ns.toFixed(3)}`,`+${b.setup_slack_ns.toFixed(3)}`],['50MHz 接口Hold裕量 / ns',a.hold_slack_ns.toFixed(3),b.hold_slack_ns.toFixed(3)]],64,179,1152,397,[562,295,295],23);
text(s8,'50MHz Setup通过，配置接口Hold未过。\nFmax不能当作整机可用频率，尚未上板或测功耗。',64,605,1152,76,28,{bold:true,color:C.orange});
const n8={title:'Quartus 给出资源规模，也暴露接口时序问题',spoken:'LE是Logic Element，FPGA逻辑单元。这是布局布线之后的真实工具报告，不是按代码估资源。1路占11837个LE，4路14334个，多约21.1%；寄存器分别6505和7667。两版片上存储都是127520bit，9位乘法资源计数都是11。增加浮点加法器没有增加乘法器数量。网格本身约2MB在外部接口后面，DDR控制器、外存、主机传输不计入这些资源。Fmax是静态时序给出的频率上限，最差分析角分别50.42与56.07MHz，不是上板测得的频率。Setup要求数据在采样前到达，两个设计在50MHz均通过。Hold要求采样后继续稳定一小段时间，当前配置输入到寄存器的路径分别有负1.577和负1.935纳秒裕量，尚未通过。我们另查核心寄存器之间的slow和fast模型，内部Hold均为正，但不能据此掩盖外部接口失败。该工程用虚拟引脚作核心评估，需要建立实际接口约束并修复短路径后才能谈板级可靠运行。降频不一定能解决Hold问题。尚未做门级时序仿真、上板或功耗，FPGA资源数也不能换算成ASIC面积。',transition:'因此下一步应同时处理吞吐、接口时序和长期数值验收。',sources};
// Existing conclusion and budget table retain their native objects and reference geometry.
change(6,'下一阶段完善','下一阶段优先提高吞吐并完成验收');
change(6,'现有输入、状态','已有可复查的RTL基线。下一步围绕计算吞吐、接口时序和长期数值一致性继续。');
const s9=p.resolve(oldSlides[6].id),t=s9.tables.items[0];
const nextRows=[['工作','具体交付','完成条件'],['定位敏感小步','在第65至96帧附近\n细化输入重放，逐阶段比较。','指出差异明显放大的阶段，\n再做针对性修改。'],['贡献计算流水化','把权重、矩阵运算和译码分级，\n记录启动间隔与完整核周期。','质量门槛保持不变，\n吞吐收益覆盖新增资源成本。'],['接口与系统验证','按真实接口约束修复Hold，\n补齐外存与主机传输成本。','Setup与Hold均通过，\n再做上板及活动率功耗评估。']];
for(let r=0;r<nextRows.length;r++)for(let c=0;c<3;c++)t.cells.set(r,c,nextRows[r][c]);
change(6,'P2G 仍是','已完成RTL功能仿真、综合和布局布线。\n下一步提高贡献计算吞吐，并完成接口时序和长期数值验收。');
setNote(6,'下一阶段有三项具体工作。第一，GPU候选仍需在第65到96帧附近用更细输入重放定位数值差异，原来的长期门槛保持不变。第二，当前RTL的主要吞吐限制是贡献计算复用浮点单元，应把权重、矩阵乘向量和标量处理拆成流水阶段，记录启动间隔II，也就是隔几个周期能接收下一项工作。4路版本的关键Setup路径穿过微程序ROM到寄存器选择与写入，控制译码也需要分级，不能只盯乘法器。第三，根据真实主机和外存接口建立约束并修复Hold，统计存储等待与传输，再做上板和活动率功耗。完成RTL与工具综合只是当前进展，系统收益仍需完整流程计时和长期质量共同确认。当前GPU保持关机，这份报告不依赖现场开机。','');
change(8,'SPEC 的接口','RTL 的接口与存储边界');
const bt=p.resolve(oldSlides[8].id).tables.items[0];
const budget=[['对象','当前RTL载荷','说明'],['粒子输入','26个FP32数，共104B / 粒','x、v、C、应力、m、V，另配置4个全局参数。'],['节点贡献包','17位节点编号 + 128位增量','核内共145bit，四个数值分量仍各为FP32。'],['50³ 网格','125,000 × 16B = 2,000,000B','通过外存接口访问，未计入片上RAM资源。'],['32项 FIFO','32 × 145bit = 4,640bit','580B核内载荷。原SPEC用32位编号，预算640B。']];
for(let r=0;r<budget.length;r++)for(let c=0;c<3;c++)bt.cells.set(r,c,budget[r][c]);
change(8,'这些是接口预算','片上资源不包含2MB外部网格及DDR控制器。\n实际DRAM流量、主机传输和板级功耗仍需测量。');
setNote(8,'本次把SPEC的32位节点编号压缩成17位，足够表示125000个节点，未改变四个FP32数值分量。因此核内贡献包为145bit，32项FIFO载荷4640bit，即580字节。旧SPEC按32位编号给出20字节贡献包和640字节FIFO，这是不同编号位宽下的预算，不能混用。粒子仍是26个FP32，共104字节；另外4个参数配置h、1/h、dt和旋转阻尼。网格节点包含质量和三维动量，共16字节。50的三次方节点共200万字节，通过外部接口访问，并没有算进127520bit片上存储。这些不是实际DRAM事务数，硬件总线对齐、DDR控制器与主机传输还要另算。');
// Reorder using canonical inspected slide IDs and update every page marker.
const now=(await p.inspect({kind:'slide',maxChars:30000})).ndjson.trim().split('\n').map(JSON.parse).filter(r=>r.kind==='slide');
const ids=now.map(r=>r.id);p.slides.reorder([...ids.slice(0,6),ids[9],ids[10],ids[6],ids[7],ids[8]]);
notes[3].title='P2G 的 FP32 RTL 已实现并通过功能仿真';
notes[6].title='下一阶段优先提高吞吐并完成验收';notes[8].title='RTL 的接口与存储边界';
const allNotes=[...notes.slice(0,6),n7,n8,notes[6],notes[7],notes[8]];
for(let i=0;i<p.slides.items.length;i++){
 const slide=p.slides.items[i];slide.hidden=i>=9;
 // Existing page number has its own textbox; new pages need one.
 const old=i<6?i:i===8?6:i===9?7:i===10?8:null;
 const marker=old!==null?rec.find(r=>r.kind==='textbox'&&r.slideIndex===old&&r.position?.top===687):null;
 if(marker)p.resolve(marker.id).text=i<9?`${i+1} / 9`:`附录 ${i-8}`;
 else text(slide,`${i+1} / 9`,1135,687,80,22,16,{color:C.muted,align:'right'});
 const n=allNotes[i];n.slide=i+1;
 slide.speakerNotes.text=n.spoken+(n.transition?'\n\n衔接：'+n.transition:'')+'\n\n依据：\n'+n.sources.join('\n');
}
await fs.writeFile(path.join(BUILD,'speaker_notes.json'),JSON.stringify(allNotes,null,2));
await fs.writeFile(path.join(BUILD,'EDIT_RECEIPT.json'),JSON.stringify({sourceSha256:crypto.createHash('sha256').update(sourceBytes).digest('hex'),sourceSlides:9,finalSlides:11,mainSlides:9,preservedSourceSlideIds:oldSlides.map(s=>s.id),hardwareSource:sources,hardwareEvidence:R},null,2));
let guide=await fs.readFile(path.join(WORK,'交付','逐页讲稿与问答_20261029.md'),'utf8');
const qa=guide.slice(guide.indexOf('## 常见追问')).replace('**硬件创新点是什么？** 当前是功能SPEC和候选路径，不是已验证创新。需在明确数值约束后，验证局部合并、存储组织和冲突控制是否带来系统收益，再与已有方案比较。','**硬件创新点是什么？** 已实现可仿真、可综合的P2G基线。4路累加局部约快3.06倍，但完整核同频仅少0.074%周期，说明上游贡献计算仍限制吞吐。后续应验证流水化、存储组织和数值顺序的收益，当前还不能声称已验证系统级硬件创新。');
const spoken=allNotes.map((n,i)=>`## ${i<9?'第'+(i+1)+'页':'备查'+(i-8)} ${n.title}\n\n${n.spoken}\n\n${n.transition?'衔接：'+n.transition+'\n\n':''}依据：\n${n.sources.map(s=>'- '+s).join('\n')}\n`).join('\n');
await fs.writeFile(path.join(OUT,'逐页讲稿与问答_20261029.md'),'# 组会逐页讲稿\n\n2026-10-29 RTL更新。主报告9页，建议10–12分钟，末2页备查默认隐藏。GPU长期候选验收和RTL合成小样本测试分别说明。\n\n'+spoken+'\n'+qa+'\n\n**Fmax超过50MHz，为什么还不能说能跑50MHz？** Setup和Hold是两种约束。Setup要求数据在采样前赶到，Hold要求采样后继续稳定。当前配置接口Hold为负，尚未时序完全闭合。Fmax不能代替Hold检查，也不是上板实测。\n\n**局部3倍能不能算整个P2G快3倍？** 不能。独立累加压力测试从15036降到4910周期，完整24粒子计算与排空只从970815降到970095，二者工作范围不同，均为同频周期对照。\n\nLE（Logic Element，逻辑单元）表示FPGA资源规模。II（Initiation Interval，启动间隔）表示硬件隔几个周期能接收下一项工作。FPGA资源数不能直接换成ASIC面积，本轮尚未测功耗或完成上板。\n');
await fs.writeFile(path.join(OUT,'00_使用说明.md'),'# 组会汇报使用说明\n\n2026-10-29 RTL更新版：9页主报告，建议10–12分钟，2页隐藏备查。第7页为RTL周期对照，第8页为Quartus资源与接口时序，第9页是下一步。PPT备注含讲稿与HTTPS来源，另有独立逐页讲稿及问答。\n\nPPT保留可编辑图表、表格和新增RTL机制图。PDF为最终PPT重新导入后的高分辨率固定版式投屏备份，包含全部11页；修改使用PPT。\n\nGPU候选尚未全质量通过。RTL通过合成小样本功能仿真并完成综合/布局布线，但配置接口Hold未过，没有上板或功耗实测。新资料不宣称GPU系统加速、ASIC面积或完成长期轨迹验收。\n');
for(let i=0;i<p.slides.items.length;i++){
 await fs.writeFile(path.join(BUILD,'previews',`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await (await p.export({slide:p.slides.items[i],format:'png',scale:1.5})).arrayBuffer()));console.log('RENDER',i+1);
}
const candidate=path.join(BUILD,'candidate.pptx');await(await PresentationFile.exportPptx(p)).save(candidate);
await finalizePresentation({workspaceDir:WORK,candidatePath:candidate,finalPath:path.join(OUT,'PhysGaussian_P2G_组会汇报_20261029_RTL更新.pptx'),pythonExecutable:PY,integrityValidatorPath:path.join(SKILL,'container_tools','inspect_presentation_package_integrity.py'),layoutValidatorPath:path.join(SKILL,'container_tools','inspect_presentation_layout_geometry.py'),layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit',...[6,8,9,11].flatMap(n=>['--require-native-table-slide',String(n)])],explicitTotalSlideCount:11,requiredNativeTableOwnerSlides:[6,8,9,11],requiredNativeChartOwnerSlides:[3,5,7,10],materializeLiteralChartWorkbooks:true,fontPolicy:{basis:'reference',families:[FONT],referencePath:src,referenceSha256:crypto.createHash('sha256').update(sourceBytes).digest('hex')},verifyArtifactToolImport:true,receiptPath:path.join(BUILD,'PPTX_VALIDATION.json')});
console.log('FINALIZED_UPDATED_DECK');
