# mumu-claude-plugin: Claude Code plugins

[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-donate-yellow)](https://buymeacoffee.com/kalaluthien)

Three Claude Code plugins for one person who runs several Claude sessions at once. Each works alone, so install only the ones you need. The skills start from plain words, so you rarely type a slash command.

The table below says what each plugin is for and gives one first thing to try.

| plugin | use it to | first thing to try |
| --- | --- | --- |
| **teamwork** | hand a job to Claude and get it back reviewed and merged | in a herdr tab: "Be this project's teamwork manager: fix the login timeout" |
| **paperwork** | explain a system, a process or requirements as a page you can browse | `/paperwork:system describe how the release pipeline works` |
| **homework** | stop Claude from repeating a mistake you already corrected | set a memory folder, correct a session, then say "keep this as a lesson" |

## Install

Type these lines inside a Claude Code session, for the plugins you want. Then run `/reload-plugins` once.

```
/plugin marketplace add kalaluthien/mumu-claude-plugin
/plugin install teamwork@mumu-claude-plugin
/plugin install paperwork@mumu-claude-plugin
/plugin install homework@mumu-claude-plugin
```

Every plugin needs Claude Code (`claude update` updates it) and [uv](https://docs.astral.sh/uv/), which runs each script under Python 3.14. Each plugin section below lists what it adds.

## Teamwork

Teamwork hands a job to Claude and returns it reviewed and merged. You make one session your project's manager and say what you want. It files the ask as a task and starts a worker session in a new tab. The worker builds the change in its own copy of the repository. A fresh reviewer checks the work, and nothing merges without its approval. You only answer questions.

**Needs**: Claude Code 2.1.299 or later; macOS; `git`; [herdr](https://herdr.dev), a terminal app that gives each session its own tab, or hc, from [herdr-core](https://github.com/herdrdev/herdr-core), which runs each session with no window. Add GitHub's `gh` tool, signed in, only if your repository takes pull requests.

The words below name the parts of a team.

- **manager**: the one session per project that files tasks, starts workers and answers their questions. Its tab is `<project>-manager`.
- **task**: one unit of work, with a goal and checks that fail before the change and pass after it.
- **worker**: a session that builds one task in its own git worktree, a separate copy of the repository.
- **judge**: a fresh reviewer that runs the task's checks and answers `approve` or `fix`.
- **board**: the tasks and their comments, kept in the folder `.git/teamwork/` of your repository, never on GitHub. All of teamwork's data for the repository is there, so deleting that folder removes it.
- **`BLOCKED:` and `DECIDED:`**: a worker's question on a task, and the answer that binds every later session until a newer one replaces it.

The [authority table](teamwork/skills/kick-off/references/protocol.md#authority) lists what each role may decide alone.

### Before you start

1. Install herdr with `curl -fsSL https://releases.herdr.dev/app/install.sh | sh`, then start it with `herdr` in your terminal. Or install hc with `curl -fsSL https://releases.herdr.dev/core/install.sh | sh`.
2. Go to your repository's folder in a herdr tab and start `claude`, or there run `hc run --bg --name <name> claude` and join it by `hc attach <name>`. Restart a `claude` that began outside both.
3. Check that the repository has a commit on its main branch, since workers branch from it and merge back.

### First run

1. Type `Be this project's teamwork manager: fix the login timeout`, with your own ask after the colon.
2. Watch the manager file the task and start a worker. The Tasks pane opens beside the chat and lists the task.
3. Answer the manager when a worker needs you. Reply to a numbered question with the number alone, such as `2`.
4. Wait for a judge to approve the exact commit. The worker then merges into your main branch and pushes it to `origin`. If your repository's rules ask for pull requests, such as in `AGENTS.md` or its branch protection, the worker opens one on GitHub before the judge and merges it after approval. To hold a change back, tell the manager before the judge approves.
5. Read the manager's message that the task is done.

One task spends several sessions' worth of usage, since each worker is a session of its own and each judge a fresh subagent.

### What runs by itself

You call none of these. The [`kick-off` skill](teamwork/skills/kick-off/SKILL.md) starts the manager and worker roles. Ask the manager to hand over to a fresh manager when its context grows long.

| part | when it runs | what it does |
| --- | --- | --- |
| [`route-event.py`](teamwork/hooks/route-event.py) hook | a session starts | tells a manager or worker its role and what waits on it |
| `route-event.py` hook | a session runs a shell command | refuses a call of a teamwork script that does not exist; in a team session, also a write to a GitHub issue and a worker's `cd` into your main checkout |
| `route-event.py` hook | a worker tries to stop | sends it back once while a task it holds waits on the worker and no subagent, background command, monitor or workflow of it still runs |
| [`print-team-gaps.py`](teamwork/monitors/print-team-gaps.py), the `heartbeat` monitor | a manager has a worker, and in each worker | shows the manager new reports and where the board and the team disagree, and tells a worker of an answer, a changed task or an ended wait |
| Tasks pane `teamwork-tasks`, [`draw-task-pane.tsx`](teamwork/hooks/draw-task-pane.tsx) | a session becomes a manager | shows the open tasks in two tabs: `Inbox` groups them by what they need from you, with each worker and what it does now, and `Goals` puts them under their root task; a press on a task in `Inbox` opens its parent and the tasks it waits on, a press on a folded line opens it |

## Paperwork

Paperwork describes a subject, such as code, a process or requirements, so that a reader can rebuild it. It writes one **contract**: a data file (JSON) of the subject's parts and how they connect, its step-by-step scenarios, and each question no source answers, kept as a named **gap**. A checker refuses a contract that breaks its rules. A fresh reader then tests whether the subject can be rebuilt from the contract alone.

**Needs**: Claude Code 2.1.98 or later, and a browser to open its pages. It has no hooks and no monitors.

### First run

1. Start a session in the folder that holds your subject.
2. Type `/paperwork:system describe how <your subject> works`, or say the same in plain words.
3. Answer the questions the session asks where the sources do not settle a point.
4. Open the HTML page path it gives you in a browser. The page shows a diagram per level, a card for what is under the pointer, playable scenarios, and search (press `/`). A **level** is one zoom of the subject, small enough to read at once.

[A finished example page](paperwork/skills/system/examples/self/page.html) shows the result. Clone the repository, or save the file's raw view, and open it in a browser.

### Skills

- [`system`](paperwork/skills/system/SKILL.md): describes a system, a process or requirements.
- [`flow`](paperwork/skills/flow/SKILL.md): draws calls between systems, or a plan of work, as sequence diagrams.

## Homework

Homework makes each session keep what it learned, a **lesson**, where the next session will read it. Claude Code keeps an auto-memory: note files a session reads before it acts, listed in a `MEMORY.md` index. Homework adds each lesson once, to that memory or to the project document that should say it, and cleans up older notes now and then.

**Needs**: Claude Code 2.1.224 or later; macOS or Linux; `git`; GitHub's `gh` tool, signed in.

### First run

1. Make a shared memory folder with `mkdir -p ~/.claude/memory`.
2. Name it in `~/.claude/settings.json`, as one more key of the object already there:

   ```json
   { "autoMemoryDirectory": "~/.claude/memory" }
   ```

   Every project's sessions now read and write that folder, so copy in any older notes you want to keep.
3. Correct a session and say "keep this as a lesson". It runs a **retro**: it reviews what went wrong, then puts each lesson in the folder, or in the project's own document or code when it holds only there.
4. Or work as usual. When a session in a git repository stops after enough happened, a hook asks it for a retro with a line that starts `Wrap-up signal:`.
5. Read `~/.claude/memory/MEMORY.md` to see what was kept there. Each situation is one file with its lessons under it.
6. Ask what a project's work cost. The session names the total of its ended sessions, the costliest of them, what drove their cost and what would have avoided it.

### Dream: memory that learns and forgets

A **dream** keeps memory small and true, as sleep does for an animal. A stopping session is asked for one when a memory folder it works in passes 40,000 bytes, or a week after the last ask, and does it on that memory and its own project's documents:

1. **Replay**: list the failures that came back, what you said, and which files past sessions opened.
2. **Doubt**: check what is written against the real thing, correct or cut what is false, and settle two rules that order opposite things.
3. **Merge**: join entries that say one thing, while a fresh reader puts back any line lost without a reason.
4. **Forget**: while a folder is over 40,000 bytes, its least used file falls asleep, leaving an index line with when it applies and the command that prints it.
5. **Wake**: a sleeping file some session opened by that command comes back at the next dream, and sleeps again there only if it is still the least used of a full folder.

Documents change on a branch your project lands its own way, and one that people read, or that another file names, is shortened and never sleeps. A dream also reads the project's code, the files changed most often first, for comments that only repeat the code and names that no longer match it. The [dream playbook](homework/skills/wrap-up/references/dream.md) lists each step.

### What runs by itself

You call none of these.

| part | when it runs | what it does |
| --- | --- | --- |
| [`print-repository-memory.py`](homework/hooks/print-repository-memory.py) hook | a session starts | tells the session where lessons go, and shows the index of lessons kept for this repository |
| [`signal-wrap-up.py`](homework/hooks/signal-wrap-up.py) hook | a session in a git repository stops | asks for a retro at the session's 25th tool call and after each further 100, and for a dream when one is due |

### What gets written where

- **A lesson on the work a plugin's skills do**: that plugin, when you may change the checkout it is installed from, with nothing private in it.
- **Any other lesson true in every project**: the shared memory folder.
- **A lesson of one repository you may not change, or this person's alone**: `<memory folder>/<repo>/`, where `<repo>` is the origin's name, else the checkout's folder name.
- **A lesson one project's document should hold**: that document, such as `AGENTS.md`, `docs/`, a wiki or a skill, whatever the project has and you may change.
- **A fix to code, a hook, a skill or a document**: the project's own repository, landed the way that project takes changes. For a repository that is not yours, it works around the fault in what you manage, else leaves a patch in the plugin's data folder.
- **History of every retro and dream**: `~/.claude/memory.git`, a bare git directory beside the folder. `git --git-dir ~/.claude/memory.git log -p` shows each change. The command on a line marked `asleep:` in an index prints that file. It keeps a credential once written, so delete it to purge one.

Move a memory file between the two memory folders, from a clone of this repository, with `homework/skills/wrap-up/scripts/move-memory.py <file> <folder>`.

### Turn the ask off

Set `HOMEWORK_WRAP_UP=off` in the environment Claude Code starts with, or in a repository's `.claude/settings.local.json`, merged into the object already there:

```json
{ "env": { "HOMEWORK_WRAP_UP": "off" } }
```

The hook then neither asks nor writes. You can still ask for a retro.

## Contribute

- [AGENTS.md](AGENTS.md) holds the rules every plugin follows, from [Plugin layout](AGENTS.md#plugin-layout) on.
- [CONTRIBUTING.md](CONTRIBUTING.md) says how to report a problem, ask a question or run a local clone.

## License

[Apache-2.0](LICENSE). This project is not affiliated with Anthropic.
