"""Headless full campaign using movement and combat commands, no forced damage."""
import os,sys,heapq,math,json,time,argparse
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
from world.simulation import Simulation,distance
from world.terrain import LANDMARKS,blocked
from player.progression import new_character

parser=argparse.ArgumentParser();parser.add_argument('--element',choices=['fire','water','earth','air'],default='fire');args=parser.parse_args()
s=Simulation();p=s.add_player('bot',new_character('Test pilgrim',args.element));steps=0;deaths=0

def tick():
    global steps,deaths
    before=p['hp'];s.step(1/30);steps+=1
    if before>0 and p['hp']<=0:deaths+=1
    if p['hp']<=0:raise AssertionError('Campaign bot fell in combat')

def route_to(x,z):
    scale=2.5
    def clear_edge(ax,az,bx,bz,r=.80):
        return all(not blocked(ax+(bx-ax)*t,az+(bz-az)*t,r) for t in (.2,.4,.6,.8,1.))
    near=(round(p['x']/scale),round(p['z']/scale))
    candidates=[(near[0]+dx,near[1]+dz) for dx in range(-3,4) for dz in range(-3,4)]
    candidates.sort(key=lambda n:math.hypot(n[0]*scale-p['x'],n[1]*scale-p['z']))
    start=next(n for n in candidates if clear_edge(p['x'],p['z'],n[0]*scale,n[1]*scale,.50))
    goal=(round(x/scale),round(z/scale));queue=[(0,start)];cost={start:0};parents={};end=None
    while queue:
        _,node=heapq.heappop(queue)
        if abs(node[0]-goal[0])+abs(node[1]-goal[1])<=1:end=node;break
        for dx,dz in [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]:
            nxt=(node[0]+dx,node[1]+dz);nx,nz=nxt[0]*scale,nxt[1]*scale
            if abs(nx)>203 or abs(nz)>203 or not clear_edge(node[0]*scale,node[1]*scale,nx,nz):continue
            new=cost[node]+math.hypot(dx,dz)
            if new<cost.get(nxt,1e9):
                cost[nxt]=new;parents[nxt]=node;heapq.heappush(queue,(new+math.hypot(nxt[0]-goal[0],nxt[1]-goal[1]),nxt))
        if len(cost)>25000:raise AssertionError('Navigation search exhausted')
    assert end,'No route'
    path=[]
    while end!=start:path.append((end[0]*scale,end[1]*scale));end=parents[end]
    path.append((start[0]*scale,start[1]*scale))
    for nx,nz in reversed(path):
        previous=1e9;stuck=0
        for i in range(130):
            dx,dz=nx-p['x'],nz-p['z'];d=math.hypot(dx,dz)
            if d<.25:break
            if d>=previous-.002:stuck+=1
            else:stuck=0
            assert stuck<30,('Stuck navigating',p['x'],p['z'],nx,nz)
            previous=d
            s.command('bot',{'type':'input','mx':dx/d,'mz':dz/d,'yaw':math.atan2(dx,dz),'block':False})
            # Defend against incidental encounters while travelling.
            if i%12==0:
                nearest=min((e for e in s.enemies.values() if e['hp']>0),key=lambda e:distance(p,e))
                if distance(p,nearest)<13:
                    yaw=math.atan2(nearest['x']-p['x'],nearest['z']-p['z']);s.command('bot',{'type':'input','mx':dx/d,'mz':dz/d,'yaw':yaw});s.command('bot',{'type':'light'})
            if p['hp']<45:s.command('bot',{'type':'tonic'})
            tick()
    s.command('bot',{'type':'input','mx':0,'mz':0,'yaw':0})

def fight(eid):
    e=s.enemies[eid]
    for i in range(3300):
        if e['hp']<=0:break
        dx,dz=e['x']-p['x'],e['z']-p['z'];d=math.hypot(dx,dz);yaw=math.atan2(dx,dz)
        # Approach with guard, using only authorized actions and real cooldowns.
        forward=1 if d>12 else 0
        s.command('bot',{'type':'input','mx':math.sin(yaw)*forward,'mz':math.cos(yaw)*forward,'yaw':yaw,'block':True})
        s.command('bot',{'type':'light'})
        if d<8:s.command('bot',{'type':'heavy'})
        if p['character']['skills']['offense']>=2:s.command('bot',{'type':'ultimate'})
        if p['hp']<55:s.command('bot',{'type':'tonic'})
        tick()
    assert e['hp']==0,('Failed to defeat',eid,e['hp'])
    print('Defeated',eid,'HP',int(p['hp']),'Level',p['character']['level'],flush=True)

if __name__=='__main__':
    start=time.perf_counter();route_to(-4,8);s.command('bot',{'type':'interact'});assert s.quest['started']
    for lid in ('grove','frost','ember','rift'):
        lm=next(l for l in LANDMARKS if l['id']==lid);route_to(lm['x'],lm['z']+9);fight(lid)
        if lid!='rift':
            route_to(lm['x'],lm['z']+2);s.command('bot',{'type':'interact'});assert lid in s.quest['seals']
        while p['character']['points']>0 and p['character']['skills']['offense']<3:s.command('bot',{'type':'skill','branch':'offense'})
    assert s.quest['finished'];print(json.dumps({'ending':True,'simulated_seconds':round(s.time,1),'steps':steps,'deaths':deaths,'level':p['character']['level'],'wall_seconds':round(time.perf_counter()-start,2)},indent=2))
