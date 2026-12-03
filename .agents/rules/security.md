---
trigger: always_on
---
# Security & Guardrail Rules for Thalven AI

1. Never mount dynamic SQL (`execute_sql`) or unconstrained shell/filesystem tools.
2. Register ADK `BasePlugin` middleware on `Runner(plugins=[...])` in strict order:
   - `PolicyCheckPlugin` (tracks read-exposure flags in session state; blocks unapproved external egress)
   - `CallerScopePlugin` (enforces verified `tool_context.user_id` and tenant/clearance claims)
   - `ModelArmorScreenPlugin` (decodes Base64 via `with_decoded_base64`, screens via Model Armor `HIGH` prompt-injection threshold, redacts 10-digit account numbers to `******XXXX`)
3. `before_tool_callback` must return `None` to allow execution and a non-empty `dict` to block/override.
4. `validate_regex` must run with strict input-length caps and hard per-execution timeouts to prevent ReDoS.
