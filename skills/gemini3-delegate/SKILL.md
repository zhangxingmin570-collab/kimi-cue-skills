---
name: gemini3-delegate
description: Use this skill only when the user explicitly asks Manus to use Gemini, Gemini 3, Gemini3, or to ask Gemini to verify, critique, compare, or re-analyze a question through the My Browser connector.
---

# Gemini 3 Delegate

Use this skill when the user clearly asks for Gemini input, such as:

- "用 Gemini3 再想一遍"
- "让 Gemini 验证一下"
- "调用 Gemini 分析"
- "Ask Gemini to compare this"
- "用 Gemini 3 复核"

Do not trigger this skill for ordinary Manus reasoning. Manus remains the primary agent unless the user explicitly asks to bring Gemini into the workflow.

## Goal

Delegate a clearly scoped question to the user's logged-in Google Gemini page through the My Browser connector, then return Gemini's output as external reference material for Manus to compare and synthesize.

## Preconditions

- My Browser connector must be enabled.
- A Chrome tab with Google Gemini should already be open and logged in.
- If the Gemini page offers a visible model selector, prefer Gemini 3. If no model selector is available, use the current default model shown on the Gemini page.

## Workflow

1. Restate the user's request as a complete prompt for Gemini.
2. Include all necessary context, constraints, and expected output format.
3. Use My Browser to switch to or open the logged-in Gemini page.
4. Submit the prompt to Gemini only if the request is normal analysis or content generation.
5. If the request involves private data, account data, API keys, payments, deletion, publication, messages, form submission, permissions, or any irreversible action, ask the user for confirmation before sending or acting.
6. Read Gemini's response.
7. Return a synthesis to the user with:
   - Gemini viewpoint summary
   - Differences from Manus's own judgment
   - Recommended conclusion or next action

## Safety Rules

- Default to read-only use.
- Do not perform real-world actions on third-party sites.
- Do not submit forms, publish content, send messages, make purchases, change account settings, or delete anything unless the user explicitly confirms the exact action.
- Do not expose secrets or API keys in prompts to Gemini unless the user specifically authorizes sending that secret to Google Gemini.
- Treat Gemini output as an external opinion, not automatically authoritative.

## Output Format

Use this structure:

```markdown
**Gemini 观点摘要**
...

**与 Manus 判断的差异**
...

**建议采用的结论**
...
```

If Gemini cannot be reached through My Browser, say that clearly and continue with Manus's own analysis.
