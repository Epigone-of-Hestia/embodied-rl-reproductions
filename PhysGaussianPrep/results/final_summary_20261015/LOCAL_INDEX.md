# PhysGaussian 实验成果与恢复入口

2026-10-15 已按用户要求存档、完整回读核验并清理历史阶段文件。本目录只保留两份最终成果及本索引；项目工作日志和交接状态在上一级。

## 本机成果

- [最终实验总结](PhysGaussian_最终实验总结_20261015.md)：独立阅读版，配图和核验资料指向固定私有 GitHub 版本；访问需要仓库权限。
- [汇报资料包](PhysGaussian_最终实验总结_汇报资料包_20261015.zip)：原始七项离线包，369513 字节，SHA256 `15f0aaddc6ac1ad3897092b906e300e7bcb1f7b91e590d926ee73e59e1b8c5ac`。完整解压后阅读，包内文稿使用相对配图路径。

独立文稿仅调整引用方式并增加归档说明，实验正文与包内文稿相同；其 SHA256 为 `ec42d11a14c41c25e202f6af86dea08f7faa9b1856ce404a7cd03f33da0a6d70`。原配图核对回执对应包内旧版文稿，独立版身份以新归档回执为准。

## GitHub 存档

- [最终总结和汇报资料 Release](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/releases/tag/physgaussian-final-summary-20261015)：英文附件名分别为 `PhysGaussian_final_experiment_summary_20261015.md`、`PhysGaussian_final_briefing_package_20261015.zip`。
- [固定版本 Git 文稿、配图、来源与历史资料](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/tree/9329c000117540fe77f788cea393f3ed9c3a6d38/PhysGaussianPrep/results/final_summary_20261015)。
- [上传和全量回读核验回执](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/blob/2a31e0cbded70f047d0703e702d0be842c20c1b2/PhysGaussianPrep/results/final_summary_20261015/VERIFICATION.json)：Git commit/tree/blob、Release 附件散列和全部 ZIP 成员均核对通过；回执中的清理状态是删除前历史快照。

Release 附件 `PhysGaussian_local_stage_archive_20261015.zip` 保存清理前 68 个非缓存文件，33376310 字节，SHA256 `f992e9e20c7161f9744f5a45d24017b2790f6b8fe2c80ffcbb5b392a77b10e61`。旧阶段报告、统计、工具、回执、恢复包和散图均可从中恢复到新的空目录；按 `LOCAL_MANIFEST.json` 核对，不覆盖当前独立版文稿。一个可重建 Python 字节码缓存未保留。

## 原始实验数据

[此前全量云端数据 Release](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/releases/tag/physgaussian-cloud-preservation-20261015) 不受本次清理影响：9466 文件，9 卷压缩载荷，含模型、源码、NPZ、冻结输入与完整结果。恢复方法和精确环境资料均在该 Release；普通 git clone 不包含附件。旧实例已由用户释放，不重连。

本次不提交本机清理产生的删除状态，不改变其他复现项目。需要继续实验时从 GitHub 恢复，不在本机保留重复阶段副本。
