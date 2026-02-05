# Claude Code: App (Web) vs VS Code

A practical guide for VS Code users transitioning to Claude Code on the web.

## Where It Runs

| | VS Code Extension | App (claude.ai/code) |
|---|---|---|
| **Execution** | Your local machine | Cloud VM managed by Anthropic |
| **Environment** | Your local dev tools | Pre-built image with common languages/tools |
| **Persistence** | Stops when VS Code closes | Continues running even if you close the browser |
| **Access** | VS Code only | Any browser, including Claude iOS app |

## Key Differences

### Setup

- **VS Code**: Install the extension, works with your local repo and tools.
- **App**: Link your GitHub account. No local install required. GitHub is the only supported Git host (no GitLab or Bitbucket).

### Permission Modes

- **VS Code**: Ask, Code, Plan, and Auto-accept modes.
- **App**: Ask, Code, and Plan modes only. There is no auto-accept mode on the web.

### Background Execution

The biggest workflow change: on the web, tasks keep running in the cloud even when you close the tab. This makes it well suited for long-running tasks like large refactors or test suites. You can kick off work and check back later.

### Checkpoints

- **VS Code**: Full checkpoint support. You can rewind code to any previous state.
- **App**: Limited checkpoint support.

### Diff Review

- **VS Code**: Side-by-side diff view integrated in your editor.
- **App**: Diff view in the browser before creating a PR.

### MCP Servers

- **VS Code**: Configure via CLI, use within the extension.
- **App**: Configuration via CLI config files only.

### Parallel Tasks

On the web, you can launch multiple tasks in parallel using the `&` prefix, each running in its own cloud VM. This is useful for tackling several independent bug fixes simultaneously.

## Transferring Work Between Environments

### Terminal/VS Code to Web

Use the `&` prefix to send a task to the cloud:
```
& Fix the authentication bug in src/auth/login.ts
```
This creates a web session you can monitor from claude.ai.

### Web to Terminal/VS Code

Use `/teleport` to pull a web session into your local environment. Requires a clean git state and the same repository checked out locally.

## When to Use Which

**Use the App (Web) when you want to:**
- Run tasks in the background while you do other work
- Work from a machine without a dev environment set up
- Run multiple independent tasks in parallel
- Explore or learn a codebase you don't have locally

**Use VS Code when you want to:**
- Steer Claude interactively with real-time feedback
- Use checkpoint/rewind to experiment safely
- Keep code entirely local
- Work within your full IDE setup (keybindings, other extensions, etc.)

## Things to Watch Out For

1. **GitHub only** -- The web version only works with GitHub repositories.
2. **No auto-accept** -- You'll need to approve tool use more actively on the web.
3. **Network access** -- The cloud VM has limited network access by default (configurable).
4. **Pre-built environment** -- The cloud VM comes with common tools (PostgreSQL 16, Redis 7, standard language runtimes), but if your project needs unusual dependencies, you may need to configure setup hooks.
