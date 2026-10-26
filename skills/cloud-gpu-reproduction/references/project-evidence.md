# 本项目经验

下述为PhysGaussian案例，不是其他算法的默认环境或授权。

本机论文工作区`复现与代码/AutoDL_单实例监控_20261026`和`PhysGaussian_P2G优化_20261026`保存普通市场监控、部署、输入和失败回执；不是跨账户通用API。先读最新README/状态，再复用；旧PID、镜像、费用和实例配置不能照搬。

历史入口：[PhysGaussianPrep固定归档](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/tree/dc28e1a0b505cc95e7cc0bec87b4516e053638e2/PhysGaussianPrep)。`scripts/setup_cloud.sh`、`preflight.py`、`run_cloud.py`是环境/功能入口；bootstrap含旧架构7.5。`scripts/archive_to_github.py`示范限定路径Git Data API发布/回读；`results/release_backup_20261015/cloud_release_backup.py`和`RESTORE.py`是分卷备份/恢复经验，均含个案路径/标签，不原样执行。

[历史完整Release](https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/releases/tag/physgaussian-cloud-preservation-20261015)曾上传核验9466文件/9卷；不代表新实例完整恢复。

2026-10-26 RTX3080Ti/CC8.6环境：Python3.9.25、Torch2.0.0+cu118、vision0.15.1+cu118、Warp0.10.1、Taichi1.5.0、NumPy1.24.1、nvcc11.8.89；实际sm86、50工程测试及官方三帧通过。17万余粒子/50³/400子步是ficus场景参数。

N15-3080Ti-20261026-v2由5条125帧轨迹在第1/65/125帧P2G入口捕获，每份22数组/19参数，15份均有文件/字段SHA与有限性复验。0预热/1回放只用于生成校验；不是旧2080Ti H15，也不是正式20/100微基准。

S1/G1尚未实现或正式比较。三帧pilot仅每版本1进程×2测量帧，不引用速度比；旧分析器文字固定20帧须以本次参数纠正。应力/C门槛需B0重复预实验，不能用历史波动放宽。

已踩过的坑：

- 错误初始化让实例关机并丢失GPU，之后删除该接口许可；未观察running不能授权重置。
- SSH重置后重连证实nohup已完成；不可达不等于关机。
- 全量备份未恢复，部分分卷与Range失败保留断点，不冒称成功。
- Windows源码pin仅统一CRLF/LF，不跳过其余检查；散列结构化回读，不手抄终端折行。
- 备份缺空Git refs等目录，补齐必需结构再核对提交；Git查询会刷新index，不能把它当不可变科学文件。

遵守项目当前用户要求：长期资料D盘、skill安装属`.codex`应用配置；大文件不落本机、共享文档用官网链接等后续明确指令优先于旧交接文件。
