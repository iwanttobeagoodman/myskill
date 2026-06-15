---
name: mobile-composite-task-graph-builder
description: Build lightweight action@V variable composition graphs for Android mobile task synthesis. Use when abstracting each verified atomic task as an action plus variable binding V, then composing actions with AND, CHAIN, SELECT, and THINK parameter-slot relations before Python implementation research.
---

# Mobile Composite Task Graph Builder

Use this skill for the **lightweight graph-design stage**. It builds compact composition graphs from atomic operations and variables. It must not generate Python code or embed Python implementation details.

## Core abstraction

An atomic task is abstracted as:

```text
action@V
```

Here `V` means **Variable / parameter binding**, not checkpoint ID.

- `action`: the atomic function/action. Prefer a stable ID derived from verified simple task class names under the `simple/` directory, with the atomic docs `功能名称` as the display/semantic name.
- `V`: a named variable binding object containing parameters such as target object/resource, content value, setting value, filter value, switch value, or a value derived from a previous node.
- SQL, verifiers, checkpoint details, helper methods, imports, and Python code are researched later by `mobile-composite-task-from-graph`.

Example:

```text
ExampleActionClass@V_target_object
ExampleFollowupActionClass@V_same_output_from_n1
```

The graph is built by repeatedly adding relation types:

```text
and | chain | select | think
```

`think` is an implicit parameter-slot resolution operator. It does **not** add a user action node or alter the action topology; it replaces one explicit parameter value `v` in an action variable slot with a natural description `Q` that can be uniquely resolved from **UI-visible initial app state**. `Q` must replace the explicit answer, not merely append clues after the resolved value has already been stated. Do not base `Q` on fields whose UI visibility has not been established for the current app/task path.

## Meaning of the relations

### AND

Independent combination: multiple `action@V` nodes must all be completed, and their order is essentially exchangeable.

### CHAIN

Data/state transfer: a predecessor action produces an output `X`, and a successor action must consume that same `X`.

Example:

```text
create_or_update_object@V1 -> followup_action@V_same_output_from_n1
```

### SELECT

Object/value selection: choose exactly one concrete object or value from visible candidates, then bind that selected object/value to a downstream action variable.

`select` is **not** an if/else branch over a produced value, and it is **not** CHAIN. It should not create fake wrong action branches. The selected object/value is the output of the SELECT relation; later actions that operate on that same object must be connected with CHAIN.

Canonical form:

```text
SELECT(selector_node, slot=name, candidates=[v1, v2, v3], selected=v*) -> CHAIN(consumer uses selected name)
```

Rules:

1. include one selector node/action or selector relation that corresponds to the act of choosing an object/value;
2. include 2-3 realistic candidates when possible;
3. mark exactly one candidate as `selected=true`;
4. expose the selected binding through `selected` / `outputs`;
5. use CHAIN, not SELECT, when a later node consumes the selected object.

Example:

```json
{
  "type": "select",
  "selector": "n1",
  "selects": "target_object",
  "selected": {"var": "target_object", "value": "$n1.target_object"},
  "candidates": [
    {"label": "目标候选对象", "param_ref": "P_target_object", "selected": true},
    {"label": "相似候选对象 A", "param_ref": "P_distractor_a", "selected": false},
    {"label": "相似候选对象 B", "param_ref": "P_distractor_b", "selected": false}
  ],
  "rule": "choose one concrete object/value; downstream actions use the same selected object/value"
}
```

Do **not** use `branches`, `condition`, or `correct=true` to model SELECT. If a design needs an if/else decision, redesign it as THINK on a parameter slot plus ordinary AND/CHAIN/SELECT relations.

### THINK

Implicit parameter resolution: replace an explicit variable-slot value `v` with a description `Q` that requires information retrieval, filtering, light reasoning, and distractor exclusion over UI-visible initial app state, embedded visible text, or observable historical state.

THINK does **not** change the action structure. It is not an extra UI step in the graph. The action still executes with the resolved value `v`; only the user-facing parameter wording changes from `v` to `Q`.

Formal intent:

```text
Think(slot, v, Q), with Resolve(Q, UI_visible_init) = v and v unique
```

Hard THINK constraints:

