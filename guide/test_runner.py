"""Runner tests with no AppKit, web, real apps or live GUI."""
from threading import Event
import subprocess
import unittest
from unittest.mock import Mock, patch

from .engine import GuideError
from .runner import Run
from .tasks import Action, local_plan


CLOCK = dict(owner='Clock',bundle='com.apple.clock',id=11,pid=33)
BROWSER = dict(owner='Safari',bundle='com.apple.Safari',id=22,pid=44)
APPS = {'clock':('/System/Applications/Clock.app',CLOCK['bundle']),
        'safari':('/Applications/Safari.app',BROWSER['bundle'])}


class Runner(unittest.TestCase):
    def setUp(self):
        self.guide = Mock(cancel=Event(), goal='open youtube')
        self.guide.job.side_effect = self.job
        self.timers = []
        self.launch = self.mock('subprocess.run')
        self.launch.return_value.returncode = 0
        self.native = self.mock('native')
        self.native.side_effect = self.mac
        self.mock('QTimer').singleShot.side_effect = lambda ms,fn:self.timers.append((ms,fn))

    def mock(self,name):
        p=patch('guide.runner.'+name)
        self.addCleanup(p.stop)
        return p.start()

    def job(self,work,done):
        try:
            value=work()
            if not self.guide.cancel.is_set():done(value)
        except GuideError as e:
            self.guide.failure(str(e))

    def mac(self,op,**req):
        if op=='browser':return dict(bundle=BROWSER['bundle'])
        if op=='windows':return dict(windows=[CLOCK,BROWSER])
        if op=='front':return req
        raise AssertionError('unexpected '+op)

    def run_steps(self,steps):
        runner=Run(self.guide,APPS,steps)
        runner.start()
        self.delays=[]
        while self.timers:
            delay,task=self.timers.pop(0)
            self.delays.append(delay)
            self.assertLess(len(self.delays),40)
            task()
        return runner

    def test_open_youtube_direct(self):
        video=self.mock('video_url')
        ai=self.mock('generate')
        runner=self.run_steps(local_plan('open youtube',{}))
        self.assertEqual(self.launch.call_args.args[0],['/usr/bin/open','https://www.youtube.com/'])
        video.assert_not_called()
        ai.assert_not_called()
        self.assertEqual(sum(self.delays),0)
        self.assertEqual(runner.bundle,BROWSER['bundle'])
        self.assertIn('Sent www.youtube.com to Safari',runner.last)
        self.native.assert_any_call('front',**BROWSER)

    def test_chosen_browser(self):
        self.run_steps([Action('web','https://example.org/','safari')])
        self.assertEqual(self.launch.call_args.args[0],['/usr/bin/open','-b','com.apple.Safari','https://example.org/'])

    def test_open_failure_never_reported_as_success(self):
        self.launch.return_value.returncode=1
        self.run_steps([Action('web','https://example.org/')])
        self.guide.failure.assert_called_once()
        self.guide.explain.assert_not_called()

    def test_timeout_never_guesses_success(self):
        self.launch.side_effect=subprocess.TimeoutExpired('open',6)
        self.run_steps([Action('web','https://example.org/')])
        self.guide.failure.assert_called_once()
        self.guide.explain.assert_not_called()

    def test_cancel_before_launch(self):
        def cancel_then_run(work,done):
            self.guide.cancel.set()
            self.job(work,done)
        self.guide.job.side_effect=cancel_then_run
        self.run_steps([Action('web','https://example.org/')])
        self.launch.assert_not_called()
        self.guide.explain.assert_not_called()

    def test_cancel_after_dispatch(self):
        self.launch.side_effect=lambda *a,**k:(self.guide.cancel.set() or Mock(returncode=0))
        self.run_steps([Action('app','clock'),Action('click','Stopwatch')])
        self.native.assert_not_called()
        self.guide.present.assert_not_called()

    def test_no_duplicate_scan_on_local_launch(self):
        def mac(op,**kw):
            if op=='scan':
                self.assertTrue(kw['controlsOnly'])
                return dict(window=CLOCK,labels=[dict(text='Stopwatch',box=(.1,.1,.1,.1),confidence=1)])
            return self.mac(op,**kw)
        self.native.side_effect=mac
        self.run_steps([Action('app','clock'),Action('click','Stopwatch')])
        self.assertEqual(sum(call.args[0]=='scan' for call in self.native.call_args_list),1)
        self.assertLess(sum(self.delays),100)
        self.guide.present.assert_called_once()

    def test_changed_front_window_cannot_receive_typing(self):
        self.guide.goal='type hello'
        self.run_steps([Action('type','hello','safari')])
        self.guide.failure.assert_called_once()
        self.assertNotIn('type',[call.args[0] for call in self.native.call_args_list])

    def test_selection_must_be_verifiable(self):
        self.native.side_effect=lambda op,**kw:dict(windows=[]) if op=='windows' else self.mac(op,**kw)
        runner=Run(self.guide,APPS,[Action('click','Stopwatch')])
        runner.current=runner.steps.pop()
        runner.last_selection=False
        with self.assertRaises(GuideError):runner.observe('Pressed')
        self.guide.explain.assert_not_called()

    def test_focus_after_cold_start(self):
        answers=iter([[],[],[BROWSER,CLOCK],[BROWSER,CLOCK],[CLOCK]])
        def mac(op,**kw):
            if op=='windows':return dict(windows=next(answers))
            if op=='scan':return dict(window=CLOCK,labels=[dict(text='Stopwatch',box=(.1,.1,.1,.1),confidence=1)])
            return self.mac(op,**kw)
        self.native.side_effect=mac
        self.run_steps([Action('app','clock'),Action('click','Stopwatch')])
        self.guide.present.assert_called_once()
        self.native.assert_any_call('front',**CLOCK)

    def test_missing_browser_cannot_target_another_app(self):
        def mac(op,**kw):
            if op=='browser':return dict(bundle='')
            return self.mac(op,**kw)
        self.native.side_effect=mac
        self.run_steps([Action('web','https://example.org/'),Action('scroll','down')])
        self.guide.failure.assert_called_once()
        self.assertNotIn('scroll',[call.args[0] for call in self.native.call_args_list])

if __name__=='__main__':
    unittest.main()
