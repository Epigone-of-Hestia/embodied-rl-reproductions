import fs from 'node:fs/promises';import path from 'node:path';import {fileURLToPath} from 'node:url';
import {PresentationFile,FileBlob} from '@oai/artifact-tool';
const B=path.dirname(fileURLToPath(import.meta.url)),W=path.dirname(B),SRC=path.dirname(W),ROOT=path.dirname(path.dirname(SRC));
const revision=process.argv[2]||'a1';
const p=await PresentationFile.importPptx(await FileBlob.load(path.join(B,'source.pptx')));
const scan=(await p.inspect({kind:'slide,textbox,shape,chart,table',maxChars:300000})).ndjson.trim().split('\n').map(JSON.parse);
const old=scan.filter(x=>x.kind==='slide');if(old.length!==19)throw Error('Wrong source deck');
const oldNotes=JSON.parse(await fs.readFile(path.join(W,'.build/speaker_notes.json'),'utf8'));
const C={ink:'#183447',blue:'#326D97',green:'#247967',orange:'#AB5D2C',red:'#AF3F41',muted:'#5B6D79',line:'#D5E0E6',pale:'#EAF2F6',palegreen:'#EAF4EF',paleorange:'#FCF0E5',white:'#FFFFFF'};
const FONT='Microsoft YaHei',main=[],supp=[],noteMap=new Map(),geo=[];
const git='https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/blob/85ed90ca64af075ab12687856e6e308e89383502/PhysGaussianP2G_20261026/four_deliverables_20261030/';
const U={spec:git+encodeURIComponent('P2G加速器SPEC_v1.0.md'),evidence:git+'evidence/'+encodeURIComponent('实验汇总.json'),p1:git+'code/coeff_reuse_20261030/assemble.py',p2:git+'code/separable_reuse_20261030/assemble.py',fpu:'https://github.com/dawsonjon/fpu/tree/c45d5e0a9f1b7e945e2be6770dbc1203825a05c4'};
function tx(s,value,x,y,w,h,size=28,o={}){const t=s.shapes.add({geometry:'textbox',name:value.replace(/\n/g,' ').slice(0,42),position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});t.text=value;t.text.style={typeface:FONT,fontSize:size,bold:o.bold??false,color:o.color??C.ink,alignment:o.align??'left',verticalAlignment:'top',wrap:'square',autoFit:'none',insets:0};geo.push({s,value,x,y,w,h,size});return t;}
function box(s,value,x,y,w,h,fill=C.pale,col=C.blue){const t=s.shapes.add({geometry:'rect',name:value.replace(/\n/g,' '),position:{left:x,top:y,width:w,height:h},fill,line:{fill:col,width:1}});t.text=value;t.text.style={typeface:FONT,fontSize:27,color:C.ink,alignment:'center',verticalAlignment:'middle',insets:10,wrap:'square',autoFit:'none'};return t;}
function link(s,a,b,from='right',to='left'){s.shapes.connect(a,b,{kind:'straight',fromSide:from,toSide:to,line:{fill:C.blue,width:2.4},tail:{type:'triangle',width:'sm',length:'sm'}});}
function tbl(s,values,x,y,w,h,widths,size=25){const t=s.tables.add({rows:values.length,columns:values[0].length,left:x,top:y,width:w,height:h,columnWidths:widths,values});t.borders.assign({fill:C.line,width:1,style:'solid'});for(let r=0;r<values.length;r++){t.rows[r].height=r?((h-54)/(values.length-1)):54;for(let c=0;c<values[0].length;c++){const a=t.getCell(r,c);a.fill=r?C.white:C.pale;a.text.style={typeface:FONT,fontSize:size,bold:r===0,color:C.ink,verticalAlignment:'middle',insets:{left:12,right:12,top:8,bottom:8},autoFit:'none',wrap:'square'};}}return t;}
function base(title,sub='',appendix=false){const s=p.slides.add();s.background.fill=C.white;tx(s,title,64,40,1152,65,44,{bold:true});if(sub)tx(s,sub,64,122,1152,72,28);(appendix?supp:main).push(s);return s;}
function note(s,spoken,question,answer,transition='',sources=[U.spec,U.evidence]){noteMap.set(s,{spoken,question,answer,transition,sources});}
function take(index,appendix=false){const s=p.resolve(old[index].id);(appendix?supp:main).push(s);const n=oldNotes[index];noteMap.set(s,{spoken:n.spoken,transition:n.transition,sources:n.sources,question:'这一页的证据范围是什么？',answer:n.brief});return s;}
function change(index,prefix,value){const q=scan.find(x=>x.slideIndex===index&&x.kind==='textbox'&&x.text.startsWith(prefix));if(!q)throw Error('Missing '+prefix);p.resolve(q.id).text=value;}
p.delete(scan.filter(x=>x.kind==='textbox'&&x.position?.top>=680).map(x=>x.id));

