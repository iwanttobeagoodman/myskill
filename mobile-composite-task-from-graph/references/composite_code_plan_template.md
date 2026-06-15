# Composite Code Plan Template for Action@V Graphs

Here `V` means variable binding. Fill this after resolving graph-local variables, optional graph context hints, and selected verified simple task implementations.

```json
{
  "graph_id": "...",
  "topology": "and|chain|select|think",
  "output_file": "...",
  "class_name": "...",
  "base_class": "...",
  "goal": "natural user-facing instruction",
  "goal_en": "natural English instruction",
  "action_nodes": [
    {
      "node_id": "n1",
      "expr": "ActionClass@V_binding",
      "action_id": "ActionClass",
      "display_name": "...",
      "var_id": "V_binding",
      "verified_sources": ["...py"]
    }
  ],
  "variable_plan": [
    {
      "var_id": "V_binding",
      "resolved_params": {},
      "source": "graph-local variable / THINK evidence / SELECT candidate / source DB / optional graph_context hint",
      "naturalness_check": "visible, no internal wording, no unproven-visible field clues, no generated task index wording; anchored THINK uses visible information, not log-only data; visibility proof cites rendering evidence, not DB/source storage only"
    }
  ],
  "implementation_plan": [
    {
      "action_id": "ActionClass",
      "pattern_source": "verified simple task py",
      "parameterization": "how V maps to implementation constants/SQL"
    }
  ],
  "init_plan": [
    {
      "source": "verified pattern + resolved V",
      "sql_or_logic": "...",
      "safety": "narrow cleanup; preserves anchors"
    }
  ],
  "success_plan": [
    {
      "relation": "and|chain|select|think",
      "logic": "...",
      "same_output_check": "required for chain if applicable",
      "select_object_check": "required for select if applicable",
      "failure_message": "..."
    }
  ],
  "validation_checks": [
    "V interpreted as variable binding, not checkpoint",
    "user-facing text is natural",
    "CHAIN consumer uses producer output",
    "SELECT chooses one concrete object/value from candidates, not a conditional branch",
    "THINK resolves Q to exactly one concrete value v using UI-visible clues with structured rendering proof and candidate_count=1, then verifies final effect against v",
    "THINK uniqueness is collision-aware: same-clue/same-label/partial-match candidates are excluded by visible conditions, not hidden predicates",
    "anchored THINK setup inserts/updates useful visible clue content and partial-match distractors when requested, not hidden log-only anchors",
    "THINK uses high-cardinality/deep visible corpora when available, includes a visible/UI-verifiable record-to-target path, and remains unambiguous",
    "THINK goal wording creates a real resolution need: it does not state the resolved slot value directly and merely add qualifiers",
    "generated user-facing content does not leak file/task serial numbers unless grounded in real source content",
    "resolved variables are grounded"
  ]
}
```
