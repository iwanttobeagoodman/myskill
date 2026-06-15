---
name: mobile-source-atomic-docs-authoring
description: 从 Android/移动 App 源代码直接抽取真实功能、落库影响、枚举约束、初始化口径，并生成原格式 atomic/verify/init JSON 原子功能点文档；适用于没有现成原子文档，或需要按最新源码重做原子功能点文档并供 MobileWorld 任务生成使用。
---

# Mobile Source Atomic Docs Authoring

## 目标

本 skill 合并了两类能力：

1. **从源代码直接生成原子功能点文档**：扫描 App 源码、数据库 schema、Repository/DAO 写库路径、UI 入口和枚举/选项，生成原格式三份 JSON 文档。
2. **保证文档可被后续任务生成使用**：每个功能点必须能追溯到可验证 check 点、可初始化数据和明确枚举/允许值，避免后续 MobileWorld/BaseTask 任务生成时出现幻觉校验或错误枚举。

当用户要求“根据源代码生成/更新原子功能点文档”“补齐 verify/init 原子点”“从源码直接产出原格式功能点文档”“为任务生成准备 atomic docs”时，必须使用本 skill。

## 输入

用户通常需要提供：

- App 源码根目录，例如 `<project_root>`；
- 目标输出目录；若未指定，默认输出到 `<project_root>`；
- 可选：App 名称、包名、数据库名、已有 mockapps_docs、旧 atomic docs、任务定义目录。

如果用户只给源码目录，也应先自动发现：

- Android package/applicationId；
- Room Database / SQLiteOpenHelper / DataStore / SharedPreferences / KV 表；
- seed asset DB、migrations、默认账号/默认数据；
- UI 导航入口、按钮动作、表单字段、枚举选项。

## 输出物：原格式三份 JSON

默认生成到目标项目或用户指定目录：

- `atomic_function_points.json`
- `verify_atomic_function_points.json`
- `init_atomic_function_points.json`

要求：

- 文件内容必须是合法 JSON；
- 不要输出 Markdown 表格作为最终产物；
- 如历史原因要求 `.md` 扩展名，内容仍必须保持 JSON；
- 三份文档之间的功能名称、Check点ID、影响表/键必须互相可追溯。

## 总体原则

### 源码优先，不凭直觉猜测

事实来源优先级：

1. DB schema：Room `@Entity`、DAO、Database、Migration、SQLiteOpenHelper、资产库、建表 SQL；
2. 写库路径：Repository/ViewModel/UseCase/DAO 中的 insert/update/delete/upsert/execute SQL；
3. UI 触发路径：Compose/View/XML、导航、按钮、表单提交、菜单动作；
4. UI 选项列表：`ChoiceSheet`、Spinner、RadioGroup、Dropdown、固定 list；
5. 语言级枚举：Kotlin/Java `enum class`、sealed class、常量 object；
6. 默认值/种子数据：仅在 UI/enum/常量没有更直接来源时兜底；
7. 旧文档/旧 dump：只能作为参考，不能覆盖最新源码，除非源码存在迁移/兼容逻辑。

禁止：

- 根据文案、产品常识或旧工程猜枚举值；
- 把 UI 没实现或没有持久化的动作写成可稳定 DB 校验；
- 把表单字段误拆为顶层原子功能点；
- 生成 verify 时漏掉允许值集合；
- 生成 init 时假设某表/键可写但没有源码或 schema 依据。

### 原子功能点建模口径

原子功能点应表示“用户完成的最小业务动作”，而不是单个字段。

正确示例：

- 新增课程；
- 编辑课程；
- 删除课程；
- 创建计划；
- 发送聊天消息；
- 加入社团；
- 修改课表皮肤；
- 开启/关闭某设置。

不应作为独立原子功能点的示例：

- `title` 字段；
- `allDay` 字段；
- `cycle` 选项；
- `remindEnabled` 开关；
- `createdAtMillis` 字段。

这些字段应写入 verify 的“枚举值/可选项表”或功能 check 点的字段约束。

## 文档 1：atomic_function_points.json

### 必须字段

