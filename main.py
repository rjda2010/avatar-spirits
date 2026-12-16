#!/usr/bin/env python3
"""Run the game, or launch a graphics-free dedicated server."""
import argparse,logging,sys
from config import ROOT

def main():
    parser=argparse.ArgumentParser(description='Avatar · Spirits of the Four Nations');parser.add_argument('--server',action='store_true',help='Start a dedicated room server');parser.add_argument('--port',type=int,default=47652);parser.add_argument('--advertise');parser.add_argument('--characters',action='store_true',help='Open the character roster on launch');parser.add_argument('--smoke',action='store_true',help='Render a short non-saving smoke run')
    parser.add_argument('--gardens',action='store_true',help='Start in the water gardens in Soravallei')
    parser.add_argument('--moonwake',action='store_true',help='Open the current Moonwake story scene in Haven')
    parser.add_argument('--quality',choices=('ultra','high','medium','low','minimal'),help='Graphics preset; minimal is for very weak PCs')
    parser.add_argument('--echo',action='store_true',help='Open the solo Echokring arena')
    args=parser.parse_args()
    ROOT.joinpath('saves').mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s',handlers=[logging.FileHandler(ROOT/'saves'/'game.log'),logging.StreamHandler()])
    if args.server:
        from multiplayer.server import main as serve
        sys.argv=[sys.argv[0],'--port',str(args.port)]+(['--advertise',args.advertise] if args.advertise else []);serve();return
    try:
        from engine.game import Game
        game=Game(smoke=args.smoke,quality=args.quality)
        if args.echo:game.action('echo_start')
        elif args.gardens:game.start_gardens()
        elif args.moonwake:game.start_moonwake()
        elif args.characters:
            game.start_solo()
            if game.state=='play':game.action('panel:roster')
        logging.info('Game ready · OpenGL renderer: %s',game.renderer.ctx.info['GL_RENDERER']);game.run(max_frames=120 if args.smoke else None)
    except Exception:
        logging.exception('Game could not continue. See saves/game.log.');raise
if __name__=='__main__':main()
