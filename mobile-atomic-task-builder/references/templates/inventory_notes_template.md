# Initial-state inventory for {{APP_NAME}}

| candidate | source table/entity | id | visible label/text | current state | why visible | reset needed | success check |
|---|---|---:|---|---|---|---|---|
| {{task idea}} | {{table}} | {{id}} | {{label}} | {{field=value}} | {{UI query evidence}} | {{reset SQL}} | {{success SQL}} |

Rules:
- Use existing rows where possible.
- Prefer rows already active/unarchived/not deleted/not expired unless testing the opposite state.
- Record enough UI query evidence to avoid invisible targets.
