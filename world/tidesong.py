"""Moonwake's place in the campaign, from Reijer's table to Nahl's listening stone."""
from math import hypot
from world import crossing
from world.moonwake import MOONCALF

TITLE='Moonwake · Het getijdenlied'
SHELL=(30.,1.)
STONE=(5.,-142.)
INVITED='moonwake_sena'
ANSWERED='moonwake_haven'
SONG='moonwake_lied'
TOWERS=(
    ('De zoutlantaarn','Reijer','Die eerste lamp draaide vroeger met de schepen mee. Nu wijst ze alleen naar de moeder.'),
    ('Het verdronken koor','Ruben','Hoor je die hoge noot onder de hare? Er roept nog iemand.'),
    ('De sterrenkroon','Reijer','Daar is haar jong. Laat de laatste toren los. Geef ze de tijd om elkaar te vinden.'),
)


def stage(c):
    lore=c.get('lore',())
    if SONG in lore:return 'done'
    if INVITED not in lore:return 'meet'
    if MOONCALF not in lore:return 'sail'
    return 'report' if ANSWERED in lore else 'answer'


def active(c):
    return stage(c) not in ('meet','done')


def merge(known,local):
    """Carry the completed conversations alongside the pilot's existing record."""
    lore=local.get('lore')
    if not isinstance(lore,list) or INVITED not in lore:return
    for mark in (INVITED,ANSWERED,SONG):
        if mark not in lore:break
        if mark!=INVITED and MOONCALF not in known['lore']:break
        if mark not in known['lore']:known['lore'].append(mark)


def stone_ready(c,quest):
    return stage(c)=='done' and not quest['finished'] and len(quest['seals'])==3


def sena_position(c):
    n=next(n for n in crossing.cast(c) if n['id']=='sena')
    return n['x'],n['z']


def destination(c,quest):
    current=stage(c)
    if current in ('meet','report'):return sena_position(c)
    return STONE if stone_ready(c,quest) else SHELL


def instruction(c,quest):
    if stone_ready(c,quest):return 'Breng het getijdenlied naar de luistersteen vóór de noordelijke kloof.'
    return {'meet':'Vraag Reijer in Haven naar de stem in de rivier.',
            'sail':'Volg de oever naar de maanschelp en vlieg de herinnering in.',
            'answer':'Laat het jong bij de maanschelp zijn moeder roepen.',
            'report':'Vertel Reijer wie er vanaf de overkant antwoordde.',
            'done':'Het getijdenlied leeft in Haven. Bij de maanschelp kun je het opnieuw horen.'}[stage(c)]


def near(p,pos,r=4.2):
    return hypot(p['x']-pos[0],p['z']-pos[1])<r


def contact(p,quest,explicit=False):
    if p['hp']<=0 or p.get('gliding') or p.get('sky_run') or p.get('ferry_trip'):return None
    c=p['character'];now=stage(c)
    if near(p,STONE) and stone_ready(c,quest):return 'rift'
    if near(p,SHELL):
        return {'meet':'lead','sail':'sail','answer':'answer','report':'revisit','done':'revisit'}[now]
    if near(p,sena_position(c)) and (explicit or p.get('tide_focus') or (
            'frost' in quest['seals'] and not quest['finished'] and not p.get('ferry_focus'))):
        if now=='meet':return 'invite'
        if now=='report':return 'report'
    return None


