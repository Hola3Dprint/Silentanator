"""Prepare and toggle the local Windhawk styles used for the Wi-Fi appearance."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from .updater import open_url
from .wifi_presets import PRESETS, TASKBAR, QUICK_SETTINGS, with_preset

WINDHAWK_RELEASE = 'https://github.com/ramensoftware/windhawk/releases/download/2.0.0-beta.1/windhawk_setup.exe'
WINDHAWK_SHA256 = 'c1b437e0a4684966aafa19a61f74994d069f72d602df273d7ebf7b6bc0fce4f4'
WINDHAWK_BYTES = 18_638_520
MOD_VERSIONS = {TASKBAR: '1.11.2', QUICK_SETTINGS: '1.8'}


def _run(args, *, timeout=10, executable=None, input_text=None):
    result = subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                            errors='replace', timeout=timeout, executable=executable, input=input_text,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or 'Windows command failed.')
    return result.stdout


def install_portable_windhawk(windhawk):
    if windhawk.exists():
        raise RuntimeError('Windhawk is already present but its command-line tool is unavailable. Update Windhawk to 2.0 or later.')
    windhawk.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='silentanator-windhawk-', dir=windhawk.parent) as staging:
        scratch = Path(staging)
        installer = scratch / 'windhawk_setup.exe'
        portable = scratch / 'portable'
        digest = hashlib.sha256()
        size = 0
        with open_url(WINDHAWK_RELEASE) as download, installer.open('wb') as target:
            while chunk := download.read(128 * 1024):
                size += len(chunk)
                if size > WINDHAWK_BYTES:
                    raise RuntimeError('The Windhawk installer is larger than expected.')
                digest.update(chunk)
                target.write(chunk)
        if size != WINDHAWK_BYTES or digest.hexdigest() != WINDHAWK_SHA256:
            raise RuntimeError('The Windhawk installer failed its size or SHA-256 check.')
        # NSIS requires an unquoted /D argument at the end of its raw command line.
        command = subprocess.list2cmdline([str(installer), '/S', '/PORTABLE']) + f' /D={portable}'
        _run(command, executable=str(installer), timeout=180)
        if not all((portable / file).is_file() for file in ('windhawk.exe', 'windhawk-cli.exe', 'windhawk.ini')):
            raise RuntimeError('The portable Windhawk installation did not finish.')
        portable.rename(windhawk)


def installed_mods(cli):
    mods = json.loads(_run([cli, '--json', 'mod', 'list']))['data']['mods']
    return {mod['id']: mod['enabled'] for mod in mods}


def prepare_wifi_appearance():
    windhawk = Path(os.environ['LOCALAPPDATA']) / 'Programs' / 'Windhawk'
    cli = windhawk / 'windhawk-cli.exe'
    if not cli.is_file():
        install_portable_windhawk(windhawk)

    installed = installed_mods(cli)
    for mod in PRESETS:
        if mod not in installed:
            _run([cli, 'mod', 'install', mod, MOD_VERSIONS[mod], '--disabled'], timeout=120)
        response = json.loads(_run([cli, '--json', 'mod', 'settings', 'get', mod]))
        settings = response['data']['settings']
        configured = with_preset(mod, settings)
        if configured != settings:
            _run([cli, 'mod', 'settings', 'write', mod, '-'], input_text=json.dumps(configured))
    return cli


def toggle_wifi_appearance():
    cli = prepare_wifi_appearance()
    windhawk = cli.parent
    installed = installed_mods(cli)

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
