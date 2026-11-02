import fs from 'node:fs/promises';import path from 'node:path';import {fileURLToPath,pathToFileURL} from 'node:url';
import {Presentation,PresentationFile} from '@oai/artifact-tool';
const H=path.dirname(fileURLToPath(import.meta.url)),B=path.join(H,'.build_slides'),O=path.resolve(H,'../../会议与计划/20261102_MPM双设计/展示文件');
const F=JSON.parse(await fs.readFile(path.join(H,'文档/最终事实.json'),'utf8'));if(F.status!=='PASSED')throw Error('Evidence not ready');
const SKILL=String.raw`C:\Users\Aroma\.codex\plugins\cache\openai-primary-runtime\presentations\26.1026.10807\skills\presentations`;
const {applyPresentationChartFont,finalizePresentation}=await import(pathToFileURL(path.join(SKILL,'container_tools/artifact_tool_utils.mjs')).href);
process.env.RUNTIME_NODE_MODULES=String.raw`C:\Users\Aroma\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules`;process.env.RUNTIME_NODE=process.execPath;
await fs.mkdir(B,{recursive:true});await fs.mkdir(path.join(B,'staged'),{recursive:true});await fs.mkdir(O,{recursive:true});
const p=Presentation.create({slideSize:{width:1280,height:720}}),font='Microsoft YaHei',ink='#183447',blue='#326D97',muted='#5B6D79',red='#A8463A',line='#D5E0E6';
const notes=[],tables=[],charts=[],N=x=>Number(x).toLocaleString('en-US'),pct=x=>x.toFixed(3)+'%';
const pair=(k,d)=>F.server_pairs.find(x=>x.particles===16384&&x.distribution===k&&x.pair===d);
const r=(k,m)=>F.rtl_rounds.find(x=>x.case===k&&x.mode===m&&x.latency===17&&x.round===1);
function tx(s,t,x,y,w,h,size=28,bold=false,color=ink){const z=s.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});z.text=t;z.text.style={typeface:font,fontSize:size,bold,color,wrap:'square',autoFit:'none',insets:0};return z;}
function base(t,sub=''){let s=p.slides.add();s.background.fill='#FFFFFF';tx(s,t,64,38,1152,70,43,true);if(sub)tx(s,sub,64,123,1152,78,28);tx(s,String(p.slides.items.length),1160,680,56,24,16,false,muted);return s;}
function note(s,t,urls=[]){s.speakerNotes.text=t+'\n\n来源：\n'+urls.join('\n');notes.push({slide:p.slides.items.length,title:s.shapes.items[0]?.text?.toString()||'',spoken:t,sources:urls});}
function tbl(s,rows,widths,y=225,h=340,size=25){const t=s.tables.add({rows:rows.length,columns:rows[0].length,left:64,top:y,width:1152,height:h,columnWidths:widths,values:rows});t.borders.assign({fill:line,width:1,style:'solid'});for(let i=0;i<rows.length;i++){t.rows[i].height=i?(h-54)/(rows.length-1):54;for(let j=0;j<rows[0].length;j++){let c=t.getCell(i,j);c.fill=i?'#FFFFFF':'#EAF2F6';c.text.style={typeface:font,fontSize:size,bold:i===0,color:ink,wrap:'square',autoFit:'none',verticalAlignment:'middle',insets:{left:12,right:12,top:8,bottom:8}};}}tables.push(p.slides.items.length);return t;}
// Native diagrams are required algorithm/dataflow evidence, not decorative assets.
function block(s,t,x,y,w=200,h=100){const z=s.shapes.add({geometry:'rect',position:{left:x,top:y,width:w,height:h},fill:'#EAF2F6',line:{fill:blue,width:1.5}});z.text=t;z.text.style={typeface:font,fontSize:25,color:ink,alignment:'center',verticalAlignment:'middle',insets:9,wrap:'square',autoFit:'none'};return z;}
function arrow(s,a,b){s.shapes.connect(a,b,{kind:'straight',fromSide:'right',toSide:'left',line:{fill:blue,width:2.4},tail:{type:'triangle',width:'sm',length:'sm'}});}
function chart(s,categories,series,y=220,h=360){const c=s.charts.add('bar',{position:{left:76,top:y,width:1128,height:h},categories,series,hasLegend:false,legend:{position:'bottom'},barOptions:{direction:'column',grouping:'clustered'},xAxis:{textStyle:{fontSize:24}},yAxis:{textStyle:{fontSize:22},numberFormatCode:'0.0',majorGridlines:{fill:line,width:1}},dataLabels:{showValue:true,position:'outEnd',textStyle:{fontSize:23}}});applyPresentationChartFont(c,{fontFamily:font});charts.push(p.slides.items.length);return c;}
const repo='https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/tree/main/PhysGaussianP2G_20261026/dual_design_20261102';
{
const s=base('MPM-P2G双设计：实现、验证与取舍');tx(s,'保留原始FP32求和顺序，检查加速是否值得',64,232,1152,120,46,true,blue);tx(s,'A：小冲突缓冲   B：两粒子原序引用链',64,415,1152,70,32);tx(s,'2026-11-02  ·  服务器模型 / RTL / Quartus',64,593,1152,56,25,false,muted);note(s,'本次没有修改物理公式、核函数或FP32精度。A在成熟缓存方案上增加两个冲突槽。B先试全收齐脚本，发现双上下文生存期问题，再改为两粒原序窗口。我们交付可复查的实现和负结果，不把实现完成等同于有净加速或领域首创。',[repo]);
}
{
const s=base('本轮结论','均匀16384粒；同输入、同强缓存基线。负的周期减少率表示更慢。');tbl(s,[['方案','模型系统周期减少率','硬件代价 / 结论'],['A：64槽+2副槽',pct(pair('uniform','A').system_reduction_pct),'LE增加25.48%，Fmax略降；无净收益'],['B：两粒原序窗口',pct(pair('uniform','B').system_reduction_pct),'生存期修复；临时数据和引用流量过高']], [330,330,492],245,250,25);tx(s,'没有GPU/板卡加速比；B的全球机制首创仍未证明',64,568,1152,84,31,true,red);note(s,'减少率是1减候选除基线，负号必须保留。这些模型周期不是GPU测速。模型分母包含共同前端、清零、配置搬运和方案维护。B独立于A。即使最终B硬件资源不高，额外外存成本也使它不值得直接扩大。',[repo]);
}
{
const s=base('MPM完整小步','MPM（Material Point Method，物质点法）：粒子保存物体状态，临时网格传递相互作用。');const names=['材料受力\n算应力','P2G\n粒子→网格','网格更新\n速度/边界','G2P\n网格→粒子','更新粒子\n进入下一步'];let prev;names.forEach((v,i)=>{let b=block(s,v,64+i*235,266,212,135);if(prev)arrow(s,prev,b);prev=b;});tx(s,'本轮硬件输入：已算好的节点贡献包；输出：质量+三维动量的更新网格',64,474,1152,108,31,true,blue);tx(s,'不把P2G后端周期当整帧时间，材料、G2P、渲染另有成本',64,612,1152,58,25,false,muted);note(s,'Particle to Grid是P2G全称；Grid to Particle是G2P。P2G不直接输出RGB图像。一个画面通常包含许多物理子步，最后才渲染。新RTL的边界是贡献包到网格外存接口，输入已经带有应力算出的贡献；没有重写材料或G2P。',['https://github.com/XPandora/PhysGaussian/blob/8339ed6aa2cd5d50e1001a254a3d95aea678a956/mpm_solver_warp/mpm_solver_warp.py']);
}
{
const s=base('一个粒子如何贡献给27个节点','位置确定3×3×3邻域，每节点一份质量和三维动量。');let a=block(s,'位置 / 速度\n质量 / C / 应力',64,238,240,118),b=block(s,'prepare\n公共量算一次',370,238,240,118),c=block(s,'consume ×27\n权重 / 质量 / 动量',676,238,240,118),d=block(s,'节点旧值\n+本次贡献',982,238,234,118);arrow(s,a,b);arrow(s,b,c);arrow(s,c,d);tx(s,'手算例：质量2，速度4，节点权重1/8 → Δ质量0.25，Δ动量1',64,430,1152,94,30,true,blue);tx(s,'C：局部速度变化矩阵；F：形变梯度；FP32：每次加法单独舍入',64,570,1152,83,27);note(s,'prepare不是神经网络，是为单粒子准备公共中间值。consume是逐邻居使用这些值。C与F不可混称。假设C和应力为零，质量2乘权重1/8等于0.25，再乘速度4得动量1；节点原质量1、动量2，更新后1.25和3。真实输入还叠加C与应力项，公式保持不变。每粒769乘、631加减、6转换，后端108加不减少。',[repo]);
}
{
const s=base('为什么优先研究P2G','旧GPU活动占比（%）：ficus第65帧，384.172ms为本页分母；不是本轮复测。');chart(s,['P2G','G2P','材料受力','其余'],[{name:'GPU活动占比 %',values:[74.41,13.81,7.48,4.30],fill:blue}],215,363);tx(s,'本轮只改后端存储和调度，仍保留108次FP32加法/粒',64,614,1152,60,28,true,blue);note(s,'旧GPU测量给出了选题优先级，不给新硬件速度背书。整帧平均和独立GPU记录不是同一分母，不能把两个百分比相乘。P2G大并不自动证明全部慢在DDR；本轮只对节点更新的具体机制做实验。',[repo,'https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/tree/main/PhysGaussianPrep/results']);
}
{
const s=base('A：给被挤出的节点留两个位置','缓存保存的是节点当前累计值，命中后仍逐次FP32相加，不合成部分和。');let a=block(s,'原序贡献\n读 / 加 / 写',64,251,270,135),b=block(s,'64槽主缓存\n↔ 2槽副缓存',441,251,340,135),c=block(s,'外存grid\n必要时读/回写',888,251,328,135);arrow(s,a,b);arrow(s,b,c);tx(s,'理论上少一次“脏写+重读”可省32B；前提是2槽确实接得住复用',64,450,1152,93,30,true,blue);tx(s,'代价：比较、交换、替换、flush；不能只数256bit新增数据',64,600,1152,70,28);note(s,'节点低6位决定主槽，0与64会争同一槽。victim cache保存刚被挤出的行，命中时交换所有权。dirty表示比外存新，必须等写确认才能丢弃。两个槽无法接住交替两组27节点的全部冲突，所以要看实际复用距离。此思想来自Jouppi，不是本项目首创。',['https://acg.cis.upenn.edu/milom/cis501-Fall09/papers/jouppi-victim.pdf',repo]);
}
{
const s=base('B的隐藏问题：上下文不能提前释放','prepare暂存必须等本粒27份网格更新提交后才能覆盖。包进暂存区不等于提交完成。');tbl(s,[['两上下文 / 三粒子反例','修正后的硬件协议'],['粒子0、1已生成；上下文都还活着','原始ID连续两粒一窗，最多54包'],['旧B等收齐第3粒才执行；前端却没有空位','本窗建链并执行，所有grid/header写确认'],['双方互等，死锁（已跑反例）','window_done后释放两上下文，再开始下一窗']], [576,576],235,310,26);tx(s,'先修合法性，再重新测性能；旧全收齐B保留为负例',64,603,1152,68,29,true,blue);note(s,'如果放宽为全部N粒子状态都保存，旧全收齐B可以工作，但已改变固定双上下文的资源边界。不能偷偷把这个状态存储算成免费。新B的窗口提交脉冲在所有外存写确认后产生，测试监测活跃包数不能超过54，禁止在前窗提交前接下一窗。',[repo]);
}
{
const s=base('B：两粒窗口内按节点走原序链','链只安排“下一份贡献在哪里”；每个节点的FP32加法顺序保持原样。');let a=block(s,'两粒54包\n原序建引用',64,245,250,125),b=block(s,'活动节点列表\n最多54项',365,245,250,125),c=block(s,'读grid旧值\n沿链逐份加',666,245,250,125),d=block(s,'写grid / 清头\n全部确认后换窗',967,245,249,125);arrow(s,a,b);arrow(s,b,c);arrow(s,c,d);tx(s,'例：包0→节点7，包1→节点8，包2→节点7；节点7仍按0→2累加',64,428,1152,95,30,true,blue);tx(s,'暂存容量1728B + 2MB头表；容量小不等于总访问流量小',64,591,1152,74,28);note(s,'首次触及某节点就将它写入活动列表，省去每窗扫描全125000节点。节点完成后清头，后窗可复用局部包号。grid累计值保留；因为窗口按原ID顺序串行，同节点跨窗顺序也保持。新方案不使用A的缓存。独立硬件包含建链、补尾、执行、清头和提交，不只是一个FIFO。',[repo]);
}
{
const s=base('服务器模型：把维护成本一起算进去','72次运行；其中最终版A/B对应48次。全部125000节点逐位核对，均一致。');tbl(s,[['口径','本轮设置'],['规模与分布','24 / 2048 / 16384粒 × 4分布，固定种子'],['对照','A、B各自独立重跑64槽强基线；输入SHA一致'],['模型参数','读/写各200拍，FP加18拍，50MHz；前端旧值校准'],['系统分母','共同前端 + 后端维护 + 清零 + 配置/搬运']], [300,852],218,348,25);tx(s,'这是在服务器实际执行的性能模型，非GPU/真实DDR测速',64,613,1152,61,28,true,red);note(s,'服务器是用户指定的2080Ti，但本轮模型只用CPU。模型数字来自真实运行计数再代入显式服务参数。没有计入未测重叠。共同前端每粒26211拍来自旧小样本校准，不能称新端到端测量。旧全收齐B与修正版都保存独立结果，最终表只使用修正版。',[repo]);
}
{
const s=base('B的总流量没有因片上存储少而变小','16384粒均匀输入；不含各版共同清grid的2MB。MB采用十进制。');let b=pair('uniform','B'),a=pair('uniform','A');chart(s,['基线64槽','A：64+2槽','B：两粒窗'],[{name:'总流量 MB',values:[b.baseline_bytes/1e6,a.candidate_total_bytes/1e6,b.candidate_total_bytes/1e6],fill:blue}],220,360);tx(s,'B：112P + 48V + 16G 字节，引用和贡献读写必须全部计入',64,615,1152,60,28,true,blue);note(s,'P是包数，G是网格节点数，V是各窗活动节点数之和。同一个节点在不同窗多次出现，就要多次读写。本负载V=442331，几乎每包都落在窗内不同节点。当前B在grid本身也未胜过64槽缓存，更有元数据开销。不能拿旧全收齐B的全局grid节约背书最终版。',[repo]);
}
{
const s=base('RTL周期：容量对照与真实状态机','每请求额外17拍及扰动，上游间隔3拍；第二轮结果。表中不含清零和共同前端。');tbl(s,[['输入','64槽','A 64+2','128槽','B两粒窗'],...['frozen','dense','alias','micro_alias'].map((k,i)=>[['冻结24粒','密集48粒','别名48粒','16包微压力'][i],... [0,1,3,2].map(m=>N(r(k,m).backend_cycles))])],[280,218,218,218,218],220,344,24);tx(s,'最终48配置×清零重跑两轮；B额外核对window_done与54包活跃上限',64,613,1152,63,26,true,blue);note(s,'128槽数据量更大，是强容量对照，不是严格等66槽。微压力只是少量别名节点更新，不是完整MPM负载。全网格未触及节点也检查为0。系统任务应再加清零，B初始还要清头。RTL逐周期结果和服务器服务参数模型是两套证据，不强行令其相等。',[repo]);
}
{
const s=base('PPA：收益和硬件代价一起看','同器件、同50MHz、同seed1；包→外存后端边界，不含共同前端/DDR控制器。');tbl(s,[['配置','LE / 寄存器','RAM bit','Fmax MHz','Setup / Hold ns'],...F.ppa.runs.map(x=>[({baseline:'64槽基线',A_victim2:'A 64+2',capacity128:'128槽对照',B_window:'B两粒窗'})[x.name],`${N(x.LE)} / ${N(x.registers)}`,N(x.memory_bits),String(Math.min(...x.fmax_MHz)),`${x.min_setup_ns.toFixed(3)} / ${x.min_hold_ns.toFixed(3)}`])],[235,250,180,190,297],218,348,23);tx(s,'四版静态时序裕量均为正；无板级DDR、门级延迟仿真或实测功耗',64,613,1152,62,26,true,red);note(s,'PPA是Power、Performance、Area。LE作面积代理；此处功耗未测，不给节能结论。A的LE增25.48%，Fmax略降。B修正后4092LE，不再引用旧2991LE小面积。B增加window_done输出，480虚拟引脚，其余479；均1时钟引脚。Fmax为工具静态估计，非板上量测。',[repo]);
}
{
const s=base('已有技术与我们的实例化差异','新名字不构成新机制；“没搜到一样的”不能证明首创。');tbl(s,[['已有路径','本轮采用 / 受限之处'],['GPU-MPM / Principles','借局部性与维护成本分析；禁用改变FP32顺序的归约'],['FPGA PIC / MD','局部缓冲、多管线、交错存储已有成熟工作'],['Jouppi victim cache','A明确是经典思想用于当前累计值缓存'],['DAB / FPGA SpMV脚本','B保序缓冲与脚本化有先例；新颖性未通过']], [430,722],222,354,25);tx(s,'当前可交付的是实现与对照证据，不能宣称B已满足全球机制创新',64,616,1152,57,27,true,red);note(s,'GPU、二维PIC和分子动力学不是同一物理问题，不能直接挪用它们的速度数字。DAB提供确定性，但它的约定顺序不自动等于本项目原ID顺序。B的双上下文窗口是本项目约束下的实例化，不足以证明完全区别于现有任何方案。',['https://microarch.org/micro53/papers/738300a981.pdf','https://ic.ese.upenn.edu/pdf/smvm_fpga2005.pdf',repo]);
}
{
const s=base('后续优化从已测出的代价入手','本轮结果支持先收敛方向，再扩大系统。');tx(s,'1 先查真实访问序列：冲突复用距离、容量与索引',64,232,1152,67,32,true,blue);tx(s,'A需要证明：少量副槽比相同预算的组相联/更好索引划算',96,310,1120,66,27);tx(s,'2 先压元数据：引用读写、头维护与活跃状态成本',64,420,1152,67,32,true,blue);tx(s,'B不能靠跨越上下文生存期扩大复用窗口；更大窗口必须报状态容量',96,500,1120,70,27);tx(s,'共同前端仍1269指令/粒；可研究执行器、寄存器组RF与指令存储ROM供数',64,612,1152,61,26,false,muted);note(s,'不建议直接给A更多槽或给B更多外存后就宣布方案成立。先从真实访问轨迹判断复用，再比较同资源强基线。共同前端仍有大量算术和控制成本，可研究流水与供数，不改物理或精度。完整旧前端接线、真实状态规模、长轨迹和板级验证按顺序补。',[repo]);
}
{
const s=base('SPEC与验收边界','SPEC、算法五问、前人对照、模型数据和原始Quartus报告配套归档。');tbl(s,[['已执行','未完成 / 不可声称'],['最终48次服务器对比、全节点逐位核对','不是GPU实测加速比'],['最终48配置×2轮RTL，6项边界回归','不是完整物理长轨迹0.001验收'],['4个最终配置Quartus多角落时序','不是上板、真实DDR/主机和功耗测量'],['B双上下文窗口提交协议','旧完整前端接线仍待集成；全球新颖性未证']], [576,576],224,350,25);tx(s,'实例仍保持运行；本轮服务器模型已结束，没有GPU任务',64,614,1152,60,27,false,muted);note(s,'完整验收需分层看：单步合同正确、性能是否有净收益、RTL可实现、板级和长期物理是否合格。这轮没有用一种通过替代另一种。实例未擅自关机或释放。若组会问能否部署，答案是当前负收益后端研究原型，还缺全系统、板级与轨迹证据。',[repo]);
}
await fs.writeFile(path.join(B,'notes.json'),JSON.stringify(notes,null,2));
await(await PresentationFile.exportPptx(p)).save(path.join(B,'candidate.pptx'));
const FINAL=path.join(O,'MPM双设计_组会汇报_20261102.pptx');
await finalizePresentation({workspaceDir:H,candidatePath:path.join(B,'candidate.pptx'),finalPath:path.join(B,'staged/validated_r2.pptx'),pythonExecutable:String.raw`C:\Users\Aroma\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe`,integrityValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_package_integrity.py'),layoutValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_layout_geometry.py'),layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit',...tables.flatMap(n=>['--require-native-table-slide',String(n)])],explicitTotalSlideCount:15,requiredNativeTableOwnerSlides:tables,requiredNativeChartOwnerSlides:charts,materializeLiteralChartWorkbooks:true,fontPolicy:{basis:'design',families:[font]},verifyArtifactToolImport:true,receiptPath:path.join(B,'PPTX_VALIDATION_r2.json')});
await fs.copyFile(path.join(B,'staged/validated_r2.pptx'),FINAL);
await fs.writeFile(path.join(O,'逐页讲稿_20261102.txt'),notes.map(n=>`第${n.slide}页\n${n.spoken}\n来源：${n.sources.join('\n')}\n`).join('\n'));
console.log('FINALIZED',FINAL);
