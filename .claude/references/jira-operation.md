# JIRA 操作规则

JIRA 单的创建与状态流转统一权威源。其他地方涉及 JIRA 操作时一律指向本文档；配套参数配置：[jira-story-params.json](jira-story-params.json)（按项目分节，Story 创建参数）。认证方式见 [token-authentication.md](token-authentication.md)（PAT Bearer）。

## 1. 创建 Story 单

### 1.1 通用规则（所有项目）

- **summary 必须英文**（与笔记 H1 同名），description 正文可中文
- 中文 payload 必须写临时 JSON 文件 + `--data-binary @file.json`（直接 `-d` 会报 Invalid UTF-8 start byte；Windows python 看不到 git bash 的 `/tmp`，临时文件放项目 `.tmp/` 或用 `cat file | python -c` 解析）；python 打印中文前置 `PYTHONIOENCODING=utf-8`
- 创建端点：`POST /rest/api/2/issue`；关联链接：`POST /rest/api/2/issueLink`
- 创建成功后立即删除临时 payload 文件
- 遇到 HTTP 400 "xxx是必需的" = 项目特有必填字段缺失 → 把解决后的结论补进 jira-story-params.json 对应项目节

### 1.2 项目参数（配置文件）

**创建前必读 [jira-story-params.json](jira-story-params.json)**，按目标项目取参数。字段总表：

| 字段 | API 字段名 | 必填性 | 说明 |
| --- | --- | --- | --- |
| 项目 | `project` | 必填 | `{"key": "IDC310GAC"}` 等 |
| 问题类型 | `issuetype` | 必填 | Story = `{"id": "10001"}` |
| 概要 | `summary` | 必填 | 英文标题 |
| 描述 | `description` | 必填 | 正文 |
| 模块 | `components` | 必填 | 如 `[{"name": "Diagnostic"}]` |
| 修复的版本 | `fixVersions` | 必填 | 项目内版本名（版本 id 归属见 §2.3 排错链） |
| 截止日期 | `duedate` | 必填 | 创建日 + 7 天 |
| Vehicle Variant | `customfield_15000` | 按项目 | IDC310GAC 必填，数组格式 |
| 经办人 | `assignee` | 必填 | 默认 `{"name": "Hua.Yao"}` |
| Implements_JRQ | `issuelinks` | 选填 | 链接需求单（type `implemented`） |
| Link to Problems | `issuelinks` | 选填 | 链接问题单（type `is solved by`） |

已配置项目：**IDC310GAC**（含 fixVersion 换算规则、变体示例、模板单 7833）、**D3ACYI / F4CMC / D1CYC / IDC310BAIC**（参数取自各项目 Story 模板单，components 均为 `sw-cp`）、**C097FAWVW**（J02 项目，含 Problem 类型实测参数：screen 无 description 字段、正文放 customfield_12007）。其他项目参数后续总结时补进配置文件。

### 1.3 创建步骤

1. 从 jira-story-params.json 取目标项目参数，组装 payload 写入 `.tmp/` 下临时 JSON
2. `POST /rest/api/2/issue` 创建，记下返回的 key
3. 创建关联链接 `POST /rest/api/2/issueLink`（需求单/问题单方向按配置文件 `issuelinks` 节）
4. 删除临时文件，向用户汇报 Story key + 链接

## 2. 状态流转

流转是关单/交付类外部动作，执行前先向用户确认方向。Problem 单与 Story 单两条独立流转主干。

### 2.1 Problem 单状态流转

#### 路线一：走向实施解决（问题成立）

```
OPEN（开启/新建）→ IN_ANALYSIS（分析中）→ ANALYZED（已分析）→ IMPLEMENTED（已实施）
```

适用场景：经评估确认为有效问题，并完成了修复方案的落地实施。RESOLVED 由测试侧回归后关，不替测试关单。

#### 路线二：走向关闭拒绝（问题不成立）

```
OPEN（开启/新建）→ IN_ANALYSIS（分析中）→ ANALYZED（已分析）→ REJECTED（已拒绝）
```

适用场景：经技术或业务分析后，发现属于非缺陷、无法复现或无需处理，予以驳回/拒绝。

#### 返工与重开机制（Reopen）

