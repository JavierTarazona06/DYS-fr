"""The window never leaves this computer. smoke_test_v2.py checks the real connections."""
from dysfr.app.window import ARGUMENTS, OFFLINE, stay_offline


def test_the_webview_cannot_resolve_any_other_host():
    environment = {}
    stay_offline(environment)
    assert "MAP * ~NOTFOUND, EXCLUDE 127.0.0.1" in environment[ARGUMENTS]


def test_other_arguments_survive_and_it_can_run_twice():
    environment = {ARGUMENTS: "--remote-debugging-port=9222"}
    stay_offline(environment)
    stay_offline(environment)
    assert environment[ARGUMENTS] == f"--remote-debugging-port=9222 {OFFLINE}"
