# Current status

Updated: 2026-10-30 11:38 Asia/Shanghai

## Current goal
用户要求新的、符合四项要求的组会展示报告。已在本轮四项交付内新增组会展示/，提供15页主汇报+4隐藏备查的可编辑PPT、19页PDF、逐页讲稿问答。讲解沿两张表与一次往返展开，覆盖GPU负结果、SPEC、P1/P2、PPA和独特性。没有新增GPU/算法/板级实验；旧教学和报告保留。最新资料订正M0/P2功耗活动覆盖率误写。

## Completed
- 10/30新版组会展示：会议与计划/20261030_MPM四项交付/组会展示/交付/。PPT680982B/SHA00e1c07de2b71664d3021f3b247eb5ac7d6fba110e81b5ced11de45514cda30a，19页含16–19隐藏，14原生表格、3原生图表及3嵌入工作簿、3真实帧、19页完整备注。PDF2281419B/SHAde51bb9a077fc4aa158f12d8fc6babc2c61f7fd013d0a8db217bc6908adb1ba5，19页像素与已审最终幻灯片相同。讲稿27718B，含逐页衔接、10问答和术语解释，建议15–18分钟。
- 新展示稿/源码证据包45成员5756637B/SHA55eda7b68b2287e237e65094b227df9249607c689a20f6cb7c8a33e874fb58a9；Git核心fe77ff078aa06849935c1a3809b7e48184ff9964，14文件完整回读。按受控绝对路径清理84个可重建草稿/渲染缓存16706589B，最终交付/制作源/预览保留。收尾日志回读见组会展示/收尾归档核验.json。
- 10/30四项交付：会议与计划/20261030_MPM四项交付/，入口MD、12页/9图易读PDF、5页SPEC PDF及MD、PPA报告、6篇同类工作/独特性对照、199文件资料包；全部17页最终Poppler渲染已查看，关键数值/边界/HTTPS链接/原教学PDF及6原文SHA核验过。
- 原M0保留；variants/coeff_reuse_20261030(P1)和separable_reuse_20261030(P2)只改微程序，指令2317→1849→1444。同一24粒648包/243节点参考，P1/P2各7功能/回压/异常测试过；本轮重放M0仍970815。计算/排空周期970815→800723→630164(P2少35.1%)；含清零/配置任务1222304→881653(少27.9%)。非完整MPM/GPU收益。
- P1单/四路、P2单路Quartus编译完成，源码SHA未变；M0/P1/P2单路资源均LE11837/寄存器6505/RAM127520bit/9bit乘法资源11，Fmax50.42MHz、setup+.168、hold-1.577ns，仍未闭合。P2四路只功能仿真，不声称已综合。
- M0/P2同第2非零粒子50MHz活动模型功耗196.08/191.05mW；匹配窗口41967/27031周期，模型能量164.58/103.29μJ。11:38订正：仿真活动覆盖分别25.8%/31.1%，寄存器76.0%/92.2%，vectorless74.2%/68.9%。原始pow/JSON未变，旧文字误把两版覆盖率统一为P2。本次只订正新展示/讲稿，旧文件保留，两版均Low置信度，不当板级实测。
- 四项交付Git核心提交85ed90ca64af075ab12687856e6e308e89383502，15文件完整回读；ZIP3038190B/SHA457f54f6e79ba09ed3f4ed82058c9a69da47bbc2fe0effdf617434ccc1430764，199成员逐个核对。清理仅新变体可重建db缓存和本轮临时波形/可执行文件，共128276295B，报告/源码/压缩活动保留，自己的O/P/Q映射已解除。收尾增量见该目录证据/收尾归档核验.json。
- 21:09新版MPM机制讲解已生成：算法分析/MPM_完整计算与硬件数据流_20261025/MPM机制讲解_两张表与一次往返_20261029.pdf，13页/13图、475040字节、SHA a43dc546e8fe0b05426523e1759b03d3a2dce7d7e8c34196612fa748c8d94355。逐页查看最终PNG，边界/字体/术语/链接/CPU手算检查通过；旧PDF及9份固定来源未变。源码和PLAIN_REVISION_QA.json在原制作目录。本次无新实验或Git上传。
- 20:06组会RTL更新版已交付：9页主报告+2页隐藏备查，5原生图表/5工作簿/4表格，旧4图XML和XLSX原字节保留。PPT原位更新，SHA d981578b1d40694363d813d943da3bd5366efe3aefd772bacaede9a0c9ad89e1。原PDF不可写入，新增RTL更新.pdf，11页像素与已审PPT全同，SHA ca1acfe23aa4fc170aad6d0d4d980d7abb4f130b6b742deb1cf0070f7c88f97a。讲稿、问答、说明同步。没有新GPU/硬件实验；.build_rtl保存编辑与核验证据，归档核验.json记录Git回读。
- 10/29硬件原型：复现与代码/P2G_RTL_20261029/。内部完成FP32位置换算、27邻域权重/梯度、C/应力贡献、32深FIFO、外部网格读改写/清零/排空及错误恢复。微程序复用浮点单元，2317指令；不是II=1粒子流水线，不含DDR/PCIe/材料/G2P/渲染。
- 11392组FPU测试、4组24粒子/648包/243节点P2G、1/4路各160包满队列冲突测试、集成溢出清零恢复均过；ModelSim相同1路测试0错误警告。合成小样本，不是171553粒子或125帧验收；FP32参考独立计算，±0按相等。
- Quartus目标EP4CE115F29C7，1/4累加器布局后LE11837/14334、寄存器6505/7667、RAM127520bit、9位乘法资源11/11。最差Fmax50.42/56.07MHz；50MHz setup+.168/+2.164ns，但全接口hold-1.577/-1.935ns。内部寄存器slow/fast hold复查正，不得掩盖cfg_data接口失败。
- 独立累加周期15036→4910（同频3.062倍），24粒子计算/排空970815→970095（仅少.074%），LE多21.1%。上游复用引擎限制吞吐；不能外推GPU收益/功耗/ASIC面积。原网格2MB在外存，未计片上。
- 新源码/结果91文件资料包610690字节，SHA17b4c7bbaf67da111a0478f228f6207a7339ee66ea26d8e5fa7de78c00bdac78，压缩包已逐文件回读核验。Git上传/回读以该目录归档核验.json为准。
- 10/29组会报告已生成：会议与计划/20261029_MPM组会实测汇报/交付/。PPTX 9页，其中1–7为主报告、8–9隐藏；4张原生数据图表、4份嵌入工作簿、3张原生表格、9页备注均在文件中。所有最终幻灯片经重新导入并逐页查看，PDF9页嵌入像素与最终幻灯片完全一致。
- 新讲稿使用完整自然语言解释因果和页间衔接，保留MPM/P2G/G2P/SPEC/FIFO/RTL/PPA等术语并解释含义。两批实验与计时分母分开，三新候选仍未全质量通过，不宣传合格加速或未测PPA。
- 19:54补充：用户直接确认GPU已关机，来源为本聊天用户消息；POWER_STATE_EVIDENCE状态已更新USER_CONFIRMED_GPU_POWERED_OFF。此前未能自动查询控制台是历史核验限制，不再当作关机待办；不额外推断准确关机时间或账单金额。
- 最终交付MD/PDF/ZIP、代码、统计与临时证据154文件已Git完整回读，核心提交c1dfcab1c89292e16141e7c237409e778303f4dc。总结PDF 5页/1159871字节，资料包135文件/2821298字节。临时清理16文件/2570138字节，逐文件按核心Git SHA/大小/受控绝对路径预检后删除；报告/ZIP/源码/小统计保留，未递归删除、未动其他项目。
- 当前实例rml149b1gp-8b0e78f7，RTX3080Ti12GB/sm86。全部GPU和云端上传任务已结束。原SSH入口connect.bjb2.seetacloud.com:46634现三次拒绝连接；不要再盲目发关机/开机请求。
- late-window-v2完成4条32帧及8完整state/model重放输入；阶段8192粒抽样/全网格。168次后期同输入重放；最大节点8313粒贡献。单步误差近C0自控，不证明公式错误或舍入唯一根因。
- scheduling-v1 450次单步热重放旧容差过；中位ms B0 .932864、排序C0 1.564160、loop128原顺序.977920、一致归约8粒.455680。孤立区间不是完整帧速度。
- 有限矩阵6×32帧完成，选DIRECT原顺序loop128和MATCHED最多2粒一致质量/动量；formal-v1完成20×125帧（5独立B0参考、5B0质量、5DIRECT、5MATCHED）。
- 全局精度补充global-precision-v2完成3×32帧和5×125帧，选局部FP64+全局FP64质量动量+FP64除法，沿用冻结B0参考。合计25条正式长轨迹。
- 三候选主检查均过，但全质量均失败、timing为空、qualified=false。DIRECT应力最大上界.000458、C .002365857（仅96帧失败）；MATCHED .014683812/.002550944；GLOBAL64 .017615323/.003040163，原门槛均.001未放宽。
- global-v1曾因observer快路径覆盖FP64归一化，保留并标无效，不用于验收。v2逐步路由计数断言通过；运行冻结源码保留，旧官方CUDA/适配器SHA未改。本机29项CPU检查通过，原云端27项过。
- 云端CPU追加逐粒C96分析与正式统计相符；最大偏差trial1，误差最高1%粒子占平方和20.5186%、10粒占.561655%，125帧额外C回落.000252975；不支持“只几个坏点”或“单调失稳”，未查明具体放大小步。小衍生JSON已回取核对SHA。
- 最终原件4807文件/11905958212字节，6卷6422245441字节，云端独立解包逐文件SHA全过；14附件17:12上传完成。新Release425219548已发布，标签physgaussian-p2g-numerical-repair-20261027，private。
- 固定元数据commit b7b05381a763c583df4f083275ec3c615fc62974。此前获准一次15分钟Actions的工作流run列表为空，本轮沿用该未用授权，仅运行40479391661一次，success，head0a719638f8616082ed5ffea178a2cf93ec527391。
- GitHub内完整回读6卷、解包逐文件SHA通过；本机回读验证证明并核对run/head/assetID/元数据/计数。VERIFICATION SHA d590dd4b0b23a2123e12b76595a33d7bd2e44ca4d3454268190b05907d8fad2f。原始数组没有落PC。
- 本机urllib TLS失败，官方gh部分内存回读慢，已停止该部分回读器及精确子进程，不宣称本机全回读。云端慢速只读16MiB探测也停止，不作为证明。完整证明来自上述成功Actions。
- 关机prepare于17:19:46通过所有备份/任务/GPU空检查，精确supervisord PID774/start8313923；随后提交官方停机核心命令，SSH立即远端关闭，未收到signal成功ACK。17:21:12/17/22入口三次ConnectionRefused。未释放/初始化/删原件。
- 电脑控制台自动核验此前被审批拒绝（无法可靠确认Windows浏览器网址），未取得独立API电源/计费查询；随后用户已确认关机，不能混淆两种证据来源。
- 中文总结MD/PDF及ZIP已交付、Git回读与本机清理均完成；最终收尾增量提交01b9166fb5c0cb7ecdb112f426ac38010d5ed497核验通过。

