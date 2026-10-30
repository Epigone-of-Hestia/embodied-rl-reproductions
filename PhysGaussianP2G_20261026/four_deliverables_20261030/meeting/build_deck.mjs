import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {Presentation,PresentationFile} from '@oai/artifact-tool';
const ROOT=String.raw`D:\ChatGPT工作区\论文下载与阅读\3DGS+VLA`;
const WORK=path.join(ROOT,'会议与计划','20261030_MPM四项交付','组会展示');
const BUILD=path.join(WORK,'.build'),OUT=path.join(WORK,'交付'),SOURCE=path.dirname(WORK);
const SKILL=String.raw`C:\Users\Aroma\.codex\plugins\cache\openai-primary-runtime\presentations\26.1026.10807\skills\presentations`;
process.env.RUNTIME_NODE_MODULES=String.raw`C:\Users\Aroma\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules`;
process.env.RUNTIME_NODE=process.execPath;
const {applyPresentationChartFont}=await import(pathToFileURL(path.join(SKILL,'container_tools/artifact_tool_utils.mjs')).href);
const C={ink:'#183447',blue:'#326D97',green:'#247967',orange:'#AB5D2C',red:'#AF3F41',muted:'#5B6D79',line:'#D5E0E6',pale:'#EAF2F6',palegreen:'#EAF4EF',paleorange:'#FCF0E5',white:'#FFFFFF'};
const FONT='Microsoft YaHei';
const p=Presentation.create({slideSize:{width:1280,height:720}}),notes=[],geometry=[],facts={};
await fs.mkdir(OUT,{recursive:true});
const R=JSON.parse(await fs.readFile(path.join(SOURCE,'证据/实验汇总.json'),'utf8'));
const M=R.variants.M0,P1=R.variants.P1,P2=R.variants.P2;
if(M.p2g['1_0']!==970815||P2.full_job_cycles!==881653||R.timing_closed)throw Error('Unexpected evidence');
const oldGit='https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/blob/c1dfcab1c89292e16141e7c237409e778303f4dc/PhysGaussianP2G_20261026/';
const newGit='https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/blob/85ed90ca64af075ab12687856e6e308e89383502/PhysGaussianP2G_20261026/four_deliverables_20261030/';
const urls={old:encodeURI(oldGit+'reports/PhysGaussian_P2G优化实测报告_20261026.md'),long:encodeURI(oldGit+'reports/P2G连续优化与正式验收总结_20261027.md'),rtl:newGit+'evidence/'+encodeURIComponent('实验汇总.json'),spec:newGit+encodeURIComponent('P2G加速器SPEC_v1.0.md'),paper:'https://arxiv.org/pdf/2311.12198',kernel:'https://github.com/XPandora/PhysGaussian/blob/8339ed6aa2cd5d50e1001a254a3d95aea678a956/mpm_solver_warp/mpm_utils.py',r1:'https://kuiwuchn.github.io/GPU_MPM/GPU_MPM.pdf',r2:'https://arxiv.org/pdf/2111.00699',r3:'https://jzhao.people.ust.hk/home/PDFs/2025-CG-Hao.pdf',r4:'https://arxiv.org/pdf/2605.28525v4',r5:'https://jaewoong.org/pubs/asplos24-gscore.pdf',r6:'https://arxiv.org/pdf/2503.16681v2'};
function text(s,value,x,y,w,h,size=28,opt={}){
 const {bold=false,color=C.ink,align='left'}=opt;
 const t=s.shapes.add({geometry:'textbox',name:value.replace(/\n/g,' ').slice(0,48),position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
 t.text=value;t.text.style={typeface:FONT,fontSize:size,bold,color,alignment:align,verticalAlignment:'top',wrap:'square',autoFit:'none',insets:0};
 geometry.push({slide:p.slides.items.indexOf(s)+1,value,x,y,w,h,size});return t;
}
function slide(title,sub='',appendix=false){
 const s=p.slides.add();s.background.fill=C.white;s.hidden=appendix;
 text(s,title,64,40,1152,65,44,{bold:true});if(sub)text(s,sub,64,121,1152,70,28);
 const n=p.slides.items.length;text(s,appendix?`备查 ${n-15}`:`${n} / 15`,1120,686,96,22,16,{color:C.muted,align:'right'});return s;
}
function note(s,spoken,transition,sources,brief=''){
 const n=p.slides.items.indexOf(s)+1,title=geometry.find(x=>x.slide===n)?.value;
 const record={slide:n,title,spoken,transition,sources:[...new Set(sources)],brief,appendix:n>15};notes.push(record);
 s.speakerNotes.text=spoken+(transition?'\n\n衔接：'+transition:'')+'\n\n来源：\n'+record.sources.join('\n');
}
function table(s,values,x,y,width,height,widths,size=25){
 const t=s.tables.add({rows:values.length,columns:values[0].length,left:x,top:y,width,height,columnWidths:widths,values});
 t.borders.assign({fill:C.line,width:1,style:'solid'});
 for(let r=0;r<values.length;r++){
  t.rows[r].height=r===0?56:(height-56)/(values.length-1);
  for(let col=0;col<values[0].length;col++){
   const cell=t.getCell(r,col);cell.fill=r===0?C.pale:C.white;
   cell.text.style={typeface:FONT,fontSize:size,bold:r===0,color:C.ink,verticalAlignment:'middle',insets:{left:14,right:14,top:8,bottom:8},autoFit:'none',wrap:'square'};
  }
 }return t;
}
function box(s,label,x,y,w,h,fill=C.pale,col=C.blue){
 const a=s.shapes.add({geometry:'rect',name:label.replace(/\n/g,' '),position:{left:x,top:y,width:w,height:h},fill,line:{fill:col,width:1}});
 a.text=label;a.text.style={typeface:FONT,fontSize:27,color:C.ink,alignment:'center',verticalAlignment:'middle',insets:10,wrap:'square',autoFit:'none'};return a;
}
function arrow(s,a,b,fromSide='right',toSide='left',col=C.blue){return s.shapes.connect(a,b,{kind:'straight',fromSide,toSide,line:{fill:col,width:2.4},tail:{type:'triangle',width:'sm',length:'sm'}});}
function chart(s,cfg){const c=s.charts.add('bar',cfg);applyPresentationChartFont(c,{fontFamily:FONT});return c;}
async function image(s,file,x,y,w,h,alt){const b=await fs.readFile(file);s.images.add({blob:new Uint8Array(b),contentType:'image/png',position:{left:x,top:y,width:w,height:h},fit:'contain',alt});facts[file]={bytes:b.length,sha256:crypto.createHash('sha256').update(b).digest('hex')};}

// 1. Minimal cover with actual outputs, never generated evidence.
{
 const s=slide('PhysGaussian 中的 MPM 与 P2G 加速研究','复现、计算机制、硬件规格与本轮验证结果');
 const root=path.join(ROOT,'复现与代码/PhysGaussian_P2G优化_20261026/实测证据/campaign-v4b-20261026-evidence/campaign-v4b-20261026/quality_B0_00/images');
 for(let i=0;i<3;i++){
  await image(s,path.join(root,['0000','0064','0124'][i]+'.png'),91+i*380,221,338,338,`原版同一固定相机第${[1,65,125][i]}帧`);
  text(s,`第 ${[1,65,125][i]} 帧`,91+i*380,568,338,38,26,{align:'center',color:C.muted});
 }
 text(s,'2026年10月30日',64,636,400,40,25,{color:C.muted});
 note(s,'本次研究围绕PhysGaussian中的MPM展开。图里是此前3080Ti实验原版、同一固定相机的第1、65、125帧，展示模型经过物理更新后怎样变形。当前输入是已经重建好的Gaussian集合和物理条件，不是把一张新RGB图片直接送入MPM。我们已完成GPU复现和热点测量，并补做P2G硬件原型、计算复用和初步PPA对照。接下来分别说明已经验证的结果，以及还需要哪些证据。','先对应师兄的四项要求，说明目前各项做到了哪里。',[urls.paper,urls.old,urls.rtl],'介绍研究对象和实际输出，不在封面展开所有数字。');
}
// 2. Four deliverables first, as the user requested.
{
 const s=slide('四项交付与当前结论','当前主线保持MPM物理模型，修改计算组织后重新验证。');
 table(s,[['要求','本轮交付','当前状态'],['加速器 SPEC','接口、数据流、回压、数值与完成条件','文档与对应RTL已提供'],['优化当前算法','P1/P2乘积复用，同输入功能与周期对照','局部RTL样本通过'],['分析同类工作','原理、目的、实现及自身独特性对照','标准优化作为更强基线'],['硬件思维与 PPA','资源、时序、活动功耗模型与收益代价','初步评估，尚未上板']],64,215,1152,372,[245,560,347],25);
 text(s,'MPM前向计算没有本轮需要重训的神经网络。GPU长期质量与板级时序仍有缺口。',64,619,1152,64,25,{color:C.muted});
 note(s,'这张表直接对应四项要求。SPEC不仅是框图，还规定输入输出、等待、精度、顺序和什么时候才算完成。优化部分新增两版微程序，已经用相同输入和金标准验证。文献部分把别人的原理、目的和实现与我们逐项比较，结论是现有复用属于已知工程方法。PPA补了资源、时序和带活动的功耗模型。当前MPM前向模拟没有待训练的网络权重，因此这里做的是修改实现后再验证。系统级GPU加速、真实板卡运行和论文级独特性还没有证据。','下面先用两张表说明整个MPM怎样计算。',[urls.spec,urls.rtl,newGit+encodeURIComponent('同类工作与独特性对照.md')],'说明四项交付，不把局部验证说成整套研究已完成。');
}
// 3. Editable two-table mechanism and round trip.
{
 const s=slide('MPM的两张状态表','MPM全称 Material Point Method，物质点法。粒子保存状态，网格汇总相互作用。');
 table(s,[['粒子表','跟随材料移动'],['位置、速度','记录位置与运动'],['形变、C、应力','描述形状变化、局部速度变化和内部作用']],64,220,500,220,[205,295],25);
 table(s,[['网格表','每小步临时使用'],['质量、动量','收集附近粒子的贡献'],['节点速度','汇总后计算，供粒子取回']],716,220,500,220,[170,330],25);
 const a=box(s,'P2G\n送到网格',64,497,250,88,C.paleorange,C.orange),b=box(s,'网格更新\n计算公共速度',434,497,330,88,C.palegreen,C.green),c=box(s,'G2P\n取回并更新粒子',884,497,332,88);
 arrow(s,a,b);arrow(s,b,c);
 text(s,'材料计算先给出应力。一次往返后进入下一小步。\nP2G：Particle-to-Grid，粒子到网格。G2P：Grid-to-Particle，网格到粒子。',64,605,1152,73,23,{color:C.muted});
 note(s,'可以把粒子表看成物体的随身档案，网格表看成公共中转站。材料计算先根据形变求出应力。P2G把每个粒子的质量和动量贡献加到公共节点上。节点用动量除以质量得到速度，再处理重力、阻尼和边界。G2P从这些节点取回运动，更新粒子位置、速度、C和形变。P2G是Particle-to-Grid，粒子到网格。G2P是Grid-to-Particle，网格到粒子。相邻粒子会影响同一个节点，因此通过网格产生耦合。CPU主要提交任务和保存，原软件的数值更新与渲染在GPU完成。','接着只跟踪粒子A，看看它在P2G里究竟算什么。',[urls.paper,urls.kernel,urls.spec],'先建立两类数据，再解释一次往返。');
}
// 4. Particle's arithmetic purpose, not disconnected terminology.
{
 const s=slide('粒子A怎样向27个节点贡献运动','三维二次插值每轴取3点，共3×3×3个节点。每个节点有自己的权重。');
 const a=box(s,'读粒子A\n位置、速度、C、应力',64,225,300,108),b=box(s,'算一份贡献\n地址、质量、三维动量',490,225,300,108,C.paleorange,C.orange),c=box(s,'更新公共节点\n读旧值、相加、写回',916,225,300,108,C.palegreen,C.green);
 arrow(s,a,b);arrow(s,b,c);
 text(s,'质量增量 = 权重 × 粒子质量',64,385,1152,48,32,{bold:true,color:C.blue});
 text(s,'动量增量包含三部分：平移速度、C造成的局部速度变化、应力造成的作用。',64,454,1152,86,29);
 text(s,'C是3×3局部速度变化矩阵。应力表示材料抵抗拉伸、挤压等变形的内部作用。',64,557,1152,74,26,{color:C.muted});
 note(s,'粒子A先根据位置找出周围27个节点，并分别计算权重和权重梯度。权重表示A对这个节点影响多大。质量增量就是权重乘粒子质量。动量通常可先理解成质量乘速度，但本实现还要加上C乘节点位移带来的局部速度变化，以及应力项。C是一个3乘3矩阵，用来描述附近速度怎样随位置变化。应力是材料内部抵抗变形的作用。节点收到贡献后，先读出旧四分量，分别相加，再写回。B若也影响这个节点，就继续加到同一份总量上。详细公式和舍入顺序已经写进SPEC。','这些贡献在运行中花了多少时间，需要看实际采集。',[urls.kernel,urls.spec],'解释每一类输入为什么需要，不在这里展开全部矩阵公式。');
}
// 5. Activity denominator remains visible.
{
 const s=slide('P2G是当前场景的主要GPU热点','3080Ti原版第65帧，P2G占GPU活动时长之和81.40%。');
 chart(s,{position:{left:64,top:215,width:805,height:365},categories:['其他活动','G2P','材料与应力','P2G'],series:[{name:'活动占比',values:[.0491,.0663,.0706,.814],fill:C.blue}],barOptions:{direction:'bar',grouping:'clustered',gapWidth:70},hasLegend:false,xAxis:{textStyle:{fontSize:25,fill:C.ink},majorGridlines:null},yAxis:{min:0,max:1,majorUnit:.2,numberFormatCode:'0%',textStyle:{fontSize:23,fill:C.muted},majorGridlines:{fill:C.line,width:1}},dataLabels:{showValue:true,position:'outEnd',numberFormatCode:'0.00%',textStyle:{fontSize:24,fill:C.ink}},chartFill:C.white,chartLine:{fill:'none',width:0}});
 text(s,'171,553个粒子\n每粒27份贡献\n每帧400个小步',915,242,301,158,28,{bold:true});
 text(s,'每个小步约463万份\n粒子到节点贡献。',915,435,301,94,28);
 text(s,'分母是GPU活动时间之和。占比高支持优先研究P2G，原子冲突的具体影响仍需测量。',64,619,1152,64,24,{color:C.muted});
 note(s,'这份采集来自10月26日的3080Ti，不和此前2080Ti数据混用。第65帧P2G约254.43毫秒，占GPU活动时间之和81.40%，材料和应力7.06%，G2P6.63%。171553乘27得到每小步4631931份逻辑贡献，再重复400次才是一帧。占比说明P2G值得优先研究，但不能仅凭它就确定原子冲突是主要硬件原因。图中的分母也不是整段程序的墙钟时间，所以不能直接外推全部程序能快多少。','此前软件尝试过排序和局部合并，先看这些对照带来的约束。',[urls.old],'说明热点和分母，不直接推算整机加速。');
}
// 6. Old measured outcomes, including slower and invalid candidates.
{
 const s=slide('GPU排序与局部归约尚未通过全部验收','归约是把多份贡献先求和。它可能减少全局写，也会增加维护成本并改变求和顺序。');
 table(s,[['方案','做了什么','完整帧中位数','质量结论'],['B0 原版','逐粒直接累加','327.69 ms','参考'],['S1','只排序粒子编号','746.14 ms','通过，但更慢'],['G1','每步排序并合并动量','330.42 ms','未全部通过'],['G2','16步更新排序，逐步重新分组','288.77 ms','未全部通过']],64,216,1152,363,[165,505,235,247],24);
 text(s,'G2有较快的时间观测，但长期应力/C未全过。图片接近不能代替内部状态验证。',64,615,1152,65,26,{color:C.red});
 note(s,'B0是原版。S1只排序粒子编号，没有搬动整张粒子表，但完整帧明显更慢。G1让当前同邻域内最多8粒先合并动量，排序成本抵消了收益。G2每16小步更新一次编号顺序，每小步仍根据当前位置分组，没有复用过期物理权重。它有较快的时间观测，配对速度比为1.134，但长期应力和C没有全部通过原门槛，不能作为合格加速。表中时间是每进程20正式帧均值，再取5个进程中位数，速度比另按配对统计，不能混算。更后面的DIRECT、MATCHED和GLOBAL64也未全部通过，数值在备查页。当前仍未查明偏差放大的全部机制。','所以本轮先缩小改造范围，保持贡献和求和顺序，建立可控的硬件对照。',[urls.old,urls.long],'保留旧GPU负结果，说明本轮为何先做范围更明确的RTL改造。');
}
// 7. Actual implemented SPEC, with real pipeline and memory boundaries.
{
 const s=slide('P2G硬件SPEC与实际数据流','SPEC（Specification，设计规格）规定接口、数据流、等待和完成条件。');
 const a=box(s,'配置与预计算\n粒子104B，参数16B',64,220,300,100),b=box(s,'贡献引擎\n逐节点计算FP32增量',490,220,300,100),c=box(s,'32项FIFO队列\n节点编号与四分量',916,220,300,100,C.paleorange,C.orange);
 const d=box(s,'网格累加器\n读旧值、加、等写确认',916,424,300,100,C.palegreen,C.green),e=box(s,'外部网格\n50³节点，约2MB',490,424,300,100,C.palegreen,C.green);
 arrow(s,a,b);arrow(s,b,c);arrow(s,c,d,'bottom','top');arrow(s,d,e,'left','right');
 text(s,'队列满，上游等待（回压）。\n最后写确认后发done。\n当前按粒子依次启动。',64,419,355,118,27);
 text(s,'RTL：Register Transfer Level，寄存器传输级。FIFO：First In, First Out，先进先出队列。\n当前贡献引擎复用浮点单元，尚未实现多粒子每拍启动。',64,602,1152,76,23,{color:C.muted});
 note(s,'RTL是Register Transfer Level，寄存器传输级。输入有26个粒子FP32数，共104字节，另有h、1/h、时间步和旋转阻尼4个参数，共16字节。贡献引擎负责定位、权重、梯度与27份贡献。FIFO是先进先出队列，存放17位节点编号和128位四分量增量，满时上游必须等待。累加器一次只保留一笔未完成事务，确认上一笔写入可见后再处理下一包，保证同地址顺序。done表示当前粒子的贡献全部写完。图里的外存仍是接口，DDR和主机传输尚未集成。当前只是阶段间部分重叠，浮点单元由微程序复用，下一粒子要等上一粒子排空，不能称II为1的完整粒子流水线。','在这个面积优先结构里，可以先减少重复占用浮点单元的运算。',[urls.spec,urls.rtl],'图中只画已实现模块，外存系统边界保持可见。');
}
// 8. Mechanism and known-optimization status are both explicit.
{
 const s=slide('P1/P2复用同一粒子的相同乘积','FP32为32位单精度浮点数。粒子数、27份贡献和加法次序保持不变。');
 table(s,[['改造','为什么能够复用','怎样实现'],['P1 系数复用','一粒子的体积和应力在27节点间不变','缓存9个体积与应力系数'],['P2 方向复用','每方向位移只有3种，x/y权重组合9种','再缓存27个C乘积和9个权重乘积']],64,220,1152,238,[230,470,452],25);
 text(s,'教学例子：若C分量为2，方向位移为 -0.1、0、0.1，乘积只需算 -0.2、0、0.2。',64,505,1152,78,27);
 text(s,'这是已知的循环外提与公共乘积复用。现有CUDA已做P1，本轮先补强RTL基线。',64,613,1152,64,25,{color:C.muted});
 note(s,'P1把体积和应力的逐元素乘积放到每粒子开始处，只算一次，之后27个节点复用。检查现有CUDA发现它早已这样做，所以P1是修补初版RTL基线。P2继续观察C乘节点位移。一个方向只有3种位移，三行C、三个方向和每方向3种位置，共27个可缓存乘积。另外缓存9种x/y权重乘积。每个节点仍分别计算最终贡献，C点积和应力点积保持原来加法顺序。图中小数仅为一维教学片段，不是盆栽实测值。它们都是已知的公共子式和可分离性方法，GPU编译器是否已经消掉相同运算，仍需实测成熟基线。','接下来说明同输入验证怎样确保周期收益没有靠改变结果获得。',[urls.spec,urls.rtl,newGit+'code/separable_reuse_20261030/assemble.py'],'让听众看懂究竟少算了什么，并交代成熟软件已有部分优化。');
}
// 9. Validation scope.
{
 const s=slide('本轮功能验证与计时范围','三版使用同一硬件通路和输入，逐项核对独立公式算出的参考结果。');
 table(s,[['检查','规模或条件','通过条件'],['逐份贡献与最终网格','24粒子、648份贡献、243相关节点','逐项数值相等，正负零按相等'],['等待、冲突和异常','P1/P2各7项测试','不丢包，正确报错和清零恢复'],['核心计时','每粒start至贡献全部排空','只累加计算与写回周期'],['完整测试任务','清零、配置、24粒子与最终写回','将固定外围成本一并计入']],64,216,1152,367,[300,435,417],24);
 text(s,'这是合成小样本RTL验收。171,553粒子、125帧的系统与长期验证仍需另做。',64,617,1152,64,25,{color:C.muted});
 note(s,'金标准用独立标量公式，逐次FP32舍入，不融合乘加。24粒子产生648份贡献，比较每份地址及四分量，比较243个相关节点的结果，并扫描其他节点保持零。P1和P2各通过7项测试，包括1或4累加器、有无存储等待、独立同地址压力、回压、溢出和清零恢复。M0本轮重新编译重放仍为970815周期。原先11392组浮点测试和ModelSim结果来自10月29日基线，本轮没有声称又跑一次全部FPU测试。正常完成的有限输入路径按原顺序相等，无效输入的异常发生时间可以改变，错误后的部分网格必须清零。24粒子通过不等于所有FP32输入有形式化证明，也不等于长期状态门槛已过。','在这些相同条件下，再比较周期下降多少。',[urls.rtl,urls.spec],'区分正确性覆盖范围和两种计时分母。');
}
// 10. Two native editable charts, no mixed denominators.
{
 const s=slide('复用减少了当前RTL基线的执行周期','单累加器、同输入对照。周期越少越好，两个图的计时范围分别说明。');
 const common={barOptions:{direction:'bar',grouping:'clustered',gapWidth:75},hasLegend:false,xAxis:{textStyle:{fontSize:25,fill:C.ink},majorGridlines:null},yAxis:{min:0,max:1600000,majorUnit:800000,numberFormatCode:'0.0,,"M"',textStyle:{fontSize:21,fill:C.muted},majorGridlines:{fill:C.line,width:1}},dataLabels:{showValue:true,position:'outEnd',numberFormatCode:'#,##0',textStyle:{fontSize:23,fill:C.ink}},chartFill:C.white,chartLine:{fill:'none',width:0}};
 text(s,'计算与排空',64,206,540,44,30,{bold:true});
 chart(s,{...common,position:{left:64,top:263,width:548,height:277},categories:['P2','P1','M0'],series:[{name:'周期',values:[630164,800723,970815],fill:C.blue}]});
 text(s,'含清零和配置的任务',674,206,542,44,30,{bold:true});
 chart(s,{...common,position:{left:674,top:263,width:542,height:277},categories:['P2','M0'],series:[{name:'周期',values:[881653,1222304],fill:C.green}]});
 text(s,'P2少用35.1%周期',93,563,510,48,31,{bold:true,color:C.blue});
 text(s,'P2少用27.9%周期',705,563,510,48,31,{bold:true,color:C.green});
 text(s,'横轴M表示百万周期。清零需250,001周期，尚未计入GPU其他阶段或真实板卡传输。',64,633,1152,50,24,{color:C.muted});
 note(s,'左边只累加每粒start到排空done，M0为970815，P1为800723，P2为630164，P2少35.1%，同频周期速度比1.541。右边从清零之前一直量到24粒子全部写完，把清零、配置和握手算进去，1222304降到881653，少27.9%，同频1.386。仅清零就占250001周期，所以局部收益进入更大范围会变小。指令数由2317降到1849、1444。这里不把仿真程序在电脑上跑多久当硬件时间，也不把这个样本的周期比当GPU或整个MPM的速度比。','减少时间之后，还要看逻辑资源和时序付出了什么。',[urls.rtl],'先说计时范围，再说收益，避免两个百分比混用。');
}
// 11. Resource and timing honesty.
{
 const s=slide('资源未增加，外部接口Hold仍未通过','PPA：Power、Performance、Area，功耗、性能和面积。此处以FPGA资源表示面积。');
 table(s,[['布局布线后的结果','M0','P2'],['LE逻辑单元','11,837','11,837'],['寄存器 / 片上存储','6,505 / 127,520 bit','6,505 / 127,520 bit'],['Fmax / 50MHz Setup裕量','50.42 MHz / +0.168 ns','50.42 MHz / +0.168 ns'],['最差Hold裕量','-1.577 ns','-1.577 ns']],64,215,1152,354,[420,366,366],25);
 text(s,'Fmax是工具估算的最高频率。Setup检查采样前到达，Hold检查采样后保持。\n器件EP4CE115F29C7，Quartus20.1 Lite。外部网格、DDR与主机接口未计入资源。',64,594,1152,84,23);
 note(s,'目标是Cyclone IV E EP4CE115F29C7，Quartus20.1 Lite，seed固定为1。M0、P1、P2的单累加器实现都占11837个LE，LE是Logic Element，逻辑单元。寄存器6505，片上存储127520bit，9bit乘法资源计数11。P2有45个逻辑缓存字，但放进已有寄存器槽位，ROM仍用相同容量，所以本次资源不增加。各版ROM和sof哈希不同，源码绑定也通过，排除了拿旧程序结果来比较。Fmax是静态时序估算。Setup检查采样前能否及时到达，Hold检查采样后能否继续稳定。配置输入到寄存器的Hold短路径仍失败，不能宣称已可靠上板。应先确定真实接口预算再修路径，不能删除路径或乱改延迟。','功耗也要使用同一个工作窗口，并保留工具给出的置信度。',[urls.rtl,urls.spec],'报告实际资源和时序缺口，不把编译成功等同于时序闭合。');
}
// 12. Corrected coverage, same-window energy only.
{
 const s=slide('功耗与能量目前是低置信度模型','Power Analyzer使用同一第2粒子的活动窗口，包含配置、计算与写回，不含清零。');
 table(s,[['匹配窗口指标','M0','P2'],['50MHz模型窗口时间','0.83934 ms','0.54062 ms'],['工具总功耗估计','196.08 mW','191.05 mW'],['功耗×匹配窗口时间','164.58 μJ','103.29 μJ'],['直接仿真活动覆盖率','25.8%','31.1%']],64,215,1152,346,[510,321,321],25);
 text(s,'两版工具置信度均为Low。其余大多依赖活动推测，外存和整机功耗尚未计入。',64,591,1152,64,27,{color:C.red});
 note(s,'PPA是Power、Performance、Area，功耗、性能、面积。功耗分析采用同一个非零粒子，也就是输入中的第2粒子，按50MHz模型记录配置、计算和写回活动。M0窗口41967周期，P2为27031周期。总功耗模型196.08和191.05毫瓦，分别乘自己的匹配窗口时间，得到164.58和103.29微焦，模型能量少约37.2%，主要来自时间缩短。这个数字没有板上电流证据。原始pow报告显示M0直接活动覆盖25.8%，P2为31.1%，其余主要靠工具vectorless推测。此前文字把M0覆盖率误写成P2数值，新稿按原始证据纠正。两版置信度都为Low，因此不强调小幅功耗差，也不把模型节能当实测。P1没有同窗口功耗，不补猜。','再看同类工作已经采用了哪些路径，判断我们的独特性。',[urls.rtl],'使用匹配时间算能量，覆盖率分别列示，不把工具模型当实测。');
}
// 13. Representative MPM methods: purpose, principle, implementation, relationship.
{
 const s=slide('同类MPM工作的原理、目的和实现','已有路线同时处理计算、存储和维护成本。收益要在本项目条件下重新验证。');
 table(s,[['代表工作','目的','原理与实现','与我们的关系'],['GPU-MPM 2018','减少粒子/网格访问和重排成本','稀疏分块、分层归约、延后重排','G1/G2与其路线重合'],['Principles 2021','避免同步和维护抵消局部收益','优化映射、warp归约、数据布局与融合','需要成熟直接累加对照'],['Sparse memory 2025','降低大规模稀疏存储与通信成本','分层组织、双映射、warp级传输','可借鉴索引和节点组织'],['Unified sparse\n2026 v4','减少空网格分配、清零与遍历','建立活跃节点集合，压紧索引','先测活跃比例\n再算建表成本']],64,216,1152,383,[245,270,380,257],23);
 text(s,'warp是GPU内协同执行的一组线程。2026工作为预印本，硬件与场景差异会改变结论。',64,625,1152,55,23,{color:C.muted});
 note(s,'2018工作通过稀疏分块、分层归约和延后重排处理粒子到网格访问。2021 Principles更强调映射重建、归约、布局和融合的完整成本，提醒我们不要只数原子操作。2025 sparse-memory-encoding通过层次和双映射改善大规模稀疏MPM存储通信。2026 Unified sparse v4预印本围绕活跃节点集合和紧凑索引，减少空节点成本。warp可理解为GPU中协同执行的一组线程，常见CUDA设备中为32线程。我们的旧G1/G2属于已有映射和归约路线。当前50立方网格是否值得引入复杂稀疏结构，还要测活跃比例与构建成本。不能把不同GPU架构和论文场景的速度直接拼成排行榜。','这些对照让我们能更准确地说明哪些只是工程改造，哪些仍是假设。',[urls.r1,urls.r2,urls.r3,urls.r4],'分别说清目的和实现，不把所有加速方法都归为减少原子加。');
}
// 14. Novelty audit with no invented claim.
{
 const s=slide('我们的结果与独特性判断','目前能够确认的是更强RTL基线与局部对照结果，论文级独特性仍需验证。');
 table(s,[['我们的做法','目的与实现','与已有方法的关系','当前可声称'],['G1/G2排序与归约','减少公共网格写和排序维护','已有MPM映射/归约路线','长期质量尚未全过'],['P1系数复用','不变系数每粒只算一次','经典外提，现有CUDA已采用','补强RTL基线'],['P2方向乘积复用','缓存相同乘积，保持加法顺序','已知公共子式和可分离性','本轮RTL周期下降'],['保序多bank网格','同节点保序，不同节点并行','分bank和保序调度已有研究','待实现，并与\n成熟方案比较']],64,216,1152,384,[245,355,330,222],23);
 text(s,'bank可理解成能并行访问的存储分区。是否有创新，要证明成熟方案无法解释新增收益。',64,626,1152,53,23,{color:C.muted});
 note(s,'排序分组、归约、FIFO、四分量并行都不能单独称为我们的创新。P1已有CUDA实现，P2也采用了已知公共乘积复用。现阶段更有价值的成果是建立可控、可复查的基线，让我们知道少算同一乘积确实减少本RTL的周期。后续可以研究同一节点保持求和顺序，同时让不同节点并行，并根据真实粒子分布选择bank和缓存容量。bank是可并行访问的存储分区。但这种思路也有大量前人工作，需要和固定bank、保序直接累加和成熟映射实现比较，算清队列、转发、溢出和维护成本。尚未实现的部分只作为研究假设。','最后把下一步需要补的证据写成明确放行条件。',[urls.r1,urls.r2,urls.rtl,newGit+encodeURIComponent('同类工作与独特性对照.md')],'说明已有方法重合处和候选研究问题，避免提前宣布创新。');
}
// 15. Closing with actionable, scoped validation, not a vague roadmap.
{
 const s=slide('下一阶段的验证与放行条件','先保证同范围结果正确，再比较完整耗时、资源和能量。');
 table(s,[['下一步','要回答的问题','放行条件'],['成熟GPU基线核查','P2乘积是否已被编译器复用？','完整时间、寄存器压力及原长期门槛'],['硬件吞吐与存储组织','上游供给、同节点顺序、外存等待谁限制吞吐？','验证回压与冲突\n计入维护与资源成本'],['实际板卡接入','收益是否覆盖DDR与主机传输？','先修Hold/Setup，再量整任务与电流']],64,218,1152,314,[295,415,442],25);
 text(s,'当前成果：复现证据、可执行SPEC、P1/P2局部验证\n以及带适用范围的PPA对照。',64,573,1152,89,29,{bold:true,color:C.blue});
 note(s,'下一步分三类证据。第一，在成熟GPU实现里查看编译后的指令与寄存器，确认P2还有没有可以消除的重复计算，再按同一设备、输入和原长期质量门槛验证。第二，硬件如果继续并行，必须量上游供给、同节点顺序、存储分区冲突和回压，不能只看单个加法器更快。第三，真实板卡要先定义接口并修好Hold和Setup，再把DDR、主机传输、清零和电流一并量进去。本次没有新租GPU，没有网络重训，没有完成上板。我们已完成的是可复查的MPM复现证据、SPEC、P1/P2局部工程验证和初步PPA评估。','后面四页为备查，按提问展开。',[urls.spec,urls.rtl,urls.long],'主汇报到此结束，需要时再打开备查页。');
}
// 16. Exact interface budget and legal ordering.
{
 const s=slide('备查：接口、存储与完成条件','一次done只表示一个粒子完成。所有粒子写完，后续网格更新与G2P才能开始。',true);
 table(s,[['项目','当前实现'],['粒子配置','26个FP32数，104B，另配4个参数共16B'],['贡献包 / FIFO','17bit节点编号 + 128bit四分量，32项共4640bit'],['网格存储','50³×16B = 2,000,000B，位于外部接口后'],['同地址顺序','一次一笔未完成事务，等写确认再读下一笔'],['异常与恢复','错误后网格可能已部分更新，必须清零重启']],64,215,1152,378,[320,832],25);
 text(s,'当前无超时控制、DDR控制器或主机总线。同步复位也不会自动清空外部网格。',64,624,1152,55,24,{color:C.muted});
 note(s,'首次启动前30个配置字必须有效，后续可只更新改变的字段。配置写和启动分开时钟，控制口为同一时钟域。17位节点编号足够50立方，四个数是质量及x/y/z动量。FIFO载荷为32乘145位，4640位，和之前按32位编号预算的640字节不同。网格约2MB没有计进片上资源。单粒子done要等所有包和写响应排空，整MPM还需所有粒子完成后才能归一化和G2P。遇到数值错误不保证回滚已写节点，必须清零恢复。','',[urls.spec],'供接口和数据规模问题使用。');
}
// 17. Later long trajectories, original thresholds.
{
 const s=slide('备查：长期状态验收仍未全部通过','后续正式验收沿用旧门槛0.001，不能用图片接近或单步更快替代。',true);
 table(s,[['候选','应力额外误差上界最大值','C额外误差上界最大值','全质量'],['DIRECT','0.000458','0.002366','未通过'],['MATCHED','0.014684','0.002551','未通过'],['GLOBAL64','0.017615','0.003040','未通过']],64,218,1152,302,[230,350,350,222],25);
 text(s,'C表示局部速度变化。额外误差先扣除原版重复自身的波动，再与门槛比较。',64,558,1152,76,27);
 note(s,'该页使用10月27日formal-v1与global-precision-v2冻结统计。表中是各方案所有检查中的最大单侧上界，原门槛均为0.001。DIRECT的应力最大上界约0.000458通过，但C最大约0.002366失败，主要失败检查在第96帧。MATCHED和GLOBAL64也没有全过。额外相对L2可理解为整张状态表差异相对大小，在统计中扣除原版独立重复自身的波动。本轮RTL保持运算顺序是为了缩小问题，不是已经修复旧GPU长期误差。这些候选qualified均为false，正式timing为空，不能将孤立热重放速度充当正式合格加速。','',[urls.long,encodeURI(oldGit+'continuous_preparation_20261027/连续验收_20261027/formal-v1/analysis.json'),encodeURI(oldGit+'continuous_preparation_20261027/连续验收_20261027/global-precision-v2/analysis.json')],'回答为什么还不能报告合格GPU加速。');
}
// 18. Rendering papers are not P2G methods.
{
 const s=slide('备查：3DGS加速与MPM物理计算的边界','GSCore和GauRast主要减少把高斯画到像素上的工作，处理的是渲染阶段。',true);
 table(s,[['代表工作','目的','原理与实现','对我们的启示'],['GSCore 2024','减少无效排序与像素计算','形状感知相交、分层排序、subtile位图跳过','先定位无效工作，再分级处理'],['GauRast 2025','降低硬件接入成本','改造GPU三角形光栅化路径\n与CUDA协作','把集成和数据驻留成本算进去']],64,220,1152,284,[240,245,405,262],24);
 text(s,'像素贡献小或被遮挡，不代表物理质量和应力可以删除。跨阶段简化必须重新验证运动。',64,552,1152,94,28);
 note(s,'GSCore通过形状感知相交、分层排序和更小像素块的位图减少渲染中的无效计算。GauRast尝试利用并改造GPU已有的三角形光栅化硬件，与CUDA协作，关注专用3DGS硬件的集成成本。它们可以启发我们寻找无效工作、复用现有数据通路和评估系统接入代价，但不能直接替代MPM的P2G。某个高斯对像素不重要，并不说明它的质量和应力对其他粒子的运动不重要。不同ASIC工艺、GPU架构、FPGA资源和场景也不能直接比较速度排行榜。','',[urls.r5,urls.r6],'回答3DGS加速论文能借鉴什么，以及不能直接照搬什么。');
}
// 19. Source index for the shared deck; official paper URLs remain in notes.
{
 const s=slide('备查：主要资料与原始依据','论文入口使用作者、官方或arXiv链接。每页备注列出对应来源与完整讲稿。',true);
 text(s,'项目资料',64,221,440,45,31,{bold:true,color:C.blue});
 text(s,'P2G加速器SPEC v1.0\n硬件感知改造与PPA对照报告\n10月26日GPU实测报告\n10月27日连续优化与正式验收总结',64,287,500,235,27);
 text(s,'代表论文',680,221,536,45,31,{bold:true,color:C.blue});
 text(s,'GPU-MPM 2018 / Principles 2021\nSparse memory 2025\nUnified sparse 2026 v4 预印本\nGSCore 2024 / GauRast 2025',680,287,536,235,27);
 text(s,'本轮仅更新展示材料。旧实验、源码和阴性结果保留，未新增GPU或板级实验。',64,604,1152,68,25,{color:C.muted});
 note(s,'本页列出本报告主要依据。项目数据来自冻结统计、原始Quartus报告、独立参考和已核验Git归档。论文链接在备注与配套讲稿中。本次只重新组织已有结果，修正功耗活动覆盖率的文字误写，没有新GPU、训练、板卡或性能实验。','',Object.values(urls),'供会后查阅资料和原文。');
}
if(p.slides.items.length!==19||notes.length!==19)throw Error('Incomplete deck');
await fs.writeFile(path.join(BUILD,'speaker_notes.json'),JSON.stringify(notes,null,2));
await fs.writeFile(path.join(BUILD,'geometry.json'),JSON.stringify(geometry,null,2));
await fs.writeFile(path.join(BUILD,'facts_ledger.json'),JSON.stringify({source:'证据/实验汇总.json',sourceSha256:crypto.createHash('sha256').update(await fs.readFile(path.join(SOURCE,'证据/实验汇总.json'))).digest('hex'),images:facts,coverageCorrection:{M0:'25.8%',P2:'31.1%',M0_registers:'76.0%',P2_registers:'92.2%'},nativeChartOwnerSlides:[5,10],nativeTableOwnerSlides:[2,3,6,8,9,11,12,13,14,15,16,17,18]},null,2));
const revision=process.argv[2]||'v1';
await (await PresentationFile.exportPptx(p)).save(path.join(BUILD,revision==='v1'?'candidate.pptx':`candidate_${revision}.pptx`));
console.log('AUTHORED_19_SLIDES');
