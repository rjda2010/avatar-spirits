"""Solo arena screens, combat radar and wave goals."""
import math
import pygame
from config import ELEMENTS
from engine.echo_mode import record_key
from player.progression import max_hp
from ui.insignia import ELEMENT_NAMES, stamp
from ui.moonwake import washes, primary, spaced, GOLD, PAPER, MINT, PALE
from world.echo import CENTER, RADIUS, POOL_RADIUS, BOSS_ID, ECLIPSE_RADIUS

NIGHT = (9, 20, 33)
CORAL = (255, 139, 110)
ICE = (111,201,255)
DIFFICULTY = {'story':'Verhaal', 'normal':'Normaal', 'expert':'Expert'}


def clock(seconds):
    return f'{int(seconds)//60}:{int(seconds)%60:02d}'


def seal(s, x, y, radius, pigment=GOLD):
    # The fractured eclipse seen above the court.
    box = pygame.Rect(x-radius,y-radius,2*radius,2*radius)
    for i in range(8):
        a = i*math.pi/4
        pygame.draw.arc(s, pigment, box, a+.06, a+.72, max(2, radius//7))
    pygame.draw.circle(s, pigment, (x,y), round(radius*.58))
    pygame.draw.circle(s, NIGHT, (x+radius//5,y-radius//7), round(radius*.5))


def entry(ui):
    r = pygame.Rect(935, 55, 279, 76)
    hover = r.collidepoint(ui.mouse)
    pygame.draw.rect(ui.surface, (27,46,57,249) if hover else (*NIGHT,234), r, border_radius=5)
    pygame.draw.rect(ui.surface, GOLD if hover else (*GOLD,168), r, 1, border_radius=5)
    seal(ui.surface, r.x+41,r.centery,23)
    spaced(ui, 'SOLOARENA', r.x+83, r.y+11, 12, GOLD)
    ui.text('De Echokring',r.x+82,r.y+30,24,PAPER,True)
    ui.buttons.append((r,'echo_start',True))


def intro(ui,g):
    s, trial = ui.surface, g.sim
    s.blit(washes(ui)[0], (0,0))
    seal(s,90,90,22)
    spaced(ui,'ARENA   /   SOLO',130,80,15,GOLD,3)
    ui.text('De Echokring',65,133,58,PAPER,True)
    ui.text('Vier golven. Eén leven.',70,226,25,GOLD,True)
    ui.wrap('Versla de geesten en kies tussen de golven een kracht. In de laatste ronde wacht Aren, de Echowachter.',71,272,415,19,PAPER,1.42)
    spaced(ui,'KIES JE ELEMENT',71,372,13,PALE,2)
    for index,(el,item) in enumerate(ELEMENTS.items()):
        r = pygame.Rect(70+index*108,402,98,97)
        chosen = el == trial.element
        hot = r.collidepoint(ui.mouse)
        color = item['color']
        pygame.draw.rect(s,(31,53,61,237) if hot or chosen else (*NIGHT,200),r,border_radius=5)
        pygame.draw.rect(s,color if hot or chosen else (*PALE,100),r,2 if chosen else 1,border_radius=5)
        stamp(s,el,(r.centerx,r.y+36),38,color)
        ui.text(str(index+1),r.x+8,r.y+6,12,PALE)
        ui.text(ELEMENT_NAMES[el],r.centerx,r.y+64,17,PAPER if chosen else PALE,center=True)
        ui.buttons.append((r,'echo_element:'+el,True))
    ui.wrap(ELEMENTS[trial.element]['description'],71,517,418,17,PAPER,1.35)
    record = g.echo_scores.get(record_key(trial))
    label = f'Record   {record[0]} pt   ·   {clock(record[1]/1000)}' if record else 'Nog geen overwinning'
    ui.button(DIFFICULTY[trial.difficulty]+'   ›',(70,583,144,38),'echo_difficulty')
    ui.fitted(label,234,594,270,16,GOLD)
    primary(ui,(70,645,289,54),'Betreed de kring   ·   Enter','echo_begin')
    ui.button('Terug',(374,645,118,54),'echo_exit')
    ui.text('Je personages en verhaal blijven ongewijzigd.',71,729,15,PALE)


def choices(ui,g):
    trial = g.sim
    ui.overlay()
    ui.text(f'GOLF  {trial.wave}   /   4     ·     {trial.score} PT',640,135,16,GOLD,center=True)
    ui.text('Kies een kracht',640,174,46,PAPER,True,True)
    ui.text('Je keuze geldt tot het einde van deze poging. Krachten stapelen.',640,246,19,PALE,center=True)
    icons = ('offense','mobility','defense')
    for i,(label,desc) in enumerate(trial.boons):
        r = pygame.Rect(131+i*345,311,328,286)
        hot = r.collidepoint(ui.mouse)
        color = (CORAL,MINT,GOLD)[i]
        pygame.draw.rect(ui.surface,(29,50,59,252) if hot else (*NIGHT,240),r,border_radius=6)
        pygame.draw.rect(ui.surface,color if hot else (*color,153),r,2 if hot else 1,border_radius=6)
        x = r.centerx
        pygame.draw.circle(ui.surface,(*color,100),(x,378),39,1)
        stamp(ui.surface,icons[i],(x,378),42,color)
        ui.text(label,x,431,26,PAPER,True,True)
        ui.fitted(desc,x,483,303,18,color,center=True)
        count = trial.taken.count(label)
        ui.text(f'{i+1}    Kiezen' + (f'   ·   al {count}×' if count else ''),x,548,16,PAPER,center=True)
        ui.buttons.append((r,'echo_pick:'+str(i),True))
    p = g.current()
    ui.text(f'Leven   {math.ceil(p["hp"])} / {max_hp(p["character"])}     ·     Energie wordt aangevuld',
            640,642,18,PALE,center=True)
    ui.button('Stoppen',(567,706,146,40),'echo_exit')


def summary(ui,g):
    trial = g.sim
    paused, won = g.panel=='echo_pause', trial.phase=='won'
    ui.overlay()
    ui.panel((344,104,592,596),246)
    seal(ui.surface,640,173,32)
    title = 'Pauze' if paused else ('De kring is vrij' if won else 'De kring is gebroken')
    ui.text(title,640,223,40,PAPER,True,True)
    ui.text(f'{ELEMENT_NAMES[trial.element]}   ·   {DIFFICULTY[trial.difficulty]}   ·   Golf {trial.wave} van 4',
            640,289,18,PALE,center=True)
    ui.line(412,338,456)
    ui.text(str(trial.score)+' pt',640,352,37,GOLD,True,True)
    ui.text(f'{trial.kills} geesten verslagen     /     {clock(trial.elapsed)}',640,415,19,PAPER,center=True)
    if won and g.echo_best:
        subtitle = 'Nieuw persoonlijk record'
    elif trial.taken:
        subtitle = '   ·   '.join(trial.taken)
    else:
        subtitle = 'De groene cirkel herstelt je leven en energie.'
    ui.fitted(subtitle,640,460,526,17,MINT,center=True)
    primary(ui,(436,517,408,52),'Verder spelen' if paused else 'Opnieuw   ·   Enter',
            'echo_resume' if paused else 'echo_retry')
    ui.button('Kies element',(436,588,197,47),'echo_select')
    ui.button('Hoofdmenu',(647,588,197,47),'echo_exit')


def draw(ui,g,snap,p):
    if g.panel=='echo_intro':
        intro(ui,g)
    elif g.panel=='echo_choice':
        choices(ui,g)
    elif g.panel:
        summary(ui,g)
    elif not g.hide_hud:
        ui.hud(g,snap,p,None)


def hit_labels(ui,g):
    # Keep only recent hits in a crowded area. Leave the shield instructions clear.
    labels = []
    for n in reversed(g.effects.numbers):
        pos = g.camera.project(n['x'],n['y'],n['z'],ui.w,ui.h)
        if not pos:
            continue
        x,y = pos
        if abs(x-640)<60:
            x += 74
        for line in range(3):
            if all(abs(x-lx)>=102 or abs(y-ly)>=29 for lx,ly in labels):
                if 8<y<642 and (y>205 or x<345 or x>935):
                    ui.caption(n['text'],x,y,18,n['color'])
                    labels.append((x,y))
                break
            y -= 29


def hud(ui,g,s,p):
    trial = g.sim
    live = [e for e in s['enemies'] if e['hp']>0]
    boss = next((e for e in live if e['id']==BOSS_ID),None)
    ui.panel((446,22,388,83),212)
    label = f'GOLF  {trial.wave} / 4     ·     {len(live)} OVER'
    if trial.eclipse:
        label = f"ECLIPS    ·    SCHILD    ·    {trial.eclipse['time']:.1f} s"
    ui.text(label,640,32,14,GOLD,center=True)
    ui.text(trial.wave_name,640,54,23,PAPER,True,True)
    if boss:
        ui.bar(469,89,342,6,boss['hp']/boss['max_hp'],CORAL)
    ui.panel((26,128,306,50),205)
    ui.text(f'{trial.score} pt',44,141,19,GOLD,True)
    ui.text(clock(trial.elapsed),310,141,19,PAPER,right=True)
    # Camera-relative radar with the fighter always pointing up when aiming forward.
    surface = ui.surface
    cx,cy,r = 1163,112,81
    pygame.draw.circle(surface,(*NIGHT,211),(cx,cy),r)
    pygame.draw.circle(surface,(*GOLD,167),(cx,cy),r,1)
    sn,cs = math.sin(g.camera.yaw),math.cos(g.camera.yaw)
    def project(x,z):
        dx,dz = (x-CENTER[0])*(r-8)/RADIUS, (z-CENTER[1])*(r-8)/RADIUS
        return round(cx-cs*dx+sn*dz),round(cy-sn*dx-cs*dz)
    for e in live:
        xy = project(e['x'],e['z'])
        pygame.draw.circle(surface,CORAL,xy,6 if e is boss else 4)
        if g.focus_id==e['id']:
            pygame.draw.circle(surface,GOLD,xy,9,1)
    if trial.eclipse:
        rune = trial.eclipse
        x,z = rune['x'],rune['z']
        pygame.draw.circle(surface,ICE,project(x,z),round(ECLIPSE_RADIUS*(r-8)/RADIUS),3)
        ui.panel((403,116,474,80),237)
        ui.text('Breek het schild in de blauwe cirkel',640,124,21,ICE,True,True)
        ui.text('Blijf er even staan voordat de eclips toeslaat.',640,155,15,PAPER,center=True)
        ui.bar(425,181,430,5,rune['hold'],ICE)
    if trial.pool and not trial.eclipse:
        x,z,charge = trial.pool
        pygame.draw.circle(surface,MINT,project(x,z),round(POOL_RADIUS*(r-8)/RADIUS),2)
        ui.panel((959,211,291,76),200)
        ui.text('Groene cirkel',978,220,17,MINT,True)
        ui.text(f'{math.hypot(x-p["x"],z-p["z"]):.0f} m',1227,221,15,MINT,right=True)
        ui.text('Blijf er 1,5 s voor herstel en 150 pt',978,245,15,PAPER)
        ui.bar(978,270,250,4,charge,MINT)
    x,y = project(p['x'],p['z'])
    pygame.draw.polygon(surface,PAPER,[(x,y-8),(x+6,y+6),(x,y+3),(x-6,y+6)])
    if p['shield']>0:
        ui.caption(f'Schild   {p["shield"]:.1f} s',179,190,16,MINT)
    if trial.taken:
        for i,(name,_) in enumerate(trial.boons):
            count = trial.taken.count(name)
            if count:
                ui.caption(f'{name}   ×{count}',1145,683+31*i,15,GOLD)
    if g.settings['control_hints']:
        keys = g.settings['controls']
        ui.panel((26,660,321,112),202)
        ui.fitted(keys['focus'].upper()+'   Richt op een geest',43,675,284,16,PAPER)
        ui.fitted(keys['block'].upper()+'   Blokkeer     ·     Esc   Pauze',43,706,284,15,PAPER)
        ui.fitted('Rechtermuisknop   Rondkijken',43,738,284,14,PALE)
