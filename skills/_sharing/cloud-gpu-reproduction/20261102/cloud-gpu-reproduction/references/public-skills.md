# 公开AutoDL skills调研

2026-10-26以GitHub代码`autodl filename:SKILL.md`、仓库关键词和公开网页检索。不是全站穷尽。以下已读原始SKILL及列明参考/关键代码；没有安装执行或验证其付费操作。

| 项目 | 适合什么 | 已读后确认的边界 |
| --- | --- | --- |
| [konglingyi11/autodl-skills](https://github.com/konglingyi11/autodl-skills) | **普通容器**主机查询、创建、同区克隆、镜像 | 子账号HTTP登录；创建/迁移有指纹预览、单次提交与回执。作者明确新增付费流程只有离线契约测试、未验证登录后的实机创建。克隆/存镜像要求源已关机；不实现跨实例文件复制。 |
| [grenbel/autodl-autogpu](https://github.com/grenbel/autodl-autogpu) | 普通实例控制台开机、等卡、预算、SSH任务 | 网页开机+SSH ctl，含自动关机、定时和克隆接管。**不能照搬到禁止关机的项目**；浏览器能否执行其页面脚本另行核对。 |
| [cyicz123/autodl-skills](https://github.com/cyicz123/autodl-skills) | Pro、私有云弹性部署、库存排队、rclone增量同步 | queue-submit属于弹性部署，不是普通市场通用抢卡器。sync是文档驱动，没有`autodl.mjs sync`子命令。 |
| [wuzihuang/AUTODL-PLUGIN](https://github.com/wuzihuang/AUTODL-PLUGIN) | Codex skill+MCP的Pro/弹性API与运维知识 | README称26个typed tools；已读SKILL及HTTP client，不能因此说本环境已连接MCP或这些工具已实测。 |
| [academic-skills/autodl-training](https://github.com/ooooooomg/academic-skills/tree/main/autodl-training) | SSH部署、分片传输、nohup编排、监控、评估 | 已读SKILL及orchestrator。样例偏教师/学生训练和分割数据，MPM要换任务与指标；文件数/大小就绪判断不能替代SHA。微信通知不是必需项，发送仍需授权。 |
| [wochenlong/Cloud-All-in-one](https://github.com/wochenlong/Cloud-All-in-one) | AutoDL路径、镜像profile、网络及训练层交接 | 已读autodl-common和cloud-training；后者含应用实例/未来脚本示例，不统称成熟一键实现，不采用其默认训练后关机。 |
| [Yulivu/debuffer-skills/autodl-hpc](https://github.com/Yulivu/debuffer-skills/tree/main/skills/autodl-hpc) | 科研preflight、smoke、pilot、正式协议 | 引用仓库library/shared-references，只拷单一SKILL不完整；其默认准备命令/逐阶段许可不取消用户已有执行授权。 |

## 学习后怎么采用

先分产品：普通容器研究第一项；浏览器能力适配时研究第二项；Pro/私有云研究第三、第四项。文件和算法工作流可独立借鉴，无需安装整包、变更账户或重做当前服务器。

不直接采用外部文档中的自动关机、把密码放进`rclone obscure`命令参数、关闭主机密钥校验、打印完整HTTP响应等建议。保留受控凭据和身份验证；rclone默认copy，sync的删除语义须单独匹配授权。

现成方案已有大量运维能力。本skill只补充需求证据、普通市场防重复交易经验、直接云端到GitHub备份核验、科学复现验收与交接，不复制另一套Pro客户端。

## 本次核对版本/范围

- konglingyi11：`a28e4714bf92393f1c1bc2adefade9ddb3a09e54`，SKILL、create-and-migrate、http-api、instance脚本。
- grenbel：`5cd650f72fea3793357b15e3e8618cb10fc41d83`，SKILL、ctl的身份/不确定结果处理、目录结构。
- cyicz123：`e59a791e2ae9d449ab41459777352c5fd53ca593`，SKILL、sync-reference、队列及测试结构。
- wuzihuang：`53585287bfc9699d2c824a0c84c6128628f147c8`，SKILL、README、autodl-client。
- ooooooomg：`b599e8b9d543e9439963dd48cd26ec57b86532b6`，autodl-training/SKILL和orchestrator。
- wochenlong：`80337e379b9f2c5e7b98b13d8d0f1a2f4bed6b2f`，两个上述SKILL。
- Yulivu：`4dcd7cff2976b16864d991759c95ca82cf42f276`，autodl-hpc/SKILL。

这些是检查时仓库HEAD；仅归纳作者项目知识，不授予任何资源操作权限。接口变化须回到固定源码与当前官方证据核对。