## Current conclusions
- 用户确认MPM前向主线，无神经模型重训。P1是经典外提且现有CUDA本来已做；P2是已知公共子式/可分离性复用，先作为更强RTL基线，不能称新GPU优化或已证创新。当前只是部分生产/消费重叠，未实现多粒II=1流水。
- 10/29理解反馈优先于旧QA：推荐新版13页MPM图解，按“数据是什么→谁读→怎样算→写回何处→下一步用途”拆解，术语在使用时解释；参考对话的讲法，不沿用未经核验的GWM/HBM/FPS断言。新版算术和排版通过仍不等于用户理解已验证。
- 没有合格的新加速方案；图片接近、单步快、原子次数减少或高精度均不等于长期状态一致或物理真值。有限GPU计划结束，不无限扩展研究任务。
- 全局高精度仍未修复长期偏差。后续需更细时间窗口重放与独立物理参考；硬件规格先约定精度/归约/容差和维护成本。
- ncu缺失，未测实际DRAM/原子停顿或整机实测PPA；已有FPGA资源/STA和Low置信功耗模型不能混称实测。Warp0.10.1公开launch无block调参接口。

## Pending
- 交付新的19页展示稿、PDF和讲稿。后续按用户反馈修改展示，不自动扩大成GPU实验。若继续研究，先明确板卡接口并修Hold，或在可用GPU上按原长期门槛验收。本轮无神经网络重训待办。
- 本轮RTL用户任务已完成。Git回读结果见复现与代码/P2G_RTL_20261029/归档核验.json；后续若做板级集成须确定真实接口约束并修复Hold，不可把工具compile成功当时序闭合。无新GPU需求。
- 无剩余GPU或关机待办。原收尾证明见CONTINUOUS_RECEIPT_GIT_VERIFICATION.json；本次用户关机确认的Git增量证明见USER_POWER_CONFIRMATION_GIT_VERIFICATION.json。不得为此重新开机或租机。
- 新展示稿的GitHub回读证明见会议与计划/20261030_MPM四项交付/组会展示/归档核验.json，为VERIFIED_REMOTE_FINAL_FILES。10/29旧展示证明保留，不混为当前19页稿；无新GPU任务。

