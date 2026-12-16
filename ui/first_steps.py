"""Opt-in lessons for existing travellers. Progress follows each local character."""
from config import ELEMENTS

COUNT = 6


def advance(game, p):
    uid = p['character']['uid']
    lessons = game.settings['lessons']
    index = lessons.get(uid, COUNT)
    if index >= COUNT or game.dialogue or p.get('sky_run') or game.hide_hud:
        return
    if game.panel and game.panel != 'journal':
        return
    if (p['moving'], p['sprinting'], p['vy'] > 2., p['anim'] > 0 and p['action']=='light',
            p['anim'] > 0 and p['action']=='heavy', game.panel=='journal')[index]:
        lessons[uid] = index+1
        if game.audio.enabled:
            game.audio.sounds['ui'].play()
        if index+1 == COUNT:
            game.notify('Uitleg voltooid. Volg het gouden hoofdstuk in je dagboek.', 4.)


def draw(game, p):
    if game.panel or game.dialogue or game.hide_hud or p.get('sky_run'):
        return
    c = p['character']
    step = game.settings['lessons'].get(c['uid'], COUNT)
    if step >= COUNT:
        return
    def key(name):
        return game.settings['controls'][name].upper().replace('LEFT ','L-').replace('RIGHT ','R-')
    el = c['element']
    q, special = key('heavy'), key('ability')
    tip = {'water': f'Vertraag met LMB en bevries met {q}.',
           'earth': f'Bouw met {special} een muur en breek hem met {q}.',
           'fire': f'Raak geesten in je vlamgolf met LMB.',
           'air': f'Spring met {special} uit je draaikolk.'}[el]
    move = ' '.join(map(key, ('forward','left','backward','right')))
    title, hint = (
        (move+'   ·   Loop rond', 'Houd de rechtermuisknop vast om te kijken.'),
        (key('sprint')+'   ·   Sprint', 'Houd de toets ingedrukt terwijl je loopt.'),
        (key('jump')+'   ·   Spring', 'Je kunt ook tijdens het sprinten springen.'),
        ('Linkermuisknop   ·   '+ELEMENTS[el]['basic'], key('focus')+' kiest een geest in de buurt als doel.'),
        (q+'   ·   '+ELEMENTS[el]['heavy'], tip),
        (key('journal')+'   ·   Open je dagboek', key('map')+' opent de kaart. Praat met '+key('interact')+'.')
    )[step]
    ui = game.ui
    color = ELEMENTS[el]['color']
    ui.panel((26,366,350,98),243)
    ui.text(f'EERSTE STAPPEN    {step+1} / {COUNT}',42,375,13,color)
    if 'f1' not in game.settings['controls'].values():
        ui.text('F1   Sluiten',289,375,13,(183,197,186))
    for label,y,size in ((title,394,18),(hint,421,15)):
        while size>11 and ui.font(size).size(label)[0]>322:
            size-=1
        ui.text(label,42,y,size)
    ui.bar(42,451,318,3,(step+1)/COUNT,color)
