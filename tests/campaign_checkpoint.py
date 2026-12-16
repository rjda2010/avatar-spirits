"""Seed the earlier chapters in a playthrough's isolated, newly created save."""
from world import beacon, lanterns, story, tidesong
from world.moonwake import MOONCALF


def save_checkpoint(game, chapter, legacy=False):
    """Return to the menu with the requested chapter ready for normal play."""
    assert chapter in ('crossing', 'moonwake', 'gardens')
    hero = game.current()['character']
    quest = game.sim.quest
    quest.update(started=True, seals=['grove'])
    hero.update(milestones=['reijer'], lantern_trail=lanterns.COMPLETE,
                side_active=True, side_done=True)
    if chapter != 'crossing':
        quest['seals'].append('frost')
        hero.update(crossing={'stage': 'done', 'ending': 'watch'}, mistbaken=beacon.DONE)
    if chapter == 'gardens':
        hero['lore'].extend((tidesong.INVITED, MOONCALF, tidesong.ANSWERED, tidesong.SONG))
    if legacy:
        # A pre-campaign save with a liberated Nahl and a previous solo flight.
        quest.pop('campaign', None)
        quest.update(finished=True, seals=['grove', 'frost', 'ember'])
        if chapter == 'moonwake':
            hero['lore'].append(MOONCALF)
            hero['moonwake_best'] = 1330
    assert story.current(game.sim.snapshot(), hero) == chapter
    game.action('leave')
    assert game.state == 'menu' and game.menu_chapter == chapter
