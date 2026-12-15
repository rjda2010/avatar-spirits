"""Pygame-drawn interface composited into the OpenGL scene."""
import math
import pygame
from config import ELEMENTS,TITLE,VERSION
from player.progression import max_hp,needed,BRANCHES,ELEMENT_BRANCHES
from world.archive import KEEPER_ID, PHASES, can_wear_mantle, distance_to
from world.combat import combo_stage, in_perfect_window
from world.flight import COURSES, at_launch, has_glider, medal
from world.objectives import LANDMARK_BY_ID, SHRINES, Objective, bearing_offset, objectives
from world.terrain import LANDMARKS, ATLAS_LANDMARKS, ARCHIVE, ARCHIVE_ARENA, ARCHIVE_BELLS, ARCHIVE_CACHE, archive_distance, height, biome
from ui import atlas
from ui import beacon as beacon_ui
from ui import key_labels, moonwake, crossing as ferry_ui, lantern_journal
from world import crossing, tidesong, lanterns

INK=(231,235,222);MUTED=(163,188,185);GOLD=(224,192,121);DARK=(12,28,34,235)
class Interface:
    def __init__(self,w=1280,h=800):
        self.w=w;self.h=h;self.surface=pygame.Surface((w,h),pygame.SRCALPHA);self.buttons=[];self.fonts={};self.mouse=(0,0)
        self.atlas_terrain=None;self._text_cache={}
    def font(self,size,serif=False):
        key=(size,serif)
        if key not in self.fonts:self.fonts[key]=pygame.font.SysFont('Georgia' if serif else 'Helvetica Neue,Arial',size)
        return self.fonts[key]
    def text(self,text,x,y,size=18,color=INK,serif=False,center=False,right=False):
        s=str(text);key=(size,serif,s,tuple(color))
        im=self._text_cache.get(key)
        if im is None:
            if len(self._text_cache)>600:self._text_cache.clear()
            im=self.font(size,serif).render(s,True,color)
            self._text_cache[key]=im
        r=im.get_rect();r.topleft=(int(x),int(y))
        if center:r.midtop=(int(x),int(y))
        elif right:r.topright=(int(x),int(y))
        self.surface.blit(im,r);return r
    def wrap(self,text,x,y,width,size=18,color=MUTED,leading=1.45):
        words=text.split();line='';f=self.font(size)
        for word in words:
            nxt=(line+' '+word).strip()
            if f.size(nxt)[0]>width and line:self.text(line,x,y,size,color);y+=size*leading;line=word
            else:line=nxt
        if line:self.text(line,x,y,size,color);y+=size*leading
        return y
    def panel(self,rect,alpha=235):
        pygame.draw.rect(self.surface,(12,28,34,alpha),rect,border_radius=12);pygame.draw.rect(self.surface,(139,171,165,75),rect,1,border_radius=12)
    def line(self,x,y,w):pygame.draw.line(self.surface,(*GOLD,100),(x,y),(x+w,y),1)
    def button(self,label,rect,action,active=True,accent=False):
        r=pygame.Rect(rect);hover=r.collidepoint(self.mouse) and active
        bg=(56,81,78,245) if hover else ((62,64,47,230) if accent else (21,43,48,225))
        pygame.draw.rect(self.surface,bg,r,border_radius=7);pygame.draw.rect(self.surface,(*GOLD,180) if hover or accent else (108,139,139,100),r,1,border_radius=7)
        self.text(label,r.centerx,r.centery-12,18,GOLD if active and accent else (INK if active else (91,116,118)),center=True)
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
        self.surface.fill((0,0,0,0));self.buttons=[];self.mouse=g.ui_pos(pygame.mouse.get_pos()) if hasattr(g,'ui_pos') else pygame.mouse.get_pos()
        if g.state=='menu':self.menu(g)
        elif g.state=='moonwake':moonwake.chapter(self,g)
        elif g.state=='create':self.creation(g)
        elif g.state=='multiplayer':self.multiplayer(g)
        elif g.state=='connecting':
            self.overlay();self.panel((300,260,680,250));self.text('Crossing the spirit paths',640,295,34,INK,True,True);self.wrap(g.client.error or g.client.status,340,365,600);self.button('Back',(510,435,260,45),'cancel_connect')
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
            elif g.panel=='beacon':
                beacon_ui.journal(self,p['character'])
            elif g.panel=='lanterns':
                lantern_journal.journal(self, p['character'], key_labels(g.settings['controls'], 'interact'))
            else:
                self.hud(g,snap,p,self.flight_objective(p) or choices[selected])
                if g.panel:
                    self.buttons.clear()
                    self.page(g,p,snap,choices,selected)
                elif g.chapter_banner:self.chapter_title(g)
        if g.notice and g.notice_time>0:
            max_w=680 if (g.state=='play' and not g.panel and not g.dialogue) else 620
            words=str(g.notice).split();lines=[];line='';f=self.font(16)
            for word in words:
                nxt=(line+' '+word).strip()
                if f.size(nxt)[0]>max_w-44 and line:lines.append(line);line=word
                else:line=nxt
            if line:lines.append(line)
            w=min(max_w,max(f.size(l)[0] for l in lines)+48) if lines else 200
            h=20+len(lines)*22
            if g.state=='play' and not g.panel and not g.dialogue:
                r=pygame.Rect(0,0,w,h);r.midbottom=(640,540)
            else:
                r=pygame.Rect(0,0,w,h);r.midtop=(640,15)
            self.panel(r,236)
            for idx,l in enumerate(lines):self.text(l,640,r.y+10+idx*22,16,GOLD,center=True)
        if getattr(g,'debug',False):self.text(f'{g.fps:.0f} FPS  ·  v{VERSION}',self.w-125,self.h-22,12,MUTED,center=False).right # draw again aligned below
        return self.surface
    def menu(self,g):
        ferry_ui.menu(self,g)
    def creation(self,g):
        ferry_ui.character(self,g,{},creating=True)
    def element_icon(self,el,x,y,s,color):
        if el=='fire':pygame.draw.polygon(self.surface,color,[(x,y-s),(x+s*.7,y+s*.5),(x,y+s),(x-s*.7,y+s*.5)])
        elif el=='water':pygame.draw.circle(self.surface,color,(int(x),int(y)),int(s),2);pygame.draw.arc(self.surface,color,(x-s,y-s/2,2*s,s),0,math.pi,2)
        elif el=='earth':pygame.draw.rect(self.surface,color,(x-s,y-s,2*s,2*s),2);pygame.draw.rect(self.surface,color,(x-s/2,y-s/2,s,s),2)
        else:
            for i in range(3):pygame.draw.arc(self.surface,color,(x-s+i*4,y-s+i*4,2*s-i*8,2*s-i*8),0,math.pi*1.6,2)
    def multiplayer(self,g):
        self.overlay();self.title('Samen spelen','Deel één wereld','Maak een room voor maximaal 4 spelers of plak de roomcode van een vriend.')
        top=236
        if getattr(g,'net_error',''):
            self.panel((80,214,1120,70),240)
            pygame.draw.rect(self.surface,(230,115,115,210),(80,214,1120,70),1,border_radius=12)
            self.text('VERBINDING MISLUKT',104,224,12,(244,148,148))
            self.wrap(g.net_error,104,242,1070,15,INK,1.3)
            top=298
        h=330 if top==298 else 362
        self.panel((80,top,525,h));self.text('Host een wereld',110,top+28,30,INK,True);self.wrap('Jouw computer draait de wereld. Iedereen deelt vijanden, heiligdommen, schatten en verhaalvoortgang.',110,top+82,455,18);self.button('Maak room',(110,top+h-82,465,52),'host',bool(g.profile),True)
        self.panel((631,top,569,h));self.text('Meedoen met vrienden',661,top+28,30,INK,True);self.text('ROOMCODE',661,top+94,13,GOLD);self.panel((661,top+122,509,57));self.text(g.code_input or 'Plak roomcode (Cmd/Ctrl+V)',678,top+140,21,INK if g.code_input else MUTED);self.button('Deelnemen',(661,top+h-82,509,52),'join',bool(g.profile),True)
        self.wrap('Op hetzelfde wifi-netwerk werkt de code direct. Via internet gebruik je een gedeelde VPN of port-forwarding op TCP 47652.',80,648,1100,16)
        if not g.profile:self.text('Maak eerst een personage via Begin avontuur voordat je multiplayer start.',80,698,17,GOLD)
        self.button('Terug',(80,740,200,40),'back')
    def hud(self,g,s,p,objective):
        """In-world HUD. Fights show health, cooldowns and the goal; hints appear when they are useful."""
        c=p['character'];el=c['element'];color=ELEMENTS[el]['color'];controls=g.settings['controls']
        fighting=any(e['hp']>0 and (e['id']!='rift' or len(s['quest']['seals'])>=3)
                     and (math.hypot(e['x']-p['x'],e['z']-p['z'])<18 or (e['state']!='idle' and math.hypot(e['x']-p['x'],e['z']-p['z'])<30))
                     for e in s['enemies'])
        self.vitals(p,c,el,color,controls)
        self.objective_card(g,p,objective,compact=fighting)
        self.minimap(s,p,g,objective)
        self.compass(g.camera.yaw,p,objective)
        in_archive=archive_distance(p['x'],p['z'])<33
        zone=ARCHIVE['name'] if in_archive else next((lm['name'] for lm in LANDMARKS if math.hypot(p['x']-lm['x'],p['z']-lm['z'])<23),{'earth':'Jadeheart Wilds','fire':'The Ashen Reach','water':'Mirrorwater Tundra','air':'The High Sanctuaries'}[biome(p['x'],p['z'])])
        zw=self.font(18,True).size(zone)[0]+30
        pygame.draw.rect(self.surface,(10,24,30,155),(640-zw//2,59,zw,28),border_radius=14)
        self.text(zone,640,62,18,INK,True,True)
        boss=None;focused_id=getattr(g,'focus_id',None)
        for enemy in s['enemies']:
            if enemy['hp']<=0:continue
            if enemy['id']==KEEPER_ID:
                if distance_to(p,ARCHIVE_ARENA)<26:boss=enemy
                continue
            d=math.hypot(enemy['x']-p['x'],enemy['z']-p['z'])
            if d>38:continue
            big=enemy['kind'] in ('boss','final')
            if big and d<30 and (enemy['id']!='rift' or len(s['quest']['seals'])>=3):boss=boss or enemy
            pos=g.camera.project(enemy['x'],height(enemy['x'],enemy['z'])+(6.9 if big else 3.1),enemy['z'],1280,800)
            if pos and not big:
                x,y=pos;is_focus=enemy['id']==focused_id;w=86 if is_focus else 65
                self.bar(x-w/2,y,w,6 if is_focus else 5,enemy['hp']/enemy['max_hp'],GOLD if is_focus else (210,116,186))
                if enemy['state']=='windup':
                    hot=in_perfect_window(enemy)
                    pygame.draw.polygon(self.surface,(255,246,220) if hot else (255,138,52),[(x,y-17),(x+6,y-9),(x,y-1),(x-6,y-9)])
        for npc in crossing.cast(c):
            if math.hypot(npc['x']-p['x'],npc['z']-p['z'])<16:
                pos=g.camera.project(npc['x'],height(npc['x'],npc['z'])+3.65,npc['z'],1280,800)
                if pos:self.text(npc['name'],pos[0],pos[1],14,INK,center=True)
        for ally in s['players']:
            if ally['id']==p['id'] or ally.get('moon_flying'):continue
            pos=g.camera.project(ally['x'],ally['y']+3.65,ally['z'],1280,800)
            if pos:
                acol=ELEMENTS[ally['character']['element']]['color']
                self.text(ally['character']['name'],pos[0],pos[1]-10,16,acol,center=True)
                self.bar(pos[0]-30,pos[1]+12,60,4,ally['hp']/max_hp(ally['character']),acol)
        for n in g.effects.numbers:
            pos=g.camera.project(n['x'],n['y'],n['z'],1280,800)
            if pos:
                age=1.-n['life']/n.get('max_life',1.)
                im=self.font(n.get('size',23),True).render(n['text'],True,n['color'])
                im.set_alpha(int(255*min(1.,n['life']*3.)))
                jitter=(hash(n['text'])%41-20)*.8
                self.surface.blit(im,im.get_rect(center=(int(pos[0]+jitter),int(pos[1]-age*18))))
        banner=g.chapter_banner and 0<=g.elapsed-g.chapter_banner[2]<4.45
        if p['message_time']>0 and not banner:
            self.panel((335,104,610,58),196);self.wrap(p['message'],355,117,570,16,INK)
        if p['hp']<=0:
            destination='the Archive entrance' if in_archive and s['archive']['started'] else 'Haven'
            self.panel((420,320,440,126));self.text('The lanterns remember',640,342,32,INK,True,True);self.text(f'Returning to {destination} in {math.ceil(p["down"])}…',640,396,18,GOLD,center=True)
        elif not g.dialogue and not g.panel:
            if in_archive:self.archive_prompt(s,p,controls['interact'].upper())
            self.flight_hud(g,s,p)
            if objective.title in (crossing.TITLE,tidesong.TITLE) and not p['gliding'] and not p.get('ferry_trip'):
                tx,tz=objective.position
                if not crossing.nearby(p,(tx,tz),4.5):
                    screen=g.camera.project(tx,height(tx,tz)+4.,tz,self.w,self.h)
                    if screen and 62<screen[0]<1220 and 95<screen[1]<601:
                        self.objective_marker(*screen,9)
            beacon_ui.signals(self,g,s,p)
            if not ferry_ui.hud_prompt(self,g,p):self.interaction_prompt(s,p,controls)
        if boss and p['hp']>0 and not g.panel:self.boss_bar(boss)
        if p['gliding']:
            move=key_labels(controls,'forward','left','backward','right')
            self.hint(f'{move} sturen   ·   {controls["block"].upper()} duiken   ·   {controls["jump"].upper()} vleugel inklappen',29,752)
        else:
            self.action_bar(g,s,p,c,el,color,controls)
            self.control_hints(g,p,c,controls,fighting)
        if g.room_code:self.button('Room · '+g.room_code,(934,722,318,43),'panel:room')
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
            self.text('PERFECTE ONTWIJKING',972,573,13,GOLD)
            self.text(controls['heavy'].upper()+'   Tegenaanval  ·  +65%',972,594,18,INK)
            self.bar(972,625,250,3,p['counter']/2.7,GOLD)

    def vitals(self,p,c,el,color,controls):
        """Name, health, energy and experience in one card; unspent skill points call for attention."""
        self.panel((28,25,306,118),205)
        self.element_icon(el,61,58,17,color);self.text(c['name'],93,36,22);self.text(f'{el.upper()} · LEVEL {c["level"]}',93,69,13,color)
        frac=p['hp']/max_hp(c)
        low=frac<.35
        hp_color=(236,92,92) if low else (211,102,101)
        self.bar(47,96,266,11,frac,hp_color)
        if low and p['hp']>0:pygame.draw.rect(self.surface,(255,120,120),(45,94,270,15),1,border_radius=8)
        self.text(f'{int(p["hp"])} / {max_hp(c)}',313,77,13,INK if not low else (255,170,170),right=True)
        self.bar(47,113,266,5,p['energy']/100,(126,210,186))
        self.bar(47,124,266,3,c['xp']/needed(c['level']),GOLD)
        if c['points']>0:
            label=f'{controls["skills"].upper()}  ·  {c["points"]} skillpunt'+('en' if c['points']>1 else '')+' te besteden'
            w=self.font(13).size(label)[0]+24
            pygame.draw.rect(self.surface,(62,64,47,235),(28,148,w,26),border_radius=6)
            pygame.draw.rect(self.surface,(*GOLD,200),(28,148,w,26),1,border_radius=6)
            self.text(label,40,153,13,GOLD)

    def action_bar(self,g,s,p,c,el,color,controls):
        arts=ELEMENTS[el]
        slots=[('light',arts['basic'],'LMB'),('heavy',arts['heavy'],controls['heavy']),('ability',arts['ability'],controls['ability']),
               ('ultimate',arts['ultimate'],controls['ultimate']),('dodge','Ontwijken',controls['dodge'])]
        for i,(kind,label,key) in enumerate(slots):
            x=392+i*100;self.panel((x,689,90,78),215);cool=p['cooldowns'][kind];locked=kind=='ultimate' and c['skills']['offense']<2
            counter=kind=='heavy' and p.get('counter',0)>0
            if cool>0 and not counter:
                total={'light':.48,'heavy':2.4,'ability':7.,'ultimate':13.,'dodge':1.}[kind]
                fill=min(1.,cool/total)
                shade=pygame.Surface((90,int(78*fill)),pygame.SRCALPHA);shade.fill((0,0,0,110))
                self.surface.blit(shade,(x,689+78-int(78*fill)))
            keylabel=key.upper().replace('LEFT ','')[:8]
            if counter:
                pygame.draw.rect(self.surface,(*GOLD,255),(x,689,90,78),2,border_radius=12)
            self.text('Slot' if locked else (f'{cool:.1f}s' if cool>0 and not counter else keylabel),x+45,698,16,
                      MUTED if (cool>0 and not counter) or locked else (GOLD if counter else color),center=True)
            self.wrap('Ontgrendel met 2× Aanval' if locked else label,x+8,727,76,11,MUTED)
            if kind=='light':
                stage=combo_stage(p,s['time'])
                for step in range(3):
                    rect=(x+10+step*24,756,20,5)
                    lit=step<stage
                    pygame.draw.rect(self.surface,(GOLD if stage==3 else color) if lit else MUTED,rect,0 if lit else 1,border_radius=2)

    def hint(self,text,x,y,color=MUTED):
        self.text(text,x,y,13,color)

    def control_hints(self,g,p,c,controls,fighting):
        """Show controls while they are new (outside combat) or whenever F1 is held."""
        held=pygame.key.get_pressed()[pygame.K_F1] if pygame.get_init() else False
        early=c['level']<=2 and g.elapsed<180 and not fighting
        if held or early:
            move=key_labels(controls,'forward','left','backward','right')
            lines=[
                (f'{move} lopen · Pijltjes/rechtermuis: camera',INK),
                (f'{controls["interact"].upper()} actie · {controls["block"].upper()} blok · {controls["jump"].upper()} spring · {controls["focus"].upper()} focus',INK),
                (f"{controls['skills'].upper()} skills · {controls['inventory'].upper()} tas · {controls['journal'].upper()} dagboek · {controls['map'].upper()} kaart · H drank",MUTED),
            ]
            w=max(self.font(12).size(t)[0] for t,_ in lines)+24
            self.panel((22,672,max(310,min(364,w)),88),180)
            for i,(line,col) in enumerate(lines):self.text(line,34,682+i*25,12,col)
        else:
            self.hint('F1 besturing · Esc menu',29,752)

    def interaction_prompt(self,s,p,controls):
        """Tell the player what the interact key will do right here, mirroring the simulation's order."""
        if p['gliding'] or p.get('sky_run'):return
        key=controls['interact'].upper();text=None;blocked=False
        c=p['character']
        for npc in crossing.cast(c):
            if math.hypot(p['x']-npc['x'],p['z']-npc['z'])<4.5:
                text='Praat met '+npc['name'].split(' · ')[0];break
        if text is None:
            for item in s['items']:
                if item['id'] in s['opened'] or math.hypot(p['x']-item['x'],p['z']-item['z'])>3.5:continue
                text={'chest':'Open de kist','herb':'Pluk maanblad','lore':'Lees de steen'}[item['kind']];break
        if text is None:
            for lm in LANDMARKS:
                if math.hypot(p['x']-lm['x'],p['z']-lm['z'])>11:continue
                if lm['id'] in SHRINES:
                    guardian=next((e for e in s['enemies'] if e['id']==lm['id']),None)
                    if guardian and guardian['hp']>0:text='Bevrijd eerst de hoeder';blocked=True
                    elif lm['id'] not in s['quest']['seals']:text='Herstel het heiligdom'
                elif lm['id']=='cave':text='Lees de namen in de grot'
                break
        if not text:return
        label=text if blocked else f'{key}     {text}'
        r=pygame.Rect(0,0,self.font(19).size(label)[0]+57,47);r.midbottom=(640,594)
        pygame.draw.rect(self.surface,(12,26,30,233),r,border_radius=4)
        pygame.draw.line(self.surface,GOLD if not blocked else (200,120,140),(r.x,r.y+6),(r.x,r.bottom-6),2)
        self.text(label,640,r.y+10,19,INK if not blocked else MUTED,center=True)

    def boss_bar(self,enemy):
        """One bar style for every guardian: name, current attack, phase marks and the vulnerable window."""
        if enemy['id']==KEEPER_ID:
            return self.keeper_health(enemy)
        hot=in_perfect_window(enemy)
        active=(255,240,215) if hot else ((232,147,101) if enemy['state']=='windup' else GOLD)
        self.panel((393,604,494,72),225)
        title=enemy.get('title') or ('NAHL · THE HOLLOW KEEPER' if enemy['id']=='rift' else 'Corrupted guardian')
        self.text(title.upper(),414,613,15,INK)
        names=enemy.get('phase_names')
        state=enemy.get('attack_name') or (names[enemy['phase']-1] if names else f'Phase {enemy["phase"]}')
        if enemy['state']=='phase_change' and names:state=names[enemy['phase']-1]
        self.text(state,820,614,15,active).midright if False else self.text(state,866-self.font(15).size(state)[0],614,15,active)
        self.bar(414,639,452,9,enemy['hp']/enemy['max_hp'],active)
        x=414+226
        pygame.draw.line(self.surface,(20,31,33),(x,639),(x,648),2)
        self.text(f'FASE {enemy["phase"]} / 2',414,653,11,MUTED)
        if enemy.get('vulnerable'):self.text('KWETSBAAR  +25%',866-self.font(11).size('KWETSBAAR  +25%')[0],653,11,(141,221,185))
        elif enemy['state']=='windup':self.text('ONTWIJK' if hot else 'AANVAL',866-self.font(11).size('ONTWIJK')[0],653,11,active)

    def flight_objective(self,p):
        run=p['sky_run']
        if not run:return None
        course=COURSES[run['course']]
        x,_,z=course.gates[run['gate']]
        return Objective(course.title,'Fly through the highlighted gate.',(x,z))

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
            self.text(f'GATES  {run["gate"]}/{len(course.gates)}',973,277,13,MUTED)
            for i in range(len(course.gates)):
                color=(110,212,200) if i<run['gate'] else GOLD if i==run['gate'] else (58,84,87)
                pygame.draw.rect(self.surface,color,(973+i*21,303,16,4),border_radius=2)
            self.text(f'{controls["interact"].upper()} end run',973,316,12,MUTED)
            return
        result=p['sky_result']
        if result and 0<=s['time']-result['at']<5.5:
            self.panel((413,522,454,107),228)
            course=COURSES[result['course']]
            self.text(course.title,640,536,21,INK,True,True)
            if result['status']=='Finish':
                self.text(f'{result["medal"]}   ·   {result["ms"]/1000:.2f} s',640,568,19,GOLD,center=True)
                note='Personal best' if result['best'] else 'Run complete'
                if result['first']:note+='   ·   First clear relic earned'
                self.text(note,640,598,13,MUTED,center=True)
            else:
                self.text(result['status'],640,570,17,MUTED,center=True)
            return
        course=at_launch(p)
        if course and has_glider(p['character']):
            self.panel((426,578,428,48),222)
            self.text(f'{controls["interact"].upper()}   Fly {course.title}',640,588,18,INK,center=True)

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
        self.text('THE BELLKEEPER',414,581,16,INK)
        state=enemy['attack_name'] or PHASES[enemy['phase']-1]
        self.text(state,752,582,15,active,center=True)
        self.bar(414,611,452,9,enemy['hp']/enemy['max_hp'],active)
        for part in (1,2):
            x=414+round(452*part/3)
            pygame.draw.line(self.surface,(20,31,33),(x,611),(x,620),2)
        self.text(f'PHASE {enemy["phase"]} / 3',414,624,11,MUTED)
        if enemy['guarded']:self.text('GUARDED',752,623,11,MUTED,center=True)
        else:self.text('EXPOSED',752,623,11,(141,221,185),center=True)

    def archive_prompt(self,s,p,key):
        archive=s['archive']
        label=None
        if archive['started'] and archive['completed'] and distance_to(p,ARCHIVE_CACHE)<4.7:
            label='Read the restored records'
        elif archive['started'] and not archive['completed']:
            bell=next((bell for bell in ARCHIVE_BELLS if distance_to(p,(bell['x'],bell['z']))<4.5),None)
            if bell and bell['id'] not in archive['bells']:
                label='Wake the '+bell['name']
        if label:
            self.panel((442,518,396,44),218)
            self.text(f'{key}   {label}',640,528,18,INK,center=True)
    def objective_card(self,g,p,objective,compact=False):
        """The next step of the tracked goal. In a fight it shrinks to one line so the arena stays visible."""
        top=182
        meters=round(math.dist((p['x'],p['z']),objective.position)) if objective.position is not None else None
        if compact:
            self.panel((28,top,306,40),190)
            self.objective_marker(46,top+20,6,filled=True)
            title=objective.title if self.font(15,True).size(objective.title)[0]<=210 else objective.title[:24]+'…'
            self.text(title,60,top+10,15,INK,True)
            if meters is not None:self.text(f'{meters} m',300,top+11,13,GOLD,center=True)
            return
        self.panel((28,top,306,128),215)
        self.text('VOLGENDE STAP',47,top+13,12,GOLD)
        if meters is not None:self.text(f'{meters} m',273,top+12,14,GOLD,center=True)
        title_size = 21 if self.font(21,True).size(objective.title)[0] <= 268 else 17
        self.text(objective.title,47,top+34,title_size,INK,True)
        self.wrap(objective.instruction,47,top+64,268,15)
        controls = g.settings['controls']
        self.text(f'{controls["journal"].upper()} dagboek    {controls["map"].upper()} kaart',47,top+106,12,MUTED)

    def objective_marker(self,x,y,size=7,filled=False):
        points = [(x,y-size),(x+size,y),(x,y+size),(x-size,y)]
        pygame.draw.polygon(self.surface,GOLD if filled else (17,31,37),points)
        pygame.draw.polygon(self.surface,GOLD,points,2)

    def compass(self,yaw,p,objective):
        self.panel((445,20,390,35),205)
        for x,z,label in ((0,1,'S'),(1,0,'E'),(0,-1,'N'),(-1,0,'W')):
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
        def marker(x,z,color,size):
            dx=(x-p['x'])*1.5;dz=(z-p['z'])*1.5
            if math.hypot(dx,dz)<r-8:pygame.draw.circle(self.surface,color,(int(cx+dx),int(cy+dz)),size)
        for lm in (ATLAS_LANDMARKS if s['archive']['started'] else LANDMARKS):marker(lm['x'],lm['z'],GOLD,4)
        for npc in crossing.cast(p['character']):marker(npc['x'],npc['z'],(116,212,201),3)
        for e in s['enemies']:
            if e['hp']>0:marker(e['x'],e['z'],(218,117,147),3)
        for ally in s['players']:marker(ally['x'],ally['z'],ELEMENTS[ally['character']['element']]['color'],4)
        angle=g.camera.yaw;pygame.draw.line(self.surface,INK,(cx,cy),(cx+math.sin(angle)*13,cy+math.cos(angle)*13),2);self.text('N',cx,cy-r+4,12,GOLD,center=True)
        if objective.position is not None:
            dx = (objective.position[0]-p['x'])*1.5
            dz = (objective.position[1]-p['z'])*1.5
            scale = min(1.,(r-10)/max(1.,math.hypot(dx,dz)))
            self.objective_marker(cx+dx*scale,cy+dz*scale)

    def page(self,g,p,s,choices,selected):
        self.overlay();panel=g.panel;c=p['character'];self.panel((46,32,1188,738),245)
        if panel=='pause':
            self.title('Rest by the lanterns','Journey menu','Solo pauses here. In a shared world, time keeps moving.')
            for i,(label,action) in enumerate([('Return to world','close'),('Character','panel:character'),('Sky Trails','panel:sky'),('Settings','panel:settings'),('Room & companions','panel:room'),('Save & main menu','leave')]):self.button(label,(450,249+i*69,380,53),action,active=action!='panel:room' or bool(g.room_code),accent=i==0)
            self.button('Volg het getijdenlied',(866,249,273,53),'moon_start',accent=True)
            self.button('De laatste overtocht',(866,318,273,53),'panel:crossing',accent=True)
            self.button(lanterns.TITLE,(866,387,273,53),'panel:lanterns')
        elif panel=='skills':
            self.title(f'{c["element"]} · level {c["level"]}','The bending paths',f'{c["points"]} skill points available · Earn one point per level. All three branches can be developed.')
            desc={'offense':['+18% damage to all attacks.','+18% damage. Unlock '+ELEMENTS[c['element']]['ultimate']+'.','+18% damage. Become a master of your art.'],'defense':['+18 health and 7% damage reduction.','+18 health and another 7% reduction.','+18 health and another 7% reduction.'],'mobility':['+8% move speed; 8% shorter cooldowns.','+8% move speed; 8% shorter cooldowns.','+8% move speed; 8% shorter cooldowns.']}
            for i,(branch,names) in enumerate(ELEMENT_BRANCHES[c['element']].items()):
                x=90+i*370;self.text(branch.upper(),x+150,238,16,GOLD,center=True)
                for j,name in enumerate(names):
                    y=281+j*127;rank=c['skills'][branch];self.panel((x,y,335,107));self.text(name,x+18,y+13,23,INK,True);self.wrap(desc[branch][j],x+18,y+47,298,14)
                    if j<rank:self.text('LEARNED',x+240,y+13,11,(134,216,185))
                    elif j==rank:self.button('Learn · 1 SP',(x+188,y+76,130,26),f'skill:{branch}',c['points']>0,True)
        elif panel=='inventory':
            self.title('Your belongings','Satchel & relics','Collect treasure, gather moonleaf, and free corrupted spirits.')
            for i,(key,label,txt) in enumerate([('tonic','Healing tonics','Restore 65 health. Use in battle with H.'),('essence','Spirit essence','Return five to Naoufal in Lantern Haven.'),('relic','Ancient relics','Bring three to Ruben at the Air Temple for a skill point.')]):
                x=90+i*370;self.panel((x,260,335,270));self.text(str(c['inventory'][key]),x+167,300,64,GOLD,True,True);self.text(label,x+167,389,25,INK,True,True);self.wrap(txt,x+24,443,287,17)
                if key=='tonic':self.button('Drink tonic',(x+24,555,287,45),'tonic',c['inventory'][key]>0 and 0<p['hp']<max_hp(c),True)
            if 'pilot_light' in choices:
                self.button('Schakel loodslicht in',(90,590,275,44),'track:pilot_light',accent=True)
        elif panel=='journal':
            self.title('Stories of the divide','The journal','Main story, requests, and the voices you have found along the way.')
            self.button('Het mistbaken',(998,170,194,39),'panel:beacon')
            self.button(lanterns.TITLE,(333,104,199,38),'panel:lanterns')
            self.button('De laatste overtocht',(547,104,229,38),'panel:crossing',accent=True)
            self.button('Sky Trails',(998,104,194,38),'panel:sky')
            self.button('Moonwake',(791,104,190,38),'panel:moonwake')
            self.text('THE LISTENING PLACES',90,240,17,GOLD)
            txt='Keeper Nahl tried to contain the grief of both worlds in a spirit vessel. It shattered. The corrupted guardians hold three echoes of his memory. Restore the Grove, Mirrorwater, and Cinder Gate, then free Nahl at the northern rift.'
            self.wrap(txt,90,279,510,20)
            self.text('ECHOES RESTORED',90,464,14,GOLD)
            for i,lid in enumerate(SHRINES):
                landmark = LANDMARK_BY_ID[lid]
                restored = lid in s['quest']['seals']
                y = 492 + i * 44
                self.objective_marker(97,y+19,6,filled=restored)
                self.text(landmark['name'],112,y+7,19)
                if lid in choices:
                    self.button('Tracking' if selected == lid else 'Track',(415,y,148,36),'track:'+lid,accent=selected==lid)
            if s['quest']['finished']:
                self.text('BALANCE RESTORED',90,638,21,(135,218,189),True)
            else:
                self.button('Following main story' if selected == 'story' else 'Follow main story',(90,637,245,41),'track:story',accent=selected=='story')
            self.text('A SMALL KINDNESS · NAOUFAL',670,240,17,GOLD)
            if 'taro' in choices:
                self.wrap(choices['taro'].instruction,670,279,480,19)
                self.button('Tracking' if selected == 'taro' else 'Track request',(670,342,187,37),'track:taro',accent=selected=='taro')
            else:
                self.text('Completed · Five voices returned.',670,279,19)
            self.text('DISCOVERIES & LORE',670,389,17,GOLD)
            landmarks=ATLAS_LANDMARKS if s['archive']['started'] else LANDMARKS
            self.wrap(', '.join(l['name'] for l in landmarks if l['id'] in c['discovered']),670,425,480,16)
            self.text(f'{len(c["lore"])} memories found · {len(c["discovered"])}/{len(landmarks)} places discovered',670,520,16,MUTED)
            if s['quest']['finished']:
                self.text('THE DROWNED ARCHIVE',670,561,17,GOLD)
                self.wrap(choices['story'].instruction,670,589,480,16)
                self.button('Tracking chapter' if selected=='story' else 'Track chapter',(670,633,215,41),'track:story',accent=selected=='story')
            else:
                self.text('Look for stone tablets and the hidden western cave.',670,604,16,MUTED)
        elif panel in ('map','place_pin'):
            atlas.draw(self, g, p, choices[selected], selected, s['archive']['started'])
            if panel=='place_pin':return
        elif panel=='sky':self.sky_page(g,p,selected,s['quest']['finished'])
        elif panel=='room':
            self.title('A shared world','Your companions','Everyone shares this world’s enemies, shrines, treasure, and story.')
            self.text('ROOM CODE',90,237,14,GOLD);self.text(g.room_code or 'Solo journey',90,274,38,INK,True);self.button('Copy room code',(810,267,350,48),'copy_code',bool(g.room_code),True)
            for i,ally in enumerate(s['players']):
                ac=ally['character'];y=365+i*67;self.panel((90,y,1080,53));self.text(ac['name'],112,y+13,21);self.text(f'{ac["element"].upper()}    LEVEL {ac["level"]}',520,y+16,16,ELEMENTS[ac['element']]['color']);self.text(f'{int(ally["hp"])} HP',1000,y+16,16)
            self.wrap('LAN: friends paste this code in Multiplayer → Join. Internet: use a shared VPN or a reachable host address with TCP 47652 forwarded. See README for dedicated servers.',90,661,1060,16)
        elif panel=='roster':self.character_roster(g)
        elif panel=='settings':self.settings_page(g)
        self.button('Close · Esc',(1030,707,164,39),'close')
    def character_roster(self,g):
        self.title('Your companions','Choose your character','Each character keeps their element and progress. The shared world stays the same.')
        for index in range(4):
            x=80+index*285;self.panel((x,240,265,360))
            if index>=len(g.roster):
                self.text('Empty slot',x+132,300,27,MUTED,True,True)
                self.wrap('Create another bender to explore a different elemental art.',x+22,370,220,18)
                self.button('Create character',(x+18,535,229,45),'new_character',not g.pending_switch and not g.roster_unavailable,True)
                continue
            c=g.roster[index];data=ELEMENTS[c['element']];active=g.profile and g.profile['uid']==c['uid']
            self.element_icon(c['element'],x+132,291,23,data['color']);self.text(c['name'],x+132,337,25,INK,True,True)
            self.text(c['element'].upper()+' · LEVEL '+str(c['level']),x+132,383,16,data['color'],center=True)
            self.text(str(sum(c['skills'].values()))+' skills learned',x+132,430,17,MUTED,center=True)
            self.text(str(c['inventory']['relic'])+' relics · '+str(c['inventory']['tonic'])+' tonics',x+132,462,16,MUTED,center=True)
            label='Active' if active else ('Switching…' if g.pending_switch==c['uid'] else 'Play as character')
            self.button(label,(x+18,535,229,45),'switch:'+c['uid'],not active and not g.pending_switch,True)
        self.wrap('Switching is available away from hostile spirits. Health percentage, energy, and cooldowns carry over. Your current character is saved automatically.',80,637,1080,17,MUTED)


    def sky_page(self,g,p,selected,story_finished):
        controls=g.settings['controls']
        jump=controls['jump'].upper()
        block=controls['block'].upper()
        character=p['character']
        unlocked=has_glider(character)
        subtitle=f'{jump} in the air deploys the wing. Blue currents lift you. Hold {block} to dive.'
        self.title('Air trails','The Silkwing routes',subtitle if unlocked else 'Speak with Ruben to unlock the Silkwing Glider and all three routes.')
        if not unlocked:
            self.panel((90,254,1070,216))
            self.text('Meet Ruben at the Wind Temple',117,277,33,INK,True)
            self.wrap('Ruben keeps a spare Silkwing at the Temple of the Last Wind in the northeastern highlands.',117,334,710,19)
            self.button('Track Ruben',(117,401,217,42),'track:sky:orin',accent=True)
            if story_finished or 'sky' in character['discovered']:
                self.button('Visit Wind Temple',(353,401,231,42),'flight_travel:orin')
            self.button('Open atlas',(90,627,220,43),'panel:map')
            return
        records=character.get('sky_records',{})
        for i,course in enumerate(COURSES.values()):
            y=237+i*131
            self.panel((90,y,1080,114))
            self.text(course.title,116,y+13,25,INK,True)
            self.text(f'{course.region}   ·   {len(course.gates)} gates',117,y+52,15,MUTED)
            best=records.get(course.key)
            mark='sky:'+course.key
            self.text(f'{medal(course,best)}   ·   {best/1000:.2f} s' if best else 'No run recorded',445,y+19,18,GOLD)
            self.text(f'Gold ≤ {course.gold/1000:.1f} s   ·   Silver ≤ {course.silver/1000:.1f} s',445,y+54,13,MUTED)
            self.button('Marked' if selected==mark else 'Mark route',(765,y+34,160,43),'track:'+mark,accent=selected==mark)
            self.button('Travel to launch',(942,y+34,201,43),'flight_travel:'+course.key)
        self.button('Back to atlas',(90,658,221,42),'panel:map')
    def settings_page(self,g):
        from engine.renderer import QUALITY_PRESETS,QUALITY_DESCRIPTIONS,quality_key
        from engine.game import SHAKE_LABELS
        st=g.settings;self.title('Instellingen','Beeld, geluid & besturing','Wijzigingen worden direct opgeslagen. Klik op een toets om deze opnieuw toe te wijzen.')
        self.text('GELUID & CAMERA',90,224,14,GOLD)
        self.text(f'Volume   {int(st["volume"]*100)}%',90,256,19)
        self.button('−',(335,250,46,36),'volume:-');self.button('+',(391,250,46,36),'volume:+')
        self.text(f'Muisgevoeligheid   {st["sensitivity"]:.3f}',90,304,19)
        self.button('−',(385,298,46,36),'sensitivity:-');self.button('+',(441,298,46,36),'sensitivity:+')
        shake_label=SHAKE_LABELS.get(st.get('shake','subtle'),'Subtiel')
        self.text('Schermtrilling',90,352,19)
        self.button(shake_label,(305,346,182,36),'shake')
        self.text('SCHERM & RESOLUTIE',90,408,14,GOLD)
        res=st.get('resolution',[1280,800])
        self.button(f'Venster  ·  {res[0]}×{res[1]}',(90,434,250,40),'resolution')
        self.button('Volledig scherm' if st.get('fullscreen') else 'Venstermodus',(352,434,188,40),'fullscreen',accent=bool(st.get('fullscreen')))
        level=quality_key(st['quality']);preset=QUALITY_PRESETS[level]
        self.text('GRAFISCHE KWALITEIT · klik om te wisselen',90,496,14,GOLD)
        self.button(f'{preset["label"]}   ·   {int(preset["scale"]*100)}% 3D-schaal',(90,522,450,44),'quality',accent=True)
        self.wrap(QUALITY_DESCRIPTIONS[level]+(f'  Nu {g.fps:.0f} FPS.' if g.fps>1 else '')+' Druk F3 voor de FPS-teller.',90,578,455,15)
        self.text('BESTURING · '+('Druk een toets…' if g.rebinding else 'klik om te wijzigen'),632,224,14,GOLD)
        for i,(action,key) in enumerate(st['controls'].items()):
            col,row=divmod(i,10);x=632+col*278;y=260+row*41
            self.text(action.replace('_',' ').title(),x,y+6,15,MUTED)
            self.button('…' if g.rebinding==action else key_labels(st['controls'],action),(x+111,y,143,33),'bind:'+action)