1. **UI visibility first**: every clue in `Q` must be visible to a GUI-only solver in the app, or the graph must cite verified UI evidence that the clue is exposed. Raw ids, implementation flags, event/log-only anchors, hidden columns, and any field not proven visible for the current app are invalid. Data existence is not visibility: DB rows, schema names, model properties, DAO queries, or source fixtures alone are insufficient.
2. **THINK must create a reasoning need**: the user-facing task must not already provide the resolved slot value `v` in a way that uniquely determines the answer. If `v` is explicitly stated, either omit THINK for that slot or replace the explicit value with a useful visible clue `Q`.
3. **No field hard-coding**: do not maintain a universal allowlist/denylist of field names. A field is allowed only when current app evidence or verified atomic tasks show it is rendered on the solver's reachable UI path; otherwise it is not valid THINK material, regardless of the field name.
4. **No generation counters**: do not create query anchors or user content that looks like a task number, for example `第17轮`, `第17组`, `第17版`, `17号线索`, or appending `17` to every generated content item, unless that number already exists as genuine user-visible seed content and is not just the graph index.
5. **Natural clue density**: use one or two meaningful visible clues, not a pile of implementation attributes. Prefer clues from ordinary user-facing content or UI-exposed metadata in the current app domain.
6. **Graph-local proof**: each THINK relation must include a structured `ui_visibility_proof` explaining where a GUI solver can see the clue, plus a `uniqueness_proof` showing exactly one UI-visible candidate resolves. A vague statement like “field X is visible in list/detail” or “only one should match” is not enough.
7. **Exactly one solution**: THINK is invalid if `Q` can resolve to zero or multiple candidates. Provide `candidate_count: 1`, the predicate used to count candidates over the UI-visible candidate set, and representative distractors that fail specific clue conditions. If count is not 1, add or adjust visible anchors/disambiguating clues. A free-text claim such as “唯一/only one should match” is not sufficient.
8. **Collision-aware design**: before finalizing `Q`, list plausible collisions: candidates that match the main clue, candidates that share the same label/title/name, and candidates that match only part of the clue. The graph must either prove they do not match or add a second visible clue / visible anchor so exactly one remains.
9. **Useful visible anchors over logs**: when an anchored THINK is needed, design an information anchor that is visible in the app and useful for reasoning. Do not use log/event-only anchors as the clue; logs may exist for implementation diagnostics but cannot be the solver-facing reasoning material.
10. **Deep corpus preference**: when the current app exposes a large visible record/content corpus, prefer THINK that searches that corpus and then follows a visible association to the action target. This should stay app-agnostic: use whatever high-cardinality visible collection the app actually renders.
11. **Answer-leakage audit**: reject THINK wording if any clue directly names, uniquely aliases, or is the normal UI label for the resolved slot value `v`. This is app-agnostic: if the action slot is an object/person/resource/container/category/etc., do not put that object's visible name, owner/author/sender/publisher name, title, handle, SKU, account number, or other direct lookup key in `Q` when that value itself resolves the slot. Either use the exact value without THINK, or hide it and use independent visible evidence.

Weak-THINK patterns to reject:

- `Find the record sent/published/owned by <target person>, then act on that person/container` when `<target person>` is the resolved action target or directly determines it. The clue gives away the answer.
- `Find <target object> whose description/status also says ...` when `<target object>` is already the resolved value. The added clue is decorative.
- `Find the item with visible title/name/code <target label>` when the action slot is that same item; this is just direct selection, not THINK.

Stronger app-agnostic replacements:

- Use **two or more visible non-answer clues** in a rendered corpus that jointly identify exactly one record/container, e.g. “the only visible record containing both clue A and clue B”, then act on the associated target.
- Use a visible attribute that is not the target label but uniquely resolves it, e.g. a rendered description, category+timestamp, status+amount, content+media type, note phrase+location, or two partial-match-excluding conditions.
- If the UI reveals the target only after opening the clue-bearing record, wording may say “open/use the associated object/owner/container/publisher” but must not name that associated value in `Q`.


UI visibility proof standard:

