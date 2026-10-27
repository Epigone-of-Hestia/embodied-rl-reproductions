# Current status

Updated: 2026-10-27 14:24 Asia/Shanghai

## Current goal
用户要求先完成本机数值定位/修复准备；随后告知原3080实例已自行开机并授权直接连接。本机准备和第一轮GPU诊断已完成；一致质量/动量归约使32帧应力额外差异约减半，仍非合格修复。本轮GPU计算已结束，实例保持运行，无本轮关机/释放授权。

## Completed
- 新增数值修复准备_20261027：CPU数学参考、误差分解、恒速/同输入GPU诊断、FP32/局部FP64/补偿/一致质量归约、完整轨迹阶段捕获、贡献求和参考与短筛查；原CUDA SHA未变。最终24项CPU检查本机及服务器Python3.9均通过，正式门槛逐项比对旧campaign一致。
- 旧实现组大小1/2/4/8各3份N15输入×B0/C0/G1×(1预热+3重复)，144回放全部过原单步门槛。新诊断150次（2恒速+3真实输入×10版本×3重复）完成，未见活动节点阈值拓扑变化，局部FP64/补偿未稳定改善；非正式通过结论。
- 新内核5组合×60=300项GPU分支检查通过；6条32帧完整轨迹均完成，完整初始保存状态一致。32帧单轮C0自控扣除后的应力额外relative-L2：G8 .00874531、每组2粒 .00762764、局部FP64 .00757818、一致质量/动量 .00434460；后一项C额外.00072832，PSNR63.77dB。仅短筛查，无正式bootstrap/门槛通过结论。
- 首份真实输入4631931行GPU FP32贡献，用CPU FP64求和作参考，10版本×3次完成：网格q/m RMSE中位C0 4.93014e-8、G8 4.17097e-8、局部FP64 4.27166e-8、一致质量/动量1.72091e-8，后者较G8低约59%；不代表物理真值/全场景。
- 当前云端numerical-repair-20261027全部本轮任务完成，GPU进程查询为空；源实例仍运行。541文件/832853371字节新批次原件仍在云端，清单已回取，尚未另存Release；不要因旧10/26已备份就释放当前实例。只回取23份小型统计/元数据（312104字节压缩包），SHA与云端机器比较一致，没有NPZ/模型落本机。
- 旧short-v3因命名空间冲突停止，修复在新适配器；早期PATH/ninja、Python3.9写文件API和CUDA生成器编译错误均保留失败日志、后续新目录运行。收尾再次核对GPU进程为空和旧双源码SHA未变后，仅退出SSH58586；实例仍运行，原入口端口46634。
- 本轮小文件63项Git初次全回读commit81feb394e2d144c3f9c27002e2c1abb76eef799f；证明在新目录GITHUB_ARCHIVE_VERIFICATION.json，最后补充文稿/清理回执的提交见GITHUB_FINAL_RECEIPT.json。只删了已在该提交回读核验的10份小型传输tar，保留新文档/源码/准备ZIP/23项统计与回执；未动原始云端数据。
- 本轮原始Release已发布：https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/releases/tag/physgaussian-p2g-tests-20261026 ，ID424506868，私有，未改旧Release。
- 云端载荷6320文件/19107462109字节，10卷/9835793400字节。每个GitHub附件完整网络RAM回读SHA均匹配；相同有序分卷已在云端独立解压，全部文件内容SHA通过；与固定Git清单和源审计SHA绑定。原始分卷没有写入本机磁盘。
- 清单固定commit2d9c642e43feb696c6d94e0c9b27e262e693a95f；最新核心代码/测试/报告62文件回读commit62978900c45d2010640411d87364ae5c8fc3335c。最终元数据/清理关机等23项回执全回读commit2000cc1a833965b550407bd19467e9c33a27b180，证明见归档与核验_20261027/FINAL_RECEIPT_PUBLICATION.json。本轮归档/核验/清理/关机均已完成。
- 本机阶段快照374文件/16528593字节，Release资产PhysGaussian_P2G_local_stage_20261027.zip（SHA1eb26fe8b3f408fd426dd9d5f5b2996a92f718245c971ff7213465af786b2720），ZIP及每个成员全量回读；快照后修改的小脚本和诊断另在Git。
- 13个小附件全回读并对照固定Git/本机源；实测资料包和此前MPM组会方案包均已备份。git clone不含Release附件，恢复需下载所有分卷并按RESTORE.py核对。
- 本机清理324文件/38396423字节，零失败；逐文件预检路径/大小/SHA后删除，仅移除清空目录，未递归删除。保留PDF/MD/ZIP、数值说明、6张正文PNG、小脚本和回执；原件/论文/笔记/其他项目/旧被策略拦截目录均未碰。
- 删除后检查324路径均不存在，保留三份文稿的本地链接通过；实测PDF/ZIP SHA与已审原版一致。旧展开证据和QA预览需从阶段ZIP恢复，勿继续引用已清理的本机JSON路径。
- 源rml149b1gp-8b0e78f7历史：10/26 GPU实验后获准23:52:46关机；10/27无卡备份后10:00:25关机已核验；之后用户自行GPU开机并在本轮授权连接，当前3080Ti/12GB/sm86/10CPU/45GB运行中。未释放/初始化/删云端原件。
- 原SSH connect.bjb2.seetacloud.com:46634为关机前入口，下次开机重新核对；原云端/root/autodl-tmp/physgaussian-p2g-20261026与备份目录/root/autodl-tmp/PhysGaussianReleaseBackup_20261027_P2G均保留。
- 本机监控config为inventory_only且runtime/STOP存在，worker_active=false；不用旧RESUME自动开机。临时RAM中继和SSH转发均已停。凭据未写文件/日志/Git，runtime禁止归档。
- 本轮没有运行Actions。只准备了手动workflow verify-p2g-preservation.yml（ID397714234，15分钟、无定时触发）；可选额度询问未用于触发，实际验收由云端审计和本机RAM全回读完成。
- 10/26实测：B0/S1/C0/G1/G2各5条125帧固定相机轨迹、5个独立计时进程（5预热+20测量，含排序/同步/PNG），另有N15初始375回放、H15正式9000回放、10份CUPTI（归因100%零丢）、8个分组观测、60项GPU边界检查。
- 同卡完整ms/帧中位数：B0 327.6908，S1 746.1448，C0 565.5837，G1 330.4153，G2 288.7715。G2配对速度1.134296，95%[1.120675,1.138308]；耗时约少11.8%，但G1/G2应力/C非劣未全部通过，qualified全部false。
- 四候选位置/速度/F/F_trial/图像/质量一致/有限性过；S1/C0应力-C过。G2第125帧应力额外relative-L2上界.032333>事先.001，最低PSNR56.62dB、最大位置差1.57475e-4。门槛未放宽。
- 10/27 CPU分析：12960成员语义用例通过；trial0帧6/65/125各8192粒子FCR重算，自身应力残差各版本同量级约7e-5至4e-4。末帧G1/C0整体F相对差.00390%，去旋转F-R相对差3.76%，应力差7.418%，由F重算差7.418%、方向余弦.9999726。支持应力差与已有形变差一致，不证明舍入是唯一根因。37监控/5恢复测试重跑通过。
- H15旧源352c469ce5-87f10030按需直接scp46文件均匹配原MANIFEST，取完后单独获准22:31:43关机；其他旧实例未启动。
- 并行公开skill研究/归档仍保留：cloud-gpu-reproduction个人安装及D盘项目源；Git内容43e6d7a408f95bf77bc2a50529b1c62a372aa6f7，回执008114021eafc59e00ea952a464109fc7d9caae9，仅skills9文件，非本轮GPU档案。

