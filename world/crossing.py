"""The last ferry of Lantern Haven. Progress belongs to the current bender."""
import math

from world.terrain import NPCS, height

TITLE = 'De laatste overtocht'
BY_ID = {npc['id']: npc for npc in NPCS}
WRECK = (30., 23.)
LANDING = (30.5, 11.)
FAR_BANK = (42., 11.)
WIND_POST = (18., 32.)
DECISION = (28., 12.)
RIDE_TIME = 5.6
SIGNAL = ('low', 'low', 'high')
EVIDENCE = ('lift', 'count', 'glass')
OBSERVATIONS = {
    'closed':'Naoufals koperen spijker steekt nog boven het hout uit. Aan deze kant van de bank zie je alleen oude verf.',
    'lift':'De spijker geeft mee. Onder het achterdek zie je een rij inkepingen. Iets blauws rolt tegen de rand.',
    'count':'Je telt zes rechte kerven en één scheve. Zeven passagiers. Iemand hield nog bij wie er aan boord kwam toen de boot al bewoog.',
    'glass':'Een blauwe knikker. In het glas hangt een piepklein luchtbelletje. Het groene koord eromheen herken je van Rubens windwijzers.',
}
STAGES = ('sena', 'taro', 'wreck', 'orin', 'signal', 'choice', 'home', 'done')
ENDINGS = ('names', 'watch')
NAMES = {'sena':'Reijer', 'taro':'Naoufal', 'orin':'Ruben', 'relic':'De roeibank', 'bell':'De veerbel'}
ROLES = {'sena':'Hoeder van Lantern Haven', 'taro':'Scheepstimmerman', 'orin':'Archivaris van de wind',
         'relic':'Onder het achterdek', 'bell':'De westelijke steiger'}
CHAPTERS = ('Het veerboek', 'De timmerman', 'Het wrak', 'De windpost', 'Het antwoord', 'Aan de kade', 'Weer thuis', 'Na de overtocht')
CLUES = (
    'Praat met Reijer bij de lantaarns in Haven.',
    'Vraag Naoufal bij de werkplaats naar de laatste veerboot.',
    'Onderzoek de roeibank in het wrak aan de rivier.',
    'Breng de blauwe knikker naar Ruben bij de windpost.',
    'Speel Mira’s sein op de veerbel aan de weststeiger.',
    'Spreek Reijer aan. Hij en Naoufal wachten bij de veerbel.',
    'Loop terug naar Naoufal in Haven voor de laatste bladzijde.',
    'Keer terug naar de weststeiger om de kade te bezoeken.',
)
ENTRIES = (
    'Reijers vader schreef dat de laatste boot leeg was. Nu vraagt Reijer me die regel te controleren.',
    'Mira, Naoufals zus, kerfde voor elke passagier een streepje in de roeibank.',
    'Onder de bank vond ik zeven kleine kerven en een blauwe knikker met een belletje lucht erin.',
    'Ruben was een van de zes kinderen op de oever. De zevende was Naoufal. Twee lage slagen en een hoge betekenden dat iedereen aan boord was.',
    'Op Mira’s sein gaf de rivier één slag terug. Naoufal herkende het antwoord waar hij als kind op wachtte.',
)
PAGES = {
    'sena': (
        ('sena','Dit veerboek was van mijn vader. Kijk eens naar deze regel. Alle andere letters lopen uit in de regen. Alleen het woord ‘leeg’ staat er nog haarscherp.'),
        ('sena','Hij heeft het de volgende ochtend ingevuld. Naoufal en ik waren allebei acht. Naoufal vroeg of zijn zus nog iemand aan boord had. Mijn vader kon hem niet aankijken.'),
        ('sena','Hij repareert de boten hier iets verderop. Wil jij hem vragen waar Mira de passagiers telde? Van mij neemt hij dat boek niet aan.'),
    ),
    'taro': (
        ('taro','Mira kon amper tot drie tellen zonder dat iemand haar onderbrak. Dus maakte ze voor elke passagier een kerf. Daar. Onder de roeibank, waar het hout zacht is.'),
        ('taro','Het wrak ligt stroomop aan deze oever. Let op je mouw bij de koperen spijker. Ik haal de mijne er iedere winter aan open.'),
        ('taro','Of ik er zelf onder gekeken heb? Nee. Stel je voor dat er echt geen enkele kerf zit.'),
    ),
    'orin': (
        ('orin','Die knikker was van mij. Bij de overstroming stond ik hier met vijf andere kinderen. Ik was de oudste. Mira duwde de kleintjes een voor een mijn kant op. Mijn handen zaten vol.'),
        ('orin','Toen stak er nog een handje onder haar jas uit. Naoufal. Hij had mijn knikker zo stevig vast dat er een rondje in zijn handpalm stond.'),
        ('orin','Twee lage slagen, één hoge. Dat was hun spelletje voor ‘iedereen aan boord’. Vanaf de oever moest hij één keer antwoorden. Die nacht kreeg hij geen geluid uit de natte bel.'),
        ('orin','De bel hangt weer bij de weststeiger. Probeer hun sein eens. Ik zou graag weten of het water nog antwoord geeft.'),
    ),
    'choice': (
        ('taro','Dat laatste geluid kwam van de overkant. Ik sta hier al sinds mijn twaalfde planken te zagen. Al die tijd kon ik naar de overkant kijken.'),
        ('sena','Mira zette jullie af en roeide terug. Mijn vader had de lamp al gedoofd. Ik stond naast hem en hoorde haar riemen nog één keer in het donker. Daarna schreef hij ‘leeg’ op.'),
        ('taro','Geef me je pen, Reijer. Zeven mensen kwamen thuis met die boot. Dat moet erin, ook als de rest pijn doet.'),
        ('sena','Er is nog hout voor één ding. Naoufal wil naamlichtjes maken voor op het water. Ruben wil de nachtveer herstellen, zodat er altijd iemand klaarstaat. Wat maken we?'),
    ),
    'home_names': (
        ('taro','Ik heb Mira’s lampje als eerste gemaakt. De bodem is een beetje scheef. Ze zou zeggen dat het daardoor beter bochten neemt.'),
        ('taro','Hier, haar knikker. Houd hem eens tegen het licht. Vanavond laat ik de kinderen bij de weststeiger zelf de lampjes uitzetten. Jij mag het eerste duwtje geven.'),
    ),
    'home_watch': (
        ('taro','Hoor je het klotsen? Ik heb de riem expres een beetje speling gegeven. Zo kon ik als kind vanuit bed horen dat Mira thuiskwam.'),
        ('taro','Deze veerpenning is voor jou. Als je naar de overkant wilt, stap je bij de steiger op. Terug kan ook. De eerste nachtdienst is van mij.'),
    ),
    'names': (('taro','Kijk, die scheve vooraan. Die van mijn zus kiest alweer haar eigen koers.'),),
    'watch': (('taro','Als je de riem hoort, weet je dat er nog iemand onderweg is. Ik vind dat een prettig geluid.'),),
}


