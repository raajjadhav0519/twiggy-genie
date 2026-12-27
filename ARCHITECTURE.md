# Architecture
Web UI -> /chat (agent) -> /mcp (same tools as external clients) -> core.py -> SQLite.
- One gate (`blocked`) for allergens and diet, applied at search, menu, cart, preview and place.
- Confirmation id lives in code: per user, single use, 5 minutes, bound to the exact cart. A prompt cannot forge it.
- Genie also requires a "yes" in a later turn than the preview.
- Restaurant descriptions are never returned by any tool, so injected text cannot reach a model.
- Ask vs act: the model asks one question only when there is no craving, cuisine or constraint.
- Limits: single process, chat memory in RAM, order status derived from elapsed time.
