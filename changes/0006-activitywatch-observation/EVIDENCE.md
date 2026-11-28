# Change 0006 — evidence

## Implementation

- `python/ai_system/activitywatch_observation.py`: `ActivityWatchPolicy` (loopback-only, bounds, per-stream freshness), pure `project_activitywatch`, IO `fetch_activitywatch`, `read_activitywatch_snapshot`.
- `current_situation.py`: desktop observation carries `source` and `domain`; `build_current_situation_from_ai_dir` accepts a supplied desktop snapshot instead of the legacy coach file.
- `declared_intent_cli.py`: `--activitywatch`; unavailable server becomes an unavailable `activitywatch` observation, not a fallback.
- `tests/activitywatch_observation_smoke.py` (10 tests, in the broad smoke list).

## Verification

`nix develop path:/home/daniil/perseverance-ai -c bash dev/check.sh` — exit 0, `Standalone offline verification: PASS`; 123 Python sources compiled; all broad smoke scripts including the new suite; full task-initiation/public (43)/generated gates; 104 Markdown files link-checked.

New tests cover: titles/URLs absent from the whole projection; AFK lag within tolerance stays fresh; `afk` gives idle; stale streams give stale, never idle; incognito/non-web URLs give no domain; future/malformed events ignored with warnings; closed port and empty data give unavailable; non-loopback/https base URLs rejected; a real loopback HTTP server: this-host selection, other host ignored, query bounds sent; two window buckets ambiguous; oversized response unavailable.

## Live read-only probe

```bash
ZONE="$(timedatectl show --property=Timezone --value)"
nix develop path:/home/daniil/perseverance-ai -c env PYTHONPATH=python \
  python3 -m ai_system.declared_intent_cli --vault /home/daniil/Sync/Perseverance.Gu \
  --timezone "$ZONE" --activitywatch --summary
```

Exit 0: desktop `source=activitywatch`, `availability=fresh`, `activity_state=active`, `has_app=true`, `has_browser_domain=true`; planning complete with 24 tasks; intent unresolved (nothing planned at that instant), so `activity_relation=not_applicable`. No app names, titles or domains were printed.

## Limits

Relation between observed app/domain and the planned task is not yet classified (foundation B4: needs real intent + event examples, no static productivity labels). Android observation and multi-device sync are out of scope (nixpkgs 0.13.2). The legacy coach-daemon path is not retired; that needs an equivalence comparison.
