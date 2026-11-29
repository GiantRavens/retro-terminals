"""Exercise selection/cancellation without touching the real default."""
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import sys
import types
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

path = Path(__file__).resolve().parents[1] / 'tools/iterm-themeshow'
loader = importlib.machinery.SourceFileLoader('themeshow', str(path))
spec = importlib.util.spec_from_loader(loader.name, loader)
show = importlib.util.module_from_spec(spec)
loader.exec_module(show)


class SplashTests(unittest.TestCase):
    def test_shared_colored_banner_and_unknown_profile(self):
        art = '\n'.join(show.splash('HAL 9000'))
        self.assertIn('\x1b[38;2;', art)
        self.assertGreater(len(art.splitlines()), 3)
        self.assertEqual(show.splash('Unmapped custom profile'),
                         ['No splash screen for Unmapped custom profile.'])

    def test_crop_preserves_color_and_drops_cursor_control(self):
        result = show.clip_ansi('\x1b[31mHELLO\x1b[2J', 3)
        self.assertEqual(result, '\x1b[31mHEL\x1b[0m')


class RedrawTests(unittest.TestCase):
    def run_ui(self, keys, sizes=None):
        win = MagicMock()
        win.getmaxyx.return_value = (25, 80)
        if sizes is not None:
            win.getmaxyx.side_effect = sizes
        win.getch.side_effect = keys
        output = MagicMock()
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'profiles.json').write_text('["Test"]')
            with patch.object(show.curses, 'wrapper', side_effect=lambda fn: fn(win)), \
                 patch.object(show.curses, 'curs_set'), \
                 patch.object(show, 'splash', return_value=['colored art'] * 20), \
                 patch.object(show.time, 'monotonic', return_value=100), \
                 patch.object(show.time, 'sleep'), \
                 patch.object(show.sys, 'stdout', output):
                show.ui(folder)
        return output, win

    def test_idle_polling_does_not_repaint(self):
        output, win = self.run_ui([-1, -1, -1, ord('q')])
        self.assertEqual(output.write.call_count, 1)
        win.clear.assert_not_called()
        frame = output.write.call_args.args[0]
        self.assertNotIn('\x1b[2J', frame)
        self.assertTrue(frame.startswith('\x1b[?2026h'))
        self.assertTrue(frame.endswith('\x1b[?2026l'))

    def test_scroll_and_pause_each_paint_once(self):
        output, _ = self.run_ui([ord('j'), -1, ord(' '), -1, ord('q')])
        self.assertEqual(output.write.call_count, 3)

    def test_resize_forces_repaint_even_when_dimensions_match(self):
        output, win = self.run_ui([show.curses.KEY_RESIZE, -1, ord('q')])
        self.assertEqual(output.write.call_count, 2)
        win.clearok.assert_called_with(False)
        self.assertGreaterEqual(win.untouchwin.call_count, 3)

    def test_shrink_and_grow_repaint_without_crashing(self):
        output, _ = self.run_ui(
            [show.curses.KEY_RESIZE, show.curses.KEY_RESIZE, ord('q')],
            [(25, 80), (2, 10), (40, 120)])
        self.assertEqual(output.write.call_count, 3)


class FontSampleTests(unittest.TestCase):
    def test_samples_preserve_actual_font_and_style_settings(self):
        lines = show.font_samples(dict(normal_font='ExampleMono 14',
            non_ascii_font='Fallback 14', use_non_ascii_font=True,
            use_bold_font=False, use_italic_font=True))
        self.assertIn('Font: ExampleMono 14', lines[0])
        self.assertIn('Non-ASCII: Fallback 14', lines[0])
        self.assertIn('\x1b[1mBold', lines[1])
        self.assertIn('\x1b[3mItalic', lines[1])
        self.assertIn('\x1b[1;3mBold italic', lines[1])
        self.assertEqual(lines[2], 'Profile styles: bold off, italic on')

    def test_loading_does_not_show_previous_profiles_font(self):
        self.assertEqual(show.font_samples(None)[0], 'Font: loading profile...')


class ControllerTests(unittest.IsolatedAsyncioTestCase):
    async def run_choice(self, action, mismatch=False):
        profile = types.SimpleNamespace(name='Test', guid='test-guid',
                                         async_make_default=AsyncMock())
        actual = types.SimpleNamespace(guid='wrong' if mismatch else 'test-guid')
        session = types.SimpleNamespace(session_id='owned', async_set_profile=AsyncMock())
        window = types.SimpleNamespace(tabs=[types.SimpleNamespace(sessions=[session])],
                                       async_close=AsyncMock())

        async def create(connection, **kwargs):
            if 'command' in kwargs:
                directory = Path(__import__('shlex').split(kwargs['command'])[-1])
                show.publish(directory / 'choice.json', dict(action=action, index=0))
            return window

        api = types.SimpleNamespace(
            PartialProfile=types.SimpleNamespace(async_query=AsyncMock(return_value=[profile])),
            Profile=types.SimpleNamespace(async_get_default=AsyncMock(side_effect=[profile, actual])),
            Window=types.SimpleNamespace(async_create=AsyncMock(side_effect=create)),
            async_get_app=AsyncMock(return_value=types.SimpleNamespace(
                get_session_by_id=lambda _: session)))
        with patch.dict(sys.modules, iterm2=api), patch.object(show, 'emit'):
            if mismatch:
                with self.assertRaisesRegex(RuntimeError, 'verification failed'):
                    await show.show(None)
            else:
                await show.show(None)
        window.async_close.assert_awaited_once_with(force=True)
        return profile, api

    async def test_cancel_preserves_default_and_opens_no_extra_shell(self):
        profile, api = await self.run_choice('cancel')
        profile.async_make_default.assert_not_awaited()
        self.assertEqual(api.Window.async_create.await_count, 1)

    async def test_confirm_verifies_and_opens_selected_shell(self):
        profile, api = await self.run_choice('confirm')
        profile.async_make_default.assert_awaited_once()
        self.assertEqual(api.Profile.async_get_default.await_count, 2)
        self.assertEqual(api.Window.async_create.await_count, 2)

    async def test_detects_silent_default_failure(self):
        profile, api = await self.run_choice('confirm', mismatch=True)
        self.assertEqual(api.Window.async_create.await_count, 1)


if __name__ == '__main__':
    unittest.main()
