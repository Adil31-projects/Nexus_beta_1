# NEXUS modular architecture

The former `ui.py`, `core.py`, `skills.py`, `storage.py` and `voice.py` implementations are retained as `legacy.py` modules inside their new packages. This avoids a destructive rewrite and provides a compatibility bridge while features are migrated.

- `app/`: composition root and lifecycle.
- `ui/`: Qt presentation; existing window implementation is in `legacy.py`.
- `core/`: orchestration, task routing, context, memory and events.
- `providers/`: provider contract and registry.
- `voice/`: STT/TTS interfaces and Vosk adapter.
- `agent/`: planning, validation, permissions and execution.
- `computer/`: desktop automation adapters.
- `integrations/`: WhatsApp, Telegram, GitHub and web boundaries.
- `skills/`: skill system compatibility layer.
- `security/`: credentials and access control.
- `storage/`: persistence compatibility layer.
- `network/`: retry and rate limiting.
- `monitoring/`: performance and diagnostics.
- `tests/`: architecture smoke tests.

This is the first structural migration step. Not every legacy feature has been rewritten or moved into its final module yet; existing implementations remain available for incremental migration.