// 1. Keep original, real frames. Replace the report's question, not just its title.
{
 const s=take(0);change(0,'PhysGaussian 中的','P2G：我们怎样减少重复计算');change(0,'复现、计算机制','从原版27节点循环，逐步讲清P1/P2怎样改、怎样存、怎样验证。');
 note(s,'今天汇报的核心问题是，我们到底怎样设计这次加速。研究对象是PhysGaussian里的P2G，也就是Particle-to-Grid，粒子到网格。图中是真实原版输出，用来说明算法所处的场景。接下来不先报一堆收益，而是跟着一粒子的一份贡献，拆出它原本做的乘加，再找出27节点之间哪些输入实际上相同，最后说明微程序怎样把结果存下来再使用。我们改的是面积优先FP32硬件基线的计算组织。','这是不是新物理算法？','当前物理公式保持不变，改的是同一粒子内中间乘积的计算位置与复用。','先用原来的GPU测量确定为什么研究P2G。');
}
// 2. Keep native measured chart and workbook.
{
 const s=take(4);change(4,'分母是GPU活动','完整流程：材料应力 → P2G → 网格更新 → G2P → 更新粒子。\n本核只覆盖P2G；图中分母是GPU活动时长之和。');
 const n=noteMap.get(s);n.transition='选中P2G之后，还要判断应该增加并行单元，还是先减少单元要做的工作。';
}
// 3. Why we did not continue adding adders.
{
 const s=base('先确定该减少工作，还是增加计算单元','旧RTL（寄存器传输级）原型把累加器从1个增到4个，分别测试局部和整个核。');
 tbl(s,[['测量范围','1个累加器','4个累加器'],['独立160包累加','15,036周期','4,910周期'],['24粒子计算与排空','970,815周期','970,095周期'],['布局后LE逻辑单元','11,837','14,334']],64,221,1152,279,[510,321,321]);
 tx(s,'局部累加同频快约3.06倍，整个核只少0.074%周期。',64,535,1152,50,31,{bold:true,color:C.blue});
 tx(s,'贡献引擎产生新数据较慢，后面的累加器经常等待。下一步先减少上游重复运算。',64,611,1152,65,25,{color:C.muted});
 note(s,'我先解释设计选择。原型有前面的贡献引擎和后面的网格累加器。给后面加三个加法器，独立喂160包时确实快约3.06倍。但把前面的计算也放进来，24粒子的总周期只少0.074%，逻辑单元却多21.1%。说明当前原型的前面来不及供给数据，后面多数时间在等。于是本轮先减少前面要执行的重复运算。这里两个测试范围不同，不把局部三倍当整个核三倍，也不声称这已证明所有GPU的硬件瓶颈。','为什么不直接把所有浮点单元都加成多路？','可以作为下一步方案，但要付出单元、寄存器、调度和时序成本。当前先消除可确认的重复工作，建立更强基线，再判断额外并行是否值得。','接下来先拆开贡献引擎实际算的东西。',[U.evidence,U.fpu]);
}
// 4. Actual contribution equation, with every quantity attached to an operation.
{
 const s=base('一份节点贡献，实际由哪些运算得到','粒子A向一个节点提交四个数：质量增量，以及x、y、z三个方向的动量增量。');
 const a=box(s,'粒子状态\n质量m、速度v、矩阵C\n体积V、应力τ',64,214,320,120),b=box(s,'节点几何\n位移d、权重w、权重梯度g',480,214,384,120,C.paleorange,C.orange),c=box(s,'写入网格\n质量与三维动量',960,214,256,120,C.palegreen,C.green);link(s,a,b);link(s,b,c);
 tx(s,'① x方向局部速度 = vx + Cxx×dx + Cxy×dy + Cxz×dz',64,352,1152,55,29);
 tx(s,'② 质量增量 = w×m',64,421,1152,48,31,{bold:true,color:C.blue});
 tx(s,'③ x动量增量 = 质量增量×局部速度 + dt×应力作用',64,489,1152,55,29);
 tx(s,'d是节点相对粒子的位移；C描述局部速度变化；g说明权重如何随位置变化。\nm是粒子质量，dt是小步时长。应力作用由V、τ与g计算，下一页拆开重复部分。',64,584,1152,94,23,{color:C.muted});
 note(s,'这里就是之前被我写成“算贡献”的具体内容。先从粒子读质量m、速度v、局部速度矩阵C、体积V和应力τ。材料模块此前已经给出了应力，本P2G核不会重新做材料求解。然后从位置算节点位移d、权重w和梯度g。看x方向，C的一行三个数分别乘x/y/z位移，相加，再加粒子中心速度vx，得到这个节点处对应的局部速度。权重乘质量得到质量增量。质量增量乘局部速度，是运动带来的动量。另一条支路把体积、应力和权重梯度结合，得到材料内部作用，再乘时间步dt，加入动量增量。y/z方向同样计算。这一页的三个式子是在解释对象和数据依赖，实际FP32指令顺序仍以代码为准。','C和应力是不是同一回事？','C描述附近速度随位置怎样变化，应力描述材料抵抗变形的内部作用。它们是动量增量的不同输入支路，不能互相替代。','一粒子要对27节点重复这段工作，重复机会就出现在这里。');
}
// 5. Baseline loop, not a module list.
{
 const s=base('原版M0：27节点循环里面重算了哪些东西','M0是我们初版微程序RTL基线。它已经预计算一轴权重和阻尼后的C，但仍有重复乘积。');
 tx(s,'读入粒子A，算好邻域、一轴权重和C',64,218,1152,49,31,{bold:true,color:C.blue});
 tx(s,'依次处理27个节点，每到一个节点都执行：',64,282,1152,48,29);
 tx(s,'① 再算9个“体积×应力”系数\n② 再算该节点的3方向位移，再做9个“C×位移”乘法\n③ 再算x/y权重第一乘积，得到权重和梯度\n④ 拼出四分量贡献，按原顺序交给网格累加器',96,348,1120,205,29);
 tx(s,'我们的检查重点：其中哪些乘法虽然在循环里，两个输入却和别的节点完全一样？',64,612,1152,62,26,{color:C.orange});
 note(s,'M0不是完全没做预计算，它已经在循环外算了位置、每轴三个权重、导数和阻尼后的C。剩下27节点循环里，第一处是每次又把同一体积乘同一应力元素，再取负。第二处是每节点重算三方向位移，并用C的三行做9次乘法。第三处是算最终三维权重时乘x/y，而算z方向梯度时又乘一次相同x/y。我们不先减少27节点，也不选一个粒子代表一组，而是先检查这些乘法的两个输入是否真的逐位相同。','为什么图里只看乘积，不先把加法一起合并？','之前GPU局部归约改变求和顺序后，长期应力/C未全过。本轮先保留加法树和同节点贡献顺序，避免同时改变太多因素；这不是已经证明旧误差的全部根因。','先改最容易确认的一处：体积与应力。',[U.p1,U.p2,U.spec]);
}
// 6. P1 and executable order.
{
 const s=base('P1：同一个体积—应力系数，只算一次','同一粒子、同一小步内，体积V和应力τ不因访问的网格节点而改变。');
 tx(s,'M0：每个节点都计算',64,218,520,45,30,{bold:true,color:C.orange});
 tx(s,'V=0.5，τxx=2\n先乘：0.5×2=1\n再取负：0−1=−1\n下一个节点又算一遍',64,281,515,192,30);
 tx(s,'P1：进入27节点循环前计算',694,218,522,45,30,{bold:true,color:C.blue});
 const a=box(s,'算出 Sxx=−1',694,285,522,70),b=box(s,'存入当前粒子的寄存器槽位',694,395,522,70),c=box(s,'27个节点各自取Sxx，再乘自己的梯度',694,505,522,70,C.palegreen,C.green);link(s,a,b,'bottom','top');link(s,b,c,'bottom','top');
 tx(s,'9个系数：乘法243次变9次，取负243次变9次。梯度仍按节点分别计算。',64,620,1152,60,25,{color:C.muted});
 note(s,'教学片段取体积0.5，应力xx元素2。M0在每个节点先乘得到1，再用0减它得到负1。因为V和τ对该粒子固定，27节点会反复得到同一个负1。P1把这两个原封不动的FP32操作移到循环之前，把负1放到寄存器槽位里。之后每节点取这个系数乘自己的梯度。应力矩阵有9个元素，原来27乘9等于243次乘法和243次取负，现在各9次，分别省234条，总共468条指令。这里不是把不同节点的梯度合在一起，更不是把应力项删了。数字仅用于解释，正确性证据来自同输入RTL对照。','这算新的GPU优化吗？','不算。现有CUDA已经把体积应力系数放在27循环外，所以P1是补强我们初版RTL基线，是已知循环不变量外提。','P2进一步找位移和C乘法中的相同输入。',[U.p1,U.spec]);
}
// 7. Three editable spatial planes. The data are explicitly a teaching fragment.
{
 const s=base('P2：27个节点，沿x只有3种位移','教学例子：固定x位置后，y、z各有3种选择，所以同一个x位移会出现9次。');
 const dx=['−0.1','0','0.1'],prod=['−0.2','0','0.2'];
 for(let i=0;i<3;i++){
  const x=64+i*398;tx(s,`x位移 dx = ${dx[i]}`,x,224,356,44,29,{bold:true,color:C.blue});
  const plane=tbl(s,[[dx[i],dx[i],dx[i]],[dx[i],dx[i],dx[i]],[dx[i],dx[i],dx[i]]],x,291,356,183,[118,119,119],27);
  for(let r=0;r<3;r++)for(let c=0;c<3;c++){plane.getCell(r,c).fill=C.pale;plane.getCell(r,c).text.style={typeface:FONT,fontSize:27,bold:false,color:C.ink,verticalAlignment:'middle',insets:{left:12,right:12,top:8,bottom:8},autoFit:'none',wrap:'square'};}
  tx(s,`Cxx=2时，乘积是 ${prod[i]}`,x,501,356,76,25,{color:C.orange});
 }
 tx(s,'每张3×3表代表一个y/z平面。M0为Cxx重复乘27次，P2只需算这3种乘积。',64,616,1152,64,25,{color:C.muted});
 note(s,'这页用教学位移负0.1、0、0.1，解释真实的3乘3乘3邻域。左表表示左侧x平面，中表是中间，右表是右侧。每个平面有3乘3个y/z组合，共9节点。但在同一平面上，它们的x位移相同。若Cxx是2，左边9节点都要算2乘负0.1，中间9节点都要算2乘0，右边9节点都要算2乘0.1。M0总共乘27次，P2只算负0.2、0、0.2三个数，存下来给对应节点取用。真实粒子中三个方向的位移数值由位置和网格间距决定，不要求都和教学值一样，也不要求粒子分布均匀。','这些节点状态相似，所以可以近似共用吗？','不是近似共用。这里共用的是两个输入完全相同的那个乘法结果。节点其他方向的位移、权重和最后的贡献仍各自计算。','下一页把一个C分量推广到完整C矩阵，看看缓存的数怎样拼回贡献。',[U.p2,U.spec]);
}
// 8. Actual dot-product assembly with same addition tree.
{
 const s=base('取出三个乘积，怎样拼回一行C的运算','C描述局部速度变化。x方向的速度修正，要用C的x行分别乘三个方向位移。');
 tx(s,'教学片段：C的x行 = [2, 3, 4]，节点位移 d = [0.1, 0.2, 0.3]',64,220,1152,57,29);
 const a=box(s,'取缓存A\nCxx×dx = 0.2',64,312,310,100),b=box(s,'取缓存B\nCxy×dy = 0.6',485,312,310,100),c=box(s,'取缓存C\nCxz×dz = 1.2',906,312,310,100);
 tx(s,'仍按原次序相加：(0.2 + 0.6) + 1.2 = 2.0',64,459,1152,57,34,{bold:true,color:C.blue});
 tx(s,'再加粒子中心速度vx，接着乘质量增量，继续形成该节点的x动量贡献。',64,537,1152,75,27);
 tx(s,'三行C × 三个方向 × 每方向三种位移 = 27个缓存乘积。原来需要243次乘法。',64,628,1152,48,24,{color:C.muted});
 note(s,'把刚才的一个Cxx分量展开。C的x行有三个数，分别表示沿x、y、z位移怎样影响x方向局部速度。教学例子取2、3、4，位移取0.1、0.2、0.3，三个乘积是0.2、0.6、1.2。M0在节点里现场乘，P2从当前粒子的缓存里按方向索引取出相同乘积。接下来仍先加前两个，再加第三个，得到2，然后加中心速度vx。质量增量乘这个局部速度，继续加入应力支路，得到节点动量。y/z速度修正是C的另外两行，处理相同。全部需要三行、三方向、每方向三位置，共27乘积。M0是27节点各做9乘法，共243，省216。位移本身也从81组减法/乘法变为9组，各省72条。','为什么不把三个乘积先合成一个值给所有节点？','各节点的i/j/k组合不同，它们需要取不同的三个乘积。我们只共享单项乘积，仍逐节点按原加法树组合，不能把一个节点的整行结果套给全部节点。','还剩一个容易重复的部分：权重的x/y第一乘积。',[U.p2,U.spec]);
}
// 9. Weight product reused across k and in z-gradient.
{
 const s=base('P2还复用了x/y权重的第一乘积','三维权重w，按原顺序先乘x/y，再乘z。权重梯度的z分量也使用同一个x/y乘积。');
 const a=box(s,'wx=0.5，wy=0.5\n先算 t = wx×wy = 0.25',64,229,460,113),b=box(s,'保存 t\n同一i/j组合共用',725,229,491,113,C.palegreen,C.green);link(s,a,b);
 tx(s,'最终权重：w = t × wz',64,397,1152,56,33,{bold:true,color:C.blue});
 tx(s,'z方向梯度：gz = (t × z方向权重导数) × (1/h)',64,477,1152,60,29);
 tx(s,'i/j分别标记x/y方向的邻域位置，h为网格间距。3×3种组合，共缓存9个t。\nM0两条支路共算54次，P2算9次，少45次乘法。',64,587,1152,91,25,{color:C.muted});
 note(s,'权重是三轴权重的乘积。固定i和j时，x/y两项先相乘，结果t在三个k位置之间相同。比如教学wx和wy都是0.5，t就是0.25。计算最终权重时，t乘该节点的z权重。算梯度z分量时，同一个t改乘z方向的权重导数，再乘网格间距的倒数。M0在这两条支路各为27节点重算一次x/y乘积，共54次。P2在每粒预计算3乘3个t，共9次，再供两条支路读取，少45次乘法。梯度x和y仍按自己的乘法顺序计算，没有随便把乘法重新组合。','为什么不能直接把三轴乘法换个顺序？','FP32有限精度下，先乘哪两个数可能影响舍入。我们保留原来的x/y第一乘积和后续顺序，复用的是同一对输入相乘的结果。','这些缓存的数究竟存在哪里，下一粒子能不能继续用？',[U.p2,U.spec]);
}
// 10. Implemented storage and the life of a value.
{
 const s=base('这45个数存在哪里，什么时候重新计算','存放位置是贡献引擎已有的寄存器文件，不是新增一块外部显存或网格缓存。');
 const a=box(s,'读入当前粒子\n状态和参数',64,224,300,94),b=box(s,'先算可复用乘积\n9个S + 27个C乘积 + 9个t',470,224,410,94),c=box(s,'27节点循环\n按i/j/k读取',986,224,230,94,C.palegreen,C.green);link(s,a,b);link(s,b,c);
 tx(s,'算好C乘积后，原先保存C的9个槽位已经用完，可以改存9个t。',64,387,1152,76,29,{bold:true,color:C.blue});
 tx(s,'一粒子写回并排空后，才接下一粒子。新的粒子重新计算全部乘积并覆盖槽位。',64,477,1152,76,28);
 tx(s,'数据路径：寄存器 → 共享FP32乘加单元 → 贡献队列 → 网格累加器。',64,574,1152,48,27,{color:C.blue});
 tx(s,'45×32bit = 1440bit逻辑载荷。已有128×32bit寄存器文件容量不变，本轮资源未增加。',64,638,1152,42,23,{color:C.muted});
 note(s,'这次没有凭空增加一个cache硬件。贡献引擎原本就有128个32位寄存器槽位和一套FP32运算接口。P1的9个S、P2的27个C乘积和9个t放进既有槽位。这里还有一个生存期安排：先用C算完27乘积，此后节点只需要这些乘积，不再需要原C矩阵，所以C原来的9槽位64到72可以改存x/y的9个t。9种位移是逐个算完后立刻形成乘积，没有再额外长期保存9位移。共享范围只到同一粒子、同一小步。换粒子即覆盖重算，不按“状态差不多”复用。当前微程序按粒子串行，所以上一粒子排空再接下一粒子，不需要两套粒子上下文。','45个数为什么不增加1440bit物理RAM？','1440bit是逻辑缓存载荷。原数据通路已经预留128个槽位并可访问这些地址，本轮只换微程序和槽位用途，布局后资源相同；不能推广成任意GPU或硬连线方案都零代价。','把三项放回原来的循环，就能看到完整程序怎样变短。',[U.p2,U.spec]);
}
// 11. Before / after and operation counts derived from frozen listings.
{
 const s=base('完整改动：把重复乘法移到27节点循环前','M0、P1、P2使用同一硬件数据通路。改动在微程序的运算顺序与寄存器使用。');
 tx(s,'M0',64,217,500,48,32,{bold:true,color:C.orange});
 tx(s,'准备当前粒子\n循环27节点：\n  重算S、位移、C乘积、t\n  算该节点四分量贡献\n  按顺序提交网格累加',64,279,540,188,28);
 tx(s,'P2（包含P1）',695,217,521,48,32,{bold:true,color:C.blue});
 tx(s,'准备当前粒子\n先算S、三方向乘积和t\n循环27节点：\n  读取缓存，按原次序组合\n  按顺序提交网格累加',695,279,521,188,28);
 tbl(s,[['每粒版本','乘法','减法','加法','其他','总指令'],['M0','1336','361','576','44','2317'],['P1','1102','127','576','44','1849'],['P2','769','55','576','44','1444']],64,485,1152,190,[192,192,192,192,192,192],22);
 note(s,'左边M0把一批重复工作放在27节点循环里，右边P2先做一次预计算，再进入27节点读取乘积。注意后面逐节点组合和网格提交没有换顺序。冻结指令清单统计，乘法由1336到1102再到769，加法一直576。P1少234乘法、234取负减法，共468指令。P2相对P1再少333乘法和72减法，共405；其中C乘积省216乘法、位移省72乘法与72减法、权重省45乘法。总有效指令2317到1444，少873，即37.7%。这里是静态微程序指令计数，不能等同GPU机器指令，也不能直接当周期收益，因为浮点运算延迟和控制开销不同。','为什么指令少37.7%，周期不是也少37.7%？','不同指令和数据的延迟不同，清零、配置、等待、排空也不按这份静态指令数同比缩短，要以对应范围的实测周期为准。','先确认计算仍按同一参考结果通过，再看真实周期。',[U.p1,U.p2,U.evidence]);
}
// 12. Exactness argument at the arithmetic boundary, no proof beyond evidence.
{
 const s=base('怎样确认这次没有靠改精度获得加速','共享的条件是输入相同；保留每节点的加法树、节点顺序和网格累计顺序。');
 tx(s,'原来：同一对FP32输入 → 乘法 → 舍入 → 后续加法',64,223,1152,65,32,{color:C.orange});
 tx(s,'现在：同一对FP32输入 → 乘法 → 舍入 → 保存 / 读取 → 同一后续加法',64,322,1152,96,30,{color:C.blue});
 tx(s,'没有减少粒子或27份贡献，没有降低位宽，没有合并不同粒子的求和。',64,452,1152,84,29);
 tx(s,'固定24粒子、648份贡献及最终网格逐项核对。P1/P2各7项功能、等待、冲突和恢复测试通过。',64,555,1152,87,27);
 tx(s,'结论限于当前数值合同和测试覆盖。尚未证明所有输入或完整125帧轨迹。',64,648,1152,33,22,{color:C.muted});
 note(s,'精度不变的依据不是“小数看起来差不多”。旧程序对同一对FP32输入重复做乘法，每次得到同样舍入结果。新程序保存一次该结果，然后把同样的位模式交给同样的后续加法。C的点积仍是先a加b，再加c，未换成融合乘加。贡献依然按粒子和i/j/k顺序发出，网格同地址一次一笔累加，没把不同粒子先合并。独立参考按原FP32舍入序列生成，24粒648贡献及相关网格逐项相等，正负零按数值相等，其他节点仍为零；P1/P2各7项测试通过。这是工程验证，不是所有输入的形式化证明。无效或溢出输入可能更早报错，错误后网格必须清零；也未把新核接入完整125帧。','这是不是已经解决了旧GPU长期偏差？','没有。旧GPU改变原子加顺序的情况与当前固定RTL顺序合同不同，当前24粒子测试也不能代替GPU完整轨迹。','在这个明确范围内，周期结果如下。',[U.spec,U.evidence]);
}
// 13. Preserve both native measured charts and original workbooks exactly.
{
 const s=take(9);const n=noteMap.get(s);n.transition='周期变少之后，要把它和当前硬件资源、时序及功耗估计放在一起看。';
}
// 14. PPA as a consequence of the design, with assumptions nearby.
{
 const s=base('收益与代价：同一数据通路，程序更短','PPA：功耗Power、性能Performance、面积Area。这里用FPGA资源表示面积。');
 tx(s,'资源与时序',64,214,530,45,30,{bold:true,color:C.blue});
 tbl(s,[['指标','M0与P2'],['LE逻辑单元','均11,837'],['寄存器 / 片上存储','均6505 / 127520bit'],['50MHz Setup / Hold','+0.168 / −1.577 ns']],64,280,550,259,[285,265],23);
 tx(s,'同一粒子窗口的功耗模型',690,214,526,45,29,{bold:true,color:C.green});
 tbl(s,[['指标','M0','P2'],['窗口周期','41967','27031'],['估计功耗mW','196.08','191.05'],['直接活动覆盖','25.8%','31.1%']],690,280,526,259,[230,148,148],23);
 tx(s,'资源相同来自固定容量与槽位复用。Hold仍失败，尚未上板。\n功耗置信度均Low，外部网格、DDR与主机成本尚未计入。',64,587,1152,91,25,{color:C.muted});
 note(s,'这张页接回设计代价。因为复用既有寄存器槽位和同容量ROM，M0、P1、P2单累加器实现资源相同。更短程序没有换成更快时钟：布局后最差Fmax都50.42MHz，50MHz Setup为正，但输入配置到寄存器的Hold为负1.577ns，因此不能说板上可靠运行已完成。功耗来自同一个第2非零粒子、含配置计算写回的匹配活动窗口，M0为41967周期，P2为27031。工具估计196.08/191.05mW，但直接仿真活动覆盖只有25.8/31.1%，两版Low置信度。这里只列模型，不能声称实测节能。外部2MB网格、DDR和主机接口未计资源和功耗。本次贡献包数量和网格读改写次数也没减少，主要收益来自前面的重复算术被消掉。','能不能把这个数字当整机PPA？','不能。现阶段是虚拟引脚FPGA核心资源与STA、低置信功耗模型。真实接口、板卡电流、DDR、主机和完整算法时间都需要对应验证。','最后说明这种设计和前人方法的关系，以及后面还应做什么。',[U.evidence,U.spec]);
}
// 15. Research position, tightly tied to implemented changes.
{
 const s=base('这次设计的价值与已有方案的关系','本轮先建立更强基线。已知乘积复用不能单独包装成论文创新。');
 tbl(s,[['我们的改动','目的与实现','已有程度 / 当前结论'],['P1系数外提','同粒子不变系数只算一次','经典方法，现有CUDA已采用'],['P2方向与权重复用','按相同输入缓存乘积，保留加法顺序','已知公共子式与可分离性，RTL局部有效'],['GPU G1/G2','排序、局部归约，减少网格公共写','与已有MPM路线重合，长期质量未全过']],64,219,1152,286,[280,465,407],24);
 tx(s,'与GPU-MPM、Principles等工作相比，我们当前没有证明新的映射或归约机制。',64,545,1152,74,27);
 tx(s,'后续要用成熟直接累加、编译器优化和保序方案作对照，确认还剩多少真实空间。',64,630,1152,48,24,{color:C.muted});
 note(s,'P1就是循环不变量外提，本项目现有CUDA已经做。P2是公共子式和张量积可分离性利用，不是这些概念的首次提出。2018 GPU-MPM和2021 Principles等工作已经研究映射、归约和维护成本，我们旧G1/G2属于这条路线，长期质量还没全过。本轮能确认的是初版面积优先RTL存在冗余，我们通过可核对的寄存器和指令调度把它减少了。尚未确认GPU编译器是否早已消除相同工作。如果成熟软件基线已经有这些优化，就不能重复报成新收益。完整6篇原理、目的、实现比较放在备查。','组会上应该把什么叫我们的创新点？','当前应称工程改造和更强基线。保序多节点并行、按分布配置bank、跨阶段驻留只是可研究问题，需要成熟基线和收益代价证据后才能判断独特性。','下一步应从已确认的瓶颈和边界出发，按顺序补证据。',[U.p1,U.p2,'https://kuiwuchn.github.io/GPU_MPM/GPU_MPM.pdf','https://arxiv.org/pdf/2111.00699']);
}
// 16. Concrete next design decisions, no commitment to unrun experiments.
{
 const s=base('接下来怎样继续设计加速','先检查成熟基线，再考虑更强流水和存储组织，最后评估接入整个系统的收益。');
 tx(s,'① GPU侧：检查P2乘积是否已被编译器复用',64,225,1152,55,31,{bold:true,color:C.blue});
 tx(s,'若仍有冗余，再测完整时间、寄存器压力和原长期状态门槛。',98,290,1118,57,27);
 tx(s,'② 硬件侧：贡献引擎更快后，再看累加与外存是否变成瓶颈',64,379,1152,55,30,{bold:true,color:C.blue});
 tx(s,'考虑多上下文、流水浮点单元、不同节点并行，同时保持同节点的累计顺序。',98,447,1118,75,27);
 tx(s,'③ 系统侧：先修Hold，再把DDR、清零与主机传输计入总收益',64,558,1152,58,30,{bold:true,color:C.blue});
 tx(s,'当前MPM前向无神经网络权重需要重训。上述后续工作尚未实施，不能当成已有成果。',64,638,1152,43,23,{color:C.muted});
 note(s,'后续设计从三层继续。软件侧先看GPU机器代码和寄存器，确认成熟编译器还剩什么重复乘积，如果已经做完，就不该再报告同一优化。硬件侧当前贡献引擎仍是一套共享FP32单元，改完后可以再评估多上下文和流水单元，确认增加面积是否换来有效供给。随后若网格或累加成为瓶颈，可以研究不同地址并行、同地址保序，但要付出地址记分、转发、缓存和溢出退化成本。系统侧必须先明确真实接口并修Hold，再把DDR、传输和清零算进整任务，不能只搬出一个热点就说系统更快。当前主线不改神经网络，因此无需训练；要做的是代码修改后重新验证。本报告对四项要求分别提供SPEC与实现、优化对照、前人比较和初步PPA，仍保留未验收边界。','现在要租服务器或继续跑GPU吗？','本次是改展示与静态代码核对，没有新GPU实验。未来GPU对照要先冻结具体实现和验收范围，再使用可用设备，不自动租用。','后面是用于答辩的接口、原GPU质量、文献和PPA原始口径备查。',[U.spec,U.evidence]);
}
// Backup 17: actual register locations, including lifetime reuse.
{
 const s=base('备查：缓存索引、寄存器与生存期','同一粒子的乘积先算后读，全部节点用完后才允许下一粒子覆盖。',true);
 tbl(s,[['保存内容','逻辑字数','实现位置与索引'],['S = 0−(V×τ)','9','r58–63、r84–86；按矩阵元素取'],['C行×方向位移','27','cprod_regs；按[row×9 + axis×3 + 位置]取'],['t = wx×wy','9','r64–72；C乘积备好后覆盖原C槽位'],['临时位移','不另加9字缓存','逐轴/位置算完，立即用于建立C乘积']],64,220,1152,344,[300,180,672],24);
 tx(s,'9+27+9=45个FP32字。完整地址表和逐指令顺序见assemble.py与program_listing.txt。',64,608,1152,68,25,{color:C.muted});
 note(s,'这页用于追问寄存器安排。P1的9个缩放应力系数在58到63和84到86。P2的27个C乘积分配在cprod_regs列表，取数索引由行号、轴号和该轴位置构成。每轴位置就是i、j、k中的对应一个，范围0到2。C乘积建好后，阻尼后C矩阵的64到72不再需要，直接覆盖为9个x/y权重乘积。9种位移在构建乘积时逐个生成，没有再长期保存一份9字位移表，因此总共45字，不是54字。换粒子重算，异常后清零重启。','如果要同时处理多个粒子，这45字还能共用吗？','不能直接共用同一份活跃上下文，必须为每个在途粒子分配独立槽位或做严格调度，这正是多上下文设计需要额外付出的资源。','',[U.p2,U.spec]);
}
// Preserve source evidence tables and notes as hidden backups.
for(const i of [16,12,17,10,11,5])take(i,true);
const wanted=[...main,...supp];if(main.length!==16||wanted.length!==23)throw Error('Wrong narrative count');
const all=(await p.inspect({kind:'slide',maxChars:50000})).ndjson.trim().split('\n').map(JSON.parse).filter(x=>x.kind==='slide');
const idMap=new Map(p.slides.items.map((s,i)=>[s,all[i].id]));
const keep=new Set(wanted);p.delete(p.slides.items.filter(s=>!keep.has(s)).map(s=>idMap.get(s)));
p.slides.reorder(wanted.map(s=>idMap.get(s)));
const finalNotes=[];
for(let i=0;i<wanted.length;i++){
 const s=wanted[i],n=noteMap.get(s);s.hidden=i>=16;
 tx(s,i<16?`${i+1} / 16`:`备查 ${i-15}`,1110,686,106,22,16,{color:C.muted,align:'right'});
 const titles=(await p.inspect({target:{id:idMap.get(s)},kind:'textbox',maxChars:14000})).ndjson.trim().split('\n').map(JSON.parse);
 const title=titles.find(x=>x.kind==='textbox'&&x.position?.top===40)?.text||`第${i+1}页`;
 const r={...n,slide:i+1,title,appendix:i>=16};finalNotes.push(r);
 s.speakerNotes.text=n.spoken+'\n\n可能被问：'+n.question+'\n回答：'+n.answer+(n.transition?'\n\n衔接：'+n.transition:'')+'\n\n依据：\n'+n.sources.join('\n');
}
await fs.writeFile(path.join(B,'notes.json'),JSON.stringify(finalNotes,null,2));
await fs.writeFile(path.join(B,'geometry.json'),JSON.stringify(geo.map(({s,...r})=>({...r,slide:wanted.indexOf(s)+1})),null,2));
await fs.writeFile(path.join(B,'requirements.json'),JSON.stringify({slides:23,main:16,chartOwners:[2,13],sourceChartWorkbooksMustRemainUnchanged:true},null,2));
await(await PresentationFile.exportPptx(p)).save(path.join(B,`candidate_${revision}.pptx`));
console.log('REWRITTEN_ACCELERATION_NARRATIVE',main.length,supp.length);