- `ui_visibility_proof` must be structured, with at least: `proof_type`, `ui_surface`, `access_path`, `field_or_content`, `proof_ref`, and `not_db_only: true`.
- Accepted proof types are app-agnostic but must demonstrate rendering, for example: verified atomic task text that requires viewing/using the value; layer/accessibility cache showing the value on screen; screenshot/runtime observation; or source UI binding that maps the specific field/content to a rendered component on a reachable screen.
- Source code proof must be a UI binding/rendering proof, not only a database/entity/DAO definition.
- If no proof shows the clue is rendered before the solver must act, do not use that field/content in THINK; choose a different visible anchor surface.
- Do not let graph_context assertions override this: graph_context can suggest surfaces, but graph-local THINK still needs rendering evidence or a repair request.

Good THINK sources:

- existing user-facing content, UI-visible history/records, labels, descriptions, settings, or metadata from the current app domain;
- harmless embedded **visible information anchors** inserted by the task initializer, only if surfaced in visible app content before the solver must act;
- multiple visible distractors that make the resolved value non-obvious but still unique.

High-cardinality/deep-corpus THINK:

- Prefer THINK over large UI-visible collections discovered for the current app, such as history records, user-generated content, item lists, documents, transactions, media entries, notifications, notes, comments, or any domain-specific corpus with many visible records. Do not hard-code the corpus type; choose it from the app evidence.
- Strong generic pattern: **search visible corpus -> locate clue-bearing record -> infer associated object/resource/value -> act on that resolved slot**. The associated target may be a parent object, owner/author, linked resource, container, category, setting, or any app-domain object; the record-to-target path must be visible or UI-verifiable.
- Prefer clues that make GUI search space meaningfully large: an exact phrase in a visible record, a combination of visible record text plus visible timestamp/status/category/title, or two visible records that jointly identify one target.
- Add visible partial-match distractors deliberately: one candidate sharing the phrase but failing the second clue, one candidate sharing the second clue but not the phrase, or one nearby/similar visible record. Distractors must not change the final answer and must keep `candidate_count=1`.
- Do not use deep corpus THINK if the corpus is not rendered or reachable in UI, if the clue can only be found through hidden DB inspection, or if the record-to-target association is not observable/inferrable to a GUI solver.
- Avoid shallow THINK that only filters a tiny top-level list unless the app lacks a larger visible corpus or the user explicitly requests it. Large search space is good only if uniqueness is guaranteed; hard THINK must be difficult, not ambiguous.

Visible information-anchor design:

- An anchor is useful only when it gives the GUI solver a visible clue, not when it writes a hidden event/log row.
- Anchor content should help construct a harder `Q`: e.g. a unique phrase, relationship between two visible records, category/date/value constraint, cross-surface clue, or exclusion clue among distractors.
- Prefer 2-3 step THINK when appropriate: search a high-cardinality visible corpus -> locate a clue-bearing record -> infer target object/value -> perform action on the resolved slot.
- Use distractors deliberately: add or select similar visible records that match some but not all clue conditions.
- Anchor must not pre-complete the target action or make the verifier pass without user action.
- Anchor text/content should be natural in the current app domain and should not look like a generated task id or artificial test marker.

Good THINK examples, written generically:

```text
Explicit: 对对象 A 执行动作
THINK: 对“可见记录里包含某段独特内容”的那个对象执行动作
Reason: the exact object value is hidden; the clue is visible and uniquely resolves to A.

Explicit: 选择资源 B
THINK: 选择“详情页/列表摘要中显示某个独特描述”的资源
Reason: the field is allowed only if the graph cites rendering evidence showing this description appears on a reachable UI surface.

Explicit: 对容器/会话/项目 C 执行动作
THINK: 对“同一可见历史/记录集合中同时出现线索 A 和线索 B 的唯一容器/会话/项目”执行动作
Reason: C is not named; the solver must search visible records, combine clues, then infer the associated target.

Explicit: 联系/处理人或所有者 D
THINK: 找到“内容为 X 且类型/状态/时间等可见属性为 Y 的唯一记录”，再联系/处理该记录关联的人或所有者
Reason: the owner/author/publisher name is hidden in the task text; it is discovered only after resolving the visible record.
```

Bad THINK examples, written generically:

```text
Bad: 对“内部字段 X 为 foo、隐藏字段 Y 为 bar、并且名称就是 A”的对象执行动作
Why bad: A already gives away the answer; X/Y are invalid unless proven UI-visible. There is no real THINK.

Bad: 找“由 A 发布/发送/拥有且内容为 X”的记录，然后对 A 执行动作
Why bad: if A is the resolved person/account/container, naming A directly leaks the answer. Use content/type/time/category or multiple non-answer visible clues instead, then say to act on the associated publisher/owner/container without naming it.

Bad: 找备注“蓝卡017号线索”的对象……
Why bad: it smells like a generated task index unless this exact note is genuine visible seed content.

Bad: 选择 raw id 为 42、event log 里出现过某事件的对象……
Why bad: raw ids and event logs are not GUI-visible task clues.
```