def stage(character):
    return character.get('crossing', {}).get('stage', 'sena')


def ending(character):
    return character.get('crossing', {}).get('ending')


def valid(value):
    if (not isinstance(value, dict) or set(value)-{'stage','clues','ending'}
            or value.get('stage') not in STAGES):
        return False
    clues=value.get('clues',[])
    if (not isinstance(clues,list) or any(c not in EVIDENCE for c in clues) or len(clues)!=len(set(clues))
            or clues and (value['stage']!='wreck' or clues[0]!='lift')):
        return False
    return value.get('ending') in ENDINGS if value['stage'] in ('home', 'done') else value.get('ending') is None


def merge_checkpoint(profile, incoming):
    """Preserve mid-investigation discoveries when revisiting a known room."""
    candidate=incoming.get('crossing')
    if not valid(candidate):return
    older=stage(profile)
    if STAGES.index(candidate['stage'])>STAGES.index(older):
        profile['crossing']={**candidate}
        if 'clues' in candidate:profile['crossing']['clues']=list(candidate['clues'])
    elif older==candidate['stage']=='wreck':
        clues=profile['crossing'].get('clues',[])+candidate.get('clues',[])
        if clues:profile['crossing']['clues']=list(dict.fromkeys(clues))


def cast(character):
    """Show the witnesses where this character last arranged to meet them."""
    current = stage(character)
    moves = {}
    if current == 'orin':
        moves['orin'] = WIND_POST
    if current == 'choice':
        moves = {'sena': DECISION, 'taro': (29.8, 13.9)}
    for npc in NPCS:
        if npc['id'] in moves:
            x, z = moves[npc['id']]
            yield {**npc, 'x': x, 'z': z}
        else:
            yield npc


def point(current):
    if current in ('sena','taro','home'):
        npc = BY_ID['sena' if current == 'sena' else 'taro']
        return npc['x'], npc['z']
    return {'wreck':WRECK, 'orin':WIND_POST, 'signal':LANDING, 'choice':DECISION, 'done':LANDING}[current]


def instructions(character):
    return CLUES[STAGES.index(stage(character))]


def nearby(p, target, radius=4.5):
    return math.hypot(p['x']-target[0], p['z']-target[1]) < radius


