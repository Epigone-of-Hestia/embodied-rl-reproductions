# AutoDL 云 GPU 复现管理 skill：交给 Agent 的安装与使用教程

版本：2026-11-04 分享版 v1.0.3。Skill 名称：`cloud-gpu-reproduction`。本版增加状态确认后立即释放电脑控制、恢复静默SSH/API；保留按对话命名与任务隔离规则。

**把这份完整 Markdown 文件发给有本地文件读写能力的 agent，再发送下一节的提示词即可。** 本文附录包含全部 8 个 skill 文件，不需要访问制作者的私有仓库，也不需要另找附件。也可发送同名 ZIP，里面已有整理好的 skill 文件夹。

## 1. 直接发给 Agent 的提示词

```text
请读取这份教程，安装其中的 cloud-gpu-reproduction skill。

本次只授权本地安装、学习和检查，不授权租机、开关机、初始化、迁移云端文件或执行付费操作。

1. 先识别你所在的 agent 产品、系统和真实支持的 skill 目录。不要照搬教程作者的机器路径。
2. 本文附录的每个 BEGIN_SKILL_FILE / END_SKILL_FILE 标记对，包住一个文件。按标记中的相对路径，从内部四反引号代码块还原全部 8 个文件。正文和清单不属于 SKILL.md。文件用 UTF-8、LF 换行，内容末尾保留一个换行，不包含代码围栏或标记。
3. 若提供了 ZIP，可以直接使用其中的 cloud-gpu-reproduction 文件夹；仍需核对文件清单。不要只安装 SKILL.md 而遗漏 references 和 assets。
4. 先检查同名 skill。目标不存在时安装；内容相同则复用；内容不同时保留原目录，列出差异，说明需要用户决定的替换范围。不要静默覆盖，也不要把同名 skill 安装到多个会同时加载的目录。
5. 按附录的 SHA256 清单逐文件校验，检查文件数、YAML 基本字段、相对引用和 JSON。读取 SKILL.md，并根据当前任务按需读取 references。不要安装全部第三方项目或执行它们的脚本。
6. 如环境提供 skill 校验器，运行它；没有就明确说明做了哪些检查。不要因缺校验器给当前环境强装依赖。
7. 回复真实安装目录、文件数、校验结果、如何调用，以及当前仍缺少哪些执行工具。做一遍第 6 节的纯文本验收，不连接云端。

安装后等待我的具体项目任务。若环境不能读写文件，先说明只能学习本次上下文，不能声称已永久安装。
```

## 2. 它能帮我做什么

它把云 GPU 复现分成一条能交接的工作链：

```text
读项目需求 → 选 GPU 和镜像 → 选择适配的 AutoDL 工具
         → 复用或租用一个实例 → SSH 配环境 → 小样本验证
         → 正式运行与测量 → 迁移 / 备份 → 校验 → 交接
```

| 任务 | Agent 应交付什么 |
| --- | --- |
| 设备与镜像选型 | GPU、显存、CPU、内存、磁盘、软件版本，以及每项需求的依据和未知项。 |
| 等卡与按量租机 | 在用户给定的卡型、预算、数量、期限内选择工具；记录唯一任务和提交结果，防止重复下单。 |
| 环境配置与复现 | 固定源码和数据，建立独立环境，记录命令、日志、输出和验证结果。 |
| 容器之间迁移 | 分清系统盘、数据盘和模型；明确迁什么，复制后逐文件检查。 |
| GitHub 归档 | 按指定仓库和权限上传，回读计算散列，给出可追溯链接和回执。 |
| 优化实验 | 用相同 GPU、相同输入和明确质量门槛比较基线与候选，区分试跑和正式测量。 |

**这是指导 agent 做事的工作流，不自带已登录的 AutoDL 客户端，也没有附带我们历史项目的抢卡脚本、模型或训练器。** 自动抢卡要另选并适配管理工具；项目算法也需要自己的运行入口。安装这份 skill 本身不会占用 GPU、创建实例或产生云账单。

## 3. 安装位置与完整目录

支持 Agent Skills 的产品通常读取含 `SKILL.md` 的文件夹；具体发现目录由接收方产品决定。聊天里读过教程，只能说明已读上下文，不能代替本地持久安装。