## Key files
- 最新展示：会议与计划/20261030_MPM四项交付/组会展示/交付/PhysGaussian_MPM组会展示_20261030.pptx/.pdf、逐页讲稿与问答_20261030.md、00_使用说明.md；制作源/终版预览/核验在.build。正常放映15主页面，4页备查隐藏，PDF共19页。
- 推荐入门：算法分析/MPM_完整计算与硬件数据流_20261025/MPM机制讲解_两张表与一次往返_20261029.pdf；制作/build_mpm_plain_revision.py、verify_mpm_plain_revision.py、PLAIN_REVISION_QA.json。旧20页完整计算版保持原样。
- 最新RTL：复现与代码/P2G_RTL_20261029/P2G_RTL_仿真与综合报告.md、README.md、rtl/p2g_top.v、quartus/p2g_serial.qpf、p2g_parallel.qpf、P2G_RTL_源码工程与测试报告_20261029.zip。results/RESULTS.json、QUARTUS_*_RECEIPT.json、SIM_*_RECEIPT.json和internal_*原始证据保留。
- 历史展示：会议与计划/20261029_MPM组会实测汇报/交付/PhysGaussian_P2G_组会汇报_20261029.pptx、PhysGaussian_P2G_组会汇报_20261029_RTL更新.pdf等保留，当前展示请选择10/30版。原无RTL后缀PDF是9页旧快照。
- 复现与代码/PhysGaussian_P2G优化_20261026/P2G连续优化与正式验收总结_20261027.md/.pdf，计划新P2G连续优化汇报资料包_20261027.zip。
- 同目录数值修复准备_20261027/：实现/运行/分析/报告/备份/安全关机源码；连续验收_20261027/：formal/global统计、图表/真实帧、metadata/VERIFICATION与RELEASE_PUBLICATION、HOSTED_VERIFICATION_ADOPTION、shutdown/POWER_STATE_EVIDENCE、SHUTDOWN_INTENT。
- 旧PhysGaussian_P2G优化实测报告_20261026.pdf/.md、旧资料包、P2G数值偏差分析与6图保持；旧Release physgaussian-p2g-tests-20261026 ID424506868已另存6320文件19.1GB，不能与本轮混为一份。
- 原源码/模型依赖在physgaussian-cloud-preservation-20261015；当前原始恢复要全部分卷+RESTORE.py，git clone不下载Release附件。

## Handoff notes
- 云端ROOT=/root/autodl-tmp/physgaussian-p2g-20261026，最终归档=/root/autodl-tmp/PhysGaussianNumericalRepairBackup_Final_20261027；原件保留，中间旧3922文件pack仅历史，不当最终。
- 固定配置ficus171553、50³、27点、400小步/帧、dt1e-4、800²、seed42。Python3.9.25/Torch2.0.0+cu118/Warp0.10.1/Taichi1.5/nvcc11.8，换卡重编。
- Git私有仓库Epigone-of-Hestia/embodied-rl-reproductions，Git Data API非force；除本轮唯一手动workflow外，只动PhysGaussianP2G_20261026前缀。不stage/回滚父工作区810个旧D。
- runtime/token/密码不落文件日志Git；自动租机config=inventory_only且STOP存在，不应自动新租。没有额外Actions重试授权。
- 只清理经本轮Git全回读核验的本机临时文件；不碰论文/笔记/GWM/MPM/其他项目或旧被策略拦截目录。共享文稿论文来源官网HTTPS，回复用本机可点链接。
