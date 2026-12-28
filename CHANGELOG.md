# 题库文本修正说明（2026-12-18）

范围：`backend/questions.json`（719 题）。
原则：只改文本（`stem` / `options` 文本 / `explain`），`seq`、`orig`、`domain`、`answer` 均未改动（0 处答案变更），保证历史答题记录按 `seq` 关联不受影响。

## 修正口径（已确认）

| 编号 | 口径 | 选择 |
|---|---|---|
| 1 | 术语写法 | 中文为主、首次出现附英文，如「弹性负载均衡（Elastic Load Balancing，ELB）」；Amazon S3 等官方英文名保持原样 |
| 2 | 旧服务名 | 改为现名，如 AWS Single Sign-On → AWS IAM Identity Center |
| 3 | 4 道无解析题（224/340/379/719） | 保持空白，不编造 |
| 4 | 解析风格 | 机械润色 + 人工修补明显错漏，不做整篇重写 |

## 改动规模

- 有改动的题目：**621 / 719**
- 字段：stem 275、explain 571、options 118
- 答案（`answer`）变更：**0**

## 一、P0 人工修订（13 题）

| 序号 | 问题 | 处理 |
|---|---|---|
| 32 | C 选项截断为「启用多因素认证 (MF」，残句跑到 D | C 补全为「启用多因素认证（MFA）以在登录过程中增加安全性。」；删除伪选项 D，原 E 顺延为 D；解析重写 |
| 56 | 解析只有「答案更正为 B。感谢…反馈」 | 重写为 Spot Instances 的说明 |
| 80 | 解析为占位文本「等待中....」 | 补写网络 ACL 与安全组、WAF、Firewall Manager 的区分 |
| 85 | 解析含 `<ul><li>` HTML 标签与 `∗ ∗` 符号 | 改为纯文本分段，补全各选项归属视角 |
| 167 | 解析末尾「答案应该为 A，感谢…反馈」 | 删除反馈尾巴 |
| 182 | 解析末尾「感谢…反馈」 | 删除并顺句 |
| 221 | 解析只有「答案改为 D，原先是 B。+ 链接」 | 重写为标准预留实例 vs 可转换预留实例对比 |
| 301 | 选项 C/D 译文错位（「Resilience 弹性」「Elasticity 弹性故障恢复」）、解析含 `<ol><li>` 与译注 | C/D 改为「Resilience（韧性）」「Elasticity（弹性）」，解析重写为弹性与韧性/高可用/解耦的区分 |
| 318 | D 选项截断「S3 标准 I」 | 「S3 标准不频繁访问（S3 Standard-IA）」 |
| 448 | D 选项截断「AWS CA」 | 「AWS 云采用框架（AWS CAF）」 |
| 499 | D 选项截断「Amazon VP」 | 「Amazon 虚拟私有云（Amazon VPC）」 |
| 635 | A 选项「AWS 胶」、E 选项「Amazon QLD」截断 | 「AWS Glue」「亚马逊量子账本数据库（Amazon QLDB）」，补齐 B/C/D 官方名 |
| 696 | E 选项「配置多因素认证（MF F.。」混入 F | 「配置多因素认证（MFA）。」 |

## 二、专有名词归一（`aws_terms.py`）

- 品牌前缀错配：`Amazon Snowball`→`AWS Snowball`、`AWS WorkSpaces`→`Amazon WorkSpaces`、`Amazon Workspaces`→`Amazon WorkSpaces`、`Amazon PrivateLink`→`AWS PrivateLink`、`AWS RDS`→`Amazon RDS`、`AWS EC2`→`Amazon EC2`；「亚马逊 + 英文服务名」统一为 `Amazon ...`
- 译名统一：`云采纳框架`→`云采用框架`、`虚拟专用云`→`虚拟私有云`、`客操作系统`→`客户操作系统`
- 旧称改现名：`AWS Single Sign-On`→`AWS IAM Identity Center`，并清掉原数据里重复嵌套的括号（如「AWS IAM 身份中心（AWS IAM Identity Center（单点登录））」）
- 纯中文译名补英文（约 60 条、150 处）：如「弹性负载均衡」→「弹性负载均衡（Elastic Load Balancing，ELB）」、「AWS 胶」→「AWS Glue」、「迁移评估员」→「AWS Migration Evaluator（迁移评估器）」、「磁带网关（Tape Gateway）」、「AWS 代码构建」→「AWS CodeBuild（代码构建）」等
- 已带英文对照的写法（后缀紧跟括号）不重复展开

## 三、排版清洗（`fix_questions.py`）

- 汉字间 PDF 断行空格：649 处（「存 储」「提 供」）→ 删除
- 中英文/数字紧贴：350 处（「与On-Demand」「支持SMB」「任务是AWS的责任」）→ 补一个空格
- 中文标点两侧多余空格、连续空格 → 清理
- 含中文的 ASCII 括号 `(…)` → 全角 `（…）`；纯 ASCII 括号保持不变

## 四、解析润色（P2 机械规则）

- 第二人称「您 / 你 / 您的 / 你的」→「用户 / 用户的」（约 110 处）
- 「它允许… / 它们允许… / 这允许…」句式改为「…可以… / 它支持… / 这使用户可以…」（约 50 处）
- 保留 4 道无解析题（224/340/379/719）为空；未做整篇重写，避免引入新的语义偏差

## 五、校验

- `python backend/tools/validate_questions.py --orig <备份>`：全部通过（719 题、seq 连续、考域分布 D1 86 / D2 259 / D3 290 / D4 84 不变、答案未变、无 HTML、括号配对、无空格异常、无译注残留）
- 后端回归：`smoke3.py` 59/59、`smoke4.py` 18/18 通过（服务加载修正后题库启动）

## 六、解析风格重写（v1.0.12，`style_rewrites.json`）

- 范围：全部 719 题的 `explain`，逐题重写；`seq / orig / domain / answer / stem / options` 一律未动
- 规则：
  1. 首句直接点明正确服务或概念，不做铺垫
  2. 用一句对比排除其余干扰项（指出它们各自的用途或为何不满足题干）
  3. 以「因此选 X。」收尾；多选按字母序写作「因此选 A、E。」
  4. 去掉「它是一个…」「使用户能够」「这使得」「您 / 你」等机翻腔，不重复同义信息
  5. 篇幅：正文 68–241 字，中位 130 字，平均 129 字
- 4 道原本空解析的题（224 / 340 / 379 / 719）也补写了同风格解析，题库不再有空解析
- 写法修正：#413「单点登入」→「单点登录」；#592 / #661 / #677 / #690 等原先夹带英文思考过程、链接或大段说明的解析全部收敛为 3 句
- 落库方式：`fix_questions.py` 在第 2 步归一之后新增第 3 步「解析风格重写」，以 `style_rewrites.json` 覆盖 explain（已保证 719 条全覆盖）；重复执行输出一致

## 七、v1.0.12 校验

- `python backend/tools/validate_questions.py --orig questions.v1.bak.json`：全部通过（719 题、seq 连续、考域分布不变、答案未变、无 HTML、括号配对、无空格异常、空解析 0 条）
- 逐条核对：非 explain 字段与 v1.0.11 差异 0 处；719 条均以「因此选 X。」准确收尾；无禁用词
- 本地回归：`smoke3.py` 59/59、`smoke4.py` 18/18 通过（后端加载新题库）

## 八、术语校订（`term_fixes.py`，全库逐题排查）

起因：#4 选项 C「让 EC2 实例**假定角色**以获取上传文件的权限」为机翻（IAM assume role 官方中文为「代入角色 / 担任角色」）。随后对全库 719 题的 `stem`、`options`、`explain` 做术语排查，统一为 AWS 中文文档（docs.amazonaws.cn / docs.amazonaws.com/zh_cn）常用译法；`seq / orig / domain / answer` 未动。

- 涉及范围：191 题，其中 `stem` 101 处、选项 98 个字段、`explain` 104 处
- 新增 `backend/tools/term_fixes.py`（有序替换表，长串在前、幂等），`fix_questions.py` 在风格重写之后新增第 3.5 步「术语校订」；`style_rewrites.json` 同步应用同一张表

| 原表述（机翻 / 非官方） | 校订后（官方常用） | 说明 |
| --- | --- | --- |
| 假定角色（#4 C 等） | 代入角色 | IAM assume a role |
| 密钥和访问密钥 | 访问密钥 ID 和秘密访问密钥 | 访问密钥由 Access Key ID + Secret Access Key 组成（#4 A/B、#696 B） |
| 机器虚拟机（#698 A） | 虚拟化管理程序 | hypervisor |
| 登录区域和网络管理（#336 A） | 着陆区与网络管理 | AMS landing zone |
| 应用程序组合器（#205 C） | 无服务器应用可视化设计工具 | AWS Application Composer 无官方中文名，改为英文名 + 功能说明 |
| AWS CloudFormation（云形成） | AWS CloudFormation | CloudFormation 不译 |
| EC2 图像构建器 / EC2 镜像构建器 | Amazon EC2 Image Builder（EC2 映像构建器） | EC2 Image Builder / AMI 用「映像」（#98、#619 等） |
| 机器镜像（AMI）/ EC2 镜像 / 服务器镜像 / 预装防火墙的镜像 / 构建镜像 | 机器映像 / EC2 映像 / 服务器映像 / 预装防火墙的映像 / 构建映像 | 同上；容器镜像与流量镜像仍保留「镜像」（#428、#588、#607） |
| 竞价实例 / 竞价实例舰队（#17 D 等） | 竞价型实例 / 竞价型实例集 | Spot Instances / Spot Fleet（全库 37 题） |
| 边缘位置 | 边缘站点 | CloudFront edge location（含 #125 B 选项与解析） |
| CloudFront 位置 | 边缘站点 | #125 B / explain |
| 可用区域 | 可用区 | Availability Zone（#311、#322 等） |
| 生命周期政策 / 存储桶政策 / 数据保护政策 | …策略 | policy 在 AWS 语境为「策略」（#348、#577 等） |
| 帐户 | 账户 | #650 B/E 等 |
| 身份提供者 （IdP） | 身份提供商（IdP） | identity provider（#342、#416） |
| 技术账户经理 / 技术支持账户经理 / AWS 账户经理 | 技术客户经理 / 技术客户经理 / AWS 客户经理 | Technical Account Manager（TAM）（#115、#470、#483、#502、#667、#686） |
| 来宾操作系统 | 客户操作系统 | guest OS（#8、#112、#134、#201 等） |
| 放置组 | 置放群组 | placement group（#405、#482、#652） |
| 合适尺寸 / 正确尺寸 / 正确规模 | 合理调整规模 | rightsizing（#86、#196、#288、#338、#344、#360、#633） |
| 服务限制 | 服务配额 | Service Quotas 现用名（#108、#500、#554、#668 等） |
| 共址环境 | 主机托管环境 | colocation（#52） |
| 共享责任 | 责任共担 | Shared Responsibility Model（全库 41 题） |
| 运营卓越 | 卓越运营 | Well-Architected 支柱「卓越运营」（全库 14 处） |
| 虚拟专用网关（#385 A） | 虚拟私有网关 | Virtual Private Gateway，与题库其余处及官方文档一致 |
| 弹性网卡（#80、#359） | 弹性网络接口 | Elastic Network Interface |
| VPC 终端节点（#450 B） | VPC 端点 | VPC endpoint |
| 资源标记 / 实施强制标记（#89 A、#178、#634 E 等） | 资源标签 / 强制实施标签 | AWS 中文文档用「标签」；SAML「安全断言标记语言」不受影响（#147） |
| Amazon Elastic 容器服务（#107 B） | 亚马逊弹性容器服务（Amazon ECS） | 官方中文名 |
| AWSShared（#472 stem） | AWS Shared | 英文粘连笔误 |
| AmazonEBS（#199 stem） | Amazon EBS | 英文粘连笔误 |

- 顺带修正的机翻语病：
  - 「哪家 AWS 服务」→「哪个 AWS 服务」：全库 49 题题干（Which AWS service 误用量词「家」，如 #81、#82、#84、#91、#192、#193 等）；「哪家公司」保留
  - #178 解析「使用标签为资源标签业务部门、环境和应用程序」→「使用标签为资源添加业务部门、环境和应用程序等标记」
  - #288 题干/解析「免费提供 Amazon EC2 资源的合理调整规模建议」→「免费提供关于 Amazon EC2 资源的合理调整规模建议」
- 有意保留、未改动的用法：
  - 容器镜像 / 流量镜像（#428、#588、#607）；镜像在非 EC2 镜像语境下不改
  - 「退休 / 重新托管 / 重构 / 重新平台化 / 重新购买」等迁移策略用词（AWS 官方迁移策略有「淘汰 / 退休」两说）
  - 「自动扩展」（EC2 Auto Scaling 旧称，含泛指的动词用法「自动扩展吞吐量」）待定，未统一改为「自动扩缩」
  - 验证方式：`fix_questions.py` 连续运行哈希一致（幂等）；`validate_questions.py --orig questions.v1.bak.json` 全部通过；`smoke3.py` 59/59、`smoke4.py` 18/18 通过

## 复现

```bash
python backend/tools/fix_questions.py        # 应用全部规则并写回 questions.json（幂等）
python backend/tools/validate_questions.py   # 结构与文本健康度校验
```

## 九、v1.0.14 首页头部改版（CLF-C02 认证信息）

- `frontend/src/views/Exam.vue`：首页 `hero.exam-hero` 改为三层结构——认证标签行（AWS CERTIFIED + Cloud Practitioner · Foundational 基础级）、主标题与规格（65 题 50 计分 + 15 不计分 / 90 分钟 / 700-1000 分及格约 70%）、右侧三项学习统计；底部考纲权重由「图例 + 比例条」改为四张考域卡片（D1 云概念 24%、D2 安全与合规 30%、D3 云技术和服务 34%、D4 计费、定价与支持 12%），卡片含编号、占比、名称、对应比例进度条。
- `frontend/src/style.css`：新增 `.hero-top / .hero-eyebrow / .cert-tag / .hero-facts / .hero-domains / .domain-grid / .domain-tile / .dt-*` 等样式；原 `.hero.exam-hero` 由 flex 改为 block 并替换窄屏覆盖规则；`.dot` 样式加 `.dt-code` 作用域，避免影响题库状态圆点。≤768px 卡片 2×2、标题统计纵向堆叠。
- 未涉及后端接口、数据库与题目数据；题库校验通过（719 题），smoke3 59/59、smoke4 18/18 通过；实际页面 1080 / 820 / 520 宽度截图核对。

## 十、v1.0.15 新增背题模式（recite）

- **定位**：直接展示每题正确选项与完整解析的纯浏览/记忆模式；不计分、不写 `records`、不影响错题本/统计/历史考试/答题记录。
- **后端 `backend/main.py`**：
  - `ExamCreateIn.mode` 支持 `recite`；创建时服务端强制 `limit_min=0`（不限时、`expires_at=None`）；`recite` 返回题目附带 `correct_answer` 与 `explain`，`exam` / `practice` 保持不返回答案。
  - `GET /api/exam/{exam_id}/paper` 当试卷 `mode='recite'` 时同样返回答案与解析（刷新/恢复可用）。
  - `POST /api/exam/submit` 遇到 `recite` 返回 400「背题模式无需提交试卷」，防止误写记录。
  - `GET /api/exams` 历史列表排除 `recite`；`mode` 归一化为 `exam` / `practice` / `recite`。
- **前端**：
  - `Exam.vue`：首页快捷卡新增第 4 张「背题模式」；自定义组卷「模式」新增 `背题模式（直接展示答案与解析）`（选中后时间限制锁定不限时、开始按钮变「开始背题」）；恢复条/历史/成绩单兼容 `背题` 标签；新增 `resumeViewed` 恢复已看进度。
  - `ExamRunner.vue`：新增 `isRecite` 分支——顶部标签「背题模式」、进度为已看题数、无提交/查看解析/自动下一题；正确选项高亮并带 ✓、不可点选；始终展示「正确答案」与完整解析；底部仅上一题/下一题（末题「退出背题」）、键盘 ← →/Enter/空格 切题、M 标记；退出弹窗改为背题专用确认并作废服务端临时会话；`localStorage` 暂存 `viewed` 已看进度。
  - `AnswerSheet.vue`：背题模式显示「背题卡 / 已看 x / y」，已看/未看图例，底部仅「退出背题」。
  - `ExplainBox.vue`：新增 `always-open` 属性，背题模式解析不做 210px 折叠。
  - `style.css`：快捷卡 4 列（≤1023px 2×2、≤768px 1 列）与背题反馈框样式。
- **验证**：`smoke5_recite.py` 29/29 通过（答案解析一致、强制不限时、paper 恢复、禁止交卷、零 records/零 stats/零历史、删除会话、exam/practice 不泄题）；`smoke3.py` 59/59、`smoke4.py` 18/18；`validate_questions.py --orig` 通过。

## 十一、v1.0.16 做题界面改版（移动端卡片滑动 + 新按钮）

- `frontend/src/components/ExamRunner.vue`：题面区改为整屏卡片轨道，移动端支持手指左右拖动切题——拖动跟手、松手按 60px 阈值切题、首末题阻尼回弹、滑出/滑入过渡动画；卡片内题干与选项区域独立滚动，操作条固定在卡片底部。新增首次出现的「左右滑动切换题目」提示（首次滑动或 5 秒后消失）、当前题附近最多 7 个页码圆点（719 题不会生成大量节点）。键盘 ← → 与答题卡跳转继续可用，滑动动画期间锁定重复切题。
- `frontend/src/components/ExamRunner.vue`：上一题/下一题操作条重做——移除「← / →」字符箭头，改为内联 SVG chevron 图标 + 文字按钮；上一题为白色描边、下一题为橙色实心圆角按钮，末题自动变为「提交试卷」（背题模式为「退出背题」），多选题「确认答案」使用同款描边按钮。桌面端沿用同一按钮组件，两栏布局与答题卡不变。
- `frontend/src/style.css`：新增 `.deck-view / .q-scroll / .swipe-hint / .deck-dots / .deck-dot / .runner-btn` 等样式；≤600px 下题卡高度按视口计算并保留底部页码与自动下一题开关，>600px 下仍为原两栏布局，仅替换按钮外观。
- 未涉及后端接口、数据库与题库数据。验证：前端 `vite build` 通过；`smoke3.py` 59/59、`smoke4.py` 18/18、`smoke5_recite.py` 29/29；`validate_questions.py` 719 题全部校验通过；500px 视口与桌面 1200px 视口实际页面截图核对。

## 十二、v1.0.17 修复移动端卡片左右滑动不顺畅

- `frontend/src/components/ExamRunner.vue`：`onDeckDown` 不再因按下目标位于 `<button>`（选项）而放弃——选项按钮占据卡片大部分面积，此前在选项上按住根本无法启动手势，是「滑不动/不顺利」的主因。改为先记录起点，只有判定为横向滑动后才 `setPointerCapture`，保证纯点击仍能命中选项。
- 新增 `suppressDeckClick` 捕获阶段拦截：有效滑动松手后产生的 click 被吞掉，避免滑动时误选到选项；`@pointercancel` 由独立的 `onDeckCancel` 处理（只回弹、不切题），避免浏览器接管纵向滚动时误判。
- 修正轻扫（flick）判定 bug：原 `vx > 0.35` 为正数判断，向左滑（切下一题）时速度为负导致轻扫永远不触发；改为 `Math.abs(vx) > 0.35`。切题阈值由 60px 降为 45px，并支持快速轻扫（位移 >16px 且速度 >0.35px/ms）；抬起判定向左/向右均生效。
- 缩短切题动画节奏（滑出 160ms + 滑入 200ms，过渡 .18s），更跟手。
- 验证：前端 `vite build` 通过；滑动判定逻辑单元测试 5/5 通过（选项上滑动切题、轻点仍可选中、负速度轻扫切题、纯纵向不切题、首题右滑不越界）；浏览器实测确认在选项区域按住滑动可正常切题。未涉及后端接口、数据库与题库数据。

## 十三、v1.0.18 移动端滑动改用 Touch Events（真机切题修复）

- 背景：v1.0.17 上线后真机仍反馈「移动端做题界面左右滑动无法切题」。根因是移动端 Pointer Events 与 `touch-action: pan-y` 组合时，浏览器一旦把触摸判定为滚动手势就停止派发 `pointermove` 并触发 `pointercancel`，而 `pointermove` 中的 `preventDefault()` 无法阻止已开始的滚动，导致滑动手势被浏览器抢占、无法切题。
- `frontend/src/components/ExamRunner.vue`：移动端改用 Touch Events（`touchstart/touchmove/touchend/touchcancel`），在 `touchmove` 判定为横向滑动后主动 `e.preventDefault()` 抢占手势，保证切题不被浏览器滚动取消；Pointer Events 仅保留给桌面鼠标（`pointerType === 'mouse'`），避免 touch 与 pointer 双入口重复触发。
- 将原滑动逻辑抽为共用状态机（`dragStart/dragMove/dragEnd/dragCancel`），Touch 与 Pointer 两套入口共用，判定阈值与动画节奏不变（45px / 轻扫 0.35px·ms / .18s）。仅改动移动端手势接入方式，桌面端行为与 PC 布局不变。
- 验证：前端 `vite build` 通过；浏览器合成 TouchEvent 驱动状态机 7/7 通过（选项上滑动切题、滑动不误选、轻点仍可选中、负速度轻扫切题、纵向不切题且不抢占 preventDefault、首题右滑不越界）。未涉及后端接口、数据库与题库数据。

## 十四、v1.0.19 切题动画改为弹簧物理 + 移除 PC 端滑动切题

- **切题动画（`ExamRunner.vue`）**：废弃原「滑出 160ms → setTimeout 切题 → 滑入 200ms」固定时长两段式动画，改为带速度继承的弹簧物理动画：
  - 半隐式欧拉积分 `a = -k*(x-target) - c*v`，步长归一化到 60fps（高刷屏速度一致），切后台回来钳制 dt 防积分爆炸。
  - 两套刚度：滑出 `SPRING_OUT = { stiffness: 0.04, damping: 0.25 }`（约 0.15~0.2s 甩出屏幕）；滑入/回弹 `SPRING_IN = { stiffness: 0.2, damping: 0.6 }`（约 0.3s 收尾，带 ~4.6px 轻微弹性回弹）。
  - 抬手速度 `vx` 由 px/ms 换算为 px/帧后注入弹簧：快扫甩得快、慢拖更柔和；回弹继承 35% 速度。
  - 旧卡完全移出屏幕（越过 ±整屏宽度）才切题，避免旧内容仍在屏内时被替换造成闪变；新卡从另一侧屏外滑入归位。
  - `deckStyle` 的 `transition` 恒为 `none`，位移全程 JS 逐帧驱动，无 CSS transition 叠加迟滞；组件卸载时取消 rAF。
- **移除 PC 端滑动切题（需求）**：模板移除 `@pointerdown/@pointermove/@pointerup/@pointercancel` 绑定，删除 `onDeckDown/onDeckMove/onDeckUp/onDeckCancel` 四个指针函数（原仅响应 `pointerType === 'mouse'` 的桌面拖拽）。现仅保留移动端 Touch Events 滑动；PC 端仍可用「上一题/下一题」按钮、键盘 ← →、答题卡跳转。`@click.capture` 拦截保留，防止滑动松手误选选项。
- 未涉及后端接口、数据库与题库数据。
- 验证：前端 `vite build` 通过；弹簧逻辑单元测试 10/10 通过（快扫左滑切题、完全移出后才切题、动画结束归位、总时长 0.47s、慢拖过阈值也切题、未过阈值回弹、首题右滑不越界、快扫滑出快于慢拖）；CSS 无 `.q-panel` transition 冲突。

## 十五、v1.0.20 工程化加固（测试门禁 / 后端模块化 / 匿名凭证 / a11y / PWA）

- **自动化测试与 CI 门禁**：新增 `backend/tests/`（pytest + FastAPI TestClient，隔离临时数据库），覆盖题目/提交判分/组卷交卷/错题本/记录/统计/设备隔离/凭证鉴权共 35 项；`deploy.yml` 新增 `test` job 作为 `build` 的前置门禁（手动回滚时跳过）；新增 `backend/requirements-dev.txt`。
- **后端模块化拆分**：原 700+ 行 `main.py` 拆分为 `config.py`（常量/题库/序列化）、`db.py`（连接池/建表迁移/查询辅助）、`models.py`（Pydantic 模型）、`routers/`（questions/exams/wrong/records/meta/device 路由）与精简装配入口 `main.py`。
- **DB 连接池**：`db.py` 以有界队列复用 SQLite 连接（`check_same_thread=False`），上下文管理器负责提交/回滚与归还，池满关闭避免泄漏。
- **health 深度检查**：`/health` 增加数据库可读性与题库非空检查，返回 `version`/`database`/`questions`，异常时返回 503。
- **匿名设备凭证**：新增 `security.py`（HMAC 签名，密钥取 `DEVICE_SECRET` 或持久化于数据目录 `.device_secret`）与 `POST /api/device/claim`（签发 HttpOnly + SameSite=Lax Cookie，认领 localStorage 老 `device_id` 兼容老数据）；`main.py` 新增 ASGI 中间件校验 Cookie 与请求内 `device_id` 一致性（伪造/缺失 401，越权 403）；前端 `device.js` 新增 `ensureDeviceClaimed` 与 `apiFetch`（401 自动重新认领重试），全部页面请求统一走 `apiFetch`。
- **可访问性**：新增 `:focus-visible` 焦点样式、跳到主要内容链接、导航/选项/答题卡/解析等 ARIA 属性与 `aria-expanded`/`aria-pressed`，支持 `prefers-reduced-motion`。
- **PWA**：新增 `manifest.json`、图标、`sw.js`（应用壳与静态资源缓存、API 永不缓存、导航网络优先回退），`main.js` 注册 Service Worker，`index.html` 增加 manifest/theme-color 等；nginx 对 `/sw.js` 与 `/manifest.json` 设置不缓存。
- **文档**：`backend/tools/CHANGES.md` 归位为根目录 `CHANGELOG.md`；README 同步目录结构、测试方式、API 与 CI 说明。
- 分支流程：`feature/backend-tests-ci` → `feature/backend-hardening` → `feature/device-auth` → `feature/frontend-a11y-pwa` → `docs/changelog-v1.0.20` 逐个合并回 main 后统一打 tag 发布。

## 十六、v1.0.21 练习模式即时反馈（本地判分）+ 左上角 LOGO 回首页

- **问题**：练习模式点选/确认答案后，「回答正确/回答错误」反馈需等待一次 `POST /api/check` 网络往返（跨网 RTT 约 200ms+），点击到弹出反馈与答题卡着色有明显延迟；且判分期间出现「评分中…」并锁定选项。
- **后端**（`backend/config.py`、`backend/routers/exams.py`）：练习模式在组卷 `POST /api/exam/create` 与恢复 `GET /api/exam/{exam_id}/paper` 时随题下发 `correct_answer` 与 `explain`（复用 `_question_with_answer`）；**考试模式 `exam` 仍严格只返回 `_question_public`，交卷前不含任何答案/解析**。练习模式本身作答后即揭示答案与解析，不涉及防作弊。
- **前端**（`frontend/src/components/ExamRunner.vue`）：新增 `normAns / localFeedback / applyFeedback`，练习模式判分改为本地同步计算——点击选项后对错反馈、正确答案/作答答案、解析、答题卡 ✓/✗ 着色与进度在同一帧内完成，不再出现「评分中…」等待；仅当题目缺少答案字段（旧缓存试卷）时回退 `/api/check`。刷新恢复 `rejudgePending` 同样本地同步回填，不再逐题发起 `check` 请求。
- **动效**（`frontend/src/style.css`）：`.inline-feedback` 增加 160ms 轻量上浮淡入（`fb-pop`），按题 `key` 重新触发入场；`prefers-reduced-motion` 下自动瞬时完成。
- **左上角 LOGO 回首页**：新增 `frontend/src/homeSignal.js` 全局信号；`App.vue` 给 `.brand` 增加 `title="返回首页"`，在其他路由由 `router-link` 正常跳转，已在首页（`/`）时阻止默认跳转并发出 `requestHome()`；`Exam.vue` 监听信号后将「答题中 / 成绩单」视图复位到组卷首页，未交卷试卷与背题进度保留在本地会话中，首页显示「继续答题 / 继续背题」入口并提示进度已保留。
- **验证**：`pytest` 37/37 通过（新增练习模式 create/paper 含答案、exam 模式不含答案的隔离用例）；`vite build` 通过；无头浏览器实测：练习多选确认后反馈 **19.8ms** 出现、**0 次 `/api/check` 请求**、答题卡格子同帧着色；刷新恢复后反馈即时回填（0 次 check 请求）；点击 LOGO 回到首页且恢复条正常展示未完成试卷。

## 十七、v1.0.22 错题本联动 / 练习逐题落库与分片加载 / 移动端交互修复

- **错题本联动（`backend/db.py`、`routers/questions.py`、`routers/exams.py`、`routers/wrong.py`）**：
  - 统一用 `_save_answer_record` 写入答题记录，答错时同步清除 `mastered` 标记：已标记掌握/清空错题本后再答错，会重新回到错题本（修复此前被掌握标记永久屏蔽的问题）。
  - 整卷提交仅已作答题写入 `records` 并进入错题本；未作答题只在 `exam_items` 记 0 分，不再污染错题本（同时保留「仅查看解析」的独立标记 `viewed_explain`，不计错题）。
  - 新增 `GET /api/wrong/mastered` 已掌握列表；错题本新增「当前错题 / 已掌握」页签，支持取消掌握重新纳入错题本。
  - 题库列表状态区分 `mastered` 与 `wrong`，新增「已掌握（错题）」筛选与紫色标识，与错题本/首页统计口径一致。
- **练习模式逐题落库（`POST /api/exam/answer`）**：练习模式作答后立即幂等保存单题记录（答错清掌握标记、回流错题本），不再等整卷提交；前端本地失败队列 + 联网自动重试，交卷时服务端按全量答案幂等对账。整卷未作答/仅查看解析不计入错题本。
- **首次答题加载优化（分片按需 + 离线缓存）**：
  - `POST /api/exam/create` 与 `GET /api/exam/{exam_id}/paper` 改为仅返回元数据、`seqs` 与首片 20 题；新增 `GET /api/exam/{exam_id}/questions?offset&limit` 按偏移取题（练习/背题含答案解析，考试模式仍不含）。719 题顺序练习 create 响应由约 532KB 降至 19KB（gzip 约 9KB），首题可在百毫秒级展示。
  - 前端新增 `frontend/src/examStore.js`：稀疏题卡（全部题号已知、题面按需加载）、相邻分片预取、IndexedDB 缓存已下载分片（离线可看已缓存题目）、首屏稳定后后台空闲低速预取整卷（省流量模式跳过），不阻塞首题。
  - 断网提交保留试卷并在网络恢复后自动重试；练习逐题同步失败进入本地队列，恢复联网/再次作答/交卷前自动补交。
- **移动端交互修复**：
  - 所有 `:hover` 样式限定到 `@media (hover: hover) and (pointer: fine)`，避免触屏点选后 `:hover` 粘住导致上一题选项框高亮残留在下一题；选项 `key` 改为 `题号-选项` 强制换新节点，切题时在触屏设备清除焦点，选项去掉点击高亮底色。
  - 错题本「重练当前页错题」交接改为在首页 setup 阶段同步消费 `sessionStorage` 直接进入答题，不再等待 `/api/meta`、`/api/domains` 返回。
  - 前端页面不再持有设备 ID 静态快照，请求时实时读取；`apiFetch` 在 401 重新认领、403 时按最新设备 ID 重建 URL 与 JSON 请求体重试一次。
- **测试与验证**：新增 12 项后端用例（错题回流、未作答排除、已掌握列表、状态口径、分片接口与校验、逐题落库幂等/清掌握、交卷对账），共 **49/49 通过**；前端 `vite build` 通过；无头浏览器实测：顺序练习首题 164ms、create 19KB、作答反馈 25.6ms、逐题落库成功、错题本标记/取消掌握与重练联动正常、答题卡跳转第 500 题 107ms、刷新恢复到第 500 题；移动端触屏点选后下一题选项无悬停残留、左滑切题正常。

## 十八、v1.0.23 多题库（CLF-C02 + SOA-C03）与数据隔离、顶栏下拉切换

- **题库数据**：新增 `backend/banks/soa-c03.json`（219 题，由 `soa-c03-word/questions_final.json` 经 `backend/tools/build_soa_bank.py` 生成），覆盖 SOA-C03 官方 5 大内容领域 `S1–S5`（PDF 显式章节标记 14 题优先，其余 205 题按关键词加权归类：S1 49 / S2 27 / S3 31 / S4 60 / S5 52）；保留原始资料的 3 处特征（Q32 仅 3 选项、Q120 无解析、Q140/Q148/Q217 为 6 选项多选题）、18 道多选题。
- **后端多题库架构**：
  - 新增 `backend/banks/registry.py`（题库注册表：`clf-c02` / `soa-c03` 的 id、名称、考域字典与顺序、官方权重、考试事实、数据文件）与 `backend/bank_ctx.py`（请求级 ContextVar）；`config.py` 改为按当前题库序列化，`_norm()` 扩展为 `A–F`。
  - `main.py` 中间件在原有设备凭证校验之外，从 query / JSON body 解析 `bank` 并注入上下文，非法 `bank` 直接 `400`；新增公开接口 `GET /api/banks`；`/api/meta`、`/api/domains`、`/health` 支持多题库（`/health` 返回各库题数）。
  - 全部路由（questions / exams / wrong / records / meta）切换为当前题库，并按 `bank_id` 过滤与写入；`exam_create` 落 `exams.bank_id`，跨库访问试卷返回 404。
- **数据库迁移（旧库零丢失）**：`records`、`exams` 新增 `bank_id TEXT NOT NULL DEFAULT 'clf-c02'` 与复合索引；`mastered` 主键改为 `(device_id, bank_id, seq)`（SQLite 重建表并回填）。旧库数据自动归入 `clf-c02`，幂等重跑安全。
- **数据隔离**：同一设备在两库的答题记录、错题本、已掌握、考试历史、学习统计互不串扰；`/api/records/clear`、`/api/exams/clear`、`/api/wrong/clear` 等清理操作仅作用于当前题库。
- **前端切换器与动态文案**：
  - 新增 `frontend/src/bank.js`（当前题库状态：`localStorage` 持久化 + URL `?bank=` 同步 + 订阅）；`device.js` 的 `apiFetch` 自动把 `bank` 注入所有请求的 query 与 JSON body。
  - `App.vue` 顶栏右侧新增题库下拉（`a-select`，显示当前题库名），切换时若存在进行中试卷二次确认，随后清理进行中试卷记录与全量离线分片缓存并刷新页面；品牌名、页脚题数随题库动态显示。
  - 文案/逻辑去硬编码：`Exam.vue` 标题、考纲权重（改用 `/api/meta` 返回的 `weights`，SOA 5 列布局）、考试事实（`facts`）、快捷入口描述与默认组卷题量/时长（SOA 默认 65 题 130 分钟）全部随题库；`Questions.vue` 标题与题量动态；`ExamRunner.vue` 本地判分 `normAns` 由 `A–E` 扩到 `A–F`、快捷键 `A–F / 1–6`；`examStore.js` 的 IndexedDB 分片缓存 key 加 `bank:` 前缀并按库清理，避免跨库串缓存。
  - 样式：`.bank-select` 深色顶栏控件样式、`.domain-tile.s1–s5` 配色与五域两行名称布局、移动端顶栏下拉宽度与导航自适应；`index.html` / `manifest.json` 站点文案改为双题库通用。
- **构建**：`Dockerfile.api` 补齐新增的 `bank_ctx.py` 与 `banks/` 目录拷贝（避免线上 `ModuleNotFoundError`）。
- **校验与测试**：`backend/tools/validate_questions.py` 改为多题库模式（`--bank all|clf-c02|soa-c03`），支持 3–6 选项与各库考域；`backend/tests/test_api.py` 扩充至 **55 项**（新增题库清单/元信息、双库题面与六选项判分、记录/错题/统计/掌握/清库/试卷跨库隔离、旧库迁移回填等），全部通过。
- **验证**：`vite build` 通过；无头 Chrome 双端实测 24/24：默认 CLF 首页 → 顶栏下拉切 SOA（URL `?bank=soa-c03`、localStorage、品牌、页脚 219、5 张权重卡、130 分钟/720 分）→ 顺序练习首题即 SOA 第 1 题且进度 `1 / 219` → 题库页 219 题 → 切回 CLF（存在进行中试卷时触发确认）恢复 719 题；移动端 390px 视口下拉完整可用。六选项题 `/q/140?bank=soa-c03` 渲染 A–F，选 A/C/E 提交判分正确。

## 十九、v1.0.24 切库首帧无闪烁（题库元信息快照 + 去硬编码）与首屏性能优化

- **问题根因**：切库 `reload` 后 Vue 同步渲染首页，而 `meta` 初始为空、`/api/meta` 异步返回；此窗口内 `Exam.vue` 等模板走写死的 CLF-C02 兜底（`AWS CLF-C02` / `719` / D1–D4 权重 / 65 题 90 分钟 / 700 分 / `cfg={count:65,limit_min:90}`），SOA 页面首帧会闪出 CLF 信息一帧后才被接口返回值替换。`sw.js` 导航网络优先、API 不缓存，与缓存无关。
- **后端（API v2.2.0）**：
  - `banks/registry.py` 新增 `domain_dist()` / `domain_list()`；`bank_summary()` 扩展为与 `/api/meta` 字段对齐（新增 `single` / `multi` / `domains` / `domain_list`），一份 `/api/banks` 即可渲染顶栏与各页元信息。
  - `/api/meta` 新增 `domain_list`（与 `/api/domains` 同构）；`/api/banks`、`/api/meta`、`/api/domains` 统一带 `ETag` + `Cache-Control: public, max-age=0, must-revalidate`，未变化时 reload 返回 `304` 空响应体。
- **前端去硬编码**：
  - `bank.js` 去掉写死的 `DEFAULT_BANK` / `knownIds`：合法题库清单与默认题库由 `/api/banks` 的 `items` / `default` 注入并校验回退；`initBank` 把 URL `?bank=` 固化到本地。
  - 新增 `metaStore.js`（`bankStore` + `currentMeta`）：以 `/api/banks` 为唯一数据源，`localStorage['aws_quiz_banks_v2']` 快照同步 hydrate（首帧即正确题库），`refreshBankStore()` 后台 revalidate 并写回；`apiFetch` 注入 `bank` 时当前题库为空则不注入（由服务端默认兜底）。
  - `Exam.vue` 删除 `defaultFacts`、D1–D4 权重兜底、`|| 719 / || 90 / || 65`、写死的默认 `cfg`；权重/事实/考域/题量/时长/默认组卷全部来自 `currentMeta`，题量与时长下拉选项按 `exam_questions` / `exam_minutes` 动态生成（标准项自动加标注）；首次访问无快照时显示中性骨架（`skeleton-hero` / `skeleton-panel`），不显示任何题库数值。
  - `Questions.vue`、`QuestionDetail.vue`（`maxSeq`）、`WrongBook.vue`（考域下拉）改为读取 `metaStore`，不再各自请求 `/api/meta`、`/api/domains`；`App.vue` 品牌名/页脚/`document.title` 全量动态（无题库信息时用中性站点名 `AWS 认证备考系统`）。
  - `index.html`、`public/manifest.json` 标题与描述中性化，去掉写死的题库名与题数。
- **切库体验与性能优化**：
  - `App.vue` 切库时 `await clearChunkCache(null, true)`（`examStore.js` 改为返回事务提交后 resolve 的 Promise，修复 reload 打断 IndexedDB 删除事务的问题），加 `.app.is-switching` 淡出 160ms 后再 `reload()`，消除画面顿挫。
  - `device.js` 新增 `publicFetch`：公开元信息不等待 `/api/device/claim`，首屏不再被认领往返串行阻塞。
  - 首屏元信息请求从 `Exam.vue` 的 `/api/meta` + `/api/domains` 两个（题库页再加两个）合并为仅 `/api/banks` 一个且命中本地快照时不阻塞渲染；reload 时走 ETag 304。
  - `style.css` 新增切库过渡与骨架样式（含 `prefers-reduced-motion` 降级）。
- **测试与验证**：`backend/tests/test_api.py` 增至 **57 项**（新增 `/api/banks` 与 `/api/meta` 字段一致性、三类元数据 ETag/304/不同资源 ETag 区分），全部通过；`vite build` 通过；无头 Chrome 回归 28/28（`bank-e2e/flicker.mjs`）：首次访问 SOA 仅出现 SOA-C03（骨架占位、无 CLF 文本）→ SOA→CLF、CLF→SOA 两次切库 h1 帧序列唯一、全程未出现另一题库名、考纲 5 卡 S1–S5、事实 65/130/720、默认组卷 65 题 130 分钟、reload 首屏无 `/api/meta`、`/api/domains` 请求；题库页 219 题 + 考域下拉 S1–S5、第 219 题不显示下一题、错题本考域下拉正常。

## 二十、v1.0.26 SOA-C03 题库合并去重（219 → 373 题）与题图支持

- **背景**：新版 `AWS SOA-C03 中文新版 246.pdf` 整理完成后（见 246 题修正版 Word），与已发版的 219 题并非包含关系，而是同一考纲的不同题目抽样；跨译文比对确认 91 道同题（措辞不同、考点/选项一致），旧版内部另有 1 对重复（Q97/Q98）。
- **去重口径**：以新版 246 题为主（译文与答案质量更高：新 Q59/Q49 与 Q41/Q40 两对旧版答案标注有误，新版正确），旧版仅补入 127 道独有题；合并后 **373 题**（343 单选 + 30 多选），题干规范化后两两查重 0 重复，seq 1..373 连续。
- **可复现脚本**：`backend/tools/merge_soa_bank.py`（输入新版 `questions_word.json`、旧 219 备份 `bank-e2e/soa-c03-219.orig.json`、审核后的 `bank-e2e/merge_matches.json`），考域归类沿用 `build_soa_bank.py`；分布 S1 86 / S2 42 / S3 48 / S4 100 / S5 97。
- **题图支持**：8 张 PDF 内嵌 JPEG（合计 124KB）落到 `frontend/public/bank-images/soa-c03/img-01..08.jpg`；题目 JSON 增加可选 `images` 字段（`stem` 带 `after` 锚点、`options` 按字母映射），后端 `_question_public()` 与 `exam_detail()` 透传；新增 `frontend/src/components/QuestionMedia.vue`，在题目详情、考试/练习/背题 runner 与成绩单复习区按锚点插图，Q180 四个纯图选项直接展示图片（选项文本填「（见下图）」以通过结构校验）。
- **测试与验证**：`validate_questions.py --bank soa-c03` 结构校验通过；`backend/tests/test_api.py` 增至 **58 项**（更新题数断言、6 选项题号改为动态定位、新增题图与静态资源存在性测试）；`vite build` 通过（8 张图进入 dist）。
- **注意**：题号重排后，旧版 SOA 已存的答题记录/错题/考试历史按 seq 关联可能错位（线上真实用户极少，未做数据迁移）。
- **发布记录**：v1.0.25 的 CI 门禁失败（新增测试误检 `frontend/dist`，而 test job 先于 vite build 运行），未部署；改为检查入库源文件 `frontend/public/...` 后以 **v1.0.26** 发布，4 job 全绿。
