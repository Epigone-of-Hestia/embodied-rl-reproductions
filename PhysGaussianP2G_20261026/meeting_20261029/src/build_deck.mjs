import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {Presentation, PresentationFile, FileBlob} from '@oai/artifact-tool';

const PROJECT=String.raw`D:\ChatGPT工作区\论文下载与阅读\3DGS+VLA`;
const WORK=path.join(PROJECT,'会议与计划','20261029_MPM组会实测汇报');
const BUILD=path.join(WORK,'.build');const OUT=path.join(WORK,'交付');
const ROOT=path.join(PROJECT,'复现与代码','PhysGaussian_P2G优化_20261026');
const DATA=path.join(ROOT,'数值修复准备_20261027','连续验收_20261027');
const OLD=path.join(PROJECT,'会议与计划','20261026_MPM组会交付');
const SKILL=String.raw`C:\Users\Aroma\.codex\plugins\cache\openai-primary-runtime\presentations\26.1026.10807\skills\presentations`;
const PY=String.raw`C:\Users\Aroma\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe`;
process.env.RUNTIME_NODE_MODULES=String.raw`C:\Users\Aroma\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules`;
process.env.RUNTIME_NODE=process.execPath;
const {applyPresentationChartFont,finalizePresentation}=await import(pathToFileURL(path.join(SKILL,'container_tools','artifact_tool_utils.mjs')).href);
const C={ink:'#173447',blue:'#386F94',teal:'#277C72',orange:'#BA654D',muted:'#5F717D',pale:'#EAF2F6',line:'#D3DFE5',white:'#FFFFFF'};
const FONT='Microsoft YaHei';
const presentation=Presentation.create({slideSize:{width:1280,height:720}});
const notes=[];const geometry=[];
await fs.mkdir(path.join(BUILD,'previews'),{recursive:true});await fs.mkdir(OUT,{recursive:true});
const read=async p=>JSON.parse(await fs.readFile(p,'utf8'));
const formal=await read(path.join(DATA,'formal-v1','analysis.json'));
const global=await read(path.join(DATA,'global-precision-v2','analysis.json'));
const quality={...formal.quality,...global.quality};
if(Object.values({...formal.qualified,...global.qualified}).some(Boolean))throw Error('Deck conclusion assumes no accepted candidate');

