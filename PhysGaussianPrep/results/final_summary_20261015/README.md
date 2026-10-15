# PhysGaussian 最终实验总结与组内汇报资料

本归档汇总已训练 ficus 的 PhysGaussian 前向复现、开销分解、质量验证和后续优化路线，不代表已完成新算子、FPGA 或其他硬件加速。

## 阅读与分享

- `PhysGaussian_最终实验总结_20261015.md`：独立阅读版，配图和算术资料指向本私有仓库的固定版本；实验正文与离线版一致。
- `PhysGaussian_最终实验总结_汇报资料包_20261015.zip`：原始七项离线资料包，包含使用相对路径的总结、三张配图、计算来源、核对回执及绘图代码。下载并完整解压后阅读，不要只从 ZIP 中单独拖出文稿。
- 固定版本来源和配图保存在本目录及 `local_stage_archive/`；`LOCAL_MANIFEST.json` 保存清理前文件身份。原三份阶段报告不修改，后续查证可从这里或既有实验固定版本读取。

配图目录的原 `核对回执.json` 对应离线包内文稿；独立版因引用形式变化而产生的新 SHA256 以 `VERIFICATION.json` 为准，不把历史回执冒称为独立版散列。

Release 下载入口：[最终总结与资料包](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/releases/tag/physgaussian-final-summary-20261015)。私有仓库访问需要权限。

GitHub 会改写中文附件名，因此 Release 使用英文名：`PhysGaussian_final_experiment_summary_20261015.md`、`PhysGaussian_final_briefing_package_20261015.zip` 和 `PhysGaussian_local_stage_archive_20261015.zip`。Git 文件及本机成果保留中文名；核验回执同时记录两种名称。

## 本机清理前历史资料

Release 附件 `PhysGaussian_本机阶段资料存档_20261015.zip` 保存本机“复现与代码”目录清理前的 68 个非缓存文件，包括三份阶段报告、旧恢复包、统计、工具、回执和配图。它不是新增 GPU 实验，也不是此前约 8.76 GB 的全量云端数据载荷。另有一个可重建的 Python 字节码缓存列在清单中，但不保存。

此 ZIP 已在本机创建时逐文件核对；上传后还会全量回读到内存，对压缩包 SHA256、完整成员集合及每个成员的大小和 SHA256 复核。只有 `VERIFICATION.json` 核验通过并发布 Release 后才允许清理。

恢复本机历史阶段资料时，先按 `VERIFICATION.json` 核对附件散列，再将该 ZIP 解压到新的空目录，对照 `LOCAL_MANIFEST.json` 的 68 个 `archive_before_cleanup` 项逐一检查。不要覆盖现有最终文稿；历史资料包包含使用相对配图路径的旧版文稿，独立版只调整引用方式并添加使用说明。

`CLEANUP.json` 若存在，表示本机清理后观察结果；清理前核验回执中的 `NOT_YET_DONE` 是刻意保留的历史状态，不作为最终状态。

## 原始实验数据与恢复

模型、源码、NPZ、冻结输入与完整实验结果仍由此前的[云端全量保全 Release](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/releases/tag/physgaussian-cloud-preservation-20261015)保存。它的 9 卷载荷和核验记录不受本次操作影响；普通 `git clone` 不包含 Release 附件。恢复新 GPU 环境仍须遵守此前的版本、重编译、预检和试跑要求。

本次只更新 `PhysGaussianPrep/results/final_summary_20261015/`，保留其他 Git 路径，不 force push，不提交此前本机清理形成的删除状态，不重新连接用户已释放的旧实例。
