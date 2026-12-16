"""Application state, input, persistence, and presentation orchestration."""
import copy,logging,math,time,queue,sys
import pygame
from config import TITLE,ROOT,DEFAULT_CONTROLS,ELEMENTS,ELEMENT_HAIR,HAIRCUTS,ROBE_STYLES
DEFAULT_ELEMENT_ORDER=tuple(ELEMENTS)
from engine.camera import Camera, PortraitCamera
from engine import echo_mode
from world.echo import EchoTrial
from engine.ferry_scene import FerryMemoryCamera, MEMORY_LENGTH
from engine.tide_scene import RiverCamera, RIVER_LENGTH
from engine.renderer import Renderer, QUALITY_ORDER, QUALITY_PRESETS, quality_key
from engine.moonwake_scene import MoonwakeScene
from effects.particles import Effects
from effects.audio import Audio
from ui.interface import Interface
from ui.atlas import MAP_RECT, playable_point, world_point
from ui import first_steps
from world.archive import KEEPER_ID, can_wear_mantle
from world.objectives import objectives
from world.combat import can_focus, choose_focus, imminent_hit
from world.grove import GUARDIAN_ID, TITLE as GROVE_TITLE
from world.moonwake import Moonwake
from world import crossing, tidesong, starfall, gardens
from world.simulation import Simulation
from world.terrain import archive_distance, biome,height
from player.continuity import record_change
from player.progression import load_world, save_world, bind_key,load_profile,save_profile,new_character,settings,save_json,RESOLUTIONS
from player.roster import load_roster_state,save_roster,remember,MAX_CHARACTERS
from multiplayer.client import RoomClient
from multiplayer.server import RoomServer
from multiplayer.networking import room_code
from multiplayer.prediction import Predictor, predictable
log=logging.getLogger(__name__)
# Camera shake strength per setting; 'subtle' is the default.
SHAKE_LEVELS={'off':0.,'subtle':.6,'full':1.}
SHAKE_LABELS={'off':'Uit','subtle':'Subtiel','full':'Normaal'}

