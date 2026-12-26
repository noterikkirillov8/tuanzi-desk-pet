"""A cancellable, bounded sequence of native Mac actions."""
import subprocess
from urllib.parse import urlsplit
import json
import re
import ssl
import urllib.request
import certifi
from PyQt6.QtCore import QTimer
from . import tasks
from .engine import native, labels, GuideError, norm, SENSITIVE
from .providers import generate
from .commands import exact, automatic

def video_url(url):
    # Public result metadata only. The default browser handles playback.
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'})
        with urllib.request.urlopen(req,timeout=5,context=ssl.create_default_context(cafile=certifi.where())) as r:
            data=r.read(4500000).decode('utf-8','replace')
        payload=json.JSONDecoder().raw_decode(data.split('var ytInitialData = ',1)[1])[0]
        sections=payload['contents']['twoColumnSearchResultsRenderer']['primaryContents']['sectionListRenderer']['contents']
        for section in sections:
            for result in section.get('itemSectionRenderer',{}).get('contents',[]):
                video=result.get('videoRenderer',{}).get('videoId','')
                if re.fullmatch('[a-zA-Z0-9_-]{11}',video):
                    return 'https://www.youtube.com/watch?v='+video
    except (KeyError,IndexError,TypeError,ValueError,OSError):
        pass
    return url

