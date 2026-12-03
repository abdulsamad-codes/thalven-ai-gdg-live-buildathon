---
trigger: always_on
---
# Model & API Currency Rules for Thalven AI

1. Use only active December 2026 Gemini model IDs:
   - `gemini-4-hydrogen`, `gemini-4-carbon`
   - `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.5-flash-lite`
   - `gemini-3.8-live`, `gemini-3.8-live-extended-thinking`
   - `gemini-3.5-transcribe`, `gemini-3.8-flash-lite-tts`
   - `gemini-embedding-2`
2. Do NOT use `temperature`, `top_p`, `top_k`, or `task_type` (on `gemini-embedding-2`).
3. Always bound `max_output_tokens` on `GenerateContentConfig`.
4. Count tokens before calling `gemini-embedding-2` so inputs never silently truncate past 8,192 tokens.
5. Defensively L2-normalize all MRL vectors with dimension < 3,072 in Python.