- `RESOLVED → REOPENED`：后续测试验收、Code Review 或实际使用中发现 Bug/遗漏，重新打开
- `REOPENED → IN_PROGRESS`：重新打开后再次投入修复与开发，继续推进循环

### 2.2 Story 单状态主干流转

#### 核心推进路径

```
OPEN（开启/新建）→ IN_PROGRESS（进行中/开发中）→ RESOLVED（已解决/已完成）
```

- OPEN：团队或开发者接单后流转至 IN_PROGRESS
- IN_PROGRESS：开发与自测完成后，正常交付流转至 RESOLVED

#### IN_PROGRESS 分出的其他终态分支

- `IN_PROGRESS → REJECTED（已拒绝）`：需求变更等原因驳回
- `IN_PROGRESS → DUPLICATED（重复单）`：重复提单

#### 返工与重新打开（Reopen）机制

- 无论是 `RESOLVED`（正常到达）、`REJECTED` 还是 `DUPLICATED`（终止态），后续测试、评审或复核中需要返工均可流转回 `REOPENED`
- `REOPENED → IN_PROGRESS`：再次投入新一轮开发修复

### 2.3 实操备注

- API：`GET /rest/api/2/issue/<key>/transitions` 查可用流转，`POST .../transitions` body `{"transition":{"id":"<id>"}}` 执行；必填字段按 400 报错补齐
- 流转可用项随当前状态变化（如"开放"态只见 More Info Needed / Start Analysis，进入 In Analysis 后才出现 Duplicated 等）
- 实测先例（2026-10-20，IDC310GAC-5861 同类 0x27 单）：`开放 → In Analysis → Analyzed → Implemented → 已解决（RESOLVED，resolution=完成）`

#### Problem 三步流转的 transition id 与必填字段（IDC310GAC 项目实测）

| 步骤 | transition id | 流转 | 必填字段 |
| --- | --- | --- | --- |
| 1 | `121` | OPEN → In Analysis | 无 |
| 2 | `31` | In Analysis → Analyzed | `customfield_12017`（英文根因描述）+ `duedate` + `fixVersions` |
| 3 | `41` | Analyzed → Implemented | `customfield_12305`（Link to Bugfix，easy-links 格式 `[{"key":"<story单号>"}]`，传字符串数组会报 expected Object）+ `customfield_12022`（Feature Test Results，英文测试结论） |

> **必填字段填法（2026-12-01 IDC310GAC-9962 实测）**：31/41 步的必填字段**放进 transition body 不生效**（仍报「不能为空」）——先 `PUT /issue/<key>` 写入字段（204），再 `POST .../transitions` 只传 transition id 即可通过。41 步除 Link to Bugfix 外还要求 `customfield_12022`（Feature Test Results）。

> **D31GWM 项目实测（2026-12-08 D31GWM-2648）**：Problem transition id 与 IDC310GAC 一致（121 → 31 → 41），31/41 步必填字段也一致。差异：**`customfield_12305` 必须传对象数组 `[{"key":"<story单号>"}]`**（PUT body 里）——传 easy-links JSON 字符串报 `data was not an array`；**Story 两步流转的 5 步（处理中 → 已解决）必填 `customfield_12022`**（英文测试结论，同样先 PUT 再 transition）。C097FAWVW 项目 Story 5 步同样必填 `customfield_12022`（2026-12-10 C097FAWVW-94 实测），transition id 4/5 一致。

> **项目工作流差异（2026-11-20 F4CMC-100/101 实测）**：IDC310GAC 项目链 Implemented 后还有「→ 已解决」流转；**F4CMC 项目 Problem 单到 Implemented 即终点**（只剩 Re-Open/Duplicated/Limitation，先例 F4CMC-99/102/103 均停在 Implemented）。F4CMC 的 31 步实测只必填 `customfield_12017` + `duedate`（fixVersions 未要求）。**修正（2026-12-15 F4CMC-184~199 十单实测）**：fixVersions 为空时 31 步必填（报「修复版本不能为空」）——先 PUT 补 `fixVersions`（F4CMC 项目 M110 版本 id=23946，从 Story 的 fixVersions 取）再走 31；F4CMC Story 的 5 步同样必填 `customfield_12022`（先 PUT 再 transition）。
>
> **customfield_12305 填法限制**：不能指向单子自身（easy-links 校验 `Cannot link to the issue itself`）；Problem 单无对应实施 Story 时需先建 Story（jira-story-params.json 参数）并流转已解决再回填——先例 F4CMC-100/101 → 新建 F4CMC-114（implemented 关联 CMCRXJ6B 需求单）。该字段在流转 body 直接填即可解除 41 步必填校验，事后也可 `PUT /issue/<key>` 单独改值；仅建 implemented issuelink 不满足校验。

