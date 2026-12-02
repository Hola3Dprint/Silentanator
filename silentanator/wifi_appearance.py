"""Toggle the two local Windhawk styles used for the Wi-Fi appearance."""

import json
import os
from pathlib import Path
import subprocess


TASKBAR = 'windows-11-taskbar-styler'
QUICK_SETTINGS = 'windows-11-notification-center-styler'


def _run(args):
    result = subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                            errors='replace', timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or 'Windows command failed.')
    return result.stdout


def toggle_wifi_appearance():
    windhawk = Path(os.environ['LOCALAPPDATA']) / 'Programs' / 'Windhawk'
    cli = windhawk / 'windhawk-cli.exe'
    if not cli.is_file():
        raise RuntimeError('The local Windhawk installation is missing.')

    mods = json.loads(_run([cli, '--json', 'mod', 'list']))['data']['mods']
    installed = {mod['id']: mod['enabled'] for mod in mods}
    if TASKBAR not in installed or QUICK_SETTINGS not in installed:
        raise RuntimeError('Install the two Wi-Fi appearance styles in Windhawk first.')

    enabled = not (installed[TASKBAR] or installed[QUICK_SETTINGS])
    changed = []
    try:
        for mod in (TASKBAR, QUICK_SETTINGS):
            if installed[mod] != enabled:
                _run([cli, 'mod', 'enable' if enabled else 'disable', mod])
                changed.append(mod)
        if enabled:
            subprocess.Popen([windhawk / 'windhawk.exe', '-tray-only'], cwd=windhawk,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_BREAKAWAY_FROM_JOB)
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        for mod in changed:
            _run([cli, 'mod', 'enable' if installed[mod] else 'disable', mod])
        raise

    if enabled:
        return 'Offline Wi-Fi appearance on.'
    if QUICK_SETTINGS in changed:
        # A cached Quick Settings flyout can retain the replaced icon after disabling its style.
        # Recycle only this session's flyout host so Windows restores its original controls.
        try:
            powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
            _run([powershell, '-NoProfile', '-NonInteractive', '-Command',
                  '$sessionId = (Get-Process -Id $PID).SessionId; '
                  'Get-Process -Name ShellHost -ErrorAction SilentlyContinue | '
                  'Where-Object SessionId -EQ $sessionId | Stop-Process -ErrorAction Stop'])
        except (OSError, RuntimeError, subprocess.TimeoutExpired):
            return 'Offline Wi-Fi appearance off. Sign out and back in if Quick Settings retains the styled icon.'
    return 'Offline Wi-Fi appearance off.'