```json
{
  "headers": ["功能名称", "功能分类", "影响表", "影响字段 / 键", "变更说明", "代码依据"],
  "rows": []
}
```

每行要求：

- `功能名称`：动宾短语，描述用户动作；
- `功能分类`：如 `设置`、`课程`、`聊天/社交`、`计划`、`笔记`、`账号` 等，按目标 App 实际模块命名；
- `影响表`：真实表名、KV 表名、SharedPreferences/DataStore 文件名，或明确写 `log_event` / `无持久化`；
- `影响字段 / 键`：真实列名、JSON key、KV key；
- `变更说明`：insert/update/delete/upsert/append JSON/写日志/无持久化；
- `代码依据`：精确到类/函数/文件，优先写 `Repository.method`、`Dao.method`、`ViewModel.action`。

### 示例

```json
{
  "headers": ["功能名称", "功能分类", "影响表", "影响字段 / 键", "变更说明", "代码依据"],
  "rows": [
    {
      "功能名称": "发送聊天消息",
      "功能分类": "聊天/社交",
      "影响表": "app_state",
      "影响字段 / 键": "chat_conversation_messages",
      "变更说明": "向 JSON 数组追加一条消息，包含 chatId/text/fromMe/sentAtMillis",
      "代码依据": "LocalAppRepository.appendChatConversationMessage"
    }
  ]
}
```

## 文档 2：verify_atomic_function_points.json

### 必须包含两张表

```json
{
  "tables": [
    {
      "headers": ["领域", "字段/键", "可选值（以代码为准）", "代码依据", "是否人工验证"],
      "rows": []
    },
    {
      "headers": ["功能名称", "Check点ID", "Check点描述", "校验方式（建议）", "关键代码", "是否人工验证"],
      "rows": []
    }
  ]
}
```

### 表 1：枚举值/可选项表

用途：约束任务生成和 evaluator 校验时的允许值集合，防止 hallucination。

每个需要约束的字段都应有一行，例如：

- 设置项可选值；
- 表单 Dropdown/Radio/ChoiceSheet 选项；
- enum class 所有值；
- 布尔值实际存储形态，例如 `"true"/"false"` 字符串、`0/1` 整数、JSON boolean；
- 时间格式，例如 `HH:mm`、epoch millis、ISO date；
- JSON schema，例如数组元素字段。

字段说明：

- `领域`：模块或业务域；
- `字段/键`：真实列/键/JSON 字段；
- `可选值（以代码为准）`：精确列出值，或写清格式约束；
- `代码依据`：UI 选项/enum/常量/默认值所在代码；
- `是否人工验证`：`true` 表示需要真机/AVD 手工确认；`false` 表示源码证据已足够。

### 表 2：功能 check 点表

要求：

- 每个 atomic 功能点至少有一个 check 点；
- Check点ID 使用稳定编号，例如 `V001`、`V002`；
- 一个功能点可有多个 check 点；
- check 点必须描述“动作完成后的可验证状态”，不能只重复操作步骤；
- `校验方式（建议）` 应尽量可执行，例如 SQLite SQL、JSON parse、SharedPreferences XML 读取、DataStore 读取、日志表查询；
- `关键代码` 写明 evaluator 可依据的源码位置或 DAO/Repository 方法；
- 如果无法稳定校验，必须明确写出原因和可替代弱证据。

示例：

```json
{
  "功能名称": "发送聊天消息",
  "Check点ID": "V023",
  "Check点描述": "app_state.chat_conversation_messages 中存在目标 chatId 的用户发送消息，text 与任务要求一致，fromMe=true",
  "校验方式（建议）": "SELECT value FROM app_state WHERE key='chat_conversation_messages'; 解析 JSON 数组并匹配 chatId/text/fromMe",
  "关键代码": "LocalAppRepository.appendChatConversationMessage; ChatConversationScreen.onSend",
  "是否人工验证": false
}
```

## 文档 3：init_atomic_function_points.json

### 必须字段

```json
{
  "headers": [
    "Init 原子功能（可重置项）",
    "影响表/键",
    "初始化方式（sqlite）",
    "允许值/约束",
    "Verify Check 点",
    "校验方式（sqlite）",
    "是否建议初始化",
    "备注",
    "是否人工验证"
  ],
  "rows": []
}
```

