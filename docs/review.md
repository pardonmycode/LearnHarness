# Code Review: LearnHarness

Snapshot: commit `8ea1183` (2026-12-18). Scope: `client/`, `protocol/`, `server/`, CI, scripts
and docs. Review goals: **clean architecture**, **no code smells**, **no duplicated scripts**.

## Summary

LearnHarness is in good shape for a project of its size (about 38k lines, 393 files). Ruff is
clean, both test suites pass (client + protocol: 337 passed, 3 skipped; server: 300 passed), the
three parts are separated by a shared Pydantic protocol, and almost every file stays under the
250-line target. Pylint finds very little copy-paste in production code.

The main risks are structural, not cosmetic:

1. **Small files, big classes.** `MainWindow` (10 mixins) and `Tutor` (4 mixins) are god
   classes split across files. The files are small, but every mixin still reads and writes the
   same `self`, so the coupling stays where it was.
2. **Knowledge is defined twice.** Skills, the ten levels, exercise kinds, tasks and missions are
   defined in the server *and* re-defined in the client's built-in fake server (about 1,400
   lines). The protocol package, the one place both sides share, holds none of them.
3. **The harness is not pure, and the server is not type-checked.** `harness/` should be a
   Django-free rules layer but imports `AiSettings`, and the server code (the security-critical
   part) is not under mypy while the client is.
4. **A few hotspot functions** (`user_prompt`, `build_exercise`, `check_scene_changes`,
   `_review_received`) have grown into long `if` chains that every new feature extends.

| Area | Rating | Note |
|---|---|---|
| Layering (client / protocol / server) | Good | One-way dependencies, shared protocol |
| Layering inside the server | Fair | Harness imports models; cross-app private imports |
| Layering inside the client | Fair | Qt types in `domain/`, `net/`, `config/` |
| File size | Very good | Largest source file 253 lines |
| Function complexity | Fair | 4 functions rated D/E by radon |
| Code duplication (code) | Good | Pylint: mostly tests and layout boilerplate |
| Duplication (knowledge / constants) | Poor | Skills, levels and content defined in several places |
| Scripts | Good | One shell script (`server/scripts/backup.sh`), no copies |
| Docs | Fair | Same content in 3 places, two stale TODO files at the root |
| Tests / CI | Very good | Ruff, strict mypy (client), pytest, migration check, release build |

---

## 1. Architecture

### What works

- **Three packages with one-way dependencies.** `protocol` depends only on Pydantic; `client`
  and `server` depend on `protocol`, never on each other (the only cross-reference is the
  teststand, which starts the other side as a process; that is fine).
- **Engine / harness / providers split on the server.** `engine/` decides what to do per intent,
  `harness/` checks AI output and keeps answers on the server, `providers/` is a clean strategy
  pattern (`base.Provider` with Anthropic, OpenAI and Claude-CLI implementations).
- **Safety rules live in code, not only in prompts.** Answers never leave the server, code is
  released only after a correct answer (`engine/reviews.py`), the client writes only through
  `PathGuard`.
- **Texts are centralised** in `client/.../texts/`, which keeps UI code free of German strings.

### A1. Mixins hide god classes (high)

```python
class MainWindow(WindowActions, ProjectActions, ExplainMissionActions, LearningActions,
                 ServerResponses, WindowDialogs, CheckActions, RunActions, ProjectFlow,
                 SceneActions, QMainWindow): ...

class Tutor(AiCalls, TutorRounds, TutorMissions, TutorReviews): ...
```

`docs/ARCHITEKTUR.md` presents this as the pattern for large classes. It keeps files short, but
it is not a separation of concerns: each mixin can use any attribute any other mixin sets
(`self._exercise_owner`, `self.mission_panel`, `self.session`, ...), the method resolution order
decides which override wins, and no mixin can be tested on its own.

**Recommendation:** for new code, prefer composition. Turn a mixin into a collaborator object
that gets only what it needs:

```python
class MainWindow(QMainWindow):
    def __init__(self, ...):
        self.learning = LearningController(tutor_client, self.learn_agent_panel, editor)
        self.missions = MissionController(tutor_client, self.mission_panel, editor)
```

On the server, `Tutor` can become a thin dispatcher that hands a `TutorContext`
(`session`, `settings`, `provider`) to `RoundService`, `MissionService` and `ReviewService`.
Do it one mixin at a time; start with the one with the fewest `self.` attributes from others.

### A2. The harness depends on Django models (medium)