## Current conclusions
- 原版每粒直接累加；S1只排序ID；C0同CUDA直接累加对照；G1最多8粒局部合并动量、质量逐粒写；G2每16步复用ID顺序，每步按当前cell重新分段，不缓存旧物理邻域/权重。
- 单步/图像接近不代替内部状态验收。G1也失败，因此复用排序不是必要原因；重点查归约及其写入、质量/动量一致性和后续放大链。无新候选已修复或物理真值精度证明。
- 下一轮先恒速无力不变量、同输入逐阶段q/m、低质量节点与首次分叉，再比较组大小/局部高精度/补偿，最后恢复5轮完整质量和计时。MPM实现优化不需神经网络重训练。
- 逻辑原子加减少约2.84～2.87倍不等于提速；CUPTI占比分母非完整墙钟；静态寄存器C0=96/G1=80不是实测占用率或PPA。未测实际DRAM/原子停顿/硬件周期面积功耗。

## Pending
- 本机准备及第一轮诊断完成。下一步late_window_plan.json尚未执行：第7～32帧间加密阶段窗口，定位累积过程，再冻结敏感小步同输入重放。正式5轮长轨迹与计时、修复通过、跨场景及硬件PPA未做，原门槛不改。
- 新批次832853371字节原件只在当前云端；本轮代码/报告/统计的Git凭据见新目录两份GITHUB回执。原始状态与旧Release区别记录，不误报新原件已全备份。源端现状以本轮CLOUD_RUN_RECEIPT及后续用户操作为准。
- 旧清理项_physgaussian_final_archive_20261015_201632历史策略拦截仍保留，本轮未碰。
- 如需旧原始模型/源码，按10/15已核验Release依赖恢复；当前新Release为完整选择的新实验载荷，不包含旧全盘/Conda二进制/轮子/可重建缓存。

