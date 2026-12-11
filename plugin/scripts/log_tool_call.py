#!/usr/bin/env python3
"""PostToolUse / PostToolUseFailure (Bash|PowerShell) hook: record a shell call.

Appends to the project's event log (see session_state.py):

1. The call's time window, so the Stop gate can tell which files Claude's own
   shell wrote.
2. A check result, when the call ran the project's check command (see
   checks.py). This is what clears the gate: a passing run needs no wrapper.
3. A pending check instead of both, when the check went on running in the
   background. The Stop hook reads its exit code from the transcript once
   Claude Code reports it finished.

Runs async. It decides nothing, and the Stop hook only reads its records after
a full model response, by which time they have long landed.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import checks  # noqa: E402
import hook_io  # noqa: E402
import session_state  # noqa: E402


def main():
    event = hook_io.read_event()
    command = hook_io.tool_input(event, "command")
    if not command or not isinstance(command, str):
        return 0

    project = hook_io.project_dir(event)
    try:
        pending = checks.background(event, project)
        if pending:
            # No shell window: the check ends the call, so the only writes
            # left to attribute are its own build output.
            session_state.record_pending(pending[0], pending[1], event)
        else:
            session_state.record_shell(command, event)
            outcome = checks.result(event, project)
            if outcome:
                session_state.record_check(outcome[0], outcome[1], event)
    except OSError:
        # A hook that cannot write its log has nothing useful to say about it.
        # Failing loudly here would interrupt the user's actual work.
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