class Game:
    def __init__(self,smoke=False,quality=None):
        pygame.mixer.pre_init(22050,-16,2,512,allowedchanges=0);pygame.init();self.settings=settings()
        saved_res=self.settings.get('resolution',[1280,800])
        self.w,self.h=(1280,800) if smoke else (int(saved_res[0]),int(saved_res[1]))
        if quality:self.settings['quality']=quality
        self.settings['quality']=quality_key(self.settings['quality'])
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION,3);pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION,3);pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK,pygame.GL_CONTEXT_PROFILE_CORE)
        pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE,24)
        pygame.display.set_caption(TITLE+' · shaping the four nations…')
        self.smoke=smoke
        self._open_window()
        from engine.loading import show_loading
        show_loading(self.w,self.h)
        self.renderer=Renderer(self.w,self.h,self.settings['quality']);self.camera=Camera();self.camera.yaw=0;self.effects=Effects();self.audio=Audio(self.settings['volume']);self.ui=Interface(1280,800)
        self.effects.density=QUALITY_PRESETS[self.settings['quality']]['effects']
        self.window = pygame.Window.from_display_module()
        self._moon_scene=None
        self.reach_at = -10.
        self.moon=None
        self.moon_paused=False
        self.journey_after_create=self.start_solo
        self.pending_ending=None
        self.creation_hair=None
        self.ferry_chimes={}
        self.profile=None;self.notice='';self.notice_time=0;self.net_error=''
        try:self.profile=load_profile(self.notify)
        except (OSError,ValueError) as e:self.notify(str(e),20)
        self.roster=[];self.roster_unavailable=False;self.creation_return=None;self.pending_switch=None
        self.tracked_objective = 'story'
        self.pin_cursor = None
        self.focus_id=None
        self.chapter_banner = None
        try:
            self.roster,selected=load_roster_state(self.profile, self.notify)
            if selected and self.profile is None:self.notify('Actief personage hersteld uit de personagelijst.')
            self.profile=selected
        except (OSError,ValueError) as e:self.roster_unavailable=True;self.notify(str(e),20)
        self.state='menu';self.panel=None;self.panel_return='play';self.dialogue=None;self.running=True;self.smoke=smoke
        self.name_input=self.profile['name'] if self.profile else 'Wayfarer';self.code_input='';self.selected_element='fire';self.rebinding=None;self.client=None;self.server=None;self.sim=None;self.pid='local';self.room_code='';self.elapsed=0.;self.fps=0.;self.clock=pygame.time.Clock();self.accumulator=0.;self.send_timer=0.;self.autosave=0.;self.seen_event=0;self.net_generation=-1;self.render_players={};self.visual_angles={};self.mouse_orbit=False;self.debug=False
        self.visual_stride = {}
        self.last_look_at=-math.inf
        self.last_step = None
        self.previous_position = None
        self.hit_marker = 0.
        self.hide_hud = False
        self.predictor=Predictor();self.predicted=None;self.warned=set();self.intros=set()
        self.preview=Simulation();self.preview.add_player('preview',self.profile or new_character('Wayfarer','fire'));self.snapshot=self.preview.snapshot()
        from config import VERSION
        pygame.display.set_caption(TITLE+' · '+VERSION)
        if self.settings['fullscreen'] and not self.smoke:
            self.set_fullscreen(True)

    @property
    def moon_scene(self):
        if self._moon_scene is None:
            self._moon_scene = MoonwakeScene(self.renderer)
            self._moon_scene.prepare(None, 0.)
            self._moon_scene.camera.motion = self.camera.motion
        return self._moon_scene

    def set_fullscreen(self, enabled):
        try:
            if enabled:
                self.window.set_fullscreen(desktop=True)
            else:
                self.window.set_windowed()
                self.window.size=tuple(self.settings['resolution'])
        except pygame.error as error:
            self.notify(str(error))
            return
        self.w,self.h=pygame.display.get_window_size()
        self.renderer.resize_output((self.w,self.h))
        self.settings['fullscreen'] = enabled
        self.save_settings()

    def notify(self,text,seconds=5):self.notice=str(text);self.notice_time=seconds
    def _open_window(self,fullscreen=False):
        flags=pygame.OPENGL|pygame.DOUBLEBUF|(pygame.FULLSCREEN if fullscreen else pygame.RESIZABLE)
        size=(self.w,self.h)
        try:pygame.display.set_mode(size,flags,vsync=0 if sys.platform=='darwin' else 1)
        except pygame.error:pygame.display.set_mode(size,flags)
        self.w,self.h=pygame.display.get_window_size()
    def apply_display(self):
        if self.settings['fullscreen']:
            self.set_fullscreen(True)
        else:
            self.window.size=tuple(self.settings['resolution'])
            self.w,self.h=pygame.display.get_window_size()
            self.renderer.resize(self.w,self.h)

    def ui_pos(self,pos):
        return self.renderer.pointer(pos)

    def apply_quality(self):
        self.renderer.set_quality(self.settings['quality'])
        self.effects.density=QUALITY_PRESETS[self.renderer.quality]['effects']
    def current(self):return next((p for p in self.snapshot['players'] if p['id']==self.pid),None)
    def _write(self, write, *args):
        try:
            write(*args)
            return True
        except (OSError,ValueError) as error:
            log.warning('Save failed in %s: %s', write.__name__, error)
            self.notify('Opslaan mislukt. Controleer je opslagruimte en de map saves.',12)
            return False

    def save_settings(self):
        return self._write(save_json,ROOT/'saves'/'settings.json',self.settings)

    def save(self):
        # The temporary arena character must never enter the roster or world file.
        if isinstance(self.sim, EchoTrial):
            return True
        player = self.current() if self.sim or self.client else None
        if player:
            if self.sim:
                c = player['character']
                previous = next((p for p in self.roster if p['uid']==c['uid']),None)
                record_change(c,previous)
            self.profile = copy.deepcopy(player['character'])
        if self.profile:
            if not self.roster_unavailable:
                if not self._write(remember,self.roster,self.profile):
                    return False
                if not self._write(save_roster,self.roster,self.profile):
                    return False
            if not self._write(save_profile,self.profile):
                return False
        if self.sim and not self._write(save_world,self.sim.persistent()):
            return False
        return self.save_settings()

    def begin_character_creation(self):
        if self.roster_unavailable or len(self.roster)>=MAX_CHARACTERS:return
        if not self.save():return
        self.creation_return=(self.state,self.panel,self.panel_return,self.pid,self.snapshot,
                              (self.camera.yaw,self.camera.pitch,self.camera.distance,self.camera.target.copy()))
        self.name_input='';self.selected_element=next((el for el in DEFAULT_ELEMENT_ORDER if all(c['element']!=el for c in self.roster)),'fire')
        self.creation_hair=None
        self.state='create';self.panel=None;self.set_orbit(False)

    def restore_creation_screen(self):
        if not self.creation_return:
            self.journey_after_create=self.start_solo
            self.state='menu'
            return
        state,panel,return_to,pid,snapshot,camera=self.creation_return
        self.state,self.panel,self.panel_return,self.pid=state,panel,return_to,pid
        self.snapshot=self.client.snapshot if self.client and self.client.snapshot else snapshot
        self.camera.yaw,self.camera.pitch,self.camera.distance,self.camera.target=camera
        self.creation_return=None

    def switch_character(self,uid):
        if self.pending_switch or self.roster_unavailable:return
        incoming=next((c for c in self.roster if c['uid']==uid),None)
        if not incoming or self.profile and self.profile['uid']==uid:return
        if self.client:
            if not self.save():return
            self.pending_switch=uid;self.command('switch_character',profile=incoming);return
        if self.sim:
            try:
                previous=self.sim.switch_player(self.pid,incoming)
                record_change(previous,next((c for c in self.roster if c['uid']==previous['uid']),None))
                remember(self.roster,previous)
            except ValueError as e:self.notify(str(e));return
            self.snapshot=self.sim.snapshot();self.profile=copy.deepcopy(self.current()['character'])
            self.tracked_objective=self.default_objective(self.current())
        else:
            self.profile=copy.deepcopy(incoming);self.preview.players['preview']['character']=copy.deepcopy(incoming)
        self.panel='character';self.save();self.notify('Je speelt als '+self.profile['name'])

    def start_solo(self):
        if not self.profile:self.state='create';return
        self.notice_time = 0.
        try:
            saved = load_world(self.notify)
            self.sim = Simulation(saved, difficulty=self.settings['difficulty'])
            player = self.sim.add_player('local',self.profile)
        except (OSError,ValueError) as error:
            self.sim = None
            self.state = 'menu'
            self.notify(str(error),15)
            return
        self.pid = 'local'
        self.snapshot = self.sim.snapshot()
        self.room_code = ''
        self.state = 'play'
        self.panel = None
        self.reset_view(player)

    def start_crossing(self):
        if not self.profile:
            self.journey_after_create=self.start_crossing
            self.creation_hair=None
            self.state='create'
            return
        from_title=self.state=='menu' or self.state=='create'
        if from_title:self.start_solo()
        p=self.current()
        if not p:return
        self.tracked_objective='crossing'
        self.command('ferry_track',active=True)
        self.panel=None
        current=crossing.stage(p['character'])
        if from_title:
            x,z=crossing.point(current)
            p.update(x=x+.9,z=z-2.85,y=height(x+.9,z-2.85),yaw=-.30,message_time=0.)
            self.camera.reset(p)
            self.camera.yaw=p['yaw']
        if current!='done' and crossing.nearby(p,crossing.point(current)):
            self.command('ferry_visit')
        else:
            self.notify(crossing.instructions(p['character']))

    def cycle_hair(self):
        if self.state=='create':
            current=self.creation_hair or ELEMENT_HAIR[self.selected_element]
        else:
            c=self.current()['character']
            current=c.get('haircut',ELEMENT_HAIR[c['element']])
        styles=tuple(HAIRCUTS)
        style=styles[(styles.index(current)+1)%len(styles)]
        if self.state=='create':self.creation_hair=style
        elif self.panel_return=='menu':
            self.profile['haircut']=style
            self.preview.players['preview']['character']=copy.deepcopy(self.profile)
            self.save()
        else:self.command('haircut',style=style)

    def close_dialogue(self):
        if self.dialogue and self.dialogue.get('scene'):self.command('ferry_leave')
        if self.dialogue and self.dialogue.get('tide'):self.command('tide_leave')
        self.dialogue=None

    def advance_dialogue(self,answer=None):
        d=self.dialogue
        if not d or d.get('waiting'):return
        if 'tide' in d:
            if d['index']<len(d['lines'])-1:
                d['index']+=1
                d['text']=d['lines'][d['index']]
            else:
                d['waiting']=True
                self.command('tide_reply',node=d['tide'],answer=answer or 'continue')
            return
        if 'scene' not in d:
            self.close_dialogue()
            return
        if d['scene']=='wreck':
            clues=self.current()['character']['crossing'].get('clues',[])
            if answer in crossing.EVIDENCE:
                self.command('ferry_reply',scene='wreck',answer=answer)
            elif len(clues)==len(crossing.EVIDENCE):
                self.command('ferry_reply',scene='wreck',answer='continue')
            elif not clues:self.command('ferry_reply',scene='wreck',answer='lift')
            return
        if d['scene']=='signal':
            if answer in ('low','high'):self.command('ferry_reply',scene='signal',answer=answer)
            return
        if d['index']<len(d['pages'])-1:
            d['index']+=1
            return
        if d['scene']=='choice' and answer not in crossing.ENDINGS:return
        d['waiting']=True
        self.command('ferry_reply',scene=d['scene'],answer=answer or 'continue')

    def shot_camera(self):
        if self.panel == 'echo_intro':
            return echo_mode.Vista(self)
        preview=self.state=='create' or self.panel=='character'
        d=self.dialogue
        if not preview and (not d or self.panel):return self.camera
        if d and d.get('speaker')=='kingfisher' and not preview:
            from engine.kingfisher import NestCamera
            age = self.elapsed-d['opened_at'] if self.settings['camera_motion'] else 0.
            return NestCamera(self.renderer.aspect, age)
        if d and d.get('star') and not preview:
            from engine.star_scene import LetterCamera
            age = self.elapsed-d['opened_at'] if self.settings['camera_motion'] else 0.
            return LetterCamera(starfall.stage(self.current()['character']), age, self.renderer.aspect)
        if d and 'memory' in d:
            return FerryMemoryCamera(self.elapsed-d['memory'],self.renderer.aspect)
        if d and 'river' in d:
            return RiverCamera(self.elapsed-d['river'],self.renderer.aspect)
        p=self.current() if self.state=='play' else self.preview.players['preview']
        if not p:return self.camera
        x,z=p['x'],p['z']
        yaw=p['yaw']
        speaker=None
        subject='person'
        if not preview:
            scene=d.get('scene')
            if scene=='wreck':subject='relic'
            elif scene=='signal':subject='bell'
            elif scene:subject=d['pages'][d['index']][0]
            else:subject=d.get('speaker')
            if subject=='shell':x,z=tidesong.SHELL;yaw=-1.85;subject='relic'
            elif subject=='stone':x,z=tidesong.STONE;yaw=2.8;subject='relic'
            elif subject=='relic':x,z=crossing.WRECK[0]+.76,crossing.WRECK[1];yaw=-.67
            elif subject=='bell':x,z=crossing.LANDING[0],crossing.LANDING[1]-1.60;yaw=2.70
            elif subject in ('nima','mees'):
                x,z = gardens.resident(self.snapshot['day_time'], subject=='mees')
                yaw = math.atan2(p['x']-x,p['z']-z)
                speaker = subject
            elif subject in ('sena','taro','orin'):
                actor=next(n for n in crossing.cast(p['character']) if n['id']==subject)
                x,z=actor['x'],actor['z']
                yaw=math.atan2(p['x']-x,p['z']-z) if math.hypot(p['x']-x,p['z']-z)>.25 else math.pi
                speaker=subject
            else:return self.camera
        from engine.renderer import standing_height
        ground=standing_height(x,z,height(x,z)) if subject not in ('relic','bell') else height(x,z)
        return PortraitCamera(x,ground,z,yaw,self.renderer.aspect,self.elapsed,speaker=speaker,subject=subject,preview=preview)
    def start_moonwake(self):
        if not self.profile:
            self.journey_after_create=self.start_moonwake
            self.creation_hair=None
            self.state='create'
            return
        from_title=self.state in ('menu','create')
        if from_title:self.start_solo()
        p=self.current()
        if not p:return
        self.close_dialogue()
        self.panel=None
        self.tracked_objective='moonwake'
        self.command('tide_track',active=True)
        x,z=tidesong.destination(p['character'],self.snapshot['quest'])
        if from_title:
            p.update(x=x-2.4,z=z+1.3,y=height(x-2.4,z+1.3),yaw=2.07,message_time=0.)
            self.camera.reset(p)
            self.camera.yaw=p['yaw']
        if tidesong.near(p,(x,z)):
            self.command('tide_visit')
        else:
            self.notify(tidesong.instruction(p['character'],self.snapshot['quest']))

    def start_gardens(self):
        self.start_solo()
        if self.state == 'create':
            self.journey_after_create = self.start_gardens
            return
        if not self.sim:return
        player = self.current()
        x, z = gardens.arrival(player['character'], self.sim.day_time)
        player.update(x=x, z=z, y=height(x,z), yaw=0., message_time=0.)
        self.camera.reset(player)
        self.tracked_objective = 'gardens'
        self.chapter_banner = (gardens.TITLE, 'Soravallei', self.elapsed)

    def start_starfall(self):
        self.start_solo()
        if self.state == 'create':
            self.journey_after_create = self.start_starfall
            return
        if not self.sim:return
        player = self.current()
        character = player['character']
        x, z = starfall.checkpoint(character)
        z -= 2.45
        player.update(x=x, z=z, y=height(x, z), yaw=0., message_time=0.)
        self.camera.reset(player)
        self.tracked_objective = 'starfall'
        self.chapter_banner = (starfall.TITLE, starfall.CHAPTERS[starfall.chapter(starfall.stage(character))], self.elapsed)

    def start_beacon(self):
        from world import beacon
        self.start_solo()
        if self.state=='create':
            self.journey_after_create = self.start_beacon
            return
        if not self.sim:return
        p=self.sim.players[self.pid]
        x,z = beacon.DOCK if beacon.stage(p['character']) >= 3 else beacon.ORGAN
        p.update(x=x,z=z-2.65,y=height(x,z-2.65),yaw=0.,message_time=0.)
        self.camera.reset(p)
        self.camera.yaw=0.
        self.tracked_objective='beacon'
        self.snapshot=self.sim.snapshot()

    def start_lanterns(self):
        self.start_solo()
        if self.state=='create':
            self.journey_after_create = self.start_lanterns
            return
        if not self.sim:return
        self.panel='lanterns'

    def moon_controls(self):
        keys,bind=pygame.key.get_pressed(),self.controls()
        focused=pygame.key.get_focused()
        def held(action):return int(focused and keys[bind[action]])
        return dict(steer=held('right')-held('left'),climb=held('forward')-held('backward'),
                    surge=bool(held('jump')),paused=self.moon_paused)

    def update_moonwake(self,dt):
        if self.client:
            if self.client.error:
                self.connection_lost()
                return
            self.send_timer+=dt
            if self.send_timer>=1/30:
                self.send_timer=0.
                self.command('moon_controls',**self.moon_controls())
            if self.client.snapshot:self.snapshot=self.client.snapshot
        elif self.sim:
            if self.pid in self.sim.moon_runs:
                self.command('moon_controls',**self.moon_controls())
                self.sim.step_moon(self.pid,dt)
            self.snapshot=self.sim.snapshot()
        p=self.current()
        self.handle_events(p)
        if self.state!='moonwake':return
        flight=self.moon
        if self.client and 'moon_view' in self.snapshot:flight.read_view(self.snapshot['moon_view'])
        self.audio.moonwake(flight.freed,flight.phase!='intro',self.moon_paused)
        if flight.phase=='flight' and not self.moon_paused:
            self.moon_scene.settle_look(dt,self.elapsed-self.last_look_at)
        self.moon_scene.prepare(flight,flight.time)

    @staticmethod
    def default_objective(p):
        if p.get('tide_focus'):return 'moonwake'
        return 'crossing' if p.get('ferry_focus') else 'story'

    def reset_view(self,p):
        self.previous_position = None
        self.reach_at = -10.
        self.last_step = None
        self.hit_marker = 0.
        self.hide_hud = False
        self.accumulator = 0.
        self.visual_angles.clear()
        self.visual_stride.clear()
        self.camera.reset(p);self.seen_event=0;self.effects=Effects();self.dialogue=None;self.render_players={}
        self.effects.density = self.renderer.preset['effects']
        self.last_look_at=-math.inf
        self.predictor=Predictor();self.predicted=None
        self.warned=set();self.intros=set()
        self.ferry_chimes.clear()
        self.pending_ending=None
        self.tracked_objective=self.default_objective(p)
        self.chapter_banner = None
        self.focus_id=None
    def focused_enemy(self):
        if not self.focus_id:return None
        p=self.current()
        enemy=next((e for e in self.snapshot['enemies'] if e['id']==self.focus_id),None)
        if p and p['hp']>0 and not p['gliding'] and enemy and can_focus(enemy,p,self.snapshot['quest']['seals'],43.):
            return enemy
        self.focus_id=None
        return None

    def toggle_focus(self):
        if self.focused_enemy():
            self.focus_id=None
            return
        p=self.current()
        if not p or p['hp']<=0 or p['gliding']:return
        enemy=choose_focus(self.snapshot['enemies'],p,self.camera.yaw,self.snapshot['quest']['seals'])
        if enemy:self.focus_id=enemy['id']
        else:self.notify('Geen geest binnen bereik.',1.5)
    def host(self):
        self.net_error=''
        try:
            self.server=RoomServer().start();code,_=room_code('127.0.0.1',self.server.port,bytes.fromhex(self.server.nonce));self.room_code=self.server.code;self.join(code)
            if self.server.recovery_notice:self.notify(self.server.recovery_notice,10)
        except (OSError,ValueError) as e:
            self.notify('Kamer openen mislukt. '+str(e),12)
    def join(self,code):
        if not self.profile:
            self.notify('Maak eerst een personage om mee te spelen.')
            return
        if not code:
            self.net_error='Plak eerst een volledige roomcode van de host.'
            return
        self.net_error=''
        self.client=RoomClient(code,self.profile);self.state='connecting'
        self.predictor.reset();self.predicted=None;self.render_players={}
        if not self.server:self.room_code=code.upper()
    def disconnect(self):
        self.audio.leave_world()
        if self.client:self.client.close();self.client=None
        if self.server:self.server.stop();self.server=None
        self.sim=None;self.room_code='';self.net_generation=-1;self.pending_switch=None
        self.predictor.reset();self.predicted=None;self.render_players={}
        self.moon=None;self.moon_paused=False;self.pending_ending=None

    def connection_lost(self):
        error=self.client.error
        self.save();self.disconnect();self.state='multiplayer';self.panel=None;self.dialogue=None
        self.snapshot=self.preview.snapshot();self.net_error=error;self.notice_time=0.
    def command(self,kind,**args):
        if kind == 'interact':
            self.reach_at = self.elapsed
        cmd={'type':kind,**args}
        if self.client:self.client.send(cmd)
        elif self.sim:self.sim.command(self.pid,cmd)

    def map_pin(self, player):
        return self.settings['map_pins'].get(player['character']['uid'])

    def set_map_pin(self, point):
        player = self.current()
        if self.client:
            self.command('share_pin',point=None)
        pins = self.settings['map_pins']
        uid = player['character']['uid']
        if point is None:
            pins.pop(uid, None)
            if self.tracked_objective == 'pin':
                self.tracked_objective = 'story'
        else:
            pins[uid] = list(playable_point(*point))
            self.tracked_objective = 'pin'
            self.command('ferry_track',active=False)
            self.command('tide_track',active=False)
        self.pin_cursor = None
        self.panel = 'map'
        self.save_settings()

    def action(self,a):
        if not a:return
        if self.audio.enabled:self.audio.sounds['ui'].play()
        if a.startswith('echo_'):
            echo_mode.action(self, a)
            return
        if a=='ferry_start':self.start_crossing()
        elif a=='ferry_hint' and self.dialogue and self.dialogue.get('scene')=='signal':
            self.dialogue['hint']=True;self.audio.ferry('hint')
        elif a.startswith('ferry_answer:'):self.advance_dialogue(a.split(':',1)[1])
        elif a=='ferry_visit':
            self.dialogue=None;self.start_crossing()
        elif a=='ferry_recall' and self.dialogue and self.dialogue.get('speaker')=='taro':
            result=crossing.ending(self.current()['character'])
            if result in crossing.ENDINGS:
                self.dialogue={'speaker':'taro','name':'Naoufal','text':crossing.PAGES[result][0][1],'recalled':True}
        elif a=='haircut':self.cycle_hair()
        elif a=='moon_start':self.start_moonwake()
        elif a=='star_start' and self.state=='menu':self.start_starfall()
        elif a=='gardens_start' and self.state=='menu':self.start_gardens()
        elif a=='difficulty' and not self.client:
            levels = ('story','normal','expert')
            selected = levels[(levels.index(self.settings['difficulty']) + 1) % len(levels)]
            self.settings['difficulty'] = selected
            if self.sim:
                self.sim.difficulty = selected
            self.save_settings()
        elif a=='tutorial' and self.state=='play' and self.panel_return!='menu':
            self.panel = None
            self.hide_hud = False
            self.settings['lessons'][self.current()['character']['uid']] = 0
        elif a=='beacon_start':self.start_beacon()
        elif a=='lantern_start':self.start_lanterns()
        elif a=='tide_sail':self.advance_dialogue('sail')
        elif a=='moon_replay' and self.moon:self.command('moon_retry')
        elif a=='moon_skip' and self.moon:self.command('moon_skip')
        elif a=='moon_resume':self.moon_paused=False
        elif a in ('moon_exit','moon_return') and self.moon:self.command('moon_leave')
        elif a=='play':self.start_solo()
        elif a=='multiplayer':self.state='multiplayer'
        elif a=='back':self.net_error='';self.restore_creation_screen()
        elif a=='exit':self.running=False
        elif a=='new_character':self.begin_character_creation()
        elif a.startswith('switch:'):self.switch_character(a.split(':',1)[1])
        elif a=='create':
            if self.creation_return:
                created=new_character(self.name_input,self.selected_element)
                if self.creation_hair:created['haircut']=self.creation_hair
                self.restore_creation_screen();remember(self.roster,created)
                if self._write(save_roster,self.roster,self.profile):
                    self.switch_character(created['uid'])
                return
            if not self.profile:
                self.profile=new_character(self.name_input,self.selected_element)
                if self.journey_after_create == self.start_solo:
                    self.settings['lessons'][self.profile['uid']] = 0
                if self.creation_hair:self.profile['haircut']=self.creation_hair
                remember(self.roster,self.profile);self.save()
            journey=self.journey_after_create
            self.journey_after_create=self.start_solo
            journey()
        elif a.startswith('element:'):self.selected_element=a.split(':')[1]
        elif a=='character':
            if self.profile:self.preview.players['preview']['character']=copy.deepcopy(self.profile);self.snapshot=self.preview.snapshot();self.pid='preview';self.state='play';self.panel='character';self.panel_return='menu'
            else:self.state='create'
        elif a=='settings':self.state='play';self.panel='settings';self.pid='preview';self.snapshot=self.preview.snapshot();self.panel_return='menu'
        elif a=='close':
            self.panel=None;self.rebinding=None
            if self.panel_return=='menu':self.state='menu';self.pid='local';self.panel_return='play'
        elif a.startswith('panel:'):
            if a=='panel:roster':self.save()
            self.panel=a.split(':')[1]
        elif a=='leave':
            if not self.save():return
            self.disconnect();self.state='menu';self.panel=None;self.pid='local';self.panel_return='play';self.preview.players['preview']['character']=copy.deepcopy(self.profile);self.snapshot=self.preview.snapshot()
        elif a=='host':self.host()
        elif a=='join':self.join(self.code_input.strip())
        elif a=='cancel_connect':self.disconnect();self.state='multiplayer'
        elif a=='dialogue_close':self.advance_dialogue()
        elif a=='place_pin' and self.panel=='map':
            p = self.current()
            self.pin_cursor = self.map_pin(p) or playable_point(p['x'], p['z'])
            self.panel = 'place_pin'
        elif a=='confirm_pin' and self.panel=='place_pin':
            self.set_map_pin(self.pin_cursor)
        elif a=='clear_pin' and self.panel=='map':
            self.set_map_pin(None)
        elif a == 'share_pin' and self.client and self.panel == 'map':
            player = self.current()
            point = None if player.get('shared_pin') else self.map_pin(player)
            self.command('share_pin',point=point)
        elif a.startswith('track:') and self.panel in ('room','journal', 'map', 'sky','crossing','moonwake','lanterns','beacon','starfall','gardens','inventory'):
            p = self.current()
            target = a.split(':', 1)[1]
            if p and target in objectives(self.snapshot, p['character'], self.map_pin(p)):
                self.tracked_objective = target
                self.command('ferry_track',active=target=='crossing')
                self.command('tide_track',active=target=='moonwake')
                if self.panel != 'map':
                    self.panel = None
        elif a.startswith('skill:'):self.command('skill',branch=a.split(':')[1])
        elif a in ('tonic','brew'):self.command(a)
        elif a=='toggle_lio' and self.panel=='starfall':
            self.command('toggle_lio')
        elif a=='archive_mantle':
            if self.panel_return=='menu':
                if self.profile and can_wear_mantle(self.profile):
                    self.profile['archive_mantle']=self.profile.get('archive_mantle') is not True
                    self.preview.players['preview']['character']=copy.deepcopy(self.profile)
                    self.snapshot=self.preview.snapshot();self.save()
            else:
                self.command('archive_mantle')
        elif a.startswith('travel:'):self.command('travel',id=a.split(':')[1]);self.panel=None
        elif a.startswith('flight_travel:') and self.panel=='sky':
            self.command('flight_travel',id=a.split(':',1)[1])
            self.panel=None
        elif a=='trim' and self.profile:
            style = (self.current()['character'].get('trim',0)+1) % len(ROBE_STYLES)
            if self.panel_return=='menu':
                self.profile['trim'] = style
                self.preview.players['preview']['character']['trim'] = style
                self.save()
            else:
                self.command('dye',style=style)
        elif a=='copy_code':
            try:pygame.scrap.put_text(self.room_code);self.notify('Kamercode gekopieerd.')
            except pygame.error:self.notify('Kamercode  '+self.room_code)
        elif a.startswith('volume:'):
            self.settings['volume']=max(0,min(1,round(self.settings['volume']+(.1 if a.endswith('+') else -.1),2)));self.audio.set_volume(self.settings['volume']);self.save_settings()
        elif a.startswith('sensitivity:'):
            self.settings['sensitivity']=max(.001,min(.012,self.settings['sensitivity']+(.001 if a.endswith('+') else -.001)));self.save_settings()
        elif a == 'fullscreen':
            self.set_fullscreen(not self.settings['fullscreen'])
        elif a in ('camera_motion', 'control_hints', 'cycle_light', 'weather'):
            self.settings[a] = not self.settings[a]
            self.save_settings()
        elif a=='shake':
            modes=tuple(SHAKE_LEVELS)
            self.settings['shake']=modes[(modes.index(self.settings['shake'])+1)%len(modes)]
            self.save_settings()
        elif a=='resolution' and not self.settings['fullscreen']:
            current=tuple(self.settings['resolution'])
            index=RESOLUTIONS.index(current) if current in RESOLUTIONS else -1
            self.settings['resolution']=list(RESOLUTIONS[(index+1)%len(RESOLUTIONS)])
            self.apply_display()
            self.save_settings()
        elif a=='quality':
            current=quality_key(self.settings['quality'])
            self.settings['quality']=QUALITY_ORDER[(QUALITY_ORDER.index(current)+1)%len(QUALITY_ORDER)]
            self.apply_quality();self.save_settings()
        elif a.startswith('bind:'):self.rebinding=a.split(':')[1]
    def controls(self):
        result={}
        for action,name in self.settings['controls'].items():
            try:result[action]=pygame.key.key_code(name)
            except ValueError:result[action]=pygame.key.key_code(DEFAULT_CONTROLS[action])
        return result

    def player_camera(self):
        if self.panel or self.dialogue:return None
        if self.state=='moonwake' and self.moon.phase=='flight' and not self.moon_paused:
            return self.moon_scene.camera
        if self.state=='play' and self.panel_return=='play':
            p=self.current()
            if p and p['hp']>0:return self.camera
        return None

    def update_camera_keys(self,dt):
        camera=self.player_camera()
        if camera is None or not pygame.key.get_focused():return
        keys=pygame.key.get_pressed()
        bindings=self.controls()
        right=int(keys[bindings['look_right']])-int(keys[bindings['look_left']])
        down=int(keys[bindings['look_down']])-int(keys[bindings['look_up']])
        if right or down:
            self.focus_id=None
            camera.orbit_keys(right,down,dt)
        if right or down or self.mouse_orbit:self.last_look_at=self.elapsed

    def set_orbit(self, enabled):
        if self.mouse_orbit == enabled:
            return
        self.mouse_orbit = enabled
        pygame.event.set_grab(enabled)
        pygame.mouse.set_visible(not enabled)
        pygame.mouse.set_relative_mode(enabled)
        pygame.mouse.get_rel()  # Discard motion queued before the grab/focus change.

    def events(self):
        controls=self.controls()
        for e in pygame.event.get():
            if e.type==pygame.QUIT:self.running=False
            elif e.type in (pygame.VIDEORESIZE,pygame.WINDOWSIZECHANGED):
                nw,nh=pygame.display.get_window_size()
                if nw>=640 and nh>=400 and (nw,nh)!=(self.w,self.h):
                    self.w,self.h=nw,nh;self.renderer.resize(self.w,self.h)
                    if not self.settings.get('fullscreen') and not self.smoke:
                        self.settings['resolution']=[self.w,self.h]
            elif e.type==pygame.WINDOWFOCUSLOST:
                self.set_orbit(False);self.command('input',mx=0,mz=0,yaw=self.camera.yaw,block=False,cancel_queued=True)
                if isinstance(self.sim, EchoTrial):
                    echo_mode.pause(self)
                if self.state=='moonwake' and self.moon.phase!='complete':self.moon_paused=True
            elif e.type==pygame.KEYDOWN:
                if e.key == pygame.K_F11 and not self.rebinding:
                    self.action('fullscreen')
                    continue
                if isinstance(self.sim, EchoTrial):
                    echo_mode.key(self, e.key, controls)
                    continue
                if self.state=='moonwake':
                    if e.key==pygame.K_ESCAPE:
                        if self.moon.phase=='complete':self.command('moon_leave')
                        else:self.moon_paused=not self.moon_paused
                    elif e.key==pygame.K_F12:self.capture()
                    elif self.moon_paused:
                        if e.key==pygame.K_RETURN:self.moon_paused=False
                    elif self.moon.phase=='intro' and e.key in (pygame.K_RETURN,controls['interact']):
                        self.command('moon_skip')
                    elif self.moon.phase=='complete' and e.key==pygame.K_RETURN:self.command('moon_leave')
                    elif e.key==controls['interact']:self.command('moon_call')
                    continue
                if self.rebinding:
                    if e.key in (pygame.K_h,pygame.K_p,pygame.K_c,pygame.K_F1,pygame.K_F3,pygame.K_F4,pygame.K_F9,pygame.K_F11,pygame.K_F12):
                        self.notify('This key is reserved. Choose another key.');continue
                    if e.key!=pygame.K_ESCAPE:
                        name=pygame.key.name(e.key)
                        bind_key(self.settings['controls'],self.rebinding,name)
                        self.save_settings()
                    self.rebinding=None;continue
                if self.state in ('create','multiplayer'):
                    attr='name_input' if self.state=='create' else 'code_input';value=getattr(self,attr)
                    if e.key==pygame.K_BACKSPACE:setattr(self,attr,value[:-1])
                    elif e.key==pygame.K_v and e.mod&pygame.KMOD_META or e.key==pygame.K_v and e.mod&pygame.KMOD_CTRL:
                        try:setattr(self,attr,pygame.scrap.get_text().strip()[:64])
                        except pygame.error:pass
                    elif e.key==pygame.K_ESCAPE:self.restore_creation_screen()
                    elif e.key==pygame.K_RETURN:self.action('create' if self.state=='create' else 'join')
                    elif e.unicode and e.unicode.isprintable():setattr(self,attr,(value+e.unicode)[:18 if self.state=='create' else 64])
                elif self.state=='connecting' and e.key==pygame.K_ESCAPE:
                    self.action('cancel_connect')
                elif self.state=='play':
                    if self.panel=='place_pin':
                        if e.key==pygame.K_ESCAPE:
                            self.panel='map'
                        elif e.key==pygame.K_RETURN:
                            self.action('confirm_pin')
                        elif e.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN):
                            x, z = self.pin_cursor
                            step = 12 if e.mod & pygame.KMOD_SHIFT else 2
                            self.pin_cursor = playable_point(
                                x + step * ((e.key==pygame.K_RIGHT) - (e.key==pygame.K_LEFT)),
                                z + step * ((e.key==pygame.K_DOWN) - (e.key==pygame.K_UP)))
                        continue
                    if e.key==pygame.K_F3:self.debug=not self.debug
                    if e.key==pygame.K_ESCAPE:
                        if self.dialogue:self.close_dialogue()
                        elif self.panel:self.action('close')
                        else:self.panel='pause'
                    elif not self.panel and not self.dialogue:
                        if e.key==pygame.K_F1 and e.key not in controls.values():
                            uid = self.current()['character']['uid']
                            if self.settings['lessons'].get(uid, first_steps.COUNT) < first_steps.COUNT:
                                self.settings['lessons'].pop(uid)
                            else:
                                self.action('tutorial')
                            continue
                        if e.key==pygame.K_F4:self.hide_hud = not self.hide_hud
                        if e.key==controls['focus']:self.toggle_focus()
                        for action in ('jump','dodge','heavy','ability','ultimate','interact'):
                            if e.key==controls[action]:self.command(action)
                        for action in ('skills','inventory','journal','map'):
                            if e.key==controls[action]:self.panel=action
                        if e.key==pygame.K_c:self.action('panel:roster')
                        if e.key==pygame.K_h:self.command('tonic')
                        if e.key==pygame.K_p and self.room_code:self.panel='room'
                        if e.key==pygame.K_F12:self.capture()
                        if e.key==pygame.K_F9:self.capture_photo()
                    elif self.dialogue:
                        if e.key in (controls['interact'],pygame.K_RETURN,pygame.K_SPACE):self.advance_dialogue()
                        elif e.key in (pygame.K_1,pygame.K_2):
                            scene=self.dialogue.get('scene')
                            if scene=='wreck':
                                clues=self.current()['character']['crossing'].get('clues',[])
                                answer=('count' if clues else 'lift') if e.key==pygame.K_1 else 'glass'
                                self.advance_dialogue(answer)
                            elif scene=='signal' or (scene=='choice' and self.dialogue['index']==len(self.dialogue['pages'])-1):
                                answers=('low','high') if scene=='signal' else crossing.ENDINGS
                                self.advance_dialogue(answers[1 if e.key==pygame.K_2 else 0])
                    elif self.panel in ('skills','inventory','journal','map') and e.key==controls[self.panel]:self.panel=None
            elif e.type==pygame.MOUSEBUTTONDOWN:
                pos=self.ui_pos(e.pos)
                if e.button==1:
                    pos = self.renderer.pointer(e.pos)
                    if not (0 <= pos[0] < self.ui.w and 0 <= pos[1] < self.ui.h):
                        continue
                    if self.state=='play' and self.panel=='place_pin' and MAP_RECT.collidepoint(pos):
                        self.pin_cursor = world_point(pos)
                        continue
                    if self.state=='moonwake':
                        action=self.ui.click(pos)
                        if action and action.startswith('moon_'):self.action(action)
                        elif not self.moon_paused:self.command('moon_call')
                    elif self.state!='play' or self.panel or self.dialogue:self.action(self.ui.click(pos))
                    elif self.room_code and self.ui.click(pos)=='panel:room':
                        self.action('panel:room')
                    else:self.command('light')
                elif e.button==3 and self.player_camera() is not None:
                    self.focus_id=None
                    self.set_orbit(True)
            elif e.type==pygame.MOUSEBUTTONUP and e.button==3:
                self.set_orbit(False)
            elif e.type==pygame.MOUSEWHEEL:
                camera=self.player_camera()
                if camera is not None:camera.zoom(e.y)
        camera=self.player_camera()
        if camera is None:
            self.set_orbit(False)
        elif self.mouse_orbit:
            dx,dy=pygame.mouse.get_rel()
            camera.orbit(dx,dy,self.settings['sensitivity'])
    def movement_input(self):
        keys=pygame.key.get_pressed();controls=self.controls();mx=mz=0;blocking=False
        in_control = not self.panel and not self.dialogue and pygame.key.get_focused()
        if in_control:
            forward=int(keys[controls['forward']])-int(keys[controls['backward']])
            right=int(keys[controls['right']])-int(keys[controls['left']])
            mx,mz=self.camera.movement_axes(forward,right);blocking=keys[controls['block']]
        enemy=self.focused_enemy()
        aim=self.camera.yaw
        if enemy:
            p=self.current()
            aim=math.atan2(enemy['x']-p['x'],enemy['z']-p['z'])
        return {'mx':mx, 'mz':mz, 'yaw':aim, 'block':bool(blocking),
                'sprint':bool(in_control and keys[controls['sprint']]), 'cancel_queued':not in_control}
    def capture(self):
        path=ROOT/'screenshots'/('journey-'+time.strftime('%Y%m%d-%H%M%S')+'.png');path.parent.mkdir(exist_ok=True);self.renderer.screenshot(path);self.notify('Screenshot saved in screenshots/.')
    def capture_photo(self):
        path=ROOT/'screenshots'/('journey-8k-'+time.strftime('%Y%m%d-%H%M%S')+'.png');path.parent.mkdir(exist_ok=True)
        self.renderer.capture_8k(self.snapshot,self.camera,self.effects,self.ui.surface,self.elapsed,path,viewer_id=self.pid)
        self.notify('8K photo saved in screenshots/.',8)
    def tide_event(self,event,p):
        if event['player']!=self.pid:return
        kind=event['kind']
        if kind=='tide_dialogue':
            node=event['node'];speaker=event['speaker'];lines=event['lines']
            name={'sena':'Reijer','shell':'De maanschelp','stone':'De luistersteen'}[speaker]
            self.dialogue=dict(tide=node,speaker=speaker,name=name,lines=lines,text=lines[0],index=0)
            self.tracked_objective='moonwake'
            self.notice_time=0.;self.chapter_banner=None
            if speaker!='sena':self.audio.ferry('high')
        elif kind=='tide_response':
            self.dialogue=None
            if event['node'] in ('answer','revisit'):
                self.dialogue={'river':self.elapsed}
                self.notice_time=0.
                self.audio.moon_event('call')
            else:
                if event['node']=='report':
                    self.tracked_objective='moonwake' if tidesong.stone_ready(p['character'],self.snapshot['quest']) else 'story'
                    self.chapter_banner=('Het getijdenlied','Reijer heeft het antwoord van de maanwalvis opgetekend.',self.elapsed)
                else:self.notify(tidesong.instruction(p['character'],self.snapshot['quest']))
            self.save()
        elif kind=='tide_cancel':
            self.dialogue=None
        elif kind=='tide_hint':
            self.notify('Vanuit Haven antwoordt een lage stem. Reijer zal haar herkennen.')
        elif kind=='tide_launch':
            self.moon=self.sim.moon_runs.get(self.pid) if self.sim else Moonwake()
            if self.moon is None:return
            if self.client and 'moon_view' in self.snapshot:self.moon.read_view(self.snapshot['moon_view'])
            self.state='moonwake';self.moon_paused=False;self.dialogue=None;self.panel=None
            self.notice_time=0.;self.focus_id=None;self.set_orbit(False)
            self.last_look_at=-math.inf
            self.moon_scene.reset_look()
            self.moon_scene.prepare(self.moon,self.moon.time)
        elif kind=='tide_note':
            self.audio.moon_event(event['note'])
            if event['note']=='complete':self.save()
        elif kind=='tide_landed':
            self.state='play';self.moon=None;self.moon_paused=False;self.dialogue=None
            self.camera.reset(p);self.tracked_objective='moonwake'
            if event['completed'] and tidesong.stage(p['character'])=='answer':
                self.command('tide_visit')
            else:self.notify(tidesong.instruction(p['character'],self.snapshot['quest']))

    def handle_events(self,p):
        for event in self.snapshot['events']:
            if event['id']<=self.seen_event:continue
            self.seen_event=event['id']
            if event['kind'] == 'hit' and event.get('player') == self.pid and not event.get('burn'):
                self.hit_marker = .16
            if event['kind'].startswith('tide_'):
                self.tide_event(event,p)
            elif event['kind'] in ('star_checkpoint', 'star_begin') and event['player']==self.pid:
                self.tracked_objective = 'starfall'
                self.chapter_banner = None
                self.audio.event(event, p)
                if event['kind'] == 'star_checkpoint':
                    step = event['stage']
                    if step >= starfall.DONE:
                        self.notify('De sterrenpost voltooid   ·   180 XP   ·   3 relieken', 6.)
                    self.save()
            elif event['kind']=='gardens_checkpoint' and event['player']==self.pid:
                self.tracked_objective = 'gardens'
                self.chapter_banner = None
                self.audio.event(event,p)
                self.save()
            elif event['kind']=='beacon_checkpoint' and event['player']==self.pid:
                self.tracked_objective='beacon'
                if event['stage']==3:
                    from world.beacon import DOCK
                    self.camera.yaw=math.atan2(DOCK[0]-p['x'], DOCK[1]-p['z'])
                self.save()
            elif event['kind']=='lantern_checkpoint' and event['player']==self.pid:
                self.audio.event(event, p)
                if event['progress']==1:
                    self.tracked_objective='lanterns'
                    self.command('ferry_track',active=False)
                    self.command('tide_track',active=False)
                elif event['progress']==4 and self.tracked_objective=='lanterns':
                    self.tracked_objective='story'
                self.save()
            elif event['kind']=='ending':
                result=crossing.ending(p['character'])
                sound={'watch':'Vanuit Haven klinkt de nachtveer. Eén lage slag. Nahl heft zijn hoofd.',
                       'names':'Over het water komen de kleine lampjes uit Haven. Nahl leest de namen één voor één.'}.get(result,'Bij de drie heiligdommen klinken stemmen terug.')
                if event.get('tidesong'):
                    words='Je zingt de lage toon. Uit de kloof komt een tweede, aarzelend en hoger. Nahl zet de kruik op de grond. “Zo floot mijn zusje als ik te laat thuiskwam.” Hij maakt het deksel los. '+sound
                else:words='Je zegt zijn naam. Nahl draait zich om, alsof er iemand aan de deur klopt. “Ik dacht dat ik ze allemaal moest dragen.” '+sound+' Voor het eerst wacht hij tot ze zijn uitgesproken.'
                ending={'name':'Nahl','text':words}
                if self.state=='moonwake':self.pending_ending=ending
                else:self.dialogue=ending
                self.tracked_objective='story'
                self.save()
            elif event['kind'].startswith('ferry_'):
                if event['player']!=self.pid:continue
                if event['kind']=='ferry_scene':
                    scene=event['scene']
                    pages=() if scene in ('signal','wreck') else crossing.scene_pages(scene,self.snapshot['quest'],self.snapshot['archive'],p['character'])
                    self.dialogue={'scene':scene,'pages':pages,'index':0}
                    self.tracked_objective='crossing'
                    self.notice_time=0.;self.chapter_banner=None
                elif event['kind']=='ferry_sound':
                    self.ferry_chimes[event['tone']]=self.elapsed
                    self.audio.ferry(event['tone'])
                elif event['kind']=='ferry_clue':
                    clue=event['clue']
                    self.ferry_chimes[clue]=self.elapsed
                    if self.dialogue and self.dialogue.get('scene')=='wreck':self.dialogue['clue']=clue
                    self.audio.ferry(clue)
                    self.save()
                elif event['kind']=='ferry_miss' and self.dialogue:self.dialogue['miss']=True
                elif event['kind']=='ferry_checkpoint':
                    self.dialogue=None
                    if event['stage']=='choice':
                        self.dialogue={'memory':self.elapsed}
                        self.notice_time=0.
                    elif event['stage']=='done':self.notify('De laatste overtocht voltooid · 160 XP',5.)
                    self.save()
            elif event['kind']=='dialogue' and event['player']==self.pid:
                self.dialogue = dict(event, opened_at=self.elapsed)
            elif event['kind']=='archive_arrival':
                if event['player']==self.pid:
                    self.camera.reset(p)
                    self.camera.yaw=event['yaw']
                    self.camera.pitch=.11
                    self.camera.distance=self.camera.boom_distance=self.camera.clear_distance=13.1
            elif event['kind']=='flight_launch':
                if event['player']==self.pid:
                    self.camera.reset(p)
                    self.camera.yaw=event['yaw']
                    self.camera.pitch=.17
                    self.camera.distance=10.6
                    if p['sky_run']:
                        self.chapter_banner=None
                        self.notice_time=0.
            elif event['kind']=='flight_notice':
                if event['player']==self.pid:
                    self.chapter_banner=(event['title'],event['subtitle'],self.elapsed)
            elif event['kind'] in ('archive_title','banner'):
                visible=event.get('player')==self.pid or (
                    'x' in event and math.hypot(event['x']-p['x'],event['z']-p['z'])<37)
                if visible:
                    self.chapter_banner=(event['title'],event['subtitle'],self.elapsed)
                    if event['title']=='The Drowned Archive':self.tracked_objective='story'
                    if event['kind']=='banner':self.audio.event(event,p)
            else:
                if 'x' not in event or math.hypot(event['x']-p['x'],event['z']-p['z'])<75:self.effects.event(event);self.audio.event(event,p)
                self.shake_for(event,p)
    def shake_for(self,event,p):
        """Subtle, purposeful shake: being hurt matters most, other blasts barely move the lens."""
        scale=SHAKE_LEVELS.get(self.settings.get('shake','subtle'),.6)
        if not scale or 'x' not in event:return
        kind=event['kind']
        if kind=='hit' and event.get('player')==self.pid and not event.get('burn'):
            if not self.camera.motion or self.panel or self.dialogue:
                return
            heavy = event.get('finisher') or event.get('value',0) >= 60
            if heavy and self.elapsed-self.camera.impact_at > .2:
                self.camera.impact_at = self.elapsed
                self.camera.impact_strength = scale
            amount = .24 if heavy else .08
        elif kind=='hurt' and event.get('player')==self.pid:amount=.7
        elif kind in ('archive_impact','enemy_attack') and math.hypot(event['x']-p['x'],event['z']-p['z'])<9:amount=.35
        elif kind=='nova' and event.get('art')=='ultimate' and math.hypot(event['x']-p['x'],event['z']-p['z'])<16:amount=.3
        else:return
        self.camera.shake=max(self.camera.shake,amount*scale)
    def encounter_intro(self,p):
        """Name the Grove guardian and its one rule the first time the player walks into its clearing."""
        guardian=next((e for e in self.snapshot['enemies'] if e['id']==GUARDIAN_ID),None)
        if not guardian or guardian['hp']<=0 or GUARDIAN_ID in self.intros or p['hp']<=0:return
        if math.hypot(guardian['x']-p['x'],guardian['z']-p['z'])<30:
            self.intros.add(GUARDIAN_ID)
            dodge=self.settings['controls']['dodge'].upper().replace('LEFT ','')
            self.chapter_banner=(GROVE_TITLE,f'Ontwijk ({dodge}) als de grond wit kleurt · tegenaanval met {self.settings["controls"]["heavy"].upper()}',self.elapsed)
    def watch_threats(self,p):
        """Play a short tick the moment a dodge would become perfect, once per attack."""
        for e in self.snapshot['enemies']:
            if e['hp']<=0 or e['state']!='windup':continue
            key=(e['id'],round(e.get('attack_x',0.),1),round(e.get('attack_z',0.),1),e.get('attack_index',0))
            if key in self.warned:continue
            if imminent_hit(e,p):
                self.warned.add(key);self.audio.play('dodge_now',.05)
        if len(self.warned)>64:self.warned.clear()
    def update(self,dt):
        self.elapsed+=dt;self.notice_time-=dt
        self.hit_marker = max(0., self.hit_marker - dt)
        self.renderer.cycle_light = self.settings['cycle_light']
        self.camera.motion = self.settings['camera_motion']
        self.renderer.weather_enabled = self.settings['weather']
        if self._moon_scene is not None:
            self._moon_scene.camera.motion = self.camera.motion
        if not self.audio.enabled:self.audio.reconnect()
        self.update_camera_keys(dt)
        if self.state=='moonwake':
            self.update_moonwake(dt)
            return
        if self.state=='menu':
            self.audio.update('crossing')
            return
        if self.state=='connecting' and self.client:
            if self.client.error:
                error = self.client.error
                self.disconnect()
                self.state = 'multiplayer'
                self.net_error = error
                self.notice_time = 0.
                return
            if self.client.snapshot and self.client.pid:
                self.pid=self.client.pid;self.snapshot=self.client.snapshot;self.state='play';self.panel=None;self.panel_return='play';self.reset_view(self.current());self.seen_event=self.snapshot['events'][-1]['id'] if self.snapshot['events'] else 0;self.net_generation=-1
        if self.state=='play' and self.panel_return=='play':
            inp=self.movement_input()
            if self.client:
                while True:
                    try:reply=self.client.updates.get_nowait()
                    except queue.Empty:break
                    if reply['type']=='switch_denied':self.pending_switch=None;self.notify(reply['message'])
                    else:
                        remember(self.roster,reply['previous'])
                        if self.profile['uid']==reply['previous']['uid']:self.profile=copy.deepcopy(reply['previous'])
                        self._write(save_roster,self.roster,self.profile)
                self.send_timer+=dt
                if self.client.snapshot:self.snapshot=self.client.snapshot
                me=self.current()
                self.predicted=self.predictor.update(me,self.client.generation,inp,dt) if me else None
                if self.send_timer>=1/30:
                    self.send_timer=0.
                    self.command('input',**(self.predictor.tag(inp) if me and predictable(me) else inp))
                if self.client.error:
                    self.connection_lost();return
            elif self.sim:
                self.command('input',**inp)
                if not self.panel and not self.dialogue:
                    self.accumulator=min(self.accumulator+dt,.2)
                    while self.accumulator >= 1/30:
                        player = self.sim.players[self.pid]
                        self.previous_position = (player['x'], player['y'], player['z'])
                        self.sim.step(1/30)
                        self.accumulator -= 1/30
                else:
                    self.previous_position = None
                self.snapshot=self.sim.snapshot()
            p=self.current()
            if p:
                trial = isinstance(self.sim, EchoTrial)
                if trial:
                    echo_mode.sync(self)
                else:
                    first_steps.advance(self, p)
                if self.last_step is not None and p['footfalls'] != self.last_step:
                    self.audio.footstep(p)
                    self.effects.footstep(p)
                self.last_step = p['footfalls']
                if self.tracked_objective.startswith('party:'):
                    owner = self.tracked_objective.split(':',1)[1]
                    if not any(a['id']==owner and a.get('shared_pin') for a in self.snapshot['players']):
                        self.tracked_objective = 'story'
                self.handle_events(p)
                if not trial:
                    if self.profile != p['character']:
                        self.profile = copy.deepcopy(p['character'])
                    self.autosave+=dt
                if self.state=='moonwake':return
                self.watch_threats(p);self.encounter_intro(p)
                if self.pending_ending and not self.dialogue:
                    self.dialogue,self.pending_ending=self.pending_ending,None
                if self.dialogue and 'river' in self.dialogue:
                    age=self.elapsed-self.dialogue['river']
                    if age>=2.6 and not self.dialogue.get('answered'):
                        self.dialogue['answered']=True;self.audio.moon_event('complete')
                    if age>=RIVER_LENGTH:self.close_dialogue()
                if self.dialogue and 'memory' in self.dialogue and self.elapsed-self.dialogue['memory']>=MEMORY_LENGTH:
                    self.close_dialogue()
                if self.dialogue and (self.dialogue.get('scene') or self.dialogue.get('tide')) and p['hp']<=0:self.close_dialogue()
                if not trial and self.pending_switch==self.profile['uid']:
                    self.pending_switch=None;self.panel='character';self.tracked_objective=self.default_objective(p);self.save();self.notify('Je speelt als '+self.profile['name'])
                if not trial and self.autosave>=8:self.save();self.autosave=0
                # Smooth presentation of authoritative player snapshots.
                drawn = dict(p)
                if not self.client:
                    drawn['x'], drawn['y'], drawn['z'] = self.visual_position(p)
                if self.client:
                    for pl in self.snapshot['players']:
                        if pl['id']==p['id'] and self.predicted:
                            self.render_players[pl['id']]=list(self.predicted[:3]);continue
                        prev=self.render_players.setdefault(pl['id'],[pl['x'],pl['y'],pl['z']])
                        for i,k in enumerate(('x','y','z')):
                            diff=pl[k]-prev[i];prev[i]=pl[k] if abs(diff)>8 else prev[i]+diff*min(1,dt*18)
                    pos=self.render_players[p['id']];drawn.update(x=pos[0],y=pos[1],z=pos[2])
                enemy=self.focused_enemy()
                if enemy and not self.panel and not self.dialogue:
                    goal=math.atan2(enemy['x']-drawn['x'],enemy['z']-drawn['z'])
                    turn=(goal-self.camera.yaw+math.pi)%math.tau-math.pi
                    self.camera.yaw=(self.camera.yaw+turn*(1.-math.exp(-dt*8.5)))%math.tau
                if p['gliding'] and self.elapsed-self.last_look_at>.9 and not self.panel and not self.dialogue:
                    heading=(p['yaw']-self.camera.yaw+math.pi)%math.tau-math.pi
                    speed=1.8 if p['moving'] else 3.0
                    self.camera.yaw=(self.camera.yaw+heading*(1-math.exp(-dt*speed)))%math.tau
                self.camera.update(drawn,dt,self.renderer.aspect,self.elapsed)
                self.audio.glide(p['gliding'])
                boss=next((e for e in self.snapshot['enemies'] if e['hp']>0 and e['kind'] in ('boss','final') and math.hypot(e['x']-p['x'],e['z']-p['z'])<27),None)
                self.renderer.update_weather(self.snapshot, self.camera)
                self.audio.update_landscape(drawn, self.camera.yaw, dt, bool(boss or self.panel or self.dialogue), self.renderer.weather)
                if trial:
                    self.audio.update('boss' if self.sim.phase == 'fight' else 'starfall')
                elif (self.dialogue and (self.dialogue.get('scene') or 'river' in self.dialogue or self.dialogue.get('tide'))) or (self.tracked_objective in ('crossing','moonwake') and math.hypot(p['x']-16,p['z']-16)<38):
                    self.audio.update('crossing')
                elif self.tracked_objective=='starfall' and starfall.close(p,(-33.,119.),76):
                    self.audio.update('starfall')
                elif boss:
                    self.audio.update('archive_boss' if boss['id']==KEEPER_ID else 'boss')
                else:
                    self.audio.update('gardens' if gardens.nearby(p,gardens.VALLEY,44.) else
                                      'archive' if archive_distance(p['x'],p['z'])<35 else biome(p['x'],p['z']))
        elif self.state in ('create','multiplayer') or self.panel_return=='menu':
            self.audio.glide(False)
            self.snapshot=self.preview.snapshot();p=self.preview.players['preview']
            if self.state=='create':
                p['character']['element']=self.selected_element
                p['character']['haircut']=self.creation_hair or ELEMENT_HAIR[self.selected_element]
            elif self.profile:p['character']=copy.deepcopy(self.profile)
            self.camera.yaw=.15+math.sin(self.elapsed*.04)*.25;self.camera.pitch=.25;self.camera.distance=10.5;self.camera.update(p,dt,self.renderer.aspect,self.elapsed);self.audio.update('earth')
        self.effects.update(dt)
    def visual_position(self, player):
        current = (player['x'], player['y'], player['z'])
        if self.client:
            return self.render_players.get(player['id'], current)
        if self.previous_position is None or math.dist(current, self.previous_position) > 1.5:
            return current
        # Interpolate between simulation ticks, including on high refresh displays.
        blend = min(1., self.accumulator * 30.)
        return tuple(a + (b-a)*blend for a, b in zip(self.previous_position, current))

    def draw_frame(self,dt):
        p=self.current() if self.state=='play' else None
        if self.state=='play' and self.panel_return=='menu':p=self.preview.players['preview']
        ui=self.ui.draw(self,self.snapshot,p)
        if p and self.panel_return != 'menu' and not isinstance(self.sim, EchoTrial):
            first_steps.draw(self, p)
        draw_snapshot=self.snapshot
        if self.state=='play':
            draw_snapshot={**self.snapshot,'players':[],'ferry_chimes':self.ferry_chimes}
            if p and not self.panel and not self.dialogue:
                pilot = self.tracked_objective == 'pilot_light'
                lio = starfall.stage(p['character']) >= starfall.DONE and not p['character'].get('lio_resting')
                if pilot or lio:
                    targets = objectives(self.snapshot, p['character'], self.map_pin(p))
                    guide = targets.get(self.tracked_objective, targets['story'])
                    if guide.position:
                        draw_snapshot['pilot_target' if pilot else 'lio_target'] = guide.position
            if self.dialogue and 'memory' in self.dialogue:draw_snapshot['ferry_memory']=self.elapsed-self.dialogue['memory']
            if self.dialogue and 'river' in self.dialogue:draw_snapshot['tide_age']=self.elapsed-self.dialogue['river']
            for pl in self.snapshot['players']:
                pos = self.visual_position(pl)
                old=self.visual_angles.get(pl['id'],pl['yaw']);delta=(pl['yaw']-old+math.pi)%math.tau-math.pi
                angle=old+delta*(1-math.exp(-19*dt));self.visual_angles[pl['id']]=angle
                ahead=min(.06,max(0,time.monotonic()-self.client.received_at)) if self.client else self.accumulator
                anim=max(0,pl.get('anim',0)-ahead);gait=pl.get('gait',0)+ahead*11*pl.get('stride',0.)**.68
                stride = pl.get('stride',0.) if pl.get('moving') else 0.
                prev_stride = self.visual_stride.get(pl['id'],stride)
                stride = prev_stride+(stride-prev_stride)*(1.-math.exp(-dt*17.))
                self.visual_stride[pl['id']] = stride
                turn = max(-1.,min(1.,delta*1.32))*min(1.,stride)
                reach = math.sin(math.pi*(self.elapsed-self.reach_at)/.54)**2 if pl['id']==self.pid and 0 <= self.elapsed-self.reach_at < .54 else 0.
                draw_snapshot['players'].append({**pl,'motion_stride':stride,'motion_turn':turn,'reach':reach,'x':pos[0],'y':pos[1],'z':pos[2],'yaw':angle,'anim':anim,'gait':gait})
        if self.state=='menu':
            self.renderer.final_frame.use()
            self.renderer.ctx.viewport=(0,0,self.renderer.w,self.renderer.h)
            self.renderer.draw_ui(ui)
        elif self.state=='moonwake':
            flight=self.moon if self.state=='moonwake' else None
            self.moon_scene.render(flight,self.profile,flight.time if flight else self.elapsed,ui)
        else:
            if self.renderer.static_vao is None:
                from engine.loading import show_loading
                show_loading(self.w,self.h,entering_world=True)
            self.renderer.render(draw_snapshot,self.shot_camera(),self.effects,ui,self.elapsed,dt,viewer_id=self.pid)

    def run(self,max_frames=None):
        frames=0
        impact_frame=None
        try:
            while self.running:
                dt=min(self.clock.tick(120)/1000,.05);self.fps=self.clock.get_fps();self.events();self.update(dt)
                # Hold only the completed impact image. Input, simulation and networking keep ticking.
                age = self.elapsed-self.camera.impact_at
                if (impact_frame is self.renderer.final_frame and self.state=='play'
                        and not self.panel and not self.dialogue and self.camera.motion
                        and 0. < age < .05*self.camera.impact_strength):
                    self.renderer.present()
                else:
                    self.draw_frame(dt)
                    impact_frame = self.renderer.final_frame if age == 0. else None
                pygame.display.flip();frames+=1
                if max_frames and frames>=max_frames:break
            if not self.smoke:self.save()
        finally:self.disconnect();self.audio.stop();pygame.quit()
