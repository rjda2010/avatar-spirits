"""Pygame-drawn interface composited into the OpenGL scene."""
import math
import pygame
from config import ELEMENTS,VERSION
from player.progression import max_hp,needed
from world.archive import KEEPER_ID, PHASES, can_wear_mantle, distance_to
from world.combat import imminent_hit, in_perfect_window
from world.grove import GUARDIAN_ID, TITLE as GROVE_TITLE
from world.flight import COURSES, at_launch, has_glider, medal
from world.objectives import LANDMARK_BY_ID, SHRINES, Objective, bearing_offset, objectives
from world.terrain import collectible_available, LORE, LANDMARKS, ATLAS_LANDMARKS, ARCHIVE, ARCHIVE_ARENA, ARCHIVE_BELLS, ARCHIVE_CACHE, archive_distance, height, biome
from ui import atlas, journey, echo
from ui.insignia import ELEMENT_NAMES, stamp
from ui import star_journal
from ui import beacon as beacon_ui
from ui import key_labels, moonwake, crossing as ferry_ui, lantern_journal
from world import crossing, tidesong, lanterns, gardens

INK=(231,235,222);MUTED=(163,188,185);GOLD=(224,192,121);DARK=(12,28,34,235)
class Interface:
    def __init__(self,w=1280,h=800):
        self.w=w;self.h=h;self.surface=pygame.Surface((w,h),pygame.SRCALPHA);self.buttons=[];self.fonts={};self.mouse=(0,0)
        self.atlas_terrain=None
        self.labels = {}
    def font(self,size,serif=False):
        key=(size,serif)
        if key not in self.fonts:
            self.fonts[key]=pygame.font.SysFont('Georgia,DejaVu Serif' if serif else 'Segoe UI,Arial,DejaVu Sans',size)
        return self.fonts[key]
    def text(self,text,x,y,size=18,color=INK,serif=False,center=False,right=False):
        # Reuse glyph runs across frames. Cap memory for timers and changing labels.
        key = (str(text),size,serif,tuple(color))
        im = self.labels.get(key)
        if im is None:
            im = self.font(size,serif).render(key[0],True,color)
            if len(self.labels) >= 384:
                self.labels.pop(next(iter(self.labels)))
            self.labels[key] = im
        r = im.get_rect(topleft=(int(x),int(y)))
        if center:r.midtop=(int(x),int(y))
        elif right:r.topright=(int(x),int(y))
        self.surface.blit(im,r);return r
    def fitted(self, label, x, y, width, size, color=INK, serif=False, center=False):
        # Names and key bindings can be wider than the default layout.
        while size > 13 and self.font(size,serif).size(label)[0] > width:
            size -= 1
        if self.font(size,serif).size(label)[0] > width:
            font = self.font(size,serif)
            while label and font.size(label+'…')[0] > width:
                label = label[:-1]
            label += '…'
        return self.text(label,x,y,size,color,serif,center)

    def wrap(self,text,x,y,width,size=18,color=MUTED,leading=1.45):
        words=text.split();line='';f=self.font(size)
        for word in words:
            nxt=(line+' '+word).strip()
            if f.size(nxt)[0]>width and line:self.text(line,x,y,size,color);y+=size*leading;line=word
            else:line=nxt
        if line:self.text(line,x,y,size,color);y+=size*leading
        return y
    def panel(self,rect,alpha=235):
        box = pygame.Rect(rect)
        pygame.draw.rect(self.surface,(10,27,34,alpha),box,border_radius=6)
        pygame.draw.rect(self.surface,(135,176,168,96),box,1,border_radius=6)
        if box.width > 950 and box.height > 420:
            for x,dx in ((box.left+10,1),(box.right-10,-1)):
                for y,dy in ((box.top+10,1),(box.bottom-10,-1)):
                    pygame.draw.lines(self.surface,(*GOLD,168),False,[(x+dx*46,y),(x,y),(x,y+dy*46)])
                    pygame.draw.circle(self.surface,GOLD,(x+dx*5,y+dy*5),2)
    def line(self,x,y,w):pygame.draw.line(self.surface,(*GOLD,100),(x,y),(x+w,y),1)
    def button(self,label,rect,action,active=True,accent=False):
        r=pygame.Rect(rect);hover=r.collidepoint(self.mouse) and active
        bg=(48,78,76,254) if hover else ((62,64,47,230) if accent else (21,43,48,225))
        pygame.draw.rect(self.surface,bg,r,border_radius=7);pygame.draw.rect(self.surface,(*GOLD,180) if hover or accent else (108,139,139,100),r,1,border_radius=7)
        if hover:
            pygame.draw.line(self.surface,GOLD,(r.x+2,r.y+4),(r.x+2,r.bottom-4),2)
        size = min(18, r.height-9)
        while size > 12 and self.font(size).size(label)[0] > r.width-12:
            size -= 1
        color = GOLD if active and accent else INK if active else (135,156,158)
        self.text(label,r.centerx,r.centery-self.font(size).get_height()//2,size,color,center=True)
        self.buttons.append((r,action,active));return r
    def click(self,pos):
        for r,a,active in reversed(self.buttons):
            if active and r.collidepoint(pos):return a
        return None
    def bar(self,x,y,w,h,value,color):
        pygame.draw.rect(self.surface,(24,40,44,220),(x,y,w,h),border_radius=h//2)
        if value>0:pygame.draw.rect(self.surface,color,(x,y,max(h,int(w*max(0,min(1,value)))),h),border_radius=h//2)
    def title(self,kicker,title,sub=None):
        self.text(kicker.upper(),80,63,15,GOLD);self.text(title,78,94,42,INK,True);self.line(80,157,1120)
        if sub:self.text(sub,80,174,18,MUTED)
    def overlay(self):self.surface.fill((5,17,23,175))
    def draw(self,g,snap,p):
        self.surface.fill((0,0,0,0));self.buttons=[];self.mouse=g.renderer.pointer(pygame.mouse.get_pos())
        if g.state=='menu':self.menu(g)
        elif g.state=='moonwake':moonwake.chapter(self,g)
        elif g.state=='create':self.creation(g)
        elif g.state=='multiplayer':self.multiplayer(g)
        elif g.state=='connecting':
            self.overlay();self.panel((300,260,680,250));self.text('Verbinding maken',640,295,34,INK,True,True);self.wrap(g.client.error or g.client.status,340,365,600);self.button('Terug',(510,435,260,45),'cancel_connect')
        elif g.state=='play' and p and 'echo' in snap:
            echo.draw(self,g,snap,p)
        elif g.state=='play' and p:
            choices = objectives(snap, p['character'], g.map_pin(p))
            selected = g.tracked_objective if g.tracked_objective in choices else 'story'
            if g.dialogue and not g.panel:
                ferry_ui.scene(self,g,p)
            elif g.panel=='character':
                ferry_ui.character(self,g,p['character'])
            elif g.panel=='crossing':
                ferry_ui.journal(self,g,p['character'])
            elif g.panel=='moonwake':
                moonwake.journal(self,g,p['character'],snap['quest'])
            elif g.panel=='gardens':
                from ui import garden_journal
                garden_journal.draw(self,g,p,choices['gardens'])
            elif g.panel=='starfall':
                star_journal.draw(self,g,p,choices['starfall'])
            elif g.panel=='beacon':
                beacon_ui.journal(self,p['character'])
            elif g.panel=='lanterns':
                lantern_journal.journal(self, p['character'], key_labels(g.settings['controls'], 'interact'))
            else:
                if not g.panel and not g.hide_hud:
                    self.hud(g,snap,p,self.flight_objective(p) or choices[selected])
                if g.panel:
                    self.buttons.clear()
                    self.page(g,p,snap,choices,selected)
                elif g.chapter_banner and not g.hide_hud:self.chapter_title(g)
        if g.notice and g.notice_time>0:
            limit = 775
            width = min(limit,self.font(17).size(g.notice)[0]+64)
            x = (self.w-width)//2
            y = int(15 - 10*max(0.,1.-g.notice_time*4.)) if g.settings['camera_motion'] else 15
            if self.font(17).size(g.notice)[0] > limit-64:
                self.panel((x,y,width,72),245)
                self.wrap(g.notice,x+25,y+12,width-50,16,GOLD,1.3)
            else:
                self.panel((x,y,width,52),245)
                self.text(g.notice,640,y+13,17,GOLD,center=True)
        if getattr(g,'debug',False):
            self.caption(f'{g.fps:.0f} FPS  ·  v{VERSION}',self.w-80,self.h-24,12,MUTED)
        return self.surface
    def menu(self,g):
        ferry_ui.menu(self,g)
    def creation(self,g):
        ferry_ui.character(self,g,{},creating=True)
    def element_icon(self,el,x,y,s,color):
        stamp(self.surface,el,(x,y),int(s*2),color)
    def multiplayer(self,g):
        self.overlay()
        self.panel((46,32,1188,736))
        self.title('Multiplayer','Samen op reis','Maak een kamer voor maximaal vier spelers of voer de code van een vriend in.')
        self.panel((80,233,525,362))
        self.text('Een wereld delen',110,263,30,INK,True)
        self.wrap('De wereld draait op jouw computer. Samen bevrijden jullie geesten, herstellen jullie heiligdommen en volgen jullie het verhaal.',110,320,455,19)
        self.button('Kamer maken',(110,500,465,52),'host',bool(g.profile),True)
        self.panel((631,233,569,362))
        self.text('Meespelen',661,263,30,INK,True)
        self.text('KAMERCODE',661,333,13,GOLD)
        self.panel((661,363,509,57))
        self.text(g.code_input or 'Voer de kamercode in',678,381,21,INK if g.code_input else MUTED)
        self.button('Deelnemen',(661,500,509,52),'join',bool(g.profile),True)
        self.wrap('Om samen te spelen moeten de computers elkaar kunnen bereiken. Gebruik bijvoorbeeld hetzelfde lokale netwerk.',80,618,1100,17)
        if g.net_error:
            self.wrap(g.net_error,80,655,1100,17,GOLD,1.22)
        elif not g.profile:
            self.text('Maak eerst een personage aan via Reis beginnen.',80,657,18,GOLD)
        self.button('Terug',(80,704,200,38),'back')
    def hud(self,g,s,p,objective):
        controls=g.settings['controls']
        c = p['character']
        el = c['element']
        color = ELEMENTS[el]['color']
        hp = max_hp(c)
        self.panel((26,24,306,96),222)
        pygame.draw.circle(self.surface,color,(64,66),24,1)
        self.element_icon(el,64,66,16,color)
        self.fitted(c['name'],103,36,213,19,INK,True)
        self.text(f"{ELEMENT_NAMES[el].upper()}   ·   LV {c['level']}",103,63,13,color)
        self.text(f"{math.ceil(p['hp'])} / {hp}",275,62,13,INK,center=True)
        self.bar(44,95,270,7,p['hp']/hp,(244,118,100))
        in_archive=archive_distance(p['x'],p['z'])<33
        if 'echo' in s:
            echo.hud(self,g,s,p)
        else:
            self.bar(44,107,270,3,1 if c['level']==50 else c['xp']/needed(c['level']),GOLD)
            self.objective_card(g,p,objective)
            self.minimap(s,p,g,objective)
            self.compass(g.camera.yaw,p,objective)
            zone=ARCHIVE['name'] if in_archive else next((lm['name'] for lm in LANDMARKS if math.hypot(p['x']-lm['x'],p['z']-lm['z'])<23),{'earth':'Jadeheart Wilds','fire':'The Ashen Reach','water':'Mirrorwater Tundra','air':'The High Sanctuaries'}[biome(p['x'],p['z'])])
            if math.hypot(p['x']+45, p['z']-166)<28:
                zone = 'De sterrenwacht'
            elif math.hypot(p['x']+16,p['z']-67)<19:
                zone = 'De koperen weide'
            if gardens.nearby(p,gardens.VALLEY,34):
                zone='Soravallei'
            self.caption(zone,640,60,18,INK,True)
            if g.settings.get('weather',True) and hasattr(g.renderer,'weather') and not p['sky_run']:
                self.caption(g.renderer.weather.label,1158,214,14,INK)
        if p['hp'] < max_hp(c)*.35 and p['hp'] > 0 and c['inventory']['tonic']:
            self.caption(f"H   Herstellen   ·   {c['inventory']['tonic']} drankjes",640,500,18,(255,171,136))
        guardian=None
        for enemy in s['enemies']:
            if enemy['hp']<=0:continue
            if enemy['id']==KEEPER_ID:
                if distance_to(p,ARCHIVE_ARENA)<26:self.keeper_health(enemy)
                continue
            d=math.hypot(enemy['x']-p['x'],enemy['z']-p['z'])
            if d>38:continue
            if enemy['id']==GUARDIAN_ID and d<30:
                guardian=enemy
                continue
            if enemy['id']==echo.BOSS_ID:continue
            boss=enemy['kind'] in ('boss','final');pos=g.camera.project(enemy['x'],height(enemy['x'],enemy['z'])+(6.7 if boss else 3.1),enemy['z'],1280,800)
            if pos:
                x,y=pos;w=125 if boss else 65;self.bar(x-w/2,y,w,5,enemy['hp']/enemy['max_hp'],(210,116,186))
                if boss:
                    self.caption('NAHL' if enemy['id']=='rift' else 'WACHTER',x,y-24,13,GOLD)
                elif enemy.get('frozen',0)>0:
                    self.caption('Bevroren',x,y-24,13,(153,227,255))
                elif enemy.get('slow',0)>0:
                    self.caption('Vertraagd',x,y-24,13,(153,227,255))
        for npc in crossing.cast(c):
            if math.hypot(npc['x']-p['x'],npc['z']-p['z'])<16:
                pos=g.camera.project(npc['x'],height(npc['x'],npc['z'])+3.65,npc['z'],1280,800)
                if pos:self.caption(npc['name'],pos[0],pos[1],15,INK)
        for ally in s['players']:
            if ally['id']==p['id'] or ally.get('moon_flying'):continue
            pos=g.camera.project(ally['x'],ally['y']+3.65,ally['z'],1280,800)
            if pos:
                self.caption(ally['character']['name'],*pos,16,ELEMENTS[ally['character']['element']]['color'])
                self.bar(pos[0]-37,pos[1]+24,74,4,ally['hp']/max_hp(ally['character']),(129,225,199))
        if 'echo' in s:
            echo.hit_labels(self,g)
        else:
            for n in g.effects.numbers:
                pos=g.camera.project(n['x'],n['y'],n['z'],1280,800)
                if pos:self.caption(n['text'],*pos,20,n['color'])
        if p['message_time']>0 and not ('echo' in s and g.sim.eclipse):
            y = 179 if 'star_until' in p or g.tracked_objective == 'starfall' else 105
            self.panel((350,y,580,66),215)
            self.wrap(p['message'],369,y+10,543,16,INK,1.3)
        if p['hp']<=0:
            destination='de ingang van het Archief' if in_archive and s['archive']['started'] else 'Haven'
            self.panel((420,320,440,126));self.text('De lantaarns helpen je',640,342,32,INK,True,True);self.text(f'Terug naar {destination} over {math.ceil(p["down"])}…',640,396,18,GOLD,center=True)
        elif not g.dialogue and not g.panel and 'echo' not in s:
            if in_archive:self.archive_prompt(s,p,controls['interact'].upper())
            self.flight_hud(g,s,p)
            if objective.title in (crossing.TITLE,tidesong.TITLE) and not p['gliding'] and not p.get('ferry_trip'):
                tx,tz=objective.position
                if not crossing.nearby(p,(tx,tz),4.5):
                    screen=g.camera.project(tx,height(tx,tz)+4.,tz,self.w,self.h)
                    if screen and 62<screen[0]<1220 and 95<screen[1]<601:
                        self.objective_marker(*screen,9)
            if g.tracked_objective == 'starfall' or 'star_until' in p:
                star_journal.hud(self,g,p,s)
            beacon_ui.signals(self,g,s,p)
            if gardens.nearby(p,gardens.VALLEY,44.):
                from ui import garden_journal
                garden_journal.hud(self,g,p,s)
            if not gardens.contact(p,s['day_time']):
                ferry_ui.hud_prompt(self,g,p)
        arts=ELEMENTS[el]
        move=key_labels(controls,'forward','left','backward','right')
        look=key_labels(controls,'look_left','look_right','look_up','look_down')
        if p['gliding']:
            self.text(f'{move} sturen    {look} rondkijken',29,698,13,INK)
            self.text(f'{controls["block"].upper()} duiken   ·   {controls["jump"].upper()} vleugel inpakken',29,724,14,INK)
            self.text('Rechtermuisknop draaien · Wiel zoomen · Esc menu',29,751,13,MUTED)
        else:
            journey.combat_bar(self,g,s,p,arts,color)
            if g.settings['control_hints'] and 'echo' not in s:
                sprint = controls['sprint'].upper().replace('LEFT ','')
                self.panel((26,660,321,112),202)
                lines = (
                    f"{move}  Lopen     {sprint}  Sprinten",
                    f"{controls['interact'].upper()}  Interactie     {controls['jump'].upper()}  Springen",
                    f"{controls['focus'].upper()}  Focus     {controls['block'].upper()}  Blokkeren",
                    f"{controls['skills'].upper()}  Technieken    {controls['inventory'].upper()}  Tas    F4  HUD    Esc  Menu",
                )
                for i,label in enumerate(lines):
                    self.fitted(label,43,671+i*24,292,14 if i==3 else 15,MUTED if i==3 else INK)
        if guardian and p['hp']>0 and not g.panel:
            self.panel((451,86,378,62),215)
            self.text(GROVE_TITLE,640,94,17,INK,True,True)
            color=(255,214,129) if in_perfect_window(guardian) else (210,116,186)
            self.bar(472,128,336,7,guardian['hp']/guardian['max_hp'],color)
        if g.hit_marker > 0:
            for a in (-1,1):
                for b in (-1,1):
                    pygame.draw.line(self.surface, GOLD, (640+a*7,400+b*7),(640+a*15,400+b*15),2)
        if not p['gliding'] and p['hp']>0 and p['cooldowns']['dodge']<=0 and p['energy']>=18:
            if any(imminent_hit(e,p) for e in s['enemies']):
                self.caption(controls['dodge'].upper()+'    Ontwijk!',640,454,20,(255,188,119))
        if g.room_code:self.button('Kamer · '+g.room_code,(934,722,318,43),'panel:room')
        target=g.focused_enemy()
        if target:
            tx,tz=target['x'],target['z']
            tall=3.15 if target['kind'] in ('boss','final') else 1.70
            point=g.camera.project(tx,height(tx,tz)+tall,tz,self.w,self.h)
            if point:
                x,y=map(int,point)
                for i in range(4):
                    a=math.pi*.5*i+.18
                    pygame.draw.arc(self.surface,GOLD,(x-16,y-16,32,32),a,a+.83,2)
        else:pygame.draw.circle(self.surface,(*INK,150),(640,400),3,1)
        if p.get('counter',0)>0 and not g.panel:
            self.panel((951,562,297,75),219)
            self.text('PERFECT ONTWEKEN',972,573,13,GOLD)
            self.text(controls['heavy'].upper()+'   Tegenaanval',972,594,18,INK)
            self.bar(972,625,250,3,p['counter']/2.7,GOLD)

    def caption(self, label, x, y, size, color, serif=False):
        font = self.font(size,serif)
        rect = pygame.Rect((0,0),font.size(label))
        rect.midtop = int(x),int(y)
        pygame.draw.rect(self.surface, (7,21,28,202),rect.inflate(18,5),border_radius=5)
        self.text(label,x,y,size,color,serif,True)

    def flight_objective(self,p):
        run=p['sky_run']
        if not run:return None
        course=COURSES[run['course']]
        x,_,z=course.gates[run['gate']]
        return Objective(course.title,'Vlieg door de verlichte poort.',(x,z))

    def flight_hud(self,g,s,p):
        controls=g.settings['controls']
        run=p['sky_run']
        if run:
            course=COURSES[run['course']]
            clock=s['time']-run['ready']
            self.panel((954,231,298,112),224)
            self.text(course.title,973,245,20,INK,True)
            label=f'{-clock:.1f}' if clock<0 else f'{clock:.2f} s'
            self.text(label,1197,247,17,GOLD,center=True)
            self.text(f'POORTEN  {run["gate"]}/{len(course.gates)}',973,277,13,MUTED)
            for i in range(len(course.gates)):
                color=(110,212,200) if i<run['gate'] else GOLD if i==run['gate'] else (58,84,87)
                pygame.draw.rect(self.surface,color,(973+i*21,303,16,4),border_radius=2)
            target_y = course.gates[run['gate']][1]
            difference = target_y - p['y']
            cue = 'Op hoogte' if abs(difference)<2 else ('Stijg' if difference>0 else 'Daal')+f' {abs(difference):.0f} m'
            self.text(f'{controls["interact"].upper()}  Stoppen',973,316,13,MUTED)
            self.text(cue,1170,314,15,GOLD,center=True)
            return
        result=p['sky_result']
        if result and 0<=s['time']-result['at']<5.5:
            self.panel((413,522,454,107),228)
            course=COURSES[result['course']]
            self.text(course.title,640,536,21,INK,True,True)
            if result['status']=='Finish':
                self.text(f'{result["medal"]}   ·   {result["ms"]/1000:.2f} s',640,568,19,GOLD,center=True)
                note='Persoonlijk record' if result['best'] else 'Route voltooid'
                if result['first']:note+='   ·   Eerste voltooiing levert een reliek op'
                self.text(note,640,598,13,MUTED,center=True)
            else:
                self.text(result['status'],640,570,17,MUTED,center=True)
            return
        course=at_launch(p)
        if course and has_glider(p['character']):
            self.panel((426,578,428,48),222)
            self.text(f'{controls["interact"].upper()}   Vlieg {course.title}',640,588,18,INK,center=True)

    def chapter_title(self,g):
        title,subtitle,begin=g.chapter_banner
        age=g.elapsed-begin
        opacity=int(255*max(0., min(1., age*3., (4.45-age)*2.)))
        if opacity<=0:return
        overlay=pygame.Surface((636,112),pygame.SRCALPHA)
        pygame.draw.rect(overlay,(10,25,29,217),(0,0,636,112),border_radius=12)
        pygame.draw.line(overlay,GOLD,(117,22),(519,22),1)
        for text,font,y,color in ((title,self.font(37,True),33,INK),(subtitle,self.font(16),82,GOLD)):
            label=font.render(text,True,color)
            overlay.blit(label,label.get_rect(midtop=(318,y)))
        overlay.set_alpha(opacity)
        self.surface.blit(overlay,(322,113))

    def keeper_health(self,enemy):
        active=(232,147,101) if enemy['state']=='windup' else GOLD
        self.panel((393,570,494,77),225)
        self.text('DE KLOKKENWACHTER',414,581,16,INK)
        state=enemy['attack_name'] or PHASES[enemy['phase']-1]
        self.text(state,752,582,15,active,center=True)
        self.bar(414,611,452,9,enemy['hp']/enemy['max_hp'],active)
        for part in (1,2):
            x=414+round(452*part/3)
            pygame.draw.line(self.surface,(20,31,33),(x,611),(x,620),2)
        self.text(f'FASE {enemy["phase"]} / 3',414,624,11,MUTED)
        if enemy['guarded']:self.text('BESCHERMD',752,623,11,MUTED,center=True)
        else:self.text('KWETSBAAR',752,623,11,(141,221,185),center=True)

    def archive_prompt(self,s,p,key):
        archive=s['archive']
        label=None
        if archive['started'] and archive['completed'] and distance_to(p,ARCHIVE_CACHE)<4.7:
            label='Lees de herstelde teksten'
        elif archive['started'] and not archive['completed']:
            bell=next((bell for bell in ARCHIVE_BELLS if distance_to(p,(bell['x'],bell['z']))<4.5),None)
            if bell and bell['id'] not in archive['bells']:
                label='Luid de ' +bell['name']
        if label:
            self.panel((442,518,396,44),218)
            self.text(f'{key}   {label}',640,528,18,INK,center=True)
    def objective_card(self,g,p,objective):
        self.panel((26,133,306,176),222)
        self.text('REISDOEL',46,147,13,GOLD)
        if objective.position is not None:
            meters = round(math.dist((p['x'],p['z']),objective.position))
            self.text(f'{meters} m',277,147,14,GOLD,center=True)
        self.fitted(objective.title,46,169,268,21,INK,True)
        self.wrap(objective.instruction,46,203,269,15,INK,1.2)
        controls = g.settings['controls']
        self.fitted(f'{controls["journal"].upper()} Dagboek    {controls["map"].upper()}  Kaart',46,278,268,14,MUTED)

    def objective_marker(self,x,y,size=7,filled=False):
        points = [(x,y-size),(x+size,y),(x,y+size),(x-size,y)]
        pygame.draw.polygon(self.surface,GOLD if filled else (17,31,37),points)
        pygame.draw.polygon(self.surface,GOLD,points,2)

    def compass(self,yaw,p,objective):
        self.panel((445,20,390,35),205)
        for bearing in range(0,360,10):
            offset = (math.degrees(yaw)-bearing+180)%360-180
            if abs(offset)<58 and bearing%90:
                x = int(640+offset*3.1)
                pygame.draw.line(self.surface,(*MUTED,145),(x,24),(x,29 if bearing%30==0 else 26))
        for x,z,label in ((0,1,'Z'),(1,0,'O'),(0,-1,'N'),(-1,0,'W')):
            offset = bearing_offset(yaw,x,z)
            if abs(offset) < 58:
                self.text(label,640+offset*3.1,28,13,INK,center=True)
        pygame.draw.line(self.surface,(*GOLD,180),(640,22),(640,26),1)
        if objective.position is not None:
            dx,dz = objective.position[0]-p['x'],objective.position[1]-p['z']
            if math.hypot(dx,dz) < 1:
                return
            offset = bearing_offset(yaw,dx,dz)
            if abs(offset) < 57:
                self.objective_marker(640+offset*3.1,51,6)
            else:
                edge = 820 if offset > 0 else 460
                direction = 1 if offset > 0 else -1
                pygame.draw.lines(self.surface,GOLD,False,[(edge-5*direction,32),(edge,38),(edge-5*direction,44)],2)

    def minimap(self,s,p,g,objective):
        cx,cy=1158,122;r=86;pygame.draw.circle(self.surface,(12,33,40,220),(cx,cy),r);pygame.draw.circle(self.surface,(*GOLD,120),(cx,cy),r,1)
        if not hasattr(self,'radar'):
            self.radar = atlas.terrain_relief(645)
            self.radar.set_alpha(177)
            self.radar_mask = pygame.Surface((2*r,2*r),pygame.SRCALPHA)
            pygame.draw.circle(self.radar_mask,(255,255,255,255),(r,r),r-2)
            self.radar_view = pygame.Surface(self.radar_mask.get_size(),pygame.SRCALPHA)
        self.radar_view.fill((9,29,34,237))
        self.radar_view.blit(self.radar,(r-round(322.5+p['x']*1.5),r-round(322.5+p['z']*1.5)))
        self.radar_view.blit(self.radar_mask,(0,0),special_flags=pygame.BLEND_RGBA_MULT)
        self.surface.blit(self.radar_view,(cx-r,cy-r))
        def marker(x,z,color,size):
            dx=(x-p['x'])*1.5;dz=(z-p['z'])*1.5
            if math.hypot(dx,dz)<r-8:
                center = (int(cx+dx),int(cy+dz))
                pygame.draw.circle(self.surface,(15,28,31),center,size+1)
                pygame.draw.circle(self.surface,color,center,size)
        for lm in (ATLAS_LANDMARKS if s['archive']['started'] else LANDMARKS):marker(lm['x'],lm['z'],GOLD,4)
        for npc in crossing.cast(p['character']):marker(npc['x'],npc['z'],(116,212,201),3)
        for e in s['enemies']:
            if e['hp']>0:marker(e['x'],e['z'],(218,117,147),3)
        for item in s['items']:
            if collectible_available(item,s['opened'],p['character']) and math.hypot(item['x']-p['x'],item['z']-p['z'])<20:
                marker(item['x'],item['z'],(248,225,164),2)
        for ally in s['players']:marker(ally['x'],ally['z'],ELEMENTS[ally['character']['element']]['color'],4)
        for ally in s['players']:
            if ally.get('shared_pin'):
                marker(*ally['shared_pin'],atlas.PIN_COLOR,5)
        marker(*gardens.VALLEY,(147,227,210),4)
        for merchant in (False,True):
            marker(*gardens.resident(s['day_time'],merchant),(116,212,201),3)
        angle = g.camera.yaw
        arrow = [(cx+math.sin(angle+a)*size,cy+math.cos(angle+a)*size)
                 for a,size in ((0,12),(2.47,9),(math.pi,4),(-2.47,9))]
        pygame.draw.polygon(self.surface,INK,arrow)
        pygame.draw.polygon(self.surface,DARK,arrow,1)
        for i in range(24):
            a=math.tau*i/24
            length=5 if i%6==0 else 2
            pygame.draw.line(self.surface,GOLD,(cx+math.cos(a)*(r+2),cy+math.sin(a)*(r+2)),
                             (cx+math.cos(a)*(r+2+length),cy+math.sin(a)*(r+2+length)))
        self.text('N',cx,cy-r-26,13,GOLD,center=True)
        if objective.position is not None:
            dx = (objective.position[0]-p['x'])*1.5
            dz = (objective.position[1]-p['z'])*1.5
            scale = min(1.,(r-10)/max(1.,math.hypot(dx,dz)))
            self.objective_marker(cx+dx*scale,cy+dz*scale)

    def page(self,g,p,s,choices,selected):
        self.overlay();panel=g.panel;c=p['character'];self.panel((46,32,1188,738),245)
        if panel=='pause':
            journey.pause(self,g,c,choices[selected])
            return
        elif panel=='skills':
            journey.skills(self,g,c)
        elif panel=='inventory':
            journey.inventory(self,g,p,choices)
        elif panel=='records':
            self.title('Dagboek','Gevonden inscripties','Herlees de teksten op de stenen die je onderweg hebt gevonden.')
            for index,(title,story) in enumerate(LORE):
                x = 89+index%2*556
                y = 235+index//2*222
                self.panel((x,y,536,200))
                if 'lore'+str(index) in c['lore']:
                    self.text(title,x+24,y+22,26,GOLD,True)
                    self.wrap(story,x+24,y+73,480,19,INK)
                else:
                    self.text('Nog niet ontdekt',x+24,y+24,22,MUTED,True)
            self.button('Terug naar dagboek',(90,707,253,39),'panel:journal')
        elif panel=='journal':
            self.title('Mijn reis','Dagboek','Kies een reisdoel of lees je inscripties terug.')
            self.button('De watertuinen',(547,170,229,39),'panel:gardens',accent=True)
            self.button('De sterrenpost',(791,170,190,39),'panel:starfall',accent=True)
            self.button('Het mistbaken',(998,170,194,39),'panel:beacon')
            self.button(lanterns.TITLE,(333,104,199,38),'panel:lanterns')
            self.button('De laatste overtocht',(547,104,229,38),'panel:crossing',accent=True)
            self.button('Sky Trails',(998,104,194,38),'panel:sky')
            self.button('Moonwake',(791,104,190,38),'panel:moonwake')
            self.text('DE DRIE HEILIGDOMMEN',90,240,17,GOLD)
            txt='Nahl sloot het verdriet van twee werelden op in een kruik. Toen die brak, bleven drie echo’s achter bij de wachters. Herstel de heiligdommen in het bos, bij Mirrorwater en bij Cinder Gate. Bevrijd daarna Nahl in de noordelijke kloof.'
            self.wrap(txt,90,279,510,20)
            self.text('HERSTELDE ECHO’S',90,464,14,GOLD)
            for i,lid in enumerate(SHRINES):
                landmark = LANDMARK_BY_ID[lid]
                restored = lid in s['quest']['seals']
                y = 492 + i * 44
                self.objective_marker(97,y+19,6,filled=restored)
                self.text(landmark['name'],112,y+7,19)
                if lid in choices:
                    self.button('Gevolgd' if selected == lid else 'Volg',(415,y,148,36),'track:'+lid,accent=selected==lid)
            if s['quest']['finished']:
                self.text('EVENWICHT HERSTELD',90,638,21,(135,218,189),True)
            else:
                self.button('Je volgt het hoofdverhaal' if selected == 'story' else 'Volg het hoofdverhaal',(90,637,245,41),'track:story',accent=selected=='story')
            self.text('KLEIN GEBAAR · NAOUFAL',670,240,17,GOLD)
            if 'taro' in choices:
                self.wrap(choices['taro'].instruction,670,279,480,19)
                self.button('Gevolgd' if selected == 'taro' else 'Volg verzoek',(670,342,187,37),'track:taro',accent=selected=='taro')
            else:
                self.text('Voltooid · Vijf stemmen teruggebracht.',670,279,19)
            self.text('ONTDEKKINGEN',670,389,17,GOLD)
            self.button('Inscripties lezen',(957,379,222,38),'panel:records')
            landmarks=ATLAS_LANDMARKS if s['archive']['started'] else LANDMARKS
            self.wrap(', '.join(l['name'] for l in landmarks if l['id'] in c['discovered']),670,425,480,16)
            self.text(f'{len(c["lore"])} herinneringen · {len(c["discovered"])}/{len(landmarks)} plekken ontdekt',670,520,16,MUTED)
            if s['quest']['finished']:
                self.text('THE DROWNED ARCHIVE',670,561,17,GOLD)
                self.wrap(choices['story'].instruction,670,589,480,16)
                self.button('Gevolgd' if selected=='story' else 'Volg hoofdstuk',(670,633,215,41),'track:story',accent=selected=='story')
            else:
                self.text('Zoek de stenen tabletten en de verborgen grot in het westen.',670,604,16,MUTED)
        elif panel in ('map','place_pin'):
            atlas.draw(self, g, p, choices[selected], selected, s['archive']['started'])
            if panel=='place_pin':return
        elif panel=='sky':self.sky_page(g,p,selected,s['quest']['finished'])
        elif panel=='room':
            self.title('Multiplayer','Je reisgenoten','De groep deelt de geesten, heiligdommen, schatten en het verhaal.')
            self.text('KAMERCODE',90,237,14,GOLD);self.text(g.room_code or 'Soloreis',90,274,38,INK,True);self.button('Kopieer kamercode',(810,267,350,48),'copy_code',bool(g.room_code),True)
            for i,ally in enumerate(s['players']):
                ac=ally['character'];y=365+i*67;self.panel((90,y,1080,53));self.text(ac['name'],112,y+13,21);self.text(f'{ELEMENT_NAMES[ac["element"]].upper()}    LEVEL {ac["level"]}',520,y+16,16,ELEMENTS[ac['element']]['color']);self.text(f'{int(ally["hp"])} HP',1000,y+16,16)
                if ally.get('shared_pin'):
                    self.button('Volg speld',(731,y+7,205,38),'track:party:'+ally['id'],accent=True)
            self.wrap('Deel een kaartspeld via de wereldatlas. Kies hier Volg speld om samen naar het verzamelpunt te reizen.',90,661,1060,16)
        elif panel=='roster':self.character_roster(g)
        elif panel=='settings':self.settings_page(g)
        self.button('Sluiten · Esc',(1030,707,164,39),'close')
    def character_roster(self,g):
        self.title('Mijn reis','Kies een personage','Elk personage behoudt zijn eigen element en voortgang. De gedeelde wereld blijft hetzelfde.')
        for index in range(4):
            x=80+index*285;self.panel((x,240,265,360))
            if index>=len(g.roster):
                self.text('Lege plek',x+132,300,27,MUTED,True,True)
                self.wrap('Maak een nieuw personage om een ander element te leren beheersen.',x+22,370,220,18)
                self.button('Nieuw personage',(x+18,535,229,45),'new_character',not g.pending_switch and not g.roster_unavailable,True)
                continue
            c=g.roster[index];data=ELEMENTS[c['element']];active=g.profile and g.profile['uid']==c['uid']
            self.element_icon(c['element'],x+132,291,23,data['color']);self.fitted(c['name'],x+132,337,238,25,INK,True,True)
            self.text(ELEMENT_NAMES[c['element']].upper()+' · LEVEL '+str(c['level']),x+132,383,16,data['color'],center=True)
            learned = sum(c['skills'].values())
            self.text(f'{learned} / 9 technieken geleerd',x+132,430,17,MUTED,center=True)
            stash = f"Relieken   {c['inventory']['relic']}   ·   Drankjes   {c['inventory']['tonic']}"
            self.fitted(stash,x+132,462,236,16,MUTED,center=True)
            label='Actief' if active else ('Wisselen…' if g.pending_switch==c['uid'] else 'Kiezen')
            self.button(label,(x+18,535,229,45),'switch:'+c['uid'],not active and not g.pending_switch,True)
        self.wrap('Wissel buiten het bereik van vijandige geesten. Je behoudt je levenspercentage, energie en wachttijden. Je voortgang wordt automatisch opgeslagen.',80,637,1080,17,MUTED)


    def sky_page(self,g,p,selected,story_finished):
        controls=g.settings['controls']
        jump=controls['jump'].upper()
        block=controls['block'].upper()
        character=p['character']
        unlocked=has_glider(character)
        subtitle=f'Druk in de lucht op {jump} om te zweven. Blauwe luchtstromen tillen je op. Houd {block} vast om te duiken.'
        self.title('Sky Trails','De Silkwing-routes',subtitle if unlocked else 'Praat met Ruben om de Silkwing en alle drie de routes te ontgrendelen.')
        if not unlocked:
            self.panel((90,254,1070,216))
            self.text('Ontmoet Ruben bij de windtempel',117,277,33,INK,True)
            self.wrap('Ruben bewaart een extra Silkwing in de Temple of the Last Wind in het noordoosten.',117,334,710,19)
            self.button('Volg Ruben',(117,401,217,42),'track:sky:orin',accent=True)
            if story_finished or 'sky' in character['discovered']:
                self.button('Bezoek de windtempel',(353,401,231,42),'flight_travel:orin')
            self.button('Bekijk atlas',(90,627,220,43),'panel:map')
            return
        records=character.get('sky_records',{})
        for i,course in enumerate(COURSES.values()):
            y=237+i*131
            self.panel((90,y,1080,114))
            self.text(course.title,116,y+13,25,INK,True)
            self.text(f'{course.region}   ·   {len(course.gates)} poorten',117,y+52,15,MUTED)
            best=records.get(course.key)
            mark='sky:'+course.key
            self.text(f'{medal(course,best)}   ·   {best/1000:.2f} s' if best else 'Nog geen tijd',445,y+19,18,GOLD)
            self.text(f'Goud ≤ {course.gold/1000:.1f} s   ·   Zilver ≤ {course.silver/1000:.1f} s',445,y+54,13,MUTED)
            self.button('Gevolgd' if selected==mark else 'Volg route',(765,y+34,160,43),'track:'+mark,accent=selected==mark)
            self.button('Naar het startpunt',(942,y+34,201,43),'flight_travel:'+course.key)
        self.button('Terug naar atlas',(90,658,221,42),'panel:map')
    def settings_page(self,g):
        st=g.settings;self.title('Beeld, geluid en besturing','Instellingen','Je wijzigingen worden meteen opgeslagen. Klik op een toets om hem te wijzigen.')
        self.text('GELUID EN CAMERA',90,214,15,GOLD)
        self.text(f'Volume   {int(st["volume"]*100)}%',90,252,18)
        self.button('−',(419,248,48,36),'volume:-',st['volume']>0)
        self.button('+',(479,248,48,36),'volume:+',st['volume']<1)
        self.text(f'Muisgevoeligheid   {st["sensitivity"]:.3f}',90,300,18)
        self.button('−',(419,294,48,36),'sensitivity:-',st['sensitivity']>.001)
        self.button('+',(479,294,48,36),'sensitivity:+',st['sensitivity']<.012)
        difficulty = journey.DIFFICULTY['normal' if g.client else st.get('difficulty','normal')]
        self.button('Moeilijkheid   ·   '+difficulty+('   ›' if not g.client else '   ·   Co-op'),
                    (90,347,438,40),'difficulty',not g.client,True)
        from engine.renderer import QUALITY_PRESETS,QUALITY_DESCRIPTIONS,quality_key
        level=quality_key(st['quality'])
        preset=QUALITY_PRESETS[level]
        self.text('GRAFISCHE KWALITEIT',90,412,15,GOLD)
        self.button(f'{preset["label"]}   ·   {int(preset["scale"]*100)}% resolutie   ›',(90,444,438,40),'quality',accent=True)
        self.wrap(QUALITY_DESCRIPTIONS[level]+'   F3 toont de FPS.',90,494,445,15,MUTED,1.25)
        toggles=(('camera_motion','Camerabeweging'),('control_hints','Toetshulp'),
                 ('cycle_light','Dag en avond'),('weather','Dynamisch weer'))
        for i,(key,label) in enumerate(toggles):
            active = st.get(key,True)
            self.button(label + ('   ·   Aan' if active else '   ·   Uit'),(90,568+i*44,228,37),key,accent=active)
        self.button('Volledig scherm   ·   F11',(331,568,197,37),'fullscreen',accent=st['fullscreen'])
        from engine.game import SHAKE_LABELS
        w,h=st['resolution']
        self.button(f'Venster   {w} × {h}',(331,612,197,37),'resolution',not st['fullscreen'])
        self.button('Schermtrilling   '+SHAKE_LABELS[st['shake']],(331,656,197,37),'shake')
        pygame.draw.line(self.surface,(*GOLD,70),(578,219),(578,732))
        self.text('BESTURING · '+('druk op een toets…' if g.rebinding else 'klik om te wijzigen'),632,214,15,GOLD)
        labels = {
            'forward':'Vooruit', 'backward':'Achteruit', 'left':'Links', 'right':'Rechts',
            'look_left':'Kijk links', 'look_right':'Kijk rechts', 'look_up':'Kijk omhoog',
            'look_down':'Kijk omlaag', 'jump':'Springen', 'dodge':'Ontwijken', 'block':'Blokkeren',
            'interact':'Interactie', 'heavy':'Zware aanval', 'ability':'Techniek', 'ultimate':'Ultiem',
            'focus':'Focus', 'skills':'Vaardigheden', 'inventory':'Tas', 'journal':'Dagboek',
            'map':'Kaart', 'sprint':'Sprinten',
        }
        for i,(action,key) in enumerate(st['controls'].items()):
            col,row=divmod(i,11);x=632+col*278;y=248+row*40
            self.text(labels.get(action, action),x,y+6,15,MUTED)
            self.button('…' if g.rebinding==action else key_labels(st['controls'],action),(x+111,y,143,33),'bind:'+action)
