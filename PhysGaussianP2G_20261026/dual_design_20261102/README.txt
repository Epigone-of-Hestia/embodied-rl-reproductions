MPM双设计任务 / 2026-11-02 / 实验原型资料

最终设计身份
A = rtl/cache_backend.v MODE=1 + node_cache_victim.v，64槽同步主缓存+2槽victim。
强基线 = cache_backend MODE=0 LINES=64。容量对照 = MODE=0 LINES=128。
B = rtl/window_script_backend.v；54包（两粒）原ID连续窗口、节点原序引用链、活动节点列表、grid/header提交后window_done释放上下文。独立于A，不含A缓存。
共同边界为预生成P2G包→FP32网格更新→外存请求。不是已集成完整旧P2G前端/DDR/主机的板卡系统。

旧设计不要误用
rtl/script_backend.v、server_model.py中的scripted、RTL结果/SIM_RESULTS.json中MODE2、PPA.json中B_script是“全部输入收齐再执行”的初版。与固定双上下文存在3粒死锁反例，不是最终B。
文档/01、02、03以及write_stage123.py为前期草稿，最终描述以文档/04_SPEC.txt v0.3、最终事实.json和展示报告为准。04_SPEC_全收齐负例.txt是历史规格。
check_lifetime.py记录CPU协议反例与窗口修复模型；随后实际window RTL/Quartus补齐修复，不以CPU模型代替RTL。

执行顺序与证据
1 参考资料：文档/参考资料笔记.json、原文提取、原文下载核验；另见papers/。原文官网地址在笔记内。有限检索不能证明B全球首创。
2 五问与设计：最终展示报告算法章节 + SPEC。只改硬件，不改核函数、物理、时间步或FP32求和序。
3 步骤4服务器模型：先server_model.py（48次），后server_window_model.py（24次）；最终A24次+窗口B24次为48次正式对照。云端结果两份JSON/日志/部署SHA回执。
4 步骤5硬件：run_rtl.py（48配置×2轮，含旧B）；run_window_rtl.py（12修正版B配置×2轮）；最终有效48配置×2轮。run_edge_tests.py旧6项，run_window_edges.py新B5项；最终A随机压力1+新B5=6项。
5 Quartus：run_quartus.py初4配置，run_window_quartus.py补最终B，最终对照baseline/A_victim2/capacity128/B_window。PPA_B_WINDOW.json替代旧B_script，不替换其原始文件。
6 summarize.py独立重读数据，核对包/节点/读写字节/来源SHA，输出文档/最终事实.json；build_report.py与build_slides.mjs读取该事实源。

复跑环境
服务器模型：Python3.8.10+NumPy1.24.2实际跑过；没有调用GPU，不要把其墙钟作为GPU测速。server脚本输入为inputs/两份冻结hex。模型每读/写200拍、FP加18拍、50MHz；共同前端26211拍/粒来自旧小样本校准，均明确建模假设。
本机硬件：Python3.12+NumPy、D:/iverilog/bin/iverilog.exe和vvp.exe；Quartus20.1.0 Lite D:/Quartus/quartus/bin64/quartus_sh.exe。目标EP4CE115F29C7、seed1、50MHz、BALANCED、虚拟引脚。原始rpt/summary/qsf/sdc/tcl留存。
先在一个新的工作副本复跑，不覆盖已有证据。复制rtl/vendor/inputs及Python脚本到新目录；执行run_rtl.py生成sim向量/原始回归，再run_window_rtl.py；执行两组edge脚本；执行run_quartus.py再run_window_quartus.py。模型原始输出也复制到对应云端结果目录，最后summarize.py。
脚本通过检查过的SUBST映射避免中文路径工具故障：run_rtl V、window RTL X、Quartus T、原边界W、新边界Y；若被别的聊天占用会拒绝，不擅自解除。可在脚本中改成空闲盘符；所有引用必须同步改，不能删别人映射。
当前run_rtl支持相同SHA下续跑；要完整重新执行请用新工作副本，不带旧RTL结果。run_window同理。读取归档成功不自动执行SSH部署或租机。deploy_ssh只为既有指定服务器交互登录，不保存密码；远端MODEL_STARTED防重复，源码变更须另选任务身份，禁止覆盖运行中源码。

结果解释
全部最终有限合成用例逐节点FP32一致，四配置Quartus Setup/Hold为正。A/B在本轮P2G模型均无系统净加速；A仅微型别名压力用例局部获益。B“完全区别任何已有方案”未证，验收不通过。
未完成真实DDR/主机接口、旧前端完整集成、门级延迟仿真、真实功耗、完整PhysGaussian长轨迹/应力-C 0.001。性能模型不是GPU实测，后端PPA不是全核PPA。

归档排除
不包含账号token/SSH密码、原始账户实例响应、node_modules依赖目录、Quartus db/incremental_db和VVP可再生二进制。依赖使用用户本机安装和Codex bundled runtime；不把缓存符号链接当作已打包依赖。
本轮租机不确定交易只保存脱敏回执，不能因为没在本机保留原目录就重新租同任务。最终实例由用户明确提供并核对2080Ti/57091；本轮无关机/释放动作。
