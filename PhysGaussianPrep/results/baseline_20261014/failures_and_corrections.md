# 本阶段失败与修正记录

## Windows沙箱CPU验证

初次本机验证遇到MSYS创建命名对象拒绝，以及沙箱默认TEMP目录清理拒绝。没有据此改动算法。获准的非沙箱验证使用任务runtime/cpu-temp目录；Python AST、两份Bash语法与24项CPU测试均通过。服务器Python3.9的24项测试也通过。

## Warp与Torch跨流依赖

初版组合插桩在MPM后同步，但cov/R导出还会启动额外Warp kernel。Profiler记录Torch流0与Warp非零流；初版候选没有在导出后显式等待，不能把短时误差通过当作依赖正确的证明。

修正：在导出rot后、Torch读取cov/R前加入同步；原始与候选均采用相同帧/跨流边界。baseline-2080ti-002的15个进程、profile-2080ti-002与long-2080ti-002重新运行并通过。最终组合结论只引用修正版。baseline-2080ti-001的A不渲染，B计时钩子在复用输入前已同步，因此其A/B数据继续有效。

## 证据导出版本接口

第一次export_benchmark_evidence.py在完成大部分复制后访问wp.__version__，Warp0.10.1没有该属性，抛出AttributeError。该次打包不是完整导出，不用于归档。

修正为importlib.metadata.version('warp-lang')，并增加--resume：拒绝导出目标symlink、拒绝覆盖不同已有证据。重试出现“Exported reviewed evidence”，输出完整诊断源码证据；最终TGZ SHA256为243f85378a36fd289efcedad969329d28b4b2f6aaed1fd1a4551f7fa6bdff410，本机传输核验一致。

原始快照不入Git；身份SHA256和误差指标已导出。云端GPU执行有54个独立进程记录，均退出0，其中含被替代的初版组合数据；不能将54都视为最终正式统计样本。
