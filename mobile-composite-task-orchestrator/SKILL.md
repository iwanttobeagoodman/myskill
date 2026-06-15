---
name: mobile-composite-task-orchestrator
description: Orchestrate Android mobile composite task synthesis after or alongside graph_context preparation by coordinating context-builder, graph-builder, and graph-to-task subagents. Use when planning multiple composite graphs, splitting graph-design/implementation work across subagents, deciding graph slices and diversity constraints, or running the end-to-end composite task workflow. For heavy graph_context/action catalog generation, invoke or reference $mobile-composite-task-context-builder instead of doing it inside this skill.
---

# Mobile Composite Task Orchestrator

Use this skill for the **main-agent orchestration stage** of Android composite task generation.

This skill coordinates the workflow. It does **not** own the detailed `graph_context.json` generation logic anymore. Delegate that stage to `$mobile-composite-task-context-builder` and treat its output as the shared action/content catalog.

## Responsibilities

### Own these

- Decide whether an existing `graph_context.json` is fresh enough for the requested composite-task work.
- Invoke or reference `$mobile-composite-task-context-builder` when context is missing, stale, too sparse, or too heavy to reason about inline.
- Review the generated context at a high level: actions indexed, major content categories, visibility risks, and evidence entry points.
- Create a subagent work plan: graph slices, domain slices, expected node counts, relation mix, diversity constraints, and freshness constraints.
- Decide what each subagent may use as shared context and what it must discover locally.
- Hand off graph design to `$mobile-composite-task-graph-builder` and task implementation to `$mobile-composite-task-from-graph` when requested.

### Do not own these

- Do not inline the full graph-context-building procedure here.
- Do not regenerate or expand `graph_context.json` manually when `$mobile-composite-task-context-builder` should handle it.
- Do not design all final graph JSONs here unless explicitly asked.
- Do not generate Python composite task files here unless explicitly asked.
- Do not put graph-local variable bindings, selected candidates, or final THINK queries into shared context as a reusable pool.
- Do not treat verified simple task parameters as the universe of allowed task targets.

## Workflow

1. **Locate or request context**
   - Find the intended `<graph_output_dir>/graph_context.json`.
   - If absent or stale, run/use `$mobile-composite-task-context-builder` to create or refresh it.
   - If present, inspect only enough to understand action coverage, content coverage, visibility quality, and evidence risks.

2. **Check orchestration readiness**
   - Ensure the context uses `schema_version: "action_catalog/v1"`.
   - Ensure it has actions with slots/outputs/verified refs.
   - Ensure it has current content summaries or evidence entry points.
   - Ensure THINK-supporting facts are marked UI-visible/UI-verified rather than internal-only.
   - If these fail, send the context back through `$mobile-composite-task-context-builder` with the specific gaps.

3. **Plan graph-building subagents**
   - Split by graph count, domain/content slice, relation pattern, action mix, and node range.
   - Prefer disjoint enough scopes or provide an explicit dedup rule.
   - Avoid duplicate resource fingerprints across subagents.
   - Assign freshness rules: each graph-local concrete variable must still be validated against current DB/source/fixtures.

4. **Hand off to graph-builder**
   - Give subagents the `graph_context.json` path, not a pasted large context dump unless necessary.
   - Ask graph-builder to generate compact action@V graph files using the existing context as an action/content index.
   - State that graph-builder must not regenerate or expand `graph_context.json`.

5. **Hand off to from-graph**
   - Ask from-graph to implement Python tasks from graph JSON.
   - Allow use of `graph_context.json` for actions/evidence.
   - Require validation of concrete variables against source DB/fixtures and graph-local evidence.

## Subagent prompt contract

For graph-design subagents, pass:

- `graph_context.json` path;
- assigned graph count/topology/node range;
- allowed relation types;
- required action/domain diversity constraints;
- required dedup/fingerprint rule;
- instruction that `current_content_index` is a discovery hint, not a candidate pool;
- instruction to put all concrete parameters, THINK queries, SELECT candidates, uniqueness proof, candidate-count evidence, distractors, UI-visibility proof, and optional visible information-anchor plan in the graph-local file;
- instruction that UI-visibility proof must cite rendering evidence, not only DB/source storage evidence;
- instruction that THINK queries must not mention facts not proven UI-visible for the current app;
- instruction that THINK must replace the explicit resolved slot value rather than add qualifiers after the answer is already given;
- instruction to prefer useful UI-visible information anchors over log/event anchors when anchored/embedded THINK is requested;
- instruction to use `high_cardinality_visible_corpora` when present for deep-corpus THINK design;
- instruction to avoid task-index-looking content such as “第17轮/第17组/17号线索” unless the number is real user-visible seed content, not a generation counter.

Do not pass a global `parameters`/`variables` pool unless the user explicitly wants reuse.

## Context-builder handoff prompt

When context must be created or refreshed, use a concise prompt like:

```text
Use $mobile-composite-task-context-builder to build/update <graph_output_dir>/graph_context.json for <app>. Index verified simple tasks, app source/seed DB/assets, layer cache, and fixtures. Keep it compact as action_catalog/v1; include actions, slots, outputs/consumes, current content summaries, UI-visibility classifications, high-cardinality visible corpora, visible information-anchor surfaces, evidence entry points, and subagent guidance. Do not create graph-local variables or final THINK/SELECT decisions.
```

## Validation checklist

- A fresh or accepted `graph_context.json` exists, or a context-builder handoff has been made.
- Context generation details are kept in `$mobile-composite-task-context-builder`, not duplicated here.
- The subagent plan names graph slices, relation mix, node ranges, diversity constraints, and dedup rules.
- Graph-builder instructions forbid regenerating or expanding `graph_context.json`.
- Graph-local files must contain their own variables, THINK/SELECT decisions, uniqueness evidence, UI-visibility proof, and optional visible anchor plan.
- Every planned subagent has a disjoint enough scope or a clear dedup rule.

## Final report

Report:

- `graph_context.json` path and whether it was reused or delegated to `$mobile-composite-task-context-builder`;
- high-level action/content coverage and notable risks;
- subagent plan summary;
- whether graph-builder/from-graph should be run next;
- any blocking gaps that should be fixed by context-builder before graph design.
