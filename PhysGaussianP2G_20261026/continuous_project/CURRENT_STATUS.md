# Current status

Updated: 2026-10-27 19:54 Asia/Shanghai

## Current goal
本轮GPU工作、备份核验、报告交付和临时文件清理均结束。用户随后明确确认“GPU已经关机了”，关机收尾已获用户确认。没有重新开机、释放/初始化或删除云端原件。

## Completed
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
- 没有合格的新加速方案；图片接近、单步快、原子次数减少或高精度均不等于长期状态一致或物理真值。有限GPU计划结束，不无限扩展研究任务。
- 全局高精度仍未修复长期偏差。后续需更细时间窗口重放与独立物理参考；硬件规格先约定精度/归约/容差和维护成本。
- ncu缺失，未测实际DRAM/原子停顿/PPA；Warp0.10.1公开launch无block调参接口。不能虚构硬件收益。

## Pending
- 无剩余GPU或关机待办。原收尾证明见CONTINUOUS_RECEIPT_GIT_VERIFICATION.json；本次用户关机确认的Git增量证明见USER_POWER_CONFIRMATION_GIT_VERIFICATION.json。不得为此重新开机或租机。

## Key files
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