### 行内容要求

- `Init 原子功能（可重置项）`：可被任务初始化阶段重置的最小状态；
- `影响表/键`：真实表/列/key；
- `初始化方式（sqlite）`：可执行 SQL 或明确说明非 SQLite 存储的初始化方式；
- `允许值/约束`：引用 verify 枚举表，或写明格式/JSON schema；
- `Verify Check 点`：引用 `Vxxx`；
- `校验方式（sqlite）`：初始化后可验证语句；
- `是否建议初始化`：`true/false`；
- `备注`：说明幂等性、是否会影响 UI、是否需 force-stop；
- `是否人工验证`：是否需要真机/AVD 确认。

原则：

- init 文档必须服务于可重复任务生成；
- 不再单独维护 `init_data_items.json`；相关内容合并到本文件；
- 对 Room/SQLite 表，应提供幂等 SQL 模板；
- 对 SharedPreferences/DataStore，应说明文件路径和可执行替代方案；
- 不确定可写时不要强行写 `是否建议初始化=true`。

## 从源码生成文档的最小工作流

### 1. 识别项目和存储

扫描：

- Gradle applicationId/package；
- Room `@Database`、`@Entity`、`@Dao`；
- migrations；
- `createFromAsset` / assets 下的 `.db/.sqlite`；
- SQLiteOpenHelper；
- SharedPreferences/DataStore/MMKV/自定义 KV；
- 网络/后端写入是否有本地缓存。

产出内部清单：

- package name；
- db name/path；
- table/column/schema；
- key-value keys；
- seed data 和默认账号；
- 写入 API。

### 2. 扫描写库路径

重点搜索：

- `insert` / `update` / `delete` / `upsert`；
- DAO 方法；
- Repository 方法；
- ViewModel 调用；
- `SharedPreferences.Editor.put*`；
- DataStore `edit`；
- JSON append/remove；
- log/event 埋点写入。

把“用户动作 → 写库方法 → 表/字段/键”串起来，形成 atomic rows。

### 3. 扫描 UI 触发路径

确认每个功能点是否真的可由用户触发：

- Compose `Button` / `IconButton` / `Clickable` / `DropdownMenu`；
- XML `onClick` / Adapter item action；
- Navigation route；
- Dialog/BottomSheet/Form submit；
- 菜单、长按、滑动删除等。

如果存在写库方法但无 UI 入口：

- 可在文档备注中标注“源码存在但未确认 UI 入口”；
- 不应默认作为可生成任务的高优先功能点。

如果 UI 有但无持久化：

- atomic 中仍可列出；
- `影响表` 写 `无持久化` 或只写 `log_event`；
- verify 中说明无法稳定 DB 校验或只能校验日志/弱证据。

### 4. 抽取枚举/允许值

必须为 verify 表 1 补齐：

- 所有 Dropdown/Radio/ChoiceSheet 选项；
- enum/sealed class；
- 状态机常量；
- 默认值；
- 字段格式；
- JSON schema。

每个枚举/允许值必须写代码依据。不能写“可能是/例如/常见为”。

### 5. 生成 check 点

为每个 atomic row 生成至少一个 V 编号 check 点。

推荐 check 点类型：

- 行存在：`SELECT COUNT(*) ...`；
- 字段等值：`SELECT col FROM table WHERE ...`；
- 行删除：`COUNT(*)=0`；
- JSON 包含：读取 value 后 parse JSON；
- 日志证据：`log_event` 中存在 action 和 payload；
- 顺序证据：log_event 时间/自增 id 顺序；
- 时间容忍：epoch millis 在合理区间，或仅校验非空/单调。

### 6. 生成 init 点

为任务生成中可能需要复位的状态创建 init rows：

- 设置项恢复默认值；
- 删除任务生成的唯一文本/唯一 id；
- 清理 log_event 中任务相关事件；
- 重置 JSON 数组中的目标元素；
- 恢复已加入/已点赞/已收藏状态；
- 课程/计划/笔记等 CRUD 目标数据的删除或置初值。

