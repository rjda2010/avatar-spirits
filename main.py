#!/usr/bin/env python3
"""Run the game, validate the bundled application, or host a dedicated room."""
import argparse
import logging
import sys

from config import DATA_ROOT, ROOT, VERSION


def check_package():
    """Exercise native modules, core gameplay and assets without opening a display."""
    import glcontext
    import moderngl
    import numpy as np
    import pygame
    from PIL import Image
    from engine.game import Game
    from player.progression import new_character
    from world.campaign import Campaign
    from world.story import current

    if not (glcontext.default_backend() and moderngl.create_context and pygame.display and Game):
        raise RuntimeError('Missing graphics backend')
    assets = ROOT / 'assets'
    with np.load(assets / 'models' / 'bender_head.npz') as mesh:
        if not (mesh['head'].size and mesh['hair'].size):
            raise RuntimeError('Missing head geometry')
    with np.load(assets / 'textures' / 'afternoon_sky.npz') as sky:
        if not sky['radiance'].size:
            raise RuntimeError('Missing sky data')
    textures = assets / 'textures'
    pictures = [*textures.glob('*.png'), *textures.glob('*.jpg')]
    if len(pictures) < 19 or not (textures / 'lantern_haven.png').is_file():
        raise RuntimeError('Missing textures')
    for path in pictures:
        with Image.open(path) as image:
            image.verify()
    game = Campaign()
    player = game.add_player('test', new_character('Controle', 'water'))
    game.step(1/30)
    if current(game.snapshot(), player['character']) != 'reijer':
        raise RuntimeError('Invalid story start')
    if sys.stdout:
        print(f'Avatar Spirits {VERSION} · package OK · {len(pictures)} textures')


def main():
    parser = argparse.ArgumentParser(description='Avatar · Spirits of the Four Nations')
    parser.add_argument('--server', action='store_true', help='Start a dedicated room server')
    parser.add_argument('--port', type=int, default=47652)
    parser.add_argument('--advertise')
    parser.add_argument('--characters', action='store_true', help='Open the character roster on launch')
    parser.add_argument('--smoke', action='store_true', help='Render a short non-saving smoke run')
    parser.add_argument('--check-package', action='store_true', help='Test the package without a display')
    # Old launcher flags now resume the same campaign without skipping chapters.
    parser.add_argument('--gardens', '--moonwake', '--echo', dest='resume', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--quality', choices=('ultra', 'high', 'medium', 'low', 'minimal'),
                        help='Graphics preset; minimal is for very weak PCs')
    args = parser.parse_args()
    if args.check_package:
        check_package()
        return
    save_dir = DATA_ROOT / 'saves'
    save_dir.mkdir(parents=True, exist_ok=True)
    handlers = [logging.FileHandler(save_dir / 'game.log', encoding='utf-8')]
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s', handlers=handlers)
    if args.server:
        from multiplayer.server import main as serve
        sys.argv = [sys.argv[0], '--port', str(args.port)] + (['--advertise', args.advertise] if args.advertise else [])
        serve()
        return
    try:
        from engine.game import Game
        game = Game(smoke=args.smoke, quality=args.quality)
        if args.resume:
            game.start_solo()
        elif args.characters:
            game.start_solo()
            if game.state == 'play':
                game.action('panel:roster')
        logging.info('Game ready · OpenGL renderer: %s', game.renderer.ctx.info['GL_RENDERER'])
        game.run(max_frames=120 if args.smoke else None)
    except Exception:
        logging.exception('Game could not continue. See %s', save_dir / 'game.log')
        raise


if __name__ == '__main__':
    main()
