"""Play the story in order, keeping quest flags under the campaign's control."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from player import progression as saves
from world import beacon, crossing, flight, gardens, lanterns, starfall, story, tidesong
from world.archive import KEEPER_ID
from world.campaign import Campaign
from world.objectives import LANDMARK_BY_ID, NPC_BY_ID, objectives
from world.terrain import ARCHIVE_ARENA, ARCHIVE_BELLS, ARCHIVE_CACHE, floor_height


class CampaignStoryTests(unittest.TestCase):
    def setUp(self):
        self.sim = Campaign()
        self.player = self.sim.add_player('local', saves.new_character('Fien', 'water'))

    @property
    def hero(self):
        return self.player['character']

    def command(self, action, **data):
        self.sim.command('local', {'type': action, **data})

    def move(self, point):
        x, z = (point['x'], point['z']) if isinstance(point, dict) else point
        self.player.update(x=x, z=z, y=floor_height(x, z), vy=0.)

    def use(self, point):
        self.move(point)
        self.command('interact')

    def chapter(self, expected):
        state = self.sim.snapshot()
        self.assertEqual(story.current(state, self.hero), expected)
        choices = objectives(state, self.hero)
        self.assertEqual(choices['story'].title, story.TITLES[expected])
        self.assertIsNotNone(choices['story'].position)
        route = (*story.ORDER, 'done')
        unlocked = tuple(k for k in route if story.unlocked(state, self.hero, k))
        self.assertEqual(unlocked, route[:route.index(expected) + 1])

    def reload_game(self, expected):
        with tempfile.TemporaryDirectory() as folder, patch.object(saves, 'SAVE_DIR', Path(folder)):
            saves.save_world(self.sim.persistent())
            saves.save_profile(self.hero)
            self.sim = Campaign(saves.load_world())
            self.player = self.sim.add_player('local', saves.load_profile())
        self.chapter(expected)

    def test_early_interactions_cannot_skip_the_story(self):
        self.chapter('reijer')
        for point in (lanterns.START, NPC_BY_ID['taro'], LANDMARK_BY_ID['cave'],
                      NPC_BY_ID['orin'], starfall.DESK, story.FINALE):
            self.use(point)
        self.command('echo_finish')
        self.assertFalse(self.player.get('echo_active'))
        self.assertNotIn('echo_aren', self.hero['lore'])
        self.assertEqual(lanterns.progress(self.hero), 0)
        self.assertFalse(self.hero['side_active'])
        self.assertNotIn('cave_secret', self.hero['lore'])
        self.assertFalse(flight.has_glider(self.hero))
        self.assertEqual(starfall.stage(self.hero), 0)
        self.move(NPC_BY_ID['sena'])
        self.command('ferry_visit')
        self.command('ferry_reply', scene='sena', answer='continue')
        self.command('tide_visit')
        self.command('tide_reply', node='invite', answer='continue')
        self.assertEqual(crossing.stage(self.hero), 'sena')
        self.assertEqual(tidesong.stage(self.hero), 'meet')
        self.chapter('reijer')

    def test_partial_legacy_save_resumes_missing_steps_without_repeating_rewards(self):
        self.sim.quest['started'] = True
        self.hero.update(side_active=True, side_done=True, gardens=6, sluices=7)
        self.reload_game('lanterns')
        for post in lanterns.POSTS:
            goal = objectives(self.sim.snapshot(), self.hero)['story']
            self.assertEqual(goal.position, (post['x'], post['z']))
            self.use(post)
        self.shrine('grove')
        self.chapter('crossing')
        self.assertEqual(self.hero['inventory']['tonic'], 3)
        self.assertTrue(story.done(self.sim.snapshot(), self.hero, 'gardens'))
        self.assertNotIn('gardens', objectives(self.sim.snapshot(), self.hero))
        self.assertNotIn('frost', self.sim.enemies)

    def test_party_shares_guardian_but_each_player_must_unlock_the_shrine(self):
        self.use(NPC_BY_ID['sena'])
        self.assertFalse(any(key in self.sim.enemies for key in ('grove', 'frost', 'ember', 'rift')))
        other = saves.new_character('Fleur', 'earth')
        other['lantern_trail'] = lanterns.COMPLETE
        self.sim.add_player('companion', other)
        self.assertIn('grove', self.sim.enemies)
        self.defeat('grove')
        self.use(LANDMARK_BY_ID['grove'])
        self.sim.step(1/30)
        self.assertNotIn('grove', self.sim.quest['seals'])
        self.assertNotIn('grove', self.hero['discovered'])
        self.chapter('lanterns')
        self.sim.players['companion'].update(x=self.player['x'], z=self.player['z'])
        self.sim.command('companion', {'type':'interact'})
        self.assertIn('grove', self.sim.quest['seals'])
        self.chapter('lanterns')
        self.assertEqual(self.sim.chapter(self.sim.players['companion']), 'taro')

    def test_past_discovery_and_flight_records_do_not_unlock_future_travel(self):
        self.hero['discovered'].extend(['sky', 'cave'])
        self.hero['lore'].append(flight.GLIDER)
        self.hero['sky_records'] = {'marsh': 30_000}
        choices = objectives(self.sim.snapshot(), self.hero)
        self.assertFalse({'waypoint:sky', 'waypoint:cave', 'sky:marsh', 'moonwake', 'lanterns'} & choices.keys())
        for action, target in [('travel', 'cave'), ('flight_travel', 'marsh'), ('flight_travel', 'orin')]:
            self.command(action, id=target)
            self.assertEqual((self.player['x'], self.player['z']), (0., 2.))

    def defeat(self, enemy_id):
        enemy = self.sim.enemies[enemy_id]
        self.move(enemy)
        self.sim.hurt_enemy(enemy, 9999, self.player, self.hero['element'])
        self.assertEqual(enemy['hp'], 0)

    def shrine(self, key):
        self.chapter(key)
        self.defeat(key)
        self.chapter(key)
        self.use(LANDMARK_BY_ID[key])
        self.assertIn(key, self.sim.quest['seals'])

    def ferry(self, ending):
        self.chapter('crossing')
        answers = {'wreck': (*crossing.EVIDENCE, 'continue'),
                   'signal': crossing.SIGNAL, 'choice': (ending,)}
        for stage in crossing.STAGES[:-1]:
            self.assertEqual(crossing.stage(self.hero), stage)
            self.use(crossing.point(stage))
            self.assertEqual(self.player.get('ferry_scene'), stage)
            for answer in answers.get(stage, ('continue',)):
                scene = 'home_' + ending if stage == 'home' else stage
                self.command('ferry_reply', scene=scene, answer=answer)
        self.assertEqual(crossing.ending(self.hero), ending)

    def tide_dialogue(self, node):
        self.use(tidesong.destination(self.hero, self.sim.quest))
        self.assertEqual(self.player.get('tide_node'), node)
        self.command('tide_reply', node=node, answer='continue')

    def moonwake(self):
        self.chapter('moonwake')
        self.tide_dialogue('invite')
        self.tide_dialogue('sail')
        self.command('moon_skip')
        run = self.sim.moon_runs['local']
        # Skip the distance between towers, keeping the call timing and reward path.
        for _ in range(600):
            if run.phase == 'complete':
                break
            if run.target and run.listening and run.cooldown <= 0:
                run.x, run.y, run.distance = run.target.x, run.target.y, run.target.distance - 40.
                self.command('moon_call')
            self.sim.step(1 / 30)
        self.assertEqual(run.phase, 'complete')
        self.command('moon_leave')
        self.tide_dialogue('answer')
        self.tide_dialogue('report')

    def fly(self, key):
        self.chapter('sky:' + key)
        course = flight.COURSES[key]
        self.use(course.launch)
        self.assertEqual(self.player['sky_run']['course'], key)
        self.sim.time = self.player['sky_run']['ready']
        for x, y, z in course.gates:
            self.player.update(x=x, y=y - 1.2, z=z)
            self.sim.step(1 / 30)
        self.assertIn(key, self.hero['sky_records'])
        self.command('jump')

    def stars(self, altar):
        self.chapter('starfall')
        for point in (starfall.DESK, starfall.DIALS[0], starfall.DIALS[2], starfall.GATES[0]):
            self.use(point)
        for gate in starfall.GATES[1:]:
            self.move(gate)
            self.sim.step(1 / 30)
        self.use(starfall.COURT)
        for index in starfall.FALLS:
            self.move(starfall.PADS[index])
            self.sim.time = self.player['star_until']
            self.sim.step(1 / 30)
        self.use(starfall.ALTARS[altar])
        self.assertEqual(starfall.stage(self.hero), starfall.DONE + altar)

    def archive(self):
        self.chapter('archive')
        self.use(NPC_BY_ID['sena'])
        self.command('travel', id='archive')
        self.sim.step(1 / 30)
        self.assertIn('archive', self.hero['discovered'])
        for bell in ARCHIVE_BELLS:
            self.use(bell)
        self.reload_game('archive')
        self.move(ARCHIVE_ARENA)
        keeper = self.sim.enemies[KEEPER_ID]
        for _ in range(450):
            self.sim.step(1 / 30)
            if not keeper['guarded']:
                self.sim.hurt_enemy(keeper, 9999, self.player, 'water')
            if self.sim.archive.completed:
                break
        self.assertTrue(self.sim.archive.completed)
        self.chapter('archive')
        self.use(ARCHIVE_CACHE)

    def route_to_rift(self, ferry, altar):
        self.chapter('reijer')
        self.use(NPC_BY_ID['sena'])
        self.chapter('lanterns')
        for post in lanterns.POSTS:
            self.use(post)
        self.shrine('grove')
        self.chapter('taro')
        self.use(NPC_BY_ID['taro'])
        self.defeat('spirit0')
        self.use(NPC_BY_ID['taro'])
        self.ferry(ferry)
        self.chapter('beacon')
        self.use(beacon.ORGAN)
        for score in beacon.SCORES:
            for note in score:
                self.use(beacon.BELLS[note])
        self.sim.time += beacon.ARRIVAL
        self.use(beacon.DOCK)
        self.shrine('frost')
        self.moonwake()
        self.reload_game('gardens')
        for _ in range(9):
            _, point = gardens.objective(self.hero, self.sim.day_time)
            self.use(point)
        self.shrine('ember')
        # The song and all seals are ready, but the journey is not yet complete.
        self.assertTrue(tidesong.stone_ready(self.hero, self.sim.quest))
        self.use(tidesong.STONE)
        self.command('tide_visit')
        self.command('tide_reply', node='rift', answer='continue')
        self.assertFalse(self.sim.quest['finished'])
        self.assertNotIn('rift', self.sim.enemies)
        self.chapter('cave')
        self.use(LANDMARK_BY_ID['cave'])
        self.chapter('sky')
        self.use(NPC_BY_ID['orin'])
        self.use(flight.COURSES['marsh'].launch)
        self.assertIsNone(self.player['sky_run'])
        for key in ('haven', 'temple', 'marsh'):
            self.fly(key)
        self.stars(altar)
        self.chapter('rift')

    def test_names_sun_and_combat_also_unlock_the_archive(self):
        self.route_to_rift('names', 0)
        self.defeat('rift')
        self.reload_game('archive')
        self.use(NPC_BY_ID['sena'])
        self.assertTrue(self.sim.archive.started)

    def test_reijer_to_aren_and_epilogue_survive_reload(self):
        self.route_to_rift('watch', 1)
        self.tide_dialogue('rift')
        self.assertEqual(self.sim.quest['ending'], 'tidesong')
        self.archive()
        self.chapter('echo')
        self.use(story.FINALE)
        self.assertTrue(self.player['echo_active'])
        self.command('echo_leave')
        self.assertFalse(self.player.get('echo_active'))
        self.command('echo_finish')
        self.assertNotIn('echo_aren', self.hero['lore'])
        self.reload_game('echo')
        self.use(story.FINALE)
        self.assertTrue(self.player['echo_active'])
        self.command('echo_finish')
        self.assertFalse(self.player.get('echo_active'))
        self.chapter('done')
        self.command('echo_finish')
        self.reload_game('done')
        self.assertEqual(self.hero['lore'].count('echo_aren'), 1)