`server/tutor/harness/prompts.py:7` imports `from ..models import AiSettings`. Everything else in
`harness/` is pure functions over protocol objects and dicts, which is exactly what makes it easy
to test. Pass the values the prompt needs (project description, effort, ...) as arguments, or a
small dataclass, and keep the model access in `engine/`. Add an import rule (ruff
`flake8-tidy-imports` banned-module-level-imports, or `import-linter`) so `harness` cannot import
`django` or `..models` again.

### A3. Private helpers imported across modules and apps (medium)

| Import | Problem |
|---|---|
| `server/tutor/api.py:30` `from children.api import _authenticate` | Tutor app depends on a private function of the children app |
| `server/children/device_api.py:12` `from .api import _error, _json` | Private helpers used as shared API |
| `server/tutor/engine/{rounds,reviews,missions}.py` `from .tasks import _error` | Same |
| `server/children/views/*` `from .common import _csv_response, _local, _select` | Same |
| `client/.../exercises/text_blanks.py` `from .fill_blanks import _mark_blanks` | Same |
| `client/.../theme/__init__.py` `from .stylesheet import _palette` | Same |

A leading underscore that is imported elsewhere is a lie about the API. Either drop the
underscore, or (better for `_authenticate`, `_json`, `_error`) move them into one shared module,
see D2.

### A4. Qt inside the non-UI layers of the client (low)

`domain/file_store.py` (`QSaveFile`), `config/base.py` (`QSettings`), `net/*` (`QObject`,
`QNetworkAccessManager`) and `godot/syntax_check.py` import PyQt6. For `net/` this is a
pragmatic choice (Qt networking and signals). For `domain/` it is not needed: an atomic write is
`tempfile` + `os.replace`. Keeping `domain/` Qt-free lets it be tested and type-checked without
a `QApplication` and keeps the rule "domain is pure" true.

### A5. Server code is not type-checked (medium)

CI runs `mypy --strict` only for the client scope in `client/pyproject.toml` (plus `protocol`).
The server, which holds the harness and decides when code is released, has no mypy step. AI
output is passed around as `dict[str, Any]` and read with `data.get(...)` (32 call sites in
`harness/` and `engine/`), which is where type errors hide.

**Recommendation:** add `mypy` with `django-stubs` for `server/tutor/harness` and
`server/tutor/providers` first (no Django models needed there after A2), then widen. Parse AI
output into small Pydantic models (one per exercise kind) at the boundary instead of reading
dicts deep inside `build_exercise`.

---

## 2. Code smells

### S1. Hotspot functions (radon cyclomatic complexity)

| Function | File | CC |
|---|---|---|
| `user_prompt` | `server/tutor/harness/prompts.py:142` | **E 37** |
| `check_scene_changes` | `server/tutor/harness/scene_check.py:77` | **E 34** |
| `build_exercise` | `server/tutor/harness/checks.py:94` | **E 32** |
| `LearningActions._review_received` | `client/.../ui/main_window/learning.py:143` | D 27 |
| `main` | `client/.../app.py:71` | D 21 |
| `TutorRounds._exercise_round` | `server/tutor/engine/rounds.py:63` | C 20 |
| `MissionStepView._render` | `client/.../panels/mission_panel/step_view.py:28` | C 20 |

These are the places every new feature touches, and the commit history shows it (project
description, digests, file redirects all landed here). Concrete fixes:

- **`user_prompt`**: it is a list of independent "section" rules. Turn each into a small function
  `(message) -> str | None` and keep an ordered tuple `SECTIONS = (task_section, file_section,
  code_section, scene_section, ...)`. Group the three `if message.intent == "project_plan"`
  blocks into one `project_plan_sections`. The function becomes
  `"\n\n".join(s for f in SECTIONS if (s := f(message)))`, and each rule is testable alone.
- **`build_exercise`**: `ordering`, `find_bug` and `text_blanks` go through builder functions,
  but `fill_blanks` and `multiple_choice` are built inline. Move those two into
  `exercise_kinds.py` too and dispatch with a dict:
  `BUILDERS: dict[str, Builder] = {"ordering": build_ordering, ...}`. The kind check, skill
  lookup and `filter_text` stay in `build_exercise`.
- **`check_scene_changes`**: split into one check per rule (new nodes, removed nodes, scripts,
  signals) that each return findings, and combine them.
- **`_review_received`**: first branches on `_exercise_owner` (`explain`, `mission`, learn). Give
  each owner its own handler (`{"explain": ..., "mission": ...}`), which also falls out
  naturally from A1.
