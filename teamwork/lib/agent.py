"""The agent port: the coding agent a session runs, done by the adapter `agent_<TEAMWORK_AGENT>.py` (default `lib/agent_claude.py`).

Every adapter has these names:
- `KIND` the agent's kind for the session port's `start`; `command(name, plugin_folder, model, effort, off, channels=())` its arguments after that, CHANNELS the channel plugins whose messages reach the session
- `TOOLS_OFF` the tools each role has off, comma-joined by role; `kickoff(args)` the prompt that starts a role
- `TRUST` the folder trust dialog's text and the keys that accept it; `TELL` how a session of this kind is told; `EXIT` the prompt that ends a session, and `DIALOGS`
  the text of each dialog it may show then, with the key that exits without saving anything
- `named(name, transcript)` whether the session running this process was started or renamed as NAME, since a session started inside a named one's pane must take none of its names
- `interactive()` whether the session running this process is one a person types into, not a one-shot run
- `own_id()` the session id of the session running this process, `own_transcript()` its transcript file, each or None
- `started_name()` the name the session running this process was started with, which a rename never changes, or None
- `typed(transcript)` the prompts a person typed into that session and the answers they picked in its AskUserQuestion dialogs, never one another session
  sent or its kick-off
- `draft(screen)` the text typed in the prompt box and not sent, from a styled screen: '' when the box is empty, None when the screen shows no box"""
import importlib
import os

adapter = importlib.import_module(f"agent_{os.environ.get('TEAMWORK_AGENT', 'claude')}")  # kept TEAMWORK_AGENT until #1573


def __getattr__(name):
    return getattr(adapter, name)