Graph JSON form:

```json
{
  "type": "think",
  "node": "n1",
  "slot": "target_object",
  "resolved_param_ref": "P_target_object",
  "query": "先在可见记录中找到包含某段独特内容且满足第二个可见条件的对象，再对它执行动作",
  "reasoning_steps": [
    "find the UI-visible anchor clue in a high-cardinality visible corpus when available",
    "follow the visible/UI-verifiable record-to-target association",
    "filter similar candidates using another visible condition",
    "resolve the unique target slot value"
  ],
  "visible_record_to_target_path": "visible clue-bearing record -> associated object/resource/value used by slot",
  "uniqueness_proof": {
    "candidate_set": "UI-visible objects/items reachable before the target action",
    "predicate": "all visible clue conditions in Q",
    "candidate_count": 1,
    "matched_ref": "P_target_object",
    "count_evidence": "graph-local evidence or setup plan showing exactly one visible match",
    "collision_check": "checked same-label/same-main-clue/partial-match candidates; all excluded by visible conditions",
    "post_anchor_candidate_count": 1
  },
  "distractors": [
    {"ref": "P_distractor_a", "matches": ["main visible clue"], "fails": ["second visible clue"]},
    {"ref": "P_distractor_b", "matches": ["second visible clue"], "fails": ["main visible clue"]}
  ],
  "ui_visibility_proof": {
    "proof_type": "verified_atomic_task | layer_cache_ui_text | source_ui_binding | runtime_observation",
    "ui_surface": "reachable screen/list/detail/control where the clue is rendered",
    "access_path": "steps available before the target action",
    "field_or_content": "the exact clue text/value",
    "proof_ref": "specific task/cache/source reference proving rendering",
    "not_db_only": true
  },
  "visible_anchor_plan": {
    "surface": "UI-visible record/content location with rendering proof",
    "operation": "insert_or_update_visible_hint",
    "content_role": "unique clue / distractor / disambiguating condition",
    "candidate_count_after_setup": 1,
    "not_log_only": true,
    "safety": "idempotent setup; does not pre-complete target action"
  },
  "evidence_refs": ["visible initial record / source content"]
}
```

When combining relations:

- THINK can be applied to any node variable slot in AND, CHAIN, or SELECT graphs.
- THINK should make SELECT better by making candidate labels/descriptions require resolution from data, but SELECT remains object choice.
- CHAIN should still prove same-object/state transfer after THINK resolves the source value.
## What belongs in graph JSON

Keep graph files small. Include:

- graph id, topology, and context reference;
- action nodes as `action@V`;
- variable references and lightweight variable definitions or references;
- relations: `and`, `chain`, `select`, `think`;
- for SELECT: selector node, selected slot/object, candidates, and exactly one `selected=true` candidate;
- short natural `goal_hint`;
- for THINK: `query`, resolved value/ref, structured `ui_visibility_proof`, collision-aware `uniqueness_proof` with `candidate_count: 1`, `visible_record_to_target_path` when using deep corpora, representative partial-match distractors, optional `reasoning_steps`, and optional `visible_anchor_plan`;
- dedup fingerprints;
- source references for later implementation research.

Do **not** include SQL, hook code, verifier code, full verified task source, import/base-class details, or implementation plans.

## Action source

Actions should be grounded in verified effective atomic functionality.

Preferred action identity:

1. Use verified simple task class names from `android_tasks/.../tasks/definitions/<app>/simple/*.py` as stable `action_id` when possible.
2. Map each action to the corresponding `功能名称` from `atomic_docs/atomic_function_points.json` as `display_name` / semantic label.
3. If class-name-to-function mapping is ambiguous, use a stable generated action ID and keep both `verified_refs` and `atomic_doc_ref`.


## Context input policy

`graph_context.json` / `graph_content` is generated by `mobile-composite-task-orchestrator`, not by this skill. This skill only consumes it as an optional action/content index.

