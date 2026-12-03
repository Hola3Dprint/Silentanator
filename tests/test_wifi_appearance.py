import json
import hashlib
import io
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
        with patch.object(appearance, 'prepare_wifi_appearance', return_value=self.cli), \
             patch.object(appearance, '_run', side_effect=[self.installed(True), '', '', '']) as run:
            self.assertEqual(appearance.toggle_wifi_appearance(), 'Offline Wi-Fi appearance off.')
        self.assertEqual(run.call_args_list[1].args[0], [self.cli, 'mod', 'disable', appearance.TASKBAR])
        self.assertEqual(run.call_args_list[2].args[0], [self.cli, 'mod', 'disable', appearance.QUICK_SETTINGS])
        self.assertIn('Where-Object SessionId', run.call_args_list[3].args[0][-1])
        self.launch.assert_not_called()

    def test_enable_failure_restores_the_previous_mod_state(self):
        with patch.object(appearance, 'prepare_wifi_appearance', return_value=self.cli), \
             patch.object(appearance, '_run', side_effect=[self.installed(False), '', RuntimeError('failed'), '']) as run:
            with self.assertRaisesRegex(RuntimeError, 'failed'):
                appearance.toggle_wifi_appearance()
        self.assertEqual(run.call_args_list[3].args[0], [self.cli, 'mod', 'disable', appearance.TASKBAR])
        self.launch.assert_not_called()

    def test_preparation_installs_missing_mods_disabled_and_writes_both_presets(self):
        responses = ['{"data":{"mods":[]}}', '', '{"data":{"settings":{}}}', '',
                     '', '{"data":{"settings":{}}}', '']
        with patch.object(appearance, '_run', side_effect=responses) as run:
            self.assertEqual(appearance.prepare_wifi_appearance(), self.cli)
        for index, mod in zip((1, 4), (appearance.TASKBAR, appearance.QUICK_SETTINGS)):
            self.assertEqual(run.call_args_list[index].args[0],
                             [self.cli, 'mod', 'install', mod, appearance.MOD_VERSIONS[mod], '--disabled'])
            written = json.loads(run.call_args_list[index + 2].kwargs['input_text'])
            self.assertEqual(written, appearance.with_preset(mod, {}))
        self.launch.assert_not_called()

    def test_preparation_preserves_existing_wifi_settings_and_reports_other_themes(self):
        for mod in (appearance.TASKBAR, appearance.QUICK_SETTINGS):
            settings = appearance.with_preset(mod, {})
            self.assertIs(appearance.with_preset(mod, settings), settings)
            with self.assertRaisesRegex(RuntimeError, 'different Windhawk theme'):
                appearance.with_preset(mod, {'theme': 'other'})

    def test_portable_download_is_verified_before_the_installer_starts(self):
        folder = self.cli.parent.with_name('new-windhawk')
        contents = b'invalid installer bytes'
        expected = hashlib.sha256(b'different file').hexdigest()
        with patch.object(appearance, 'WINDHAWK_BYTES', len(contents)), \
             patch.object(appearance, 'WINDHAWK_SHA256', expected), \
             patch.object(appearance, 'open_url', return_value=io.BytesIO(contents)), \
             patch.object(appearance, '_run') as run:
            with self.assertRaisesRegex(RuntimeError, 'SHA-256'):
                appearance.install_portable_windhawk(folder)
        run.assert_not_called()
        self.assertFalse(folder.exists())