## Key files
- 复现与代码/PhysGaussian_P2G优化_20261026/PhysGaussian_P2G优化实测报告_20261026.pdf及.md、PhysGaussian_P2G优化实测资料包_20261026.zip。
- 同目录P2G数值偏差分析_20261027.md、README.md、数值分析_20261027/next_gpu_protocol.json。
- 同目录数值修复准备_20261027/定位与修复步骤.md、protocol.json、test_cpu.py、run_gpu_diagnosis.py、trajectory_entry.py与run_short_campaign.py；仅拉回统计，不下载原始状态。
- 同目录归档与核验_20261027/恢复说明.md、CLOUD_VERIFICATION.json、LOCAL_REMOTE_VERIFICATION.json、FINAL_CORE_VERIFICATION.json、RELEASE_PUBLICATION.json、CLEANUP_RECEIPT.json、CPU_SHUTDOWN_VERIFICATION.json及最终Git回执。
- 会议与计划/20261026_MPM组会交付/00_先读我.md及原方案包保留；其ZIP也已存Release，实测前设计与实测结果分开。
- 阅读笔记/、论文PDF/、算法分析/MPM_完整计算与硬件数据流_20261025/及GWM机制/运算资料不动。共享文稿论文来源用官网HTTPS，回复按需给本机原文链接。

## Handoff notes
- 官方PhysGaussian8339ed6aa2cd5d50e1001a254a3d95aea678a956；准备工程dc28e1a0b505cc95e7cc0bec87b4516e053638e2。ficus171553、50³、400子步、dt1e-4、800²、FP32、seed42。
- Python3.9.25/Torch2.0.0+cu118/Warp0.10.1/Taichi1.5.0/nvcc11.8.89，3080Ti sm86重编验收，换卡重编；不复用旧GPU二进制。
- 旧全量Release physgaussian-cloud-preservation-20261015：9466文件/18571638750字节，9卷/8761594509字节，17附件，历史Actions38705241623已核验。本轮未重跑它。
- 早期质量/动量一起归约失败和首v4导入冲突均保留在新原始备份；当前正式v4b四实现文件收尾SHA未变。旧约1.298倍是诊断开销收益，不冒充本轮算子收益。
- 父Git原有810个D和未跟踪变化，不stage/回滚，不碰其他复现项目。GitHub用Git Data API非force只改本轮前缀及新手动workflow；清理D不提交为仓库删除。
