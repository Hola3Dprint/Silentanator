import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from silentanator import wifi_appearance as appearance


class WifiAppearanceTests(unittest.TestCase):
    def setUp(self):
        temporary = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, {'LOCALAPPDATA': temporary}))
        windhawk = Path(temporary) / 'Programs' / 'Windhawk'
        windhawk.mkdir(parents=True)
        self.cli = windhawk / 'windhawk-cli.exe'
        self.cli.touch()
        self.launch = self.enterContext(patch.object(appearance.subprocess, 'Popen'))

    @staticmethod
    def installed(enabled):
        return json.dumps({'data': {'mods': [
            {'id': mod, 'enabled': enabled} for mod in (appearance.TASKBAR, appearance.QUICK_SETTINGS)
        ]}})

    def test_disable_restores_the_current_sessions_popup(self):
        with patch.object(appearance, '_run', side_effect=[self.installed(True), '', '', '']) as run:
            self.assertEqual(appearance.toggle_wifi_appearance(), 'Offline Wi-Fi appearance off.')
        self.assertEqual(run.call_args_list[1].args[0], [self.cli, 'mod', 'disable', appearance.TASKBAR])
        self.assertEqual(run.call_args_list[2].args[0], [self.cli, 'mod', 'disable', appearance.QUICK_SETTINGS])
        self.assertIn('Where-Object SessionId', run.call_args_list[3].args[0][-1])
        self.launch.assert_not_called()

    def test_enable_failure_restores_the_previous_mod_state(self):
        with patch.object(appearance, '_run', side_effect=[self.installed(False), '', RuntimeError('failed'), '']) as run:
            with self.assertRaisesRegex(RuntimeError, 'failed'):
                appearance.toggle_wifi_appearance()
        self.assertEqual(run.call_args_list[3].args[0], [self.cli, 'mod', 'disable', appearance.TASKBAR])
        self.launch.assert_not_called()
