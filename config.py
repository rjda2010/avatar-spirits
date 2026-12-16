"""Shared game constants; simulation has no graphics dependencies."""
import os
from pathlib import Path
import sys

# Bundled assets can be read-only or unpacked to a temporary directory.
# Keep saves in a stable per-user folder across launches and upgrades.
ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
if not getattr(sys, 'frozen', False):
    DATA_ROOT = ROOT
elif sys.platform == 'darwin':
    DATA_ROOT = Path.home() / 'Library' / 'Application Support' / 'Avatar Spirits'
elif sys.platform == 'win32':
    DATA_ROOT = Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local') / 'Avatar Spirits'
else:
    DATA_ROOT = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share') / 'Avatar Spirits'

TITLE = 'AVATAR · Spirits of the Four Nations'
VERSION = '1.12.1'
WORLD_LIMIT = 205
TICK_RATE = 30
PORT = 47652
MAX_PLAYERS = 4
HAIRCUTS = {'sweep':'Windkam','plaits':'Dubbele vlecht','crop':'Korte krullen','knot':'Hoge knot'}
ROBE_STYLES = ('Klassiek', 'Schaduw', 'Jade', 'Zonsopgang', 'Indigo', 'Ivoor')
ELEMENT_HAIR = {'air':'sweep','water':'plaits','earth':'crop','fire':'knot'}
ELEMENTS = {
 'fire': {'color': (255,113,65), 'robe': (.65,.16,.10), 'accent': (1.,.66,.22), 'style': 'KRACHT / ONTBRANDING', 'basic':'Vuurvuist', 'heavy':'Vlamgolf', 'ability':'Vuursprint', 'ultimate':'Bliksem', 'description':'Laat een vuurspoor achter en ontsteek het met snelle vuurstoten.'},
 'water': {'color': (92,210,255), 'robe': (.10,.33,.56), 'accent': (.70,.94,1.), 'style': 'STROMING / HERSTEL', 'basic':'Waterzweep', 'heavy':'IJslans', 'ability':'Getijdeschild', 'ultimate':'Helende regen', 'description':'Vertraag geesten, bevries ze met een ijslans en genees je groep.'},
 'earth': {'color': (193,198,106), 'robe': (.24,.36,.16), 'accent': (.88,.72,.36), 'style': 'VERDEDIGING / WEERSTAND', 'basic':'Steenworp', 'heavy':'Aardschok', 'ability':'Aardemuur', 'ultimate':'Metaalstorm', 'description':'Werp een muur van steen op en versplinter hem met een aardschok.'},
 'air': {'color': (197,240,221), 'robe': (.80,.64,.35), 'accent': (.83,1.,.94), 'style': 'VRIJHEID / SNELHEID', 'basic':'Windstoot', 'heavy':'Draaikolk', 'ability':'Windsprong', 'ultimate':'Hemelstorm', 'description':'Trek geesten samen in een draaikolk en spring weg op een windstoot.'},
}
DEFAULT_CONTROLS = {
    'forward':'w', 'backward':'s', 'left':'a', 'right':'d',
    'look_left':'left', 'look_right':'right', 'look_up':'up', 'look_down':'down',
    'jump':'space', 'dodge':'left shift', 'block':'f', 'interact':'e',
    'heavy':'q', 'ability':'1', 'ultimate':'2', 'focus':'tab',
    'skills':'k', 'inventory':'i', 'journal':'j', 'map':'m', 'sprint':'left ctrl',
}
