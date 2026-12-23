# Development rules

These rules keep Firepole easy to change for years. Read them before your first pull request.

## Architecture

Firepole uses a passive-view Model-View-Presenter (MVP) design split into four layers.

| Layer | Folder | May import | Never imports |
|---|---|---|---|
| Domain | `src/firepole/domain` | the standard library | anything else from the project, Qt |
| Services | `src/firepole/services` | `domain`, Qt, the standard library | `presenters`, `views` |
| Presenters | `src/firepole/presenters` | `domain`, service and view `Protocol`s | Qt (`PySide6`, `qfluentwidgets`) |
| Views | `src/firepole/views` | `domain`, presenter message enums, Qt | services |

`src/firepole/app.py` is the composition root: the only module that creates concrete services,
views and presenters and wires them together. `tests/test_architecture.py` fails the build if a
presenter or domain module imports Qt.

- **Domain** holds plain dataclasses (`DownloadItem`, `Settings`) and pure rules (queue order,
  file naming). No I/O.
- **Services** talk to the outside world: yt-dlp processes, JSON files, the Windows registry,
  timers. Each one is described by a `typing.Protocol` in `services/ports.py` or next to it.
- **Presenters** hold all behaviour: what happens when a link is added, when a download
  finishes, when the window is closed. They receive views and services through the constructor.
- **Views** are Qt widgets. They render what presenters tell them and forward user events to the
  presenter. They contain no decisions.

### Coming from C#

| C# | Firepole |
|---|---|
| `interface IQueueView` | `class QueueView(Protocol)` |
| Presenter with constructor injection | Presenter class receiving protocols in `__init__` |
| WinForms/WPF form | `QWidget` that satisfies the view protocol |
| DI container | Manual wiring in `app.py` |
| xUnit + Moq | pytest + hand-written fakes in `tests/fakes` |
| StyleCop / analyzers | ruff + mypy (strict) |
| `event` / delegates | callbacks and listener protocols; Qt signals only inside views and services |

## SOLID in this codebase

- **Single responsibility:** one presenter per screen concern (`QueuePresenter`,
  `SettingsPresenter`, `ShellPresenter`); `ytdlp_protocol.py` only builds arguments and parses
  output, `qt_downloader.py` only runs processes.
- **Open/closed:** a new language is a new `.ts` file; a new quality is a new `Quality` member
  plus its sort string. Existing code does not change.
- **Liskov substitution:** every fake in `tests/fakes` can replace its real service without the
  presenter noticing. If a fake needs special handling, the protocol is wrong.
- **Interface segregation:** `ShellPresenter` depends on `QueueControl` (four methods), not on
  the whole `QueuePresenter`.
- **Dependency inversion:** presenters depend on `Downloader`, `Clock`, `QueueRepository`
  protocols. Only `app.py` knows about `QtDownloader` or `JsonQueueRepository`.

## Coding rules

- Python 3.15, type hints everywhere, `mypy --strict` clean.
- Models are `@dataclass(slots=True)`; enums are `StrEnum`; paths are always `pathlib.Path`.
- Every public class, method and function has a Google-style docstring. Private helpers only
  when the name is not enough.
- Comments explain *why*, never *what*. No commented-out code.
- No emojis in code, docs or the user interface.
- All code, identifiers, docstrings and repository documentation are in English.
- Every user-visible string goes through `self.tr()` or `QCoreApplication.translate()`.
- Keep files focused. If a file needs a table of contents, split it.

## Testing

- Test first: write the failing test, watch it fail, write the code, watch it pass.
- Domain and presenters are tested without Qt, using fakes from `tests/fakes`.
- Services and views use `pytest-qt` (`qtbot`).
- `tests/fakes/fake_ytdlp.py` imitates yt-dlp so tests never touch the network.
- Slow tests (building the portable zip) are marked `@pytest.mark.slow` and skipped by default;
  run them with `pytest -m slow`.

## Translations

1. Wrap new strings in `self.tr("...")` or `QCoreApplication.translate("Context", "...")`.
2. `python scripts/update_translations.py` refreshes `src/firepole/i18n/*.ts`.
3. Translate with Qt Linguist: `pyside6-linguist src/firepole/i18n/firepole_es.ts`.
4. `python scripts/build_translations.py` compiles `.qm` files (they are not committed).

To add a language, copy the update step for a new `firepole_<code>.ts` file; it appears in
Settings automatically once compiled.

## Before you commit

```powershell
ruff format .
ruff check .
mypy src
pytest
```

All four must pass. CI runs the same commands on every pull request.

## Commit messages

Use [Conventional Commits](https://www.conventionalcommits.org/): `feat: ...`, `fix: ...`,
`refactor: ...`, `test: ...`, `docs: ...`, `build: ...`, `chore: ...`.

## Branches and pull requests

- `main` is protected: changes arrive only through reviewed pull requests.
- Branch names: `feat/<topic>`, `fix/<topic>`, `docs/<topic>`.
- One topic per pull request, with tests.
