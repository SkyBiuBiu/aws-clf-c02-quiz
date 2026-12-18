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

## 复现

```bash
python backend/tools/fix_questions.py        # 应用全部规则并写回 questions.json（幂等）
python backend/tools/validate_questions.py   # 结构与文本健康度校验
```
