"""Where does early XP come from? Runs the campaign bot and logs every award.

Usage: python tests/xp_audit.py [element]
Prints XP per source, the simulated minute of each level-up and each guardian.
"""
import collections,inspect,os,runpy,sys
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from world import simulation

log=[];levels=[]
original=simulation.Simulation.xp


def traced(self,p,value):
    caller=inspect.stack()[1]
    source=caller.function
    if source=='hurt_enemy':
        frame=caller.frame.f_locals.get('e',{})
        source='defeat '+frame.get('kind','?')
    elif source=='step':source='discover'
    before=p['character']['level']
    original(self,p,value)
    log.append((self.time,source,value))
    if p['character']['level']!=before:levels.append((self.time,p['character']['level']))


simulation.Simulation.xp=traced
sys.argv=['campaign_playthrough.py','--element',sys.argv[1] if len(sys.argv)>1 else 'fire']
try:
    runpy.run_path(os.path.join(os.path.dirname(__file__),'campaign_playthrough.py'),run_name='__main__')
finally:
    totals=collections.Counter();counts=collections.Counter()
    for _,source,value in log:totals[source]+=value;counts[source]+=1
    print('\nXP by source:')
    for source,value in totals.most_common():print(f'  {source:<18}{value:>6}  ({counts[source]}x)')
    print('Level-ups (simulated minute):',', '.join(f'L{lv}@{t/60:.1f}' for t,lv in levels))
    early=[(t,s,v) for t,s,v in log if t<=600]
    print('First 10 simulated minutes:',sum(v for _,_,v in early),'XP from',len(early),'awards')