def pages(node,c,quest):
    freed=MOONCALF in c['lore']
    if node=='invite':
        shore=crossing.ending(c)
        start={'names':'Gisteravond dreef een van Naoufals naamlichtjes tegen de stroom in. Ik ben er een eindje naast blijven lopen.',
               'watch':'Naoufal hoorde tijdens zijn nachtdienst iets onder de kiel. Hij zette de riemen stil. Het zong door.'}.get(shore,
               'Leg je vingers eens op mijn kopje. Voel je hoe het trilt? Vroeger klonk dat geluid als de mist zo dik was dat je de veerbel niet meer zag.')
        if freed:
            return (start,'Kijk naar het kleintje bij je schouder. Jij hebt zijn moeder al bevrijd. Maar toen jij uit de herinnering stapte, bleef haar laatste noot aan de andere kant hangen.',
                    'Bij de oude aanlegplaats staat een maanschelp op een koperen voet. Neem het jong erheen. Ik wil weten of zijn moeder ons hier kan horen.')
        past=('Sinds je de echo van Mirrorwater hebt hersteld, klinkt er weer één heldere noot door het glas.' if 'frost' in quest['seals']
              else 'Op zee stonden drie lantarens. Schippers volgden ze en de maanwalvis zong hen veilig naar de wal.')
        return (start,past+' Toen Nahl het verdriet in zijn kruik sloot, bleven de torens haar antwoord herhalen. Niemand hoorde het jong dat terugriep.',
                'Aan de oever staat een maanschelp. Raak haar aan. Vlieg in die herinnering langs de drie torens en geef de moeder haar eigen stem terug.')
    if node=='report':
        end=('Toen jij Nahl zijn naam teruggaf, vroeg hij wie hier nog naar hem om zou kijken. Morgen neem ik hem mee naar de oever. Hij moet dit zelf horen.'
             if quest['finished'] else 'Nahl kent dit lied. Hij floot het terwijl hij de lantarens aanstak. Herstel de drie heiligdommen. Zing het daarna bij de witte luistersteen, vlak voor zijn kloof.')
        return ('Het glas stond hier nog te trillen toen je de hoek om kwam. Eerst die diepe toon. Toen een hoge die er dwars doorheen piepte. Dat was het jong, hè?',end)
    return {
        'lead':('In het parelmoer trilt een lage toon. Op de koperen voet staat: “Voor wie in de mist op antwoord wacht.” Het merkteken van Reijers vader staat eronder.',),
        'sail':('Als je je hand tegen de schelp houdt, verdwijnt het geluid van de kade. In de verte branden drie stormlichten. Tussen de golven beweegt een rug zo groot als een eiland.',),
        'answer':('Het jong cirkelt rond de schelp en stoot een kort, hoog geluid uit. Er valt een stilte. Leg je hand op het parelmoer en geef de roep door aan de rivier.',),
        'revisit':('In de schelp hoor je twee stemmen. Aan de buitenkant voel je de lage trilling van de moeder. Dichter bij de opening trilt de stem van het jong.',),
        'rift':('Drie echo’s hangen boven de kloof. Bij de witte luistersteen herken je het ritme waarmee de moeder haar jong antwoordde. Nahl staat aan de andere kant te luisteren.',),
    }[node]


def visit(sim,p,explicit=False):
    node=contact(p,sim.quest,explicit)
    if not node:return False
    c=p['character']
    p['tide_node']=node
    speaker='sena' if node in ('invite','report') else ('stone' if node=='rift' else 'shell')
    sim.emit('tide_dialogue',player=p['id'],node=node,speaker=speaker,lines=pages(node,c,sim.quest))
    return True


def respond(sim,p,node,answer):
    if not node or node!=p.get('tide_node') or contact(p,sim.quest,True)!=node:
        p['tide_node']=None
        sim.emit('tide_cancel',player=p['id'])
        return
    c=p['character']
    if answer=='sail' and node in ('sail','answer','revisit'):
        p['tide_node']=None
        sim.start_moon_flight(p)
        return
    if answer!='continue':return
    p['tide_node']=None
    if node=='rift':
        sim.free_nahl(p,through_song=True)
        return
    if node=='invite':
        c['lore'].append(INVITED)
        sim.quest['started']=True
    elif node=='report':c['lore'].append(SONG)
    elif node=='answer':c['lore'].append(ANSWERED)
    elif node=='sail':
        sim.start_moon_flight(p)
        return
    p.update(tide_focus=node!='report',ferry_focus=False,message_time=0.)
    sim.emit('tide_response',player=p['id'],node=node)