所有 init 语句应尽量幂等。

### 7. 自检和交叉一致性

提交前必须检查：

- 三份 JSON 均可被 `python -m json.tool` 解析；
- atomic 中每个 `功能名称` 在 verify 表 2 至少出现一次；
- verify 表 2 的每个 Check点ID 在 init 中引用时拼写一致；
- verify 表 2 中涉及枚举/状态/格式的字段，在 verify 表 1 有来源行；
- init 中 `允许值/约束` 能追溯到 verify 表 1 或明确 schema；
- 没有把字段当成顶层功能点；
- 没有用旧文档覆盖最新源码；
- 无持久化功能已明确说明校验限制。

## 面向后续 MobileWorld 任务生成的兼容约束

生成的 atomic docs 应能直接指导 BaseTask/Android task 生成：

- 每个 task 必须能追溯到 `功能名称` 和 `Check点ID`；
- 后续任务的 evaluator 应优先使用 verify 中的 SQLite/JSON/DataStore 检查；
- task 的 init 应优先使用 init 文档中的幂等重置项；
- 如果任务需要 mockapps_docs 中的信息，必须把必要事实复制到任务 `goal` 或 `relevant_information`，不能运行时读取文档；
- Check点数量可作为难度参考：
  - simple：1–3 个 check；
  - medium：4–7 个 check；
  - complex：8+ 个 check 或跨模块/顺序链。

去重建议：

- 为每个候选任务计算操作签名；
- 仅参数不同但操作结构相同的任务视为同质化；
- 签名可包含：模块、动作类型、影响表/键集合、check 点集合、是否有顺序链。

## 特殊场景处理

### 聊天/社交

必须先判断：

1. UI 行为是否实现；
2. 是否持久化到 Room/KV/JSON/log_event；
3. 是否可稳定 verify。

常见拆分：

- 打开列表/详情：可能只有 log_event；
- 点赞/收藏/加入：通常写状态表或 JSON id 集合；
- 发送消息/评论：通常 insert 行或 append JSON；
- 重复加入/重复点赞：需要校验去重或 repeat log_event。

### 表单型动作

如创建计划、创建笔记、手动添课：

- atomic 只写“创建/保存/编辑/删除”动作；
- verify 表 1 写字段允许值；
- verify 表 2 写完成后整行/字段 bundle 校验；
- init 写幂等删除或恢复 SQL。

### 时间和排序

若涉及 `created_at`、`updated_at`、`timestamp`、`sentAtMillis`：

- 判断源码使用 Android 设备时间、SQLite 默认时间还是固定 seed；
- verify 不要要求与主机当前时间严格一致；
- 推荐校验非空、范围、单调、相对顺序；
- 若后续任务需要稳定显示顺序，应在 init/备注中说明需要同步设备时间或使用 seed 之后的时间。

### 无法稳定校验的功能

如果功能只改变 UI 临时状态、动画、页面展开折叠等：

- atomic 可列为 `无持久化`；
- verify 明确“无法通过 DB 稳定校验”；
- 不建议用于自动化任务，除非有可观测日志或辅助状态。

## 推荐执行命令/方法

在实际生成文档时可使用以下本地检查：

```bash
find <project_root> -type f \( -name '*.kt' -o -name '*.java' -o -name '*.xml' -o -name '*.sql' \) | sort
```

```bash
grep -R "@Entity\|@Dao\|@Database\|insert\|update\|delete\|upsert\|SharedPreferences\|DataStore\|log_event" <project_root>
```

```bash
python -m json.tool atomic_function_points.json >/dev/null
python -m json.tool verify_atomic_function_points.json >/dev/null
python -m json.tool init_atomic_function_points.json >/dev/null
```

## 最终交付说明模板

完成后向用户简要说明：

- 输出目录；
- 生成/更新的三份文件；
- 发现的主要存储：数据库、KV、日志表；
- 功能点数量、check 点数量、init 点数量；
- 哪些枚举/初始化项需要人工验证；
- 是否有 UI 已实现但无持久化、或源码写库但 UI 入口未确认的功能。