function text(s,value,x,y,w,h,size=28,{bold=false,color=C.ink,align='left'}={}){
 const sh=s.shapes.add({geometry:'textbox',name:value.slice(0,35),position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
 sh.text=value;sh.text.style={typeface:FONT,fontSize:size,bold,color,alignment:align,verticalAlignment:'top',wrap:'square',autoFit:'none',insets:0};
 geometry.push({slide:presentation.slides.items.indexOf(s)+1,text:value,x,y,w,h,size});return sh;
}
function base(title,{appendix=false}={}){
 const s=presentation.slides.add();s.background.fill=C.white;s.hidden=appendix;
 text(s,title,64,40,1152,64,44,{bold:true});
 const n=presentation.slides.items.length;text(s,appendix?`附录 ${n-7}`:`${n} / 7`,1135,687,80,22,16,{color:C.muted,align:'right'});return s;
}
function note(s,spoken,sources,transition=''){
 const git='https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/blob/c1dfcab1c89292e16141e7c237409e778303f4dc/PhysGaussianP2G_20261026/';
 sources=sources.map(v=>v===oldReport?'10/26实测报告：'+encodeURI(git+'reports/PhysGaussian_P2G优化实测报告_20261026.md'):v===newReport?'10/27验收总结：'+encodeURI(git+'reports/P2G连续优化与正式验收总结_20261027.md'):v.startsWith(DATA)?'冻结统计：'+encodeURI(git+'continuous_preparation_20261027/连续验收_20261027/'+path.relative(DATA,v).split(path.sep).join('/')):v.startsWith(OLD)?'报告A与原机制图（已存档组会资料包）：https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/releases/tag/physgaussian-p2g-tests-20261026':v);
 const n=presentation.slides.items.indexOf(s)+1;
 const record={slide:n,title:geometry.find(g=>g.slide===n)?.text,spoken,transition,sources};notes.push(record);
 s.speakerNotes.text=spoken+(transition?'\n\n衔接：'+transition:'')+'\n\n依据：\n'+sources.join('\n');
}
async function image(s,file,x,y,w,h,alt,crop){s.images.add({blob:new Uint8Array(await fs.readFile(file)),contentType:'image/png',position:{left:x,top:y,width:w,height:h},fit:'contain',alt,...(crop?{crop}:{})});}
function table(s,values,x,y,width,height,widths,size=24){
 const t=s.tables.add({rows:values.length,columns:values[0].length,left:x,top:y,width,height,columnWidths:widths,values});
 t.borders.assign({fill:C.line,width:1,style:'solid'});
 for(let r=0;r<values.length;r++){
  t.rows[r].height=r===0?58:(height-58)/(values.length-1);
  for(let c=0;c<values[0].length;c++){
   const cell=t.getCell(r,c);cell.fill=r===0?C.pale:C.white;
   cell.text.style={typeface:FONT,fontSize:size,bold:r===0,color:C.ink,verticalAlignment:'middle',insets:{left:14,right:14,top:10,bottom:10},autoFit:'none',wrap:'square'};
  }
 }
 return t;
}
function chart(s,config){
 const ch=s.charts.add(config.type??'bar',config);applyPresentationChartFont(ch,{fontFamily:FONT});return ch;
}
const oldReport=path.join(ROOT,'PhysGaussian_P2G优化实测报告_20261026.md');
const newReport=path.join(ROOT,'P2G连续优化与正式验收总结_20261027.md');
const spec=path.join(OLD,'01_报告A_MPM与P2G加速器SPEC.md');

// 1. Real output and research scope. Images are original, fixed-camera renders.
{
 const s=base('PhysGaussian 的 P2G 加速研究');
 text(s,'已完成复现、热点测量和候选验证。长期内部状态的一致性仍是当前约束。',64,128,1152,76,30);
 const frames=['0000','0064','0124'];
 for(let i=0;i<3;i++){
  const file=path.join(ROOT,'实测证据','campaign-v4b-20261026-evidence','campaign-v4b-20261026','quality_B0_00','images',frames[i]+'.png');
  await image(s,file,105+i*370,228,330,330,`原版B0固定相机第${[1,65,125][i]}帧真实输出`);
  text(s,`第 ${[1,65,125][i]} 帧`,105+i*370,570,330,38,25,{align:'center',color:C.muted});
 }
 text(s,'输入是已重建的 Gaussian 模型和物理参数，输出是更新后的状态与渲染图像。',64,632,1152,46,26);
 note(s,'这次汇报围绕PhysGaussian中的物质点法MPM展开。输入不是一张新拍的RGB图片，而是已经重建好的Gaussian集合，再加材料、质量、外力和边界条件。屏幕上是同一轮原版模拟、同一固定视角的第1、65和125帧。我们已经跑通模拟到出图，也完成了热点分析和候选对照。目前还没有同时通过速度和全部质量门槛的新方案。接下来我会说明为什么先研究P2G、怎样设计硬件结构，以及实验暴露了什么问题。',[oldReport,newReport,'论文：https://arxiv.org/pdf/2311.12198'],'先看一个Gaussian粒子在每个物理小步里经历什么。');
}
// 2. Reuse the existing mechanism figure as evidence, without recreating a drawing.
{
 const s=base('MPM 通过网格连接粒子的运动');
 text(s,'MPM（Material Point Method，物质点法）用粒子保存状态，用网格汇总相互作用。',64,124,1152,72,27);
 await image(s,path.join(OLD,'配图','图1.png'),64,212,1152,380,'MPM完整数据依赖与400子步渲染一帧',{left:0,top:0,right:0,bottom:0.45});
 text(s,'CPU 提交任务并保存图片。粒子和网格状态常驻 GPU，物理更新与渲染都在 GPU 完成。',64,615,1152,62,25);
 note(s,'先沿着图看一个小步。材料计算根据形变求出内部应力。P2G全称Particle-to-Grid，粒子到网格，每个粒子把质量和动量贡献给周围27个节点。网格把动量除以质量得到速度，再处理外力和边界。G2P全称Grid-to-Particle，网格到粒子，粒子从节点取回速度，更新位置、局部速度变化C和后续形变。相邻粒子会写到共同的节点，所以能通过网格互相影响。在本场景中，171553个粒子使用50乘50乘50网格，每帧重复400个小步，最后更新高斯几何并渲染800乘800的图片。CPU负责提交和保存，主要数值计算以及状态驻留都在GPU。',[spec,oldReport,path.join(OLD,'配图','图1.png')],'这种粒子到网格的汇总在运行中占多少时间，需要看实测。');
}
// 3. Native editable evidence chart. Percentages retain their GPU-activity denominator.
{
 const s=base('P2G 是当前场景的主要 GPU 热点');
 text(s,'3080 Ti 原版第 65 帧中，P2G 占 GPU 活动时长的 81.4%。',64,126,1152,56,30);
 chart(s,{type:'bar',position:{left:70,top:205,width:780,height:380},categories:['其他 GPU 活动','G2P','材料与应力','P2G'],series:[{name:'活动占比',values:[4.91,6.63,7.06,81.4],fill:C.blue,points:[{idx:3,fill:C.teal}]}],barOptions:{direction:'bar',grouping:'clustered',gapWidth:55},hasLegend:false,xAxis:{textStyle:{fontSize:25,fill:C.ink},majorGridlines:null},yAxis:{min:0,max:100,majorUnit:20,title:{text:'GPU 活动占比（%）',textStyle:{fontSize:21}},textStyle:{fontSize:21,fill:C.muted},majorGridlines:{fill:C.line,width:1}},dataLabels:{showValue:true,position:'outEnd',numberFormatCode:'0.0"%"',textStyle:{fontSize:23,fill:C.ink}},chartFill:C.white,chartLine:{fill:'none',width:0}});
 text(s,'约463万组贡献 / 小步',890,228,326,78,28,{bold:true});
 text(s,'每粒向周围27个节点，\n贡献质量与动量。\n\n多个粒子写同一节点，\n局部合并值得研究。\n原子冲突的作用仍需测量。',890,330,326,238,26);
 text(s,'口径：一次独立采集帧的 GPU 活动时长之和。不能把 81.4% 当作整个程序的时间占比。',64,620,1152,62,23,{color:C.muted});
 note(s,'这里用10月26日3080Ti的新卡采集数据，不混用此前2080Ti的数据。第65帧P2G活动约254.43毫秒，占GPU活动时长之和81.40%；材料和应力约7.06%，G2P约6.63%。这能支持把P2G作为优先研究对象，但不能直接证明原子冲突是主要硬件原因，也不能和完整帧时间拼成同一张百分比饼图。按171553乘27计算，每个小步有4631931个粒子与节点的逻辑贡献。减少重复的全局累加有潜力，不过排序、组织贡献以及数据传输也要付成本。',[oldReport,spec],'为此，需要把P2G拆成明确的数据接口、计算单元和写回规则。');
}
// 4. Existing SPEC figure retained. Its design status is visible.
{
 const s=base('P2G 加速器 SPEC 定义计算与写回规则');
 text(s,'SPEC（Specification，设计规格）规定模块接口、数据流和完成条件。',64,112,1152,46,25);
 await image(s,path.join(OLD,'配图','图2.png'),135,165,1010,465,'M0朴素P2G功能架构初稿，控制器负责排空与完成',{left:0,top:0,right:0,bottom:0.08});
 text(s,'当前是 M0 功能架构初稿。局部合并可作为候选优化，RTL、综合和 PPA 均待完成。',64,642,1152,50,24,{color:C.muted});
 note(s,'SPEC是设计规格说明，这一页展示朴素P2G架构M0，尚不是已经做出的芯片。首先读取粒子的x位置、v速度、C局部速度矩阵、应力、m质量和V体积。定位与权重单元计算邻域、权重及导数，贡献单元生成27个节点的质量和三维动量增量。FIFO即先进先出队列，用来暂存结果。多个请求写同一地址时，控制器要等待或者转发最新累加值，防止覆盖旧值。队列满时向上游回压，最后一个粒子发出后还要排空未完成写回，才能宣布完成。局部归约可以插在贡献与全局累加之间，但需要验证精度和维护成本。如果P2G单独放在加速器，其余步骤留在GPU，每小步还会增加跨设备传输，这笔成本尚未测量。PPA指功耗、性能和面积，目前没有RTL、综合或PPA结果。',[spec,path.join(OLD,'配图','图2.png')],'软件对照先检验同样的思路：少写网格能否覆盖组织数据的成本。');
}
// 5. Native chart of the earlier end-to-end measurements.
{
 const s=base('局部合并的收益取决于组织数据的成本');
 text(s,'10月26日，G2 通过每 16 个小步复用编号顺序，降低了反复排序的开销。',64,125,1152,70,27);
 chart(s,{type:'bar',position:{left:70,top:210,width:755,height:375},categories:['G2 复用顺序','G1 每步合并','C0 直接累加','S1 仅排序','B0 原版'],series:[{name:'完整帧耗时',values:[288.7715,330.4153,565.5837,746.1448,327.6908],fill:C.blue,points:[{idx:0,fill:C.teal}]}],barOptions:{direction:'bar',grouping:'clustered',gapWidth:50},hasLegend:false,xAxis:{min:0,max:850,majorUnit:200,textStyle:{fontSize:21,fill:C.muted},majorGridlines:{fill:C.line,width:1}},yAxis:{textStyle:{fontSize:23,fill:C.ink},majorGridlines:null},dataLabels:{showValue:true,position:'outEnd',numberFormatCode:'0.0',textStyle:{fontSize:22,fill:C.ink}},chartFill:C.white,chartLine:{fill:'none',width:0}});
 text(s,'完整帧耗时（ms）',225,582,400,35,21,{color:C.muted,align:'center'});
 text(s,'配对速度比 1.134 倍\n完整流程耗时约少 11.8%',870,228,346,112,28,{bold:true,color:C.teal});
 text(s,'应力和 C 仍有超限项。\n长期状态未全部过关，\n目前还不是合格加速方案。',870,391,346,145,26,{color:C.orange});
 text(s,'每版本 5 个独立进程，各预热 5 帧、测量 20 帧。时间包含排序、模拟、渲染、同步和 PNG 输出。',64,618,1152,65,22,{color:C.muted});
 note(s,'这里是10月26日的完整帧对照，不是某个内核的单步时间。B0是原版。S1只排序编号，完整流程更慢。C0使用CUDA直接累加作为同后端对照，也包含排序。G1每步排序并局部合并动量，基本抵消了排序成本，但没有净收益。G2每16步更新编号顺序，每步仍根据当前邻域重新分段，没有缓存旧物理权重。它把完整帧中位时间从约327.69毫秒降到288.77毫秒，五轮配对速度比约1.134，95%区间为1.121到1.138。速度比是配对统计，不是简单用表中两项中位数相除。然而G1和G2都没有通过全部应力与C的长期门槛，因此这个数字只能作为未合格候选的性能观测。每个粒子仍计算自己的权重和应力，没有用一个粒子替代一组。',[oldReport],'这也解释了为什么后续要追加长期状态验证和数值诊断。');
}
// 6. Current results are computed from frozen actual JSON.
{
 const s=base('长期验收暴露了内部状态差异');
 text(s,'10月27日补充25条正式长轨迹。\n位置、速度、形变和图像等主检查通过，内部状态仍有超限项。',64,124,1152,82,27);
 const rows=[['候选方案','主检查','应力上界','C 上界','全部质量']];
 for(const [key,label] of [['DIRECT','直接调度'],['MATCHED','一致归约'],['GLOBAL64','网格 FP64']]){
  const q=quality[key];const max=f=>Math.max(...q.stress_C_noninferiority.filter(r=>r.field===f).map(r=>r.upper));
  rows.push([label,q.primary_pass?'通过':'未通过',max('particle_stress').toFixed(6),max('particle_C').toFixed(6),q.all_engineering_gates?'通过':'未通过']);
 }
 table(s,rows,64,225,1152,252,[280,180,225,225,242],25);
 text(s,'应力和 C 的额外相对差异上界都要求 ≤ 0.001。C 表示粒子附近速度如何随位置变化。',64,503,1152,72,25);
 text(s,'更高的累加精度仍未通过长期一致性门槛，因此下一步需要定位差异在哪些小步放大。',64,598,1152,77,28,{bold:true});
 note(s,'这张表来自10月27日独立的补充批次，不能和上一页的G2速度混成同一个候选。直接调度保持逐粒子FP32计算，使用原粒子顺序和每块128线程。一致归约把每组最多2个粒子的质量与动量一起汇总。网格FP64分支每组上限为8粒，使用64位局部与全局累加及除法，再生成32位后续状态。后两者不只差精度，不能把表中差值单独归因给FP64。三个候选各5条125帧，另有5条B0质量和5条独立B0参考，共25条。主检查均通过，但应力或C的额外差异上界超过预设0.001。这里扣除了原版自身重跑波动。该工程门槛衡量与原版的一致性，不能等同于真实世界物理精度。质量未全通过，所以按协议没有给这三个候选追加正式速度测试。',[newReport,path.join(DATA,'formal-v1','analysis.json'),path.join(DATA,'global-precision-v2','analysis.json')],'实验已经收窄了后续问题：需要更细的误差重放和精度规格，而不是直接增加并行通路。');
}
// 7. Concrete next steps, with completion criteria rather than speculative PPA.
{
 const s=base('下一阶段完善数值定位与硬件规格');
 text(s,'现有输入、状态和代码支持继续复查。后续工作分别交付数值证据、周期模型和硬件评估。',64,126,1152,76,27);
 table(s,[['工作','具体交付','完成条件'],['定位敏感小步','在第65至96帧附近\n细化输入重放，逐阶段比较。','指出差异首次明显放大的阶段，再做针对性修改。'],['完善 P2G SPEC','定义累加精度、网格存储、FIFO、同地址冲突与完成规则。','周期模型能统计冲突、停顿、读写和跨设备传输。'],['评估收益与代价','比较完整流程时间，再进行 RTL 仿真、综合和 PPA 评估。','同时报告长期质量、系统收益，以及新增资源成本。']],64,223,1152,340,[235,470,447],24);
 text(s,'P2G 仍是优先加速对象，长期数值一致性是当前约束。\nRTL、综合与芯片 PPA 尚未完成。',64,600,1152,76,28,{bold:true});
 note(s,'下一阶段分三项。第一，围绕敏感时间段建立更细的完整输入重放，对应力、P2G、网格速度和G2P逐阶段比较，再决定修改哪一处。本轮同输入的168次后期重放与直接累加自控接近，还没有证明某个公式写错，也没有证明舍入顺序是唯一根因。第二，把加速器SPEC从功能框图推进到可执行周期模型，明确数值精度、冲突处理、FIFO满时的停顿和所有写回完成的条件。第三，等正确性和模型明确，再做RTL仿真、综合与PPA评估，连同片上缓存和跨设备搬运成本一起核算。我们目前没有实际DRAM事务、原子停顿、面积或功耗结果。这次可以请组里重点讨论：先采用何种一致性标准，以及SPEC以什么目标器件和系统边界继续。原件和代码已备份，当前GPU已经关机，汇报不依赖现场启动服务器。',[newReport,oldReport,spec]);
}
// Appendix 1. Editable numeric-axis curves retain nonuniform frame spacing.
{
 const s=base('验收曲线与原门槛',{appendix:true});
 const frames=[1,6,32,65,96,125];const names=[['DIRECT','直接调度',C.blue],['MATCHED','一致归约',C.orange],['GLOBAL64','网格 FP64',C.teal]];
 for(let i=0;i<2;i++){
  const field=['particle_stress','particle_C'][i];const series=names.map(([key,name,color])=>({name,xValues:frames,values:frames.map(f=>Number((1000*quality[key].stress_C_noninferiority.find(r=>r.field===field&&r.frame_one_based===f).upper).toFixed(6))),line:{fill:color,width:3,style:'solid'},marker:{symbol:'circle',size:5}}));
  series.push({name:'门槛 1‰',xValues:frames,values:frames.map(()=>1),line:{fill:'#4F5960',width:2,style:'dashed'},marker:{symbol:'none'}});
  chart(s,{type:'scatter',position:{left:64+i*590,top:170,width:560,height:370},title:i===0?'应力':'C：局部速度变化',titleTextStyle:{fontSize:29},series,scatterOptions:{style:'lineWithMarkers'},hasLegend:true,legend:{position:'bottom',textStyle:{fontSize:18}},xAxis:{min:0,max:130,majorUnit:25,title:{text:'帧编号',textStyle:{fontSize:21}},textStyle:{fontSize:20},majorGridlines:null},yAxis:{min:0,max:i===0?20:3.5,majorUnit:i===0?5:1,title:{text:'额外差异上界（‰）',textStyle:{fontSize:20}},textStyle:{fontSize:20},majorGridlines:{fill:C.line,width:1}},chartFill:C.white,chartLine:{fill:'none',width:0}});
 }
 text(s,'上界来自五轮配对结果的 10,000 次重采样，并对 12 个检查作多重比较校正。',64,570,1152,66,26);
 text(s,'直接调度仅第96帧 C 检查未过，随后有所回落。曲线没有证明误差只会单调增长。',64,644,1152,42,23,{color:C.muted});
 note(s,'这页供追问时使用。横轴是真实帧编号，间距保持数值比例，不把第1、6和32帧画成相同时间间隔。纵轴把原来的0.001写成千分之一，也就是图中的1。统计使用五轮配对额外相对L2，10000次bootstrap重采样，同时考虑六个时点的应力与C，共12个检查。直接调度的应力全过，只有第96帧C未过，最后一帧又回落。云端CPU逐粒复算与正式统计一致，但还没有定位到具体的放大运算。',[newReport,path.join(DATA,'formal-v1','analysis.json'),path.join(DATA,'global-precision-v2','analysis.json')]);
}
// Appendix 2. Native table of logical interface budgets.
{
 const s=base('SPEC 的接口与存储预算',{appendix:true});
 table(s,[['对象','逻辑载荷','说明'],['粒子输入','26 个 FP32 数，共 104 B / 粒','x、v、C、应力、m、V。另计选择掩码等辅助字段。'],['节点贡献包','节点编号 + 4 个 FP32 增量，共 20 B','质量和三维动量。总线对齐可能增大实际占用。'],['50³ 网格','125,000 × 16 B = 2,000,000 B','约 1.91 MiB，仅包含质量和三维动量。'],['32 项 FIFO','32 × 20 B = 640 B','逻辑队列载荷，不含控制位、地址跟踪或流水寄存器。']],64,155,1152,349,[220,420,512],23);
 text(s,'FP32 是32位浮点数，每个数占4字节。MiB = 1,048,576字节。',64,535,1152,53,25);
 text(s,'这些是接口预算，实际 DRAM 流量仍未测量。\n存得下，还需要验证端口、冲突和每周期读写能力。',64,609,1152,77,27,{bold:true});
 note(s,'这一页解释SPEC预算，所有数值是按接口定义计算的逻辑载荷。位置和速度各3个数，C与应力各9个，质量与体积各1个，共26个FP32，也就是104字节。节点输出包含质量和三维动量，四个数共16字节。50的三次方节点对应200万字节，约1.91MiB。节点贡献包再加一个32位节点编号，共20字节，32项FIFO的载荷为640字节。实际设计还要计算对齐、掩码、冲突表、bank组织和流水寄存器，不能把这些预算当成测得的DRAM流量或芯片面积。',[spec]);
}

await fs.writeFile(path.join(BUILD,'slide_geometry.json'),JSON.stringify(geometry,null,2));
await fs.writeFile(path.join(BUILD,'speaker_notes.json'),JSON.stringify(notes,null,2));
const written=notes.map(n=>`## ${n.slide<=7?'第'+n.slide+'页':'备查'+(n.slide-7)} ${n.title}\n\n${n.spoken}\n\n${n.transition?'衔接：'+n.transition+'\n\n':''}依据：\n${n.sources.map(v=>'- '+v).join('\n')}\n`).join('\n');
await fs.writeFile(path.join(OUT,'逐页讲稿与问答_20261029.md'),'# 组会逐页讲稿\n\n主报告7页，建议8–10分钟。最后2页为备查，PPT默认隐藏。输入是已重建的Gaussian模型，即用一组可渲染的三维高斯椭球表示物体，再加材料、受力和边界参数。\n\n'+written+'\n## 常见追问\n\n**有没有做出合格加速？** 目前没有。旧G2约1.134倍速度，但长期状态门槛未全过。新三候选也未全过，因此没有给它们追加正式速度测试。\n\n**图片看着差不多，为什么判失败？** 应力和C会参与后续演化。图片接近不能替代内部状态检查，原门槛没有降低。\n\n**FP64仍失败，是否说明精度没有用？** 只能说这组高精度候选没有解决与原版的长期一致性。分组上限等设置也有差异，不能把不同候选的表格差值直接归因给精度。\n\n**是不是已经证明原子冲突导致瓶颈？** 没有。我们测到P2G的GPU活动时间很高，实际DRAM事务和原子停顿尚未取得。\n\n**有没有需要重新训练的网络？** 本轮修改MPM的数据组织和累加方式，不涉及神经网络重训练。\n\n**能不能说比原版物理上更准？** 不能。当前主要检验与原版的一致性，物理真值需要独立参考或实测验证。\n\n**硬件创新点是什么？** 当前是功能SPEC和候选路径，不是已验证创新。需在明确数值约束后，验证局部合并、存储组织和冲突控制是否带来系统收益，再与已有方案比较。\n\n## 术语备查\n\nMPM（Material Point Method，物质点法）用粒子记录材料状态，借助网格计算相互作用。P2G（Particle-to-Grid，粒子到网格）把粒子贡献汇总到网格，G2P（Grid-to-Particle，网格到粒子）再把节点运动取回粒子。\n\nSPEC（Specification，设计规格）约定模块输入输出、运算、存储与完成规则。FIFO（First In First Out，先进先出队列）暂存尚未写回的贡献。回压表示队列满时让上游暂停，避免丢数据。RTL（Register Transfer Level，寄存器传输级）是描述硬件寄存器与数据运算关系的层级。PPA（Power, Performance, Area）分别指功耗、性能和面积。\n\nFP32和FP64分别使用32位和64位浮点数。Atomic Add（原子加）保证并发累加不漏项，但求和次序仍可能影响舍入。应力描述材料内部的拉压与剪切，C描述粒子附近速度的局部变化，F描述形变。DRAM是外部动态随机存取存储器，显卡显存属于这一类存储，逻辑访问次数不等于实际DRAM事务数。\n');
for(let i=0;i<presentation.slides.items.length;i++){
 const slide=presentation.slides.items[i];
 await fs.writeFile(path.join(BUILD,'previews',`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await (await presentation.export({slide,format:'png',scale:1.5})).arrayBuffer()));
 console.log('RENDERED',i+1);
}
const candidate=path.join(BUILD,'candidate.pptx');await (await PresentationFile.exportPptx(presentation)).save(candidate);
if(process.argv.includes('--finalize')){
 const final=path.join(OUT,'PhysGaussian_P2G_组会汇报_20261029.pptx');
 await finalizePresentation({workspaceDir:WORK,candidatePath:candidate,finalPath:final,pythonExecutable:PY,integrityValidatorPath:path.join(SKILL,'container_tools','inspect_presentation_package_integrity.py'),layoutValidatorPath:path.join(SKILL,'container_tools','inspect_presentation_layout_geometry.py'),layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit',...[6,7,9].flatMap(n=>['--require-native-table-slide',String(n)])],explicitTotalSlideCount:9,requiredNativeTableOwnerSlides:[6,7,9],requiredNativeChartOwnerSlides:[3,5,8],materializeLiteralChartWorkbooks:true,fontPolicy:{basis:'design',families:[FONT]},verifyArtifactToolImport:true,receiptPath:path.join(BUILD,'PPTX_VALIDATION.json')});
 console.log('PPTX_FINALIZED',final);
}
// Native PDF export currently lacks a bundled standard-font alias on this host.
// The PDF backup is made from reviewed high-resolution slide renders separately.
console.log('EXPORTS_COMPLETE',presentation.slides.items.length);
