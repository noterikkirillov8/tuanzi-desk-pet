import json
import unittest
from unittest.mock import patch
from .tasks import Action,local_plan,public_url,decision,prompt,url_for
from .engine import GuideError,Label
from .runner import video_url

class Tasks(unittest.TestCase):
    def setUp(self):
        self.apps={'test app':('/dummy','org.example.app')}
        self.items=[Label(1,'Preview',(.1,.1,.1,.1)),Label(2,'Send',(.2,.2,.1,.1))]

    def test_chain(self):
        self.assertEqual(local_plan('Open Test App then click Preview and scroll down',self.apps),
                         [Action('app','test app'),Action('click','Preview'),Action('scroll','down')])
        self.assertEqual(local_plan('type "draft" in Test App',self.apps),[Action('type','draft','test app')])
        with self.assertRaises(GuideError):local_plan(' then '.join(['click Next']*11),self.apps)

    def test_web(self):
        for v in ['file:///tmp','javascript:alert(1)','http://x.com','https://localhost/','https://u:p@x.com','socket.local','http://192.168.1.1']:
            self.assertIsNone(public_url(v))
        self.assertEqual(public_url('example.com'),'https://example.com')
        self.assertIn('NASA+Artemis',url_for(local_plan('play NASA Artemis on YouTube',self.apps)[0]))

    def test_planner(self):
        def decide(kind,value):
            return decision(json.dumps(dict(kind=kind,value=value)),'show preview',self.apps,self.items)
        self.assertEqual(decide('click','Preview'),Action('click','Preview'))
        for kind,v in [('shell','ls'),('web','https://example.com'),('click','Send'),('type','anything'),('click','Missing'),('app','Missing'),('search','private')]:
            with self.assertRaises(GuideError):decide(kind,v)
        self.assertNotIn('"Send"',prompt('show preview',[],'Test App',self.items))

    @patch('urllib.request.urlopen',side_effect=TimeoutError)
    def test_fallback(self,opener):
        self.assertEqual(video_url('https://www.youtube.com/results?search_query=NASA'),'https://www.youtube.com/results?search_query=NASA')

    def test_direct_youtube_without_discovery(self):
        from .tasks import applications
        with patch('guide.tasks._discover_apps',side_effect=AssertionError('unnecessary app scan')):
            for request in ('open youtube','Open YouTube please!','open you tube','please open yt',
                            'Open Youtube for me','open Youtbe','opne youtube','openyoutube',
                            'Can you open up YouTube?', 'go to youtube', '打开油管'):
                with self.subTest(request=request):
                    self.assertEqual(local_plan(request,applications()),[Action('web','https://www.youtube.com/')])

    def test_sites_and_apps(self):
        apps={'youtube':('path','webapp'),'spotify':('path','spotify'),'safari':('path','browser')}
        self.assertEqual(local_plan('open YouTube',apps),[Action('web','https://www.youtube.com/')])
        self.assertEqual(local_plan('open the YouTube app',apps),[Action('app','youtube')])
        self.assertEqual(local_plan('open YouTube in Safari',apps),[Action('web','https://www.youtube.com/','safari')])
        self.assertEqual(local_plan('open Spotify',apps),[Action('app','spotify')])
        self.assertEqual(local_plan('open Spotify website',apps),[Action('web','https://open.spotify.com/')])
        self.assertEqual(local_plan('open GitHub please',apps),[Action('web','https://github.com/')])
        self.assertEqual(local_plan('visit https://example.org/MiXeD?test=1',apps),[Action('web','https://example.org/MiXeD?test=1')])
        for request in ('do not open youtube','open youtube in MissingBrowser','open javascript:alert(1)',
                        'open file:///tmp','dont open Spotify','open youtube and delete everything'):
            self.assertEqual(local_plan(request,apps),[],request)

    def test_search_operators(self):
        for request in ('Open YouTube and search for Mars','search for Mars on YouTube','search YouTube for Mars'):
            self.assertEqual(local_plan(request,{}),[Action('videos','Mars')])
        self.assertEqual(local_plan('watch Mars on YouTube in Safari',{'safari':('path','app')}),[Action('video','Mars','safari')])
        self.assertEqual(local_plan('type "Open the door and click Start" in Test App',self.apps),
                         [Action('type','Open the door and click Start','test app')])
        self.assertEqual(local_plan('Open Test App then click Preview please',self.apps),
                         [Action('app','test app'), Action('click','Preview')])

    def test_discovery_cache(self):
        from .tasks import applications,_discover_apps
        _discover_apps.cache_clear()
        self.addCleanup(_discover_apps.cache_clear)
        with patch('guide.tasks.time.monotonic',return_value=100) as clock,patch('guide.tasks.Path.glob',return_value=[]) as scan:
            self.assertNotIn('unknown',applications())
            first=scan.call_count
            self.assertGreater(first,0)
            self.assertNotIn('unknown',applications())
            self.assertEqual(scan.call_count,first)
            clock.return_value+=61
            self.assertNotIn('unknown',applications())
            self.assertEqual(scan.call_count,2*first)