- **`app.main`**: split into `parse_args` / `build_tutor_client` / `first_start` / `run`.

### S2. Magic numbers for shared rules

The ten LearnAgent levels are written as literals in many places:

- `client/.../config/profiles.py:17,92`, `ui/main_window/learning.py:185`,
  `ui/panels/learn_agent_panel/__init__.py:36,57`, `.../learn_agent_panel/levels.py:45`
  (`min(10, ...)`, `range(1, 11)`)
- `server/tutor/views.py:119` (`range(1, 11)`), `harness/prompts.py:55` (`"von 10"`)
- `server/children/models/common.py:15` already has `MAX_LEVEL = 10`, but the rest does not use it.

Put `MAX_LEVEL` (and a `clamp_level()` helper) in `protocol` and use it everywhere.

### S3. Stringly-typed dispatch

`message.intent`, exercise `kind` and `_exercise_owner` are compared as plain strings in many
`if` chains. The protocol already uses `Literal[...]` for `kind`; make `intent` a `Literal` or
`StrEnum` in `protocol` too, and dispatch with dicts. mypy can then flag a missing case.

### S4. Lint escapes

30 `# type: ignore` and 10 non-Qt `# noqa` comments. Not alarming, but each one should name its
error code (`# type: ignore[attr-defined]`) so new problems on the same line are not hidden.
Ruff rule `PGH003` enforces that.

### S5. Small things

- `vulture`: unused parameters `extra_context` (`server/tutor/admin.py:50`) and `bytes_data`
  (`server/tutor/consumers.py:61`). Both are framework signatures; prefix with `_` or leave a
  comment.
- `client/.../ui/panels/terminal_console.py` cannot be parsed by radon (line 87); harmless for
  Python itself, but worth a look in case it uses an unusual construct.
- Panel setup (`layout.addStretch(1)` + header + scroll area) is repeated in `explain_panel`,
  `learn_agent_panel`, `mission_panel`, `project_panel`. A `build_panel_frame()` helper in
  `ui/theme` or a `BasePanel` widget removes that.

---

## 3. Duplication

### Scripts

There is exactly one shell script, `server/scripts/backup.sh`, used by the `backup` service in
`docker-compose.yml`, plus the management commands `create_api_token`, `teststand_prepare` and
`teststand_check`. **No duplicated scripts were found.** Two notes:

- The systemd user units that run the server natively (`learnharness-server.service`,
  `learnharness-tunnel`) live only in `~/.config`, not in the repo. The README documents the
  setup by hand. Check them in under `server/deploy/` (with placeholders for paths and secrets)
  so the documented setup and the running one cannot drift.
- Backup and restore are described in three places (README, `server/README.md`, comments in
  `docker-compose.yml`). See D4.

### D1. The client's fake server duplicates server knowledge (high)

`client/.../net/fake_tutor_client/` and `net/fake_content/` (about 1,400 lines) re-implement
server behaviour for offline mode: tasks, missions, level exercises, skills, focus texts and
answer checking (`is_right`). The same facts are defined independently on the server:

| Fact | Server | Client fake |
|---|---|---|
| Skill ids and labels | `harness/rules.py` `SKILLS` | `fake_content/focus.py`, `fake_tutor_client/conversation.py`, `level_content.py` `_SKILLS` |
| Exercise kind per level | `harness/learn_levels.py` `LEVEL_KINDS` | `level_content.py` `FILL_LEVELS = (3, 4)` |
| Tasks | `engine/tasks.py` `TASKS` | `fake_tutor_client/conversation.py` (`move_player_right` ...) |
| Task skill | `TASK_SKILLS` (`"movement"`) vs `Task.skill="Koordinaten"` | `"Bewegung und Koordinaten"` |

The last row already shows drift: the same task has three different skill names.

**Recommendation:**

1. Move the *vocabulary* that both sides need into `protocol`: `SKILLS` (id → label),
   `MAX_LEVEL`, `LEVEL_KINDS`, `TASKS`. Server and fake both import it.
2. Keep the fake's *content* (demo missions and their fixed exercises) in the client, but load
   it from data files (JSON/YAML in `client/.../fake_content/data/`) instead of Python literals.
   Then it is clearly sample data, not a second implementation.
3. Add a contract test that runs the same `StudentMessage` sequence against the fake and against
   the real server engine (with a stub provider) and compares the response *types and fields*.
   That catches drift without forcing identical texts.