class Run:
    def __init__(self,g,apps,plan):
        self.g=g
        self.apps=apps
        self.goal=g.goal
        self.token=g.cancel
        self.steps=list(plan)
        self.ai=not self.steps
        self.history=[]
        self.bundle=None
        self.current=None
        self.items=[]
        self.owner=''
        self.last=''
        self.last_selection=None
        self.launched=False
        self.pressed_window=None

    def later(self,fn,ms=0):
        def call():
            if self.token.is_set():return
            try:fn()
            except (GuideError,OSError,subprocess.SubprocessError) as e:self.g.failure(str(e))
        QTimer.singleShot(ms,call)

    def start(self):
        self.g.task=self
        self.g.busy('Starting task','Working on your Mac. Stop cancels remaining steps.')
        self.later(self.next)

    def finish(self,note):
        short=self.g.quick_launch is True
        self.g.reset()
        if short:
            if self.g.isVisible():self.g.hide()
            self.g.pet.core.hint(note)
            return
        self.g.entry.selectAll()
        self.g.entry.setFocus()
        stage='TASK  /  %d STEP%s'%(len(self.history),'' if len(self.history)==1 else 'S')
        self.g.explain(stage,'Done',note)

    def next(self):
        if self.token.is_set():return
        if not self.ai and not self.steps:
            self.finish(self.last)
            return
        if len(self.history)>=10:raise GuideError('Stopped after 10 steps. Check the app before continuing.')
        if not self.ai:
            self.act(self.steps.pop(0))
            return
        g=self.g
        g.busy('Planning step '+str(len(self.history)+1),'Only the task and filtered control names go to your selected AI.')
        prompt=tasks.prompt(self.goal,self.history,self.owner,self.items)
        service=g.service
        model,key=g.accounts.get(service,('',''))
        def plan():
            raw=generate(service,model,key,prompt,self.token,tasks.SCHEMA)
            return tasks.decision(raw,self.goal,self.apps,self.items)
        g.job(plan,lambda a:self.later(lambda:self.act(a)))

    def record(self,note):
        if self.token.is_set():return
        self.history.append([self.current.kind,self.current.value,note])
        self.last=note
        if not self.ai and not self.steps:
            self.finish(note)
        else:
            self.later(self.next)

    def dispatch(self,args,done):
        # LaunchServices can take seconds on a cold launch. Keep Stop responsive.
        def send():
            if self.token.is_set():return False
            try:
                response=subprocess.run(['/usr/bin/open',*args],timeout=6,
                                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            except subprocess.TimeoutExpired:
                raise GuideError('macOS did not confirm the launch. Check the app before trying again.') from None
            except OSError:
                raise GuideError('Couldn’t contact macOS to open that destination.') from None
            if response.returncode:
                raise GuideError('macOS rejected the launch. Check the app or default browser.')
            return True
        def sent(ok):
            if ok and not self.token.is_set():
                self.launched=True
                done()
        self.g.job(send,sent)

    def launch(self,name,action_after=None):
        if name not in self.apps:raise GuideError('Open that app first.')
        path,self.bundle=self.apps[name]
        self.owner=name
        self.items=[]
        def sent():
            self.g.pet.core.jump()
            if action_after:
                self.act(action_after)
            elif self.ai:
                self.wait_for_app()
            else:
                # The next local step already waits for its own target. A separate
                # scan here would read every button twice before the first press.
                self.record('Asked macOS to open '+name+'.')
        self.dispatch([path],sent)

    def wait_for_app(self,n=0):
        w=self.window()
        if w:
            self.owner=w['owner']
            self.observe('Opened '+self.owner+'.',window=w)
        elif n<14:
            self.later(lambda:self.wait_for_app(n+1),min(240,50+n*25))
        else:
            raise GuideError('No supported window appeared. Open the intended window and try again.')

    def browse(self,a,link):
        if self.token.is_set():return
        if a.app:
            if a.app not in self.apps:raise GuideError('The requested browser is not installed.')
            self.bundle=self.apps[a.app][1]
            args=['-b',self.bundle,link]
        else:
            # Opening the URL directly uses the user's preferred HTTPS handler.
            args=[link]
            self.bundle=None
        self.owner='Browser'
        self.items=[]
        def sent():
            if not self.bundle:
                try:self.bundle=native('browser').get('bundle')
                except GuideError:pass
            # /usr/bin/open confirms dispatch, not network access or playback.
            # Never route a subsequent command into an unrelated front window.
            if not self.bundle and self.steps and not self.steps[0].app and self.steps[0].kind in ('click','type','scroll'):
                raise GuideError('Sent the link. Name the browser for the next step.')
            if self.bundle:
                try:
                    w=self.window()
                    if w:
                        self.owner=w['owner']
                        native('front',**w)
                except GuideError:pass  # LaunchServices already accepted the URL.
            host=urlsplit(link).hostname or 'the website'
            destination=self.owner if self.owner!='Browser' else 'your browser'
            if a.kind=='video' and 'results?' in link:
                self.record('No video confirmed. Sent search results to '+destination+'.')
            else:
                self.record('Sent '+host+' to '+destination+'.')
        self.dispatch(args,sent)

    def act(self,a):
        if self.token.is_set():return
        if self.ai and any(old[:2]==[a.kind,a.value] for old in self.history):
            raise GuideError('Stopped a repeated step. Check the app.')
        self.current=a
        g=self.g
        if a.kind=='blocked':raise GuideError(a.value)
        if a.kind=='finish':
            if not self.history:raise GuideError('No action taken. '+a.value)
            self.finish(a.value)
            return
        g.busy('Step %d · %s'%(len(self.history)+1,a.kind),a.value)
        if a.kind=='app':
            self.launch(a.value)
            return
        if a.kind in ('web','search','videos','video'):
            if SENSITIVE.search(a.value) and a.kind!='web':raise GuideError('Remove sensitive details from the search.')
            url=tasks.url_for(a)
            if a.kind=='video':g.job(lambda:video_url(url),lambda link:self.browse(a,link))
            else:self.browse(a,url)
            return
        if self.owner=='Browser' and not self.bundle and not a.app:
            raise GuideError('Name the destination app before continuing.')
        if a.kind=='click' and not automatic(a.value):
            raise GuideError('Please handle this action yourself in the app.')
        if a.kind=='type' and (SENSITIVE.search(a.value) or a.value not in self.goal):
            raise GuideError('Only non-sensitive literal text can be entered.')
        if a.app:
            if a.app not in self.apps:raise GuideError('App not found.')
            self.bundle=self.apps[a.app][1]
            if not self.window():
                self.launch(a.app,tasks.Action(a.kind,a.value))
                return
        self.focus()

    def window(self,windows=None):
        if windows is None:windows=native('windows')['windows']
        return next((w for w in windows if not self.bundle or w['bundle']==self.bundle),None)

    def focus(self,n=0):
        windows=native('windows')['windows']
        w=self.window(windows)
        if not w:
            if n<14:self.later(lambda:self.focus(n+1),min(240,50+n*25));return
            raise GuideError('No supported window. Open the app and check Accessibility.')
        self.bundle=w['bundle']
        self.owner=w['owner']
        self.g.set_source(w)
        # Bring the intended app forward once, then wait for its actual z-order
        # instead of assuming a fixed sleep covers both cold and warm launches.
        native('front',**w)
        self.later(lambda:self.ready(w),35 if windows[0]==w else 65)

    def ready(self,requested,n=0):
        windows=native('windows')['windows']
        if windows and all(windows[0][k]==requested[k] for k in ('bundle','id','pid')):
            self.execute(windows[0])
        elif n<14:
            self.later(lambda:self.ready(requested,n+1),70)
        else:
            raise GuideError('The target is not in front. Bring it forward and try again.')

    def execute(self,w):
        a=self.current
        if a.kind in ('type','scroll'):
            native(a.kind,argument=a.value,**w)
            note='Entered text without submitting.' if a.kind=='type' else 'Sent scroll '+a.value+'.'
            if self.ai:self.observe(note)
            else:self.record(note)
            return
        if a.kind!='click':raise GuideError('Unsupported step.')
        self.scan_target(w)

    def scan_target(self,w,n=0):
        def scan():
            try:return native('scan',controlsOnly=True,**w)
            except GuideError:
                if not self.launched or n>=3:raise
                return None
        def done(result):
            if result is None or (self.launched and n<3 and
                    not any(norm(i.text)==norm(self.current.value) for i in labels(result))):
                self.later(lambda:self.scan_target(w,n+1),100*(n+1))
                return
            self.launched=False
            self.candidates(result)
        self.g.job(scan,done)

    def candidates(self,result):
        g=self.g
        self.items=labels(result)
        try:item=exact(norm(self.current.value),self.items)
        except GuideError:
            if self.ai and not self.history:
                self.history.append(['inspect',self.owner,'Target missing'])
                self.later(self.next)
                return
            raise
        self.last_selection=item.selected
        if item.selected is True and self.owner=='Clock':
            self.record(item.text+' is already selected.')
            return
        self.pressed_window=result['window']
        g.spec=self.pressed_window
        g.count=len(self.items)
        g.automatic=True
        g.present([(item,'Found in '+self.owner)])

    def pressed(self,item):
        g=self.g
        g.watch.stop()
        g.pointer.stop()
        g.restore_pet()
        g.session=False
        g.spec=None
        g.busy('Checking the result',self.owner)
        self.later(lambda:self.observe('Sent a press to '+item.text+' in '+self.owner+'.'))

    def observe(self,note,window=None,n=0):
        w=window or self.window()
        verify=self.current.kind=='click' and self.last_selection is not None
        if verify and w and self.pressed_window:
            if any(w[k]!=self.pressed_window[k] for k in ('id','pid','bundle')):
                raise GuideError('The target window changed. Couldn’t verify the selection.')
        if not w:
            self.items=[]
            if verify:raise GuideError('The target window disappeared. Couldn’t verify the selection.')
            self.record(note+' No visible controls.')
            return
        def read():
            try:return labels(native('scan',controlsOnly=True,**w))
            except GuideError:return []
        def done(items):
            self.items=items
            if verify:
                matched=[i for i in items if norm(i.text)==norm(self.current.value)]
                if len(matched)!=1 or matched[0].selected is None or matched[0].selected==self.last_selection:
                    if n<2:
                        self.later(lambda:self.observe(note,n=n+1),100*(n+1))
                        return
                    raise GuideError('The selection did not change. Stopped before the next step.')
                self.record('Verified '+matched[0].text+' in '+self.owner+'.')
                return
            self.record(note)
        self.g.job(read,done)