The context may help identify:

- verified action IDs, display names, slots, outputs, and consumes;
- relation semantics;
- compact summaries of current DB/content and observable app history;
- source refs and evidence entry points for later implementation.

This skill must not:

- build, trim, refresh, or expand `graph_context.json`;
- treat context parameters or content summaries as a whitelist;
- create a global reusable `parameters` / `variables` library;
- copy only verified simple task parameters when richer DB/source evidence is available.

Each graph should carry its own local variable bindings, THINK query/resolved value/uniqueness evidence/UI-visibility proof, SELECT candidates, and dedup fingerprints. A graph may reference a parameter not predeclared in the context if graph-local evidence is sufficient for the implementation stage to verify it.

## Parameter and variable source policy

Do **not** only reuse parameters found in verified simple tasks or in `graph_context.json`. Verified simple tasks prove the action is implementable, but their concrete parameters are only examples; the context is an index, not a candidate universe.

For graph-local variable choices, use this priority order:

1. freshly inspected source/shipped DB rows, asset DBs, seed data, fixtures, or observable app history;
2. app source / DAO / UI filters proving those rows are visible/selectable;
3. harmless initializer anchors proposed locally for THINK uniqueness;
4. verified simple task parameters only as implementation examples or last-resort fallback;
5. generated natural text values for content fields, especially when the user action creates `X` for CHAIN.

For each non-obvious parameter, keep compact local evidence in the graph. Prefer varied natural targets across graphs: different entity/resource/content/setting categories appropriate to the current app domain.

Avoid user-visible values containing internal scaffolding terms such as `原子任务`, `组合任务`, `测试`, `checkpoint`, `验证`, `数据库`, `SQL`, `graph`, `artifact`, or raw IDs like `V001` unless the app itself displays them.

## Optional context reference

For batch generation, graphs may reference the context file produced by the orchestrator:

```json
"context_ref": "./graph_context.json"
```

Do not assume a `drafts/` subdirectory or `graph_registry.jsonl` unless the caller explicitly asks for them.

## Local variable bindings

`V` objects bind action slots to concrete parameters or previous outputs. Prefer defining them in the graph file, not in a shared context pool.

Normal variable:

```json
{
  "var_id": "V_action_target",
  "type": "binding",
  "bindings": {
    "target_object": {"param_ref": "P_target_object"},
    "content_value": {"resolved_value": "自然的用户内容"}
  },
  "natural_label": "对目标对象执行动作",
  "evidence_refs": ["source/fixture row + UI evidence shows target is visible"]
}
```

CHAIN variable using previous output:

```json
{
  "var_id": "V_same_output_from_n1",
  "type": "binding",
  "bindings": {
    "result_object": {"from_node": "n1", "output": "result_object"}
  },
  "natural_label": "刚产生的同一对象"
}
```

## Lightweight graph schema examples

### CHAIN

```json
{
  "schema_version": "action_variable_graph/v1",
  "graph_id": "example_chain_001",
  "app": "example_app",
  "context_ref": "./graph_context.json",
  "topology": "chain",
  "nodes": [
    {"id": "n1", "expr": "ExampleActionClass@V_primary_action", "action_id": "ExampleActionClass", "var_id": "V_primary_action", "outputs": {"result_object": "result_object"}},
    {"id": "n2", "expr": "ExampleFollowupActionClass@V_same_result_from_n1", "action_id": "ExampleFollowupActionClass", "var_id": "V_same_result_from_n1", "inputs": {"result_object": "$n1.result_object"}}
  ],
  "relations": [
    {"type": "chain", "from": "n1", "to": "n2", "pass": {"result_object": "$n1.result_object"}, "rule": "n2 uses the same object produced by n1"}
  ],
  "goal_hint": "对目标对象完成第一个动作，然后对刚产生的同一对象继续做后续动作。",
  "dedup": {"topology_fp": "chain(ActionA->ActionB)", "semantic_fp": "chain|action_a->action_b|same:result_object", "resource_fp": "target:example_object"},
  "source_refs": ["ExampleActionClass", "ExampleFollowupActionClass", "V_primary_action"],
  "status": "draft"
}
```

### SELECT + THINK