#### Story 单两步流转的 transition id（「开放」态无直接解决流转）

| 步骤 | transition id | 流转 | 必填字段 |
| --- | --- | --- | --- |
| 1 | `4` | 开放 → 处理中 | 无 |
| 2 | `5` | 处理中 → 已解决 | 无（resolution 自动为完成） |

#### Requirement 单 Reviewed → Implemented（CMCRXJ6B 项目实测，2026-11-18）

| 步骤 | transition id | 流转 | 必填字段 |
| --- | --- | --- | --- |
| 1 | `261` | Reviewed → Implemented | 无（Linked Story 已解决即可，F4CMC-105 实测） |

> **C097FAWVWREQ 项目实测（2026-11-27，J02 v3 批次 14 张单）**：路线相同——开放 →(11) Reviewed →(261) Implemented，261 无必填字段（implemented 链 inwardIssue=Story 即满足校验）。注意部分需求单立项时已被流转到 Reviewed，此时 11 步会 400（流转不存在），直接走 261 即可。

> **11/261 步必填字段校验（2026-12-14 C097FAWVWREQ-1647/1648 实测）**：11 步 400 报「需求为 "System Requirement"/"Software Requirement" 时，"Implementation approach"、"Function Indicator"、"Fix version"、"Components"、"Verification Criterion" 必填」——多为立项时 components 漏填（对比同项目已流转单，PUT `{"fields":{"components":[{"name":"sw-cp"}]}}` 补齐即可），补后 11/261 均 204。

> **261 步工作流校验（2026-11-25 IDC310BAICREQ-6700 实测）**：当 Implementation approach=`New` 且 Function Indicator=`Functional` 时，校验器要求存在「is implemented by Story/Task/Requirement」关联，且**方向必须是 Requirement 单上的 inwardIssue = Story**（建链请求里 `outwardIssue` 填 Requirement、`inwardIssue` 填 Story；在 Requirement 上 GET 表现为 `inwardIssue` 条目）。方向反了（Requirement outward→Story）会报 `限制条件：Implementation approach是New，且Functional indicator是Functional，需要链接is implemented by Story or Task or Requirement`；该报错不能靠 transition body 的 fields 解除（这些字段不在流转屏上，PUT 也会报 not on the appropriate screen）。排查：对比已关闭同类需求（如 IDC310BAICREQ-1158）的 issuelinks 方向，`DELETE /rest/api/2/issueLink/<id>` 后按正确方向重建。

#### 流转 400 报错的排查链（2026-10-20 五张单实测踩坑）

1. **fixVersions 必须传单子所属项目的版本 id**：同名版本在不同项目 id 不同（实例：`T09-Y_G710v6_260915` 在 IDC310GAC 项目是 27818，传成其他项目的 27445 报无效值）。先 `GET /rest/api/2/issue/<key>?fields=fixVersions,versions` 或查项目版本列表拿本单项目的 id
2. **旧单可能残留跨项目无效字段值，先归一再流转**：6886 实例——components 残留无效 id 16068（跨项目）、versions 残留 27445，直接流转 400。先 `PUT /rest/api/2/issue/<key>` 归一（components 改有效 id 如 Diagnostic=20703、versions 清空 `[]`），再走三步流转
3. fixVersions 为必填不能传空——31 步报错时优先核对版本 id 归属，而非删字段
4. **41 步要求关联 Story 先到已解决/关闭**：Linked Bugfix 指向的 Story 单状态必须是 Resolved/Closed，否则报 `Please to Linked Bugfix or Story issues with status of Resloved or Closed.`（2026-11-17 F4CMC-99/102/103 实测）——先走 Story 两步流转（4→5），再回问题单走 41