def scene_pages(scene, quest, archive, character=None):
    pages = PAGES[scene]
    if scene == 'sena' and quest['finished']:
        opening = ('sena','Sinds jij Nahl zijn naam teruggaf, laten de mensen bloemen achter bij het veerboek. Deze bladzijde sla ik steeds over. Zie jij waarom?')
        pages = (opening, *pages)
    if scene == 'orin' and archive.get('completed'):
        pages = (('orin','In het Archief heb je namen teruggevonden. Deze herken ik zonder een letter te lezen. Mag ik die knikker eens zien?'), *pages)
    if scene in ('home_names','home_watch') and character and 'moonwake_lied' in character.get('lore',()):
        pages+= (('taro','Hoor je de moeder en het jong? Mira hield haar riemen altijd even stil als ze voorbijkwamen. Vanavond doen we dat weer.'),)
    return pages


def visit(sim, p, explicit=False):
    if p['hp'] <= 0 or p['gliding'] or p['sky_run'] or p.get('ferry_trip'):
        return False
    current = stage(p['character'])
    if not explicit and not p.get('ferry_focus') and current != 'done':
        return False
    if current == 'done':
        result = ending(p['character'])
        if result == 'watch' and any(nearby(p, bank, 3.8) for bank in (LANDING,FAR_BANK)):
            east = nearby(p, FAR_BANK, 3.8)
            p.update(ferry_trip={'east':east,'time':0.}, dash=0., vy=0., anim=0., moving=False)
            sim.emit('ferry_sound',player=p['id'],tone='high')
            return True
        if result == 'names' and nearby(p, LANDING, 3.8):
            p['ferry_lights'] = sim.time
            sim.emit('ferry_sound',player=p['id'],tone='high')
            sim.tell(p,'Je zet het eerste lampje neer. Eén voor één kiezen ze de stroom.')
            return True
        return False
    if not nearby(p,point(current)):
        return False
    p['ferry_focus'] = True
    p['tide_focus'] = False
    p['ferry_scene'] = current
    scene = current if current != 'home' else 'home_'+ending(p['character'])
    sim.emit('ferry_scene',player=p['id'],scene=scene)
    return True


def respond(sim, p, scene, answer):
    c = p['character']
    current = stage(c)
    expected = 'home_'+str(ending(c)) if current == 'home' else current
    if (p['hp'] <= 0 or p.get('ferry_scene') != current or scene != expected
            or not nearby(p,point(current))):
        return
    if current == 'wreck':
        state=c['crossing']
        clues=state.get('clues',[])
        if answer in EVIDENCE and answer not in clues and (answer=='lift' or 'lift' in clues):
            state['clues']=[*clues,answer]
            sim.emit('ferry_clue',player=p['id'],clue=answer)
            return
        if answer!='continue' or len(clues)!=len(EVIDENCE):
            return
    elif current == 'signal':
        if answer not in ('low','high'):
            return
        index = p.get('ferry_beats',0)
        sim.emit('ferry_sound',player=p['id'],tone=answer)
        if answer != SIGNAL[index]:
            p['ferry_beats'] = 0
            sim.emit('ferry_miss',player=p['id'])
            return
        p['ferry_beats'] = index+1
        if index+1 < len(SIGNAL):
            return
        sim.emit('ferry_sound',player=p['id'],tone='answer')
    elif current == 'choice':
        if answer not in ENDINGS:
            return
    elif answer != 'continue' or current == 'done':
        return
    following = STAGES[STAGES.index(current)+1]
    state = {'stage':following}
    result = answer if current == 'choice' else ending(c)
    if result:
        state['ending'] = result
    c['crossing'] = state
    p.update(ferry_scene=None,ferry_beats=0,message_time=0.)
    if following == 'done':
        sim.xp(p,160)
        p['ferry_focus'] = False
    sim.emit('ferry_checkpoint',player=p['id'],stage=following)


def boat_position(east, fraction):
    t = min(1.,max(0.,fraction))
    t = t*t*(3.-2.*t)
    if east:
        t = 1.-t
    x = LANDING[0]+1.65+(FAR_BANK[0]-LANDING[0]-3.3)*t
    z = LANDING[1] + 1.90 + 1.1*math.sin(math.pi*t)
    return x, z


def ride(p, dt):
    trip = p.get('ferry_trip')
    if not trip:
        return False
    trip['time'] = min(RIDE_TIME,trip['time']+dt)
    x,z = boat_position(trip['east'],trip['time']/RIDE_TIME)
    p.update(x=x,z=z,y=height(x,z)+.62,yaw=-math.pi/2 if trip['east'] else math.pi/2,vy=0.,moving=False)
    if trip['time'] >= RIDE_TIME:
        p['ferry_east'] = not trip['east']
        p['ferry_trip'] = None
        x,z=LANDING if trip['east'] else FAR_BANK
        p.update(x=x,z=z,y=height(x,z))
    return True