```json
{
  "schema_version": "action_variable_graph/v1",
  "graph_id": "example_select_think_001",
  "app": "example_app",
  "context_ref": "./graph_context.json",
  "topology": "select+chain+think",
  "nodes": [
    {"id": "n1", "expr": "ExampleActionClass@V_action_to_resolved_object", "action_id": "ExampleActionClass", "var_id": "V_action_to_resolved_object", "outputs": {"result_object": "result_object", "target_object": "target_object"}},
    {"id": "n2", "expr": "ExampleFollowupActionClass@V_same_result_from_n1", "action_id": "ExampleFollowupActionClass", "var_id": "V_same_result_from_n1", "inputs": {"result_object": "$n1.result_object"}}
  ],
  "relations": [
    {
      "type": "think",
      "node": "n1",
      "slot": "target_object",
      "resolved_param_ref": "P_target_object",
      "query": "先在可见记录集合里找到包含某段独特内容且满足另一个可见条件的记录，再处理与该记录关联的对象",
      "visible_record_to_target_path": "visible clue-bearing record -> associated object used by target_object",
      "reasoning_steps": [
        "search a high-cardinality visible corpus for the clue",
        "follow the visible/UI-verifiable association to the target",
        "exclude partial-match distractors",
        "resolve exactly one target"
      ],
      "uniqueness_proof": {
        "candidate_set": "UI-visible objects reachable before the target action",
        "predicate": "all visible clue conditions in query",
        "candidate_count": 1,
        "matched_ref": "P_target_object",
        "count_evidence": "after setup/evidence, exactly one visible candidate matches",
        "collision_check": "same-clue and partial-match candidates are listed as distractors and fail a visible condition"
      },
      "ui_visibility_proof": {
        "proof_type": "verified_atomic_task | layer_cache_ui_text | source_ui_binding | runtime_observation",
        "ui_surface": "reachable screen/list/detail where the clue-bearing record is rendered",
        "access_path": "steps available before target action",
        "field_or_content": "exact clue text/value",
        "proof_ref": "specific rendering proof, not just DB/source storage",
        "not_db_only": true
      },
      "distractors": [
        {"ref": "P_distractor_a", "matches": ["main clue"], "fails": ["second visible condition"]},
        {"ref": "P_distractor_b", "matches": ["second visible condition"], "fails": ["main clue"]}
      ],
      "evidence_refs": ["initial UI-visible records or visible_anchor_plan"]
    },
    {
      "type": "select",
      "selector": "n1",
      "selects": "target_object",
      "selected": {"var": "target_object", "value": "$n1.target_object"},
      "candidates": [
        {"label": "满足可见线索的目标对象", "param_ref": "P_target_object", "selected": true},
        {"label": "相似但不满足线索的候选对象", "param_ref": "P_distractor_a", "selected": false},
        {"label": "另一个可见候选对象", "param_ref": "P_distractor_b", "selected": false}
      ],
      "rule": "choose the resolved object/value, not an if/else branch"
    },
    {"type": "chain", "from": "n1", "to": "n2", "pass": {"result_object": "$n1.result_object"}, "rule": "n2 uses the same object produced by n1"}
  ],
  "goal_hint": "请根据那条可见线索找到对应对象，完成后续动作，并继续处理依赖同一输出的动作。",
  "dedup": {"topology_fp": "think(TargetSlot)+select(Object)+chain(ActionA->ActionB)", "semantic_fp": "think|visible_unique_clue|chain:same_output", "resource_fp": "resolved:target_object"},
  "source_refs": ["ExampleActionClass", "ExampleFollowupActionClass", "P_target_object"],
  "status": "draft"
}
```

## Relation rules

### AND

```json
{"type": "and", "nodes": ["n1", "n2"], "rule": "all goals must hold; no data dependency"}
```

### CHAIN

```json
{"type": "chain", "from": "n1", "to": "n2", "pass": {"result_object": "$n1.result_object"}, "rule": "same output is reused"}
```

### SELECT

```json
{
  "type": "select",
  "selector": "n1",
  "selects": "target_resource",
  "selected": {"var": "target_resource", "value": "$n1.target_resource"},
  "candidates": [
    {"label": "详情/摘要中包含独特描述的资源", "param_ref": "P_target_resource", "selected": true},
    {"label": "同类但描述不同的资源", "param_ref": "P_distractor_resource_a", "selected": false},
    {"label": "另一个同类资源", "param_ref": "P_distractor_resource_b", "selected": false}
  ],
  "rule": "select one concrete object/value; downstream nodes use CHAIN if they consume it"
}
```

