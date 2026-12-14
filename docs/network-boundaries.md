# Network boundaries

Starting with 4.5.0, this fork removes Superlite Cloud. The plugin no longer
logs in to a run service, searches the clipboard for a token, attaches chats
to remote runs, or forwards prompts and approvals to those runs. Superlite
keeps run state, including human approval records and short reply excerpts,
in the workspace's `.superlite/` directory. Keep that directory private.
The host still processes prompts according to its own provider settings.

## What can still use the network

- Research can use the host's search and browsing tools. Review source URLs
  before approving downloads. The research downloader requires `--yes`,
  accepts HTTP and HTTPS, and can follow redirects to other destinations.
- Git and GitHub CLI operations can contact remotes, fetch changes, publish
  commits and open pull requests. Even a release dry run fetches the
  previous release branch.
- Installing plugins, dependencies and tools can contact registries.
  The CLI's `uv run --no-project python` fallback can download Python.
  Set `SUPERLITE_PYTHON` to an installed compatible interpreter to avoid
  needing that fallback.
- CI downloads actions and dependencies. Development benchmarks can invoke
  model providers. CI and benchmark sources are excluded from the trimmed
  release.
- The review adapter restricts its own HTTP probe connections to loopback.
  That restriction does not constrain the server or project code it runs.

Superlite is not a sandbox. Host tools, extensions, build commands and
tests inherit their own network access. Enforce offline operation with
host permissions and OS or container network controls.

## Migrating from earlier releases

Restart hosts with the updated plugin. If you used the old service, revoke
the token at the issuing server. Removing a file cannot revoke a credential.
Review the old `cloud.json`, `attach.json` and `attach/` under
`SUPERLITE_HOME` (default `~/.superlite`), and remove obsolete credentials
from user and project environment files. Restore any previous Claude status
line and remove only generated attach/watch skills bearing a
`.superlite-entry` marker. The upgrade leaves personal settings and old
state files untouched.