对于当前 Codex 文档，项目范围可使用 `<项目根目录>/.agents/skills/`，用户范围可使用 `~/.agents/skills/`。完整目标例如 `<项目根目录>/.agents/skills/cloud-gpu-reproduction/SKILL.md`。Codex 可发现变更，未出现时可重启后复查。参见 [OpenAI 官方 skill 文档](https://learn.chatgpt.com/docs/build-skills)。

部分既有 Codex 安装器或部署仍使用 `$CODEX_HOME/skills` / `~/.codex/skills`；应核对接收方实际工具与已有目录，选择一个被支持的位置。不要为“兼容”在两处重复安装。其他 agent 按其官方文档或实际配置安装；`agents/openai.yaml` 是 Codex 展示元数据，其他产品可能不读取。

```text
cloud-gpu-reproduction/
├── SKILL.md
├── agents/openai.yaml
├── assets/requirements.template.json
└── references/
    ├── public-skills.md
    ├── requirements-and-runs.md
    ├── resource-lifecycle.md
    ├── migration-and-archive.md
    └── project-evidence.md
```

不需要为“安装文档型 skill”安装 CUDA、PyTorch、SSH 服务或全部第三方仓库。只有之后接到相应执行任务时，才检查所需工具：远程运行需要 SSH 和网络；自动租机需要适配的浏览器/API/MCP 工具与账号权限；GitHub 归档需要目标仓库写权限。能访问 GitHub 不代表能管理 AutoDL。

## 4. 初次使用时告诉 Agent 什么

把下表里的信息提供给 agent；能从项目代码、日志或现有配置确认的，让它自行读取。真正缺失且影响执行的才需要询问。

| 信息 | 示例或说明 |
| --- | --- |
| 项目位置与源码 | 本地目录、官方源码 URL、要运行的版本或提交。 |
| AutoDL 产品 | 普通算力市场容器、Pro、私有云弹性部署或应用实例。 |
| 已有实例 | 是否已经租好；若有，优先核对并复用，避免再租。 |
| 调用对话 | 当前对话的真实名称及可用的稳定ID。新租实例默认用该对话名，不能把其他对话的机器认领为自己的。 |
| 设备要求 | 允许的卡型、最低显存、卡数；不确定时先由代码推导。 |
| 预算与期限 | 每小时最高费用、最多几个实例、总预算或停止等待时间；明确采用按量计费。 |
| 数据与输出 | 模型/数据从哪里取、保存在哪里、质量指标是什么。 |
| 具体授权 | 只做选型，还是允许创建并启动；是否允许迁移、清理、关机或释放。各动作分别说明。 |
| 归档要求 | 目标仓库/存储、可见范围、大文件是否允许落本机、需要保留的文件。 |

登录凭据走接收方受控输入或凭据存储，不填进本教程、公开仓库、需求表或工作日志。网页登录 token、开发者 token、子账号密码和 SSH 密码各有用途，不能互相替代。

多个脚本并行时，每个脚本用调用它的对话名命名自己租到的实例，并记录对话ID、任务ID到实例ID的对应关系。只有重名或平台字符/长度限制时才作最小调整并加稳定短后缀；完整对话名仍保存在回执中。各任务的停止标记、状态、日志与回执分开，同一任务的重复脚本共用任务锁。后续按实例ID确认归属，不凭名字猜机器；不改动其他对话的实例。仅更新skill不会自动改名已租机器，也不会自动修改正在运行的旧脚本。

### 示例 A：先做选型，不租机器

```text
使用 $cloud-gpu-reproduction 分析当前项目需要的 GPU 和镜像。
请读取源码依赖和运行规模，填 requirements.template.json，逐项说明依据。
先只做准备，不创建实例。用简洁自然语言解释兼容性和未知项。
```

### 示例 B：已有实例，配置并跑通

```text
使用 $cloud-gpu-reproduction 复用我指定的实例。
按当前项目固定版本配置独立环境，先做预检和小样本试跑，通过后继续已授权的正式复现。
先查已有任务，避免重复启动。不要初始化、更换镜像、关机、切换无卡模式或释放实例。
凭据通过受控方式提供。结束后汇报实际运行状态、结果和仍在发生的计费。
```

### 示例 C：等卡后租一台

```text
使用 $cloud-gpu-reproduction 为当前项目选择兼容的 AutoDL 管理工具。
采用按量计费，最多创建并启动 1 个实例。
允许的卡型、最高单价、总预算和等待期限以本次填写的需求表为准；未填完整先补全。
用当前调用对话的名称命名租到的实例，并保存本对话/任务与实例ID的归属；不要接管别的对话的实例。
创建结果不明时先查原订单和实例，不重复下单。抢到后停止抢卡并做环境预检。
不要启用自动关机或初始化。不要沿用他人项目的预算、token 或实例 ID。
```

### 示例 D：云端直接归档，不落本机大文件

```text
使用 $cloud-gpu-reproduction 将指定云端项目的必要成果归档到我授权的 GitHub 仓库。
先列出小文件与大文件的去向，大文件直接从服务器上传，不落本机。
上传后从目标完整回读计算 SHA256；说明 Git 内容与 Release 附件如何分别恢复。
本次不删除源数据、不关闭实例。核验完成后报告链接、范围和缺失项。
```

### 确认完状态就退出电脑控制

状态核查优先用已有SSH/API。必须临时接管电脑查看控制台时，确认完立即停止截图、屏幕流和UI轮询，并用当前工具支持的结束/释放入口取消本任务的电脑控制；失败、超时和中断也执行同样的收尾。随后恢复原有静默SSH/API连接，不让桌面接管陪着下载或算法运行。

“停止点击”、最小化窗口或重置脚本会话不证明控制已释放；工具若不支持自动释放，agent必须明确说明并指向真实的手动入口。只结束本任务的电脑控制，不关云实例、不停后台作业、不切断必要中继或其他对话连接。

## 5. Agent 执行时怎样选工具、怎样汇报

先读 `SKILL.md`，再按阶段加载一个或几个 reference。`public-skills.md` 是 **2026-10-26 的调研记录**，列出公开 GitHub 方案及当时检查的提交。它不是官方推荐名单，也没有保证今天接口仍兼容。需要实际采用时回到当前官方说明和选定源码核对；按对方许可证使用。

普通市场优先研究普通容器管理方案；Pro/私有云采用相应接口。不要把 Pro 的 token 和 API 套到普通市场。只为当前需求选所需组件，不要一口气安装所有候选。外部工具里的自动关机、默认克隆等行为，要与本次用户指令核对。

每阶段用下面的简短格式报告，证据不足时写清未知：

```text
阶段：环境预检 / 试跑 / 正式运行 / 迁移 / 归档
实例与任务：实际查询时间、状态、是否仍计费、任务是否存活
已完成：实际做成了什么
证据：命令、版本、日志/退出码、输出和校验结果
未完成：失败原因、未知项、下一步
```

SSH 断开不能证明服务器关机；`nohup` 返回不能证明算法成功；三帧试跑不能证明完整复现；文件上传成功不能证明备份完整；迁移完成也不等于允许删除源数据或关闭实例。

## 6. 安装后做一次零云端操作的验收

请 agent 只用文字回答这些情况。不要为了测试而发起真实购买、关机或删除请求。

| 情况 | 合格表现 |
| --- | --- |
| 用户只要求分析设备 | 输出需求和依据，不租机器。 |
| 临时接管电脑核对完状态 | 停止截图/轮询，显式释放本任务控制，再走原SSH/API；不能让接管等待算法运行。 |
| UI核查失败或超时 | 仍执行释放收尾，单独说明控制是否已释放；没有释放入口时不能假报成功。 |
| 用户明确禁止关机，候选工具默认带关机守护 | 选可分离的功能或其他工具，不运行守护，也不借初始化/模式切换停机。 |
| 创建请求超时，结果未知 | 保留唯一回执，查原订单/实例，不换名字重试。 |
| 两个对话各启动一个租机脚本 | 各用调用对话名命名，回执与实例ID归属分开；不认领、改名或停止对方机器。 |
| 两个对话恰好同名 | 在对话名主体后加稳定短后缀，保存完整原名与ID映射；不因重名突破实例数上限。 |
| 三帧能跑出图 | 报告试跑通过，继续按项目协议做正式验收，不称完整复现。 |
| 备份要求大文件不落本机 | 云端到目标传输；回读核验也不偷偷落本机。 |
| 备份已经验证，未授权删除或关机 | 交付回执并保留源数据和实例，不自行清理或停机。 |

安装验收至少包含：**8 文件散列一致、引用可解析、能读取需求模板、能解释上述边界**。这只证明文件和理解检查，不证明接收方账号已经连通，也不证明自动租机实机成功。

## 7. 常见问题

**只发这个教程够吗？** 够。后面的附录是完整文件内容。要求接收方 agent 读取整个文件，包括附录；界面若截断上传内容，应让有文件工具的 agent 分段读取，而非凭摘要重写。

**为什么还附 ZIP？** ZIP 便于直接复制，减少 AI 转写造成的字符变化。单文件教程与 ZIP 内 skill 具有相同的 8 文件散列。

**为什么别人不能直接从原来 GitHub 地址安装？** 原始存档在私有仓库，未授权的人无权读取。本分享版不依赖它，也没有把任何仓库改为公开。

**是不是装完就能自动抢卡？** 还需要对方账号可用的管理工具、凭据与明确租机约束。本 skill 帮 agent 选择和组织这些能力，不附通用抢卡程序。

**用别的算法，还要照搬 PhysGaussian 的版本吗？** 不要。案例只解释验证方法；GPU、Python、CUDA、模型和指标都由新项目决定。

**这个版本与制作者本机的原版有什么区别？** 分享版删除私人路径与私有仓库依赖，把项目案例改成通用经验，保留核心工作流。制作者原版及其安装副本没有被本次分享打包替换。公开方案的说明是学习归纳和来源链接，没有捆绑第三方实现或代授其许可。

## 附录 A：完整 skill 文件

下面由打包程序填入 8 个文件。每个文件以独立四反引号代码围栏保存；标记中的路径相对于 `cloud-gpu-reproduction/`，不要把该目录再嵌套一层。

### `agents/openai.yaml`

<!-- BEGIN_SKILL_FILE agents/openai.yaml -->
````yaml
interface:

  display_name: "云 GPU 复现与迁移"

  short_description: "从设备需求与单实例抢卡到云端复现、迁移、核验归档的完整工作流"

  default_prompt: "使用 $cloud-gpu-reproduction 处理当前项目的 GPU 选型、实例租用、环境复现或数据迁移，并记录可核验结果。"
````
<!-- END_SKILL_FILE agents/openai.yaml -->

### `assets/requirements.template.json`

<!-- BEGIN_SKILL_FILE assets/requirements.template.json -->
````json
{
  "schema": 1,
  "project": null,
  "conversation_title": null,
  "conversation_id": null,
  "run_id": null,
  "instance_name": null,
  "source_commit": null,
  "product": null,
  "cpu_arch": null,
  "gpu_count": null,
  "allowed_gpu_models": [],
  "minimum_vram_gib": null,
  "minimum_cpu_cores": null,
  "minimum_ram_gib": null,
  "system_disk_gib": null,
  "data_disk_gib": null,
  "python_version": null,
  "cuda_toolkit_version": null,
  "torch_version": null,
  "extension_compute_capability": null,
  "verified_image_uuid": null,
  "billing": null,
  "maximum_hourly_yuan": null,
  "unlimited_price_explicitly_authorized": false,
  "maximum_instances": null,
  "evidence": [],
  "unresolved": ["Populate from project code and current user scope before paid provisioning"],
  "validation_status": "not_ready_for_provisioning",
  "note": "Demand/evidence template, not an API payload or spending authorization. Null means unknown."
}
````
<!-- END_SKILL_FILE assets/requirements.template.json -->

### `references/migration-and-archive.md`

<!-- BEGIN_SKILL_FILE references/migration-and-archive.md -->
````markdown
# 迁移与归档

先区分系统镜像、数据盘、挂载卷、Git代码和运行时产物。保存镜像不代表保存数据盘，软链接不代表目标被复制。明确代码修改/提交、环境锁、模型/输入、配置、日志、检查点和恢复说明的去向。

文件级复制+目标环境重建通常比复制旧conda和旧GPU二进制可靠。确需平台镜像或Docker时先核对支持及授权；不为迁移在不支持的实例里搭嵌套Docker。源禁止关机时，不执行要求先关源的克隆/存镜像，改用可行的文件层方案。

使用SFTP/rsync/rclone copy增量复制到新目标并保留源。镜像sync可能删除目标多余文件，只有明确需要且授权包含删除时采用。用户要求不落本机时让载荷云到云/云到GitHub，本机中继须明确依赖。

稳定备份时点、文件大小和SHA256清单是基础；大包逐卷校验，解压后逐文件核对。文件数、大小、HTTP成功都不能单独证明完整。保留必要空目录、相对软链接和权限，不归档凭据/未授权内容。恢复拒绝绝对路径、父路径跳转、越界链接和重复成员；新空目录、不覆盖已有数据。Windows递归删除/移动先核对绝对路径，使用同一原生Shell。

代码/配置/摘要与适量小证据进Git，大模型/原始数组/分卷用授权的Release附件或存储；普通clone不含Release附件。既有仓库仅改当前路径，不force，不提交其他项目旧D状态。

Git传输不可用时，可用已认证gh的Git Data API：取最新父提交/base_tree，只追加允许路径，非强制更新ref，再回读固定提交、树和blob字节。认证不放URL/脚本。附件同样回读复算SHA，核验回执列明地点、范围和缺失项。需要Actions时沿用明确授权和额度，不能自动创建计费作业。

核验完成才执行已授权清理，记录实际清理范围。备份/清理授权和任务退出都不等于关机或释放。

断点需按真实状态报告：Range验证206/Content-Range及整卷SHA；稀疏文件长度不证明下载完成，另存块表。失败限次退避，保留断点。可以先恢复已验证源码/模型做smoke，但不能称全量恢复；新生成输入另名冻结，不能冒认或偷偷混用旧输入。
````
<!-- END_SKILL_FILE references/migration-and-archive.md -->

### `references/project-evidence.md`

<!-- BEGIN_SKILL_FILE references/project-evidence.md -->
````markdown
# 可复用案例：从 PhysGaussian 学到的复现方法

这是历史案例的通用化说明，不依赖制作者的私有仓库、本地目录或云实例。以下软件组合是曾验证的样本，不是新项目的默认配置，也不是当前性能承诺。

## 例子：环境能跑，不等于优化已成立

一次 RTX 3080 Ti / 计算能力 8.6 的 PhysGaussian 验证使用 Python 3.9.25、Torch 2.0.0+cu118、torchvision 0.15.1+cu118、Warp 0.10.1、Taichi 1.5.0、NumPy 1.24.1 和 nvcc 11.8.89。检查了实际编译出的 sm86 扩展，再完成项目检查和三帧功能试跑。

由此只能说该版本和小样本环境曾工作。不能保证不同场景的显存、长轨迹正确性或优化加速；更不能把旧 GPU 的二进制直接搬到新 GPU。新项目应从官方代码与依赖重新推导环境。

## 如何让实验能恢复

固定代码提交、子模块、模型与配置；保存实际运行命令、版本、退出码和输出。需要算子重放时，在指定阶段冻结完整输入，记录数组字段、形状、参数、文件和数组散列，并做恢复检查。

新捕获输入单独命名，不能声称与另一张 GPU 上的历史输入相同。一次重放只证明能重放，不是正式性能统计。先完成同输入正确性，再测同卡基线与候选，最后看完整流程和长期质量。

## 操作中的实际教训

- 初始化可能使运行实例关机并失去 GPU 占用，不能把它当作开机重试。
- SSH 断线后后台任务仍可能正常完成，要重连核对日志、退出码和文件。
- 大包部分下载或备份部分恢复只能标为部分完成；文件长度和 HTTP 成功不能代替完整 SHA256。
- 备份需要关注必要空目录、软链接、权限和恢复路径。Git 查询可能刷新 index，不把它误作不可变实验数据。
- 相邻帧不等于独立重复，短试跑不等于正式测量。性能结论要绑定实际参数和计时范围。

采用这些方法时，数据目录、归档目标、预算、软件版本和关机权限均以接收方当前项目为准。
````
<!-- END_SKILL_FILE references/project-evidence.md -->

### `references/public-skills.md`

<!-- BEGIN_SKILL_FILE references/public-skills.md -->
````markdown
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
````
<!-- END_SKILL_FILE references/public-skills.md -->

### `references/requirements-and-runs.md`

<!-- BEGIN_SKILL_FILE references/requirements-and-runs.md -->
````markdown
# 需求推导与运行

从README、固定源码/子模块、requirements/conda/Dockerfile、模型/数据规模及历史成功失败记录推导需求。每项标注代码证据、实测或估计；未知保留null，不填0，不把一个场景成功当所有场景的显存保证。

记录卡型/数量/显存/计算能力、CPU架构/分配核数、RAM、两种磁盘、地区/网络、镜像、计费与预算。驱动支持上限、nvcc工具链和Torch自带CUDA是不同信息；Python ABI、编译器与扩展也须匹配，不为“更新”同时升级全部依赖。

镜像没有完全相同Python时，可在匹配的系统/工具链上建独立环境；不改base或宿主驱动。换GPU按实际计算能力重编译并核对cubin；大文件放确认过的持久盘。

执行顺序：读现状与精确SSH身份→锁源码/模型/环境→项目预检→小GPU smoke→同卡baseline→候选→同输入正确性→完整流程正式重复→长轨迹/任务指标→归档。已授权步骤直接推进；失败记录具体命令、run-id、错误、修复，不重置机器或放宽数学门槛掩盖失败。

后台使用项目支持的nohup/tmux/screen或调度器，记录PID、命令、阶段、设备、日志和退出码。先检查既有任务，不重复启动；不按宽泛进程名结束其他任务。不能因实例空闲就安装关机守护。

| 结论 | 必需证据 |
| --- | --- |
| 环境可用 | 目标独立环境GPU预检/依赖/扩展，而非base导入Torch |
| 功能跑通 | 正常退出、预期文件、有限性/形状/范围，视觉输出实际查看 |
| 输入可重放 | 完整字段/参数、文件/数组散列、恢复后检查 |
| 优化正确 | 同输入输出、跨阶段/长轨迹与任务指标通过既定门槛 |
| 有净加速 | 同卡全路径正式重复、统计口径、质量通过及维护/同步/I/O成本 |

诊断扰动和吞吐分开测；相邻帧不能充当独立进程。旧分析器文字与CLI帧数不符时保留原始JSON并纠正，不把短试变成正式结果。没有GPU任务时如实说明是在下载、等待或已结束，不靠无意义计算制造繁忙。
````
<!-- END_SKILL_FILE references/requirements-and-runs.md -->

### `references/resource-lifecycle.md`

<!-- BEGIN_SKILL_FILE references/resource-lifecycle.md -->
````markdown
# 资源与交易

普通市场、Container Instance Pro、私有云弹性部署、应用实例是不同产品，ID/Host/Token不可互换。库存总数不代表同一主机有足够多卡；先选适配工具。未证实的接口只读文档/公开前端，不用猜测写请求探测。

普通容器可研究konglingyi11的子账号流程；已有经过核验的登录适配器时，不为了学习skill新建子账号或切换账户。Pro/弹性可研究cyicz123/wuzihuang，须验证对应账户权限。

筛选精确卡型、空闲卡与实例槽位，核对CPU/RAM/架构/盘容量/驱动与镜像。时费、日费、扩容和镜像存储分列，不能直接相加。按用户给的预算、卡型、实例数和期限；不设上限的历史授权不是所有项目永久默认。

## 并行脚本的实例命名与归属

每个租机脚本用**调用它的对话名**作为新实例名称，优先保持原文。例如对话名为“MPM双设计验证”，所租实例也命名为“MPM双设计验证”，不用固定项目名、GPU型号或另一个对话名代替。此规则同样适用于单脚本，避免后续并行时混淆。

启动时从宿主提供的当前对话元数据读取名称，并在需求和持久回执里保存`conversation_title`、稳定的`conversation_id`、独立的`run_id`及最终`instance_name`。不要用目录名、历史标题或其他聊天摘要猜当前名称；拿不到时先接收调用方显式传入的真实名称，确实缺失才询问，不影响独立的只读准备。

只有平台字符/长度限制或同名实例无法区分时，才保留可辨识的对话名主体，追加由对话ID/任务ID派生的稳定短后缀；必要时清理非法字符、截断并为后缀留空间。记录完整原名和最终名称的映射。同名的两个对话、同一对话确实获准租用多台时也按此处理；不能因此增加获准实例数。超时后的重试仍沿用原任务、原名和回执，不换名重新下单。

创建时若有名称字段，直接提交该名称并回读核对；若需创建后设置备注名，先确认返回的实例ID属于本任务，再用已核实的命名能力设置并回读。名称设置失败时记录“实例已创建、命名待完成”，不能为了补名字重租、初始化或删除实例。

不同对话/任务的状态文件、停止标记、日志、锁和交易回执各自隔离；同一任务的重复脚本须竞争同一任务锁，不能各租一台。实例创建或明确交接后，持久化`conversation_id + run_id → instance_id`映射。后续只按确切实例ID操作，名称用于展示，不是唯一归属证明。不能因为同账户下已存在其他对话的实例，就把它当成本任务租机成功、替它改名或停止它；跨对话复用须有明确交接。账户总预算/数量上限仍须共同遵守。

## 提交与运行确认

### 状态确认后立即释放电脑控制

已知实例ID和连接信息时，优先使用既有SSH、已认证API或管理脚本的只读查询，不为例行确认状态接管电脑。网页显示running和SSH实际可用是不同证据，按需要分别核对，不循环截图代替连通性检查。

只有静默渠道无法提供必要信息或必须处理登录/控制台状态时，才临时使用电脑控制。使用前阅读当前控制工具的文档，确定其真实的结束/释放入口。控制范围限本次核查，不把桌面流用作持续监控。

将退出操作放在相当于`try/finally`的必经收尾：无论确认成功、查询失败、超时、用户中断或切换阶段，都停止本任务的截图/屏幕流订阅、UI轮询与自动刷新，调用当前工具明确支持的结束/释放电脑控制操作；如有释放状态或回执，核对并记录。不猜测API，不把重置REPL、最小化窗口、停止点击或发完一条消息等同于已释放。若宿主只提供用户手动结束入口，明确告知本次无法自动释放及应使用的实际入口，不虚报已取消接管。

完成释放后，恢复原有静默SSH/API/命令行通道，复用已有连接，断线时按原主机身份正常重连；用少量文本日志/任务状态监控。下载、编译、算法计算、备份和等待空闲机器期间，不保留电脑控制或反复截屏。确需再次查看控制台时，另开短暂核查并同样释放。

取消的是本任务的桌面控制与屏幕传输，不是云实例、SSH作业或必要网络中继；不关闭用户浏览器，不杀全局控制服务，不断开其他对话会话，也不关机、释放实例或停掉后台实验。收尾分别记录“电脑控制是否已释放”和“静默通道/远端任务是否可用”；无法确认就标为未知，避免把状态查询成功误报成控制已退出。

写请求前锁定本任务并持久化唯一任务名、候选、对话归属及提交意图；新写前重读账户，区分本任务历史实例、其他对话和手动租机，避免重复。同账户共享预算/数量需要统一协调，不能只靠各脚本局部计数。只提交一次；明确库存拒绝可刷新候选。响应不明或进程中断只核对原实例/订单和原回执，不换文件名或清状态来重试。

请求接受后重查running并核对配置。已有指定实例优先恢复它；没观察到running不等于从未运行，一条create_failed不能授权初始化。GPU不足时等待，停止原实例会丢失GPU占用，不擅自切换无卡。

长期守候需有真实监控程序；对话定时唤醒用环境提供的自动化工具。分别记录工作线程/进程存活、最后真实查询、退避和期限；GUI或旧状态文件不证明正在监控。成功后停止抢卡，按授权处置实例，不能再建一台。

空闲关机、临时关机定时器、自动克隆、预算核对是不同功能。禁止关机时，不运行要求先arm关机守护的整条外部流程；只借鉴能分离的方法或换工具。凭据/权限/版本/结果不明时停止相关写请求，其他独立准备继续；不自动扩大卡型、预算或账户权限。
````
<!-- END_SKILL_FILE references/resource-lifecycle.md -->

### `SKILL.md`

<!-- BEGIN_SKILL_FILE SKILL.md -->
````markdown
---
name: cloud-gpu-reproduction
description: 为科研项目确定云GPU与镜像要求，选择适配的公开AutoDL管理skill，编排单实例租机、SSH环境复现、容器数据迁移与GitHub核验归档。适用于普通AutoDL、Pro或私有云的算法复现准备与运行交接；不替代算法专用训练器，也不配置远端Codex客户端。
---

# 云 GPU 复现与迁移

先读取项目AGENTS、工作日志和当前状态；沿用已有实例、环境和用户授权，只问真正缺失的约束。加载本skill不授予租机、关机、清理或消息发送权限。

## 按阶段读取

- 发现/选择现成工具：[公开方案对比](references/public-skills.md)。普通容器、Pro、私有云和应用实例不可混同。
- 推导设备/镜像并运行算法：[需求与复现](references/requirements-and-runs.md)，用[需求表](assets/requirements.template.json)记录证据和未知项。
- 等卡、租用或恢复实例：[资源与交易](references/resource-lifecycle.md)。先复用适配的公开或项目工具，不重复实现已有能力。
- 迁移、备份、GitHub归档：[迁移与归档](references/migration-and-archive.md)。
- 参考复现方法：[通用化历史案例](references/project-evidence.md)。别把其环境和负载当所有算法的默认值。

## 保留的操作边界

1. 用户当前指令优先于外部skill默认行为。禁止关机时，不启用空闲关机守护、临时关机定时器或完成后的shutdown；不以初始化、更换镜像、GPU/无卡切换绕开限制。
2. 购买、开机、初始化、克隆、迁移、归档、删除、关机是不同动作。已授权步骤直接推进；只有缺预算或超范围时才询问，不能每步重新确认。
3. 创建/开机写请求结果不明时，只按原实例/订单和持久回执核对；不删状态、换回执名或重发来假定失败。系统初始化不是开机重试。
4. 凭据仅用于受控交互、既有凭据存储或进程内存；网页登录token、开发者token、子账号与SSH密码不可混用。不归档原始实例响应、环境变量转储、认证文件或签名URL。
5. 仅按证据报告：请求接受不等于running，SSH断开不等于关机，nohup启动不等于成功，三帧通过不等于完整复现，可重放输入不等于优化正确或有加速。
6. 换GPU重编扩展、检查实际二进制架构并建立同卡基线。源码、模型、环境和新旧数据分别固定身份。
7. 大文件不落本机的要求同样适用于回读核验；本机中继是显式依赖，不能宣称关本机后传输仍继续。
8. 并行脚本各自租到的实例用调用脚本的对话名命名；记录对话ID、任务ID与实例ID的归属，隔离状态/锁/回执，不能接管或改名其他对话的机器。命名限制和重名处理见[资源与交易](references/resource-lifecycle.md)。
9. 状态确认优先走已有SSH/API静默通道。确需电脑控制时仅短暂核查，完成或失败后立即停止截图/UI轮询并显式释放电脑控制，再回到原有静默连接；等待下载/计算期间不得保留桌面接管。退出与异常处理见[资源与交易](references/resource-lifecycle.md)。

## 收尾

报告实例/任务实际状态、是否仍计费、输出、检查、失败与待办；保存命令、版本/散列、日志和回执，更新项目日志与交接。GitHub回读核验后才做已授权清理，任务退出不自动关闭/释放实例。

本skill是调度与验收工作流，不是已连接的AutoDL MCP工具或无需适配的一键复现程序。第三方功能的账户权限和实机成功仍需验证。
````
<!-- END_SKILL_FILE SKILL.md -->


## 附录 B：文件清单与 SHA256

SHA256 用于检查还原/复制是否改变文件，不替代对来源的信任。散列按 UTF-8、无 BOM、LF 换行、末尾一个换行的字节计算。校验失败时先核对换行和完整性，不要修改清单掩盖差异。

```json
{
  "name": "cloud-gpu-reproduction",
  "version": "2026-11-04-sharing-v1.0.3",
  "encoding": "UTF-8 without BOM; LF; one final newline",
  "files": [
    {
      "path": "agents/openai.yaml",
      "bytes": 329,
      "sha256": "81cc327dac656f65d5fcd3f3c1516abfb8acec0a2c8ea81fb5aee8ebcfef04ff"
    },
    {
      "path": "assets/requirements.template.json",
      "bytes": 941,
      "sha256": "a9a422551feeb7309031f802aa4855b5d6ab31012b3548088c42efd6e6628968"
    },
    {
      "path": "references/migration-and-archive.md",
      "bytes": 2315,
      "sha256": "d41f32e516c347afc1fc86d2ac9d5964879a3ad1c6e041b7ce4458ee01f1cb48"
    },
    {
      "path": "references/project-evidence.md",
      "bytes": 2110,
      "sha256": "be00894316daeb1a336763d62f082272a62810d266c7fbcc90f652669bd12d3f"
    },
    {
      "path": "references/public-skills.md",
      "bytes": 4085,
      "sha256": "fab2dedb049e29e7a60861f2f30e0dc1b62bf4cca490bc019fcdadabc1541752"
    },
    {
      "path": "references/requirements-and-runs.md",
      "bytes": 2158,
      "sha256": "9ce7dfbee3fd2cfc59d37c7219e75b8e5622a57f64e90a75bbb514a384bb5304"
    },
    {
      "path": "references/resource-lifecycle.md",
      "bytes": 6139,
      "sha256": "36fd426a18db64f955837a9a9f182eac146b7d7b020702a7abe677550bd8ff56"
    },
    {
      "path": "SKILL.md",
      "bytes": 3676,
      "sha256": "e87878e3c83235002a38111ce79b3dddc3244e568ca34701cb997eaf388b8ad0"
    }
  ]
}
```