### THINK

```json
{
  "type": "think",
  "node": "n1",
  "slot": "target_resource",
  "resolved_param_ref": "P_target_resource",
  "query": "先在某个可见记录集合里找到包含独特线索且满足第二个可见条件的记录，再选择与它关联的资源",
  "visible_record_to_target_path": "visible record -> associated target_resource",
  "uniqueness_proof": {
    "candidate_set": "UI-visible resources reachable before the target action",
    "predicate": "all visible clue conditions in query",
    "candidate_count": 1,
    "matched_ref": "P_target_resource",
    "count_evidence": "graph-local evidence or visible_anchor_plan count after setup",
    "collision_check": "representative same-clue/partial-match candidates are excluded by visible conditions"
  },
  "ui_visibility_proof": {
    "proof_type": "verified_atomic_task | layer_cache_ui_text | source_ui_binding | runtime_observation",
    "ui_surface": "reachable screen where the clue is rendered",
    "access_path": "steps available before target action",
    "field_or_content": "exact visible clue",
    "proof_ref": "rendering proof; DB/source storage alone is insufficient",
    "not_db_only": true
  },
  "distractors": [
    {"ref": "P_distractor_a", "matches": ["main clue"], "fails": ["second visible condition"]}
  ]
}
```

SELECT must have candidates and exactly one `selected=true`. THINK must have `query`, `resolved_param_ref` or resolved value, structured `uniqueness_proof.candidate_count == 1`, structured rendering-based `ui_visibility_proof`, distractor/collision evidence, and must not add an action node.

## Generation workflow

1. Read caller inputs and optional existing `graph_context.json` / action catalog. Do not create or mutate the context.
2. Select verified actions and graph-local variables using context as hints plus fresh DB/source evidence when available. Prefer high-cardinality UI-visible corpora for THINK when the app has them: choose a visible corpus, a clue-bearing record, a visible/UI-verifiable record-to-target path, and partial-match distractors. If anchored THINK is requested, choose UI-visible anchor surfaces and design clue/distractor content that increases reasoning difficulty without using hidden logs and still yields exactly one match.
3. Add nodes as `action@V`.
4. Add relations using `and`, `chain`, object-selection `select`, and parameter-slot `think`.
5. Put all concrete `V` bindings, THINK queries/resolved values/structured uniqueness proof with candidate_count=1/UI-visibility proof, visible anchor plans, reasoning steps, and SELECT candidates in the graph file.
6. Normalize fingerprints and avoid duplicated resources/topologies across requested graphs.
7. Write compact graph JSON files to the caller-specified output directory.

## Validation checklist

- every node expression is `action@V`;
- every action exists in the verified simple task set or optional context `actions`;
- every variable used by a node is defined locally in the graph or is a valid predecessor output binding;
- parameters are graph-local and include DB/source-backed values beyond only verified task examples when available;
- user-visible variable values are natural and do not expose graph/task indexes or generated serial-number wording;
- AND has no data dependency;
- CHAIN passes an actual predecessor output into successor variable;
- SELECT contains realistic candidates and exactly one `selected=true`;
- SELECT is not used as if/else branch logic;
- THINK clues are UI-visible, create a real need to resolve the slot, and are not based on internal-only or unproven-visible fields; structured visibility proof cites actual rendering evidence, not only DB/source storage;
- THINK has exactly one solution in the UI-visible candidate set (`candidate_count: 1`), with enough visible disambiguating clues or anchors to rule out all distractors;
- THINK uniqueness proof is structured and collision-aware: candidate_set, predicate, matched_ref, count_evidence, collision_check, and representative partial-match distractors are present;
- THINK uses high-cardinality/deep visible corpora when available rather than repeatedly relying on small obvious lists, and includes a visible record-to-target path;
- anchored THINK uses visible information anchors with meaningful clue content/distractors, not log/event-only anchors;
- THINK is not used when the resolved slot value is already explicitly supplied; the explicit value must be removed/replaced by the THINK clue;
- dedup fingerprints are present;
- graph JSON is compact and implementation-free.

## Final report

Report generated graph files, topology, `action@V` node list, relation summary, THINK slots, and major risks. Keep the report concise.
