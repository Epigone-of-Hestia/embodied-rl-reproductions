# PhysGaussian P2G 实测与连续数值诊断

2026-10-27连续GPU工作完成。三个候选都没有通过全部长期内部状态门槛，目前没有合格的新加速结论。原件已完整备份核验；关机命令提交、SSH入口关闭后，用户已直接确认GPU已经关机，本轮收尾完成。

先读 [最新总结PDF](reports/P2G连续优化与正式验收总结_20261027.pdf)、[可编辑正文](reports/P2G连续优化与正式验收总结_20261027.md) 或下载 [汇报资料包](reports/P2G连续优化汇报资料包_20261027.zip)。五页总结含结果表、计算流程、三条路线、25条正式长轨迹、真实帧、误差分析及证据局限。资料包约2.82MB/135文件，不含原始模型或数组。

- [源码与小统计](continuous_preparation_20261027/)
- [原件固定元数据](continuous_archive_20261027/)
- [核心Git回读与清理回执](continuous_closeout_20261027/)
- [项目当前状态和工作日志](continuous_project/)
- [本轮新增原件Release](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/releases/tag/physgaussian-p2g-numerical-repair-20261027)

新增原件4807文件/11905958212字节，六卷6422245441字节；云端独立逐文件审计与GitHub内完整回读/独立解包逐文件SHA均通过。唯一一次已获准15分钟核验 [Actions40479391661](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/actions/runs/40479391661) 成功，固定元数据commit b7b05381a763c583df4f083275ec3c615fc62974。原始数组从未落本机。

恢复原件需下载全部分卷和元数据，按PARTS.json校验后使用RESTORE.py恢复到一个不存在的新目录；git clone不下载Release附件。官方源码/模型依赖在physgaussian-cloud-preservation-20261015，旧驱动/N15在physgaussian-p2g-tests-20261026。失败试验和无效版本保留，依status/protocol/code_identity辨认，不能用global-v1推导验收结果。

10/26历史实验：G2完整帧约1.134倍速度，但内部状态未全部通过，不能宣布合格加速。旧6320文件/19.1GB另存[10/26 Release](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/releases/tag/physgaussian-p2g-tests-20261026)，不要混淆两批原件。原有src、analysis、monitor、verification和旧报告保留为历史；最新状态见上述连续工作入口。

本机只删除按已核验Git SHA预检的16个临时tar/排版预览，共2570138字节。最终文稿、资料包、源码和小型证据保留；没有释放/初始化实例或删除云端原件。