### D2. Duplicated API helpers on the server (medium)

`_json()` and `_error()` exist twice with the same body (`server/children/api.py:36,40` and
`server/tutor/api.py:40,44`), and `tutor/engine/tasks.py:60` has a third `_error` with a
different signature. Authentication (`_authenticate`) is shared by importing a private function.

Create `server/learnharness_server/api_common.py` (or `children/auth.py`) with public
`json_response()`, `error_response()` and `authenticate()`, and use it in both apps. Rename the
engine's helper to `error_message()` so the three are no longer confused.

### D3. Test helpers (low)

Pylint finds repeated setup in tests: the `BaseHTTPRequestHandler` stub
(`admin_sync_helpers` vs `test_device_pairing`), the `app_data_dir` monkeypatch
(`test_mission_file_redirect`, `test_terminal_panel`, `project_tab_helpers`), the
`AppSettings()` setup (`test_explain_and_missions`, `test_scene_flow`), exercise fixtures
(`test_exercises`, `test_review_fixes`) and the level-kind table copied into
`test_fake_levels`. Move these into `conftest.py` fixtures; the level table test should import
`LEVEL_KINDS` instead of copying it.

### D4. Documentation says the same thing three times (medium)

- Server setup (SQLite, Docker, native, tokens, backups) is in the root `README.md`
  (lines ~320–480), in `server/README.md`, and partly in `docs/SERVER.md`.
- The root README repeats the same three "start the app" blocks for two platforms
  (lines 223–242).
- `docs/DATEIEN_CLIENT.md` (267 lines), `DATEIEN_SERVER.md`, `DATEIEN_PROTOKOLL.md`,
  `DATEIEN_TESTS.md` list every file by hand; they go stale with every split (as in the last
  commit).
- `TODO_GPT.md` and `TODO_CLAUDE.md` (670 lines together) are planning documents from November.
  They still mention vLLM, Tailscale and `texts.py` (now a package), which no longer match the
  code.

**Recommendation:** one source per topic. Keep the root README short (what it is, quick start,
link to `docs/`). Move operations into `docs/SERVER.md` and let `server/README.md` link there.
Generate the `DATEIEN_*` lists from module docstrings with a small script (or drop them and rely
on `docs/ARCHITEKTUR.md` + package docstrings). Move the two TODO files to `docs/archive/` or
delete them, and keep open work in GitHub issues.

---

## 4. Prioritised action plan

| # | Action | Effort | Impact |
|---|---|---|---|
| 1 | Shared vocabulary in `protocol`: `SKILLS`, `MAX_LEVEL`, `LEVEL_KINDS`, `TASKS`, `Intent` (D1, S2, S3) | M | Ends client/server drift |
| 2 | `api_common.py` for `json_response`/`error_response`/`authenticate` (D2, A3) | S | Removes copies and cross-app private imports |
| 3 | Remove `models` import from `harness/`, add an import-linter rule (A2) | S | Keeps the safety layer pure |
| 4 | mypy for `server/tutor/harness` + `providers` in CI (A5) | S–M | Type safety where code is released |
| 5 | Refactor `user_prompt`, `build_exercise`, `check_scene_changes` into section/builder tables (S1) | M | The three hottest files stop growing |
| 6 | Docs: one place per topic, archive the TODO files, generate file lists (D4) | S | Docs stop contradicting code |
| 7 | Fake content as data files + fake-vs-engine contract test (D1) | M | Offline mode stays honest |
| 8 | Replace mixins with composed controllers/services, one at a time (A1) | L | Real separation of concerns |
| 9 | Test fixtures to `conftest.py` (D3); deploy units into `server/deploy/` | S | Hygiene |

Items 1–4 are small, independent and give the biggest gain for the "clean architecture" goal.
Item 8 is the largest; do it gradually, whenever a mixin is touched for a feature anyway.

## Appendix: how this review was produced

- `ruff check` (clean), `pytest` for client + protocol and server (all green)
- `pylint --enable=duplicate-code --min-similarity-lines=6` over all tracked `.py` files
- `radon cc -n C` (complexity), `vulture --min-confidence 70` (dead code)
- `grep` for cross-layer imports (`django` in `harness`, `PyQt6` in `domain`/`net`/`config`,
  private `_name` imports) and for repeated constants
- Manual reading of `engine/`, `harness/`, `providers/`, `ui/main_window/`, `net/fake_*`,
  CI workflows, `docker-compose.yml`, `scripts/backup.sh` and the docs
