"""Normalized capture areas and causal motion decisions; no role classification."""
from __future__ import annotations

from collections import deque
import copy
import math

from .scene import Line, Zone, foot_point


def number(value, low, high, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f'{name}: expected finite number in [{low}, {high}]')
    return float(value)


def point(value):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError('point: expected [x, y]')
    return [number(v, 0, 1, 'coordinate') for v in value]


def validate(raw):
    if not isinstance(raw, dict) or set(raw) - {'version', 'areas', 'motion_window', 'min_observation', 'max_gap'}:
        raise ValueError('unknown capture configuration field')
    if raw.get('version') != 1:
        raise ValueError('capture version must be 1')
    out = {'version': 1, 'areas': [],
           'motion_window': number(raw.get('motion_window', 1), .1, 10, 'motion_window'),
           'min_observation': number(raw.get('min_observation', .3), .05, 5, 'min_observation'),
           'max_gap': number(raw.get('max_gap', 1), .1, 10, 'max_gap')}
    if out['min_observation'] > out['motion_window']:
        raise ValueError('min_observation exceeds motion_window')
    areas = raw.get('areas', [])
    if not isinstance(areas, list) or len(areas) > 32:
        raise ValueError('at most 32 areas')
    names = set()
    for a in areas:
        if not isinstance(a, dict) or set(a) - {'id','name','enabled','polygon','direction','angle_tolerance','speed','stationary','stationary_max','line'}:
            raise ValueError('unknown area field')
        key = a.get('id')
        if not isinstance(key, str) or not key or len(key) > 64 or key in names:
            raise ValueError('unique nonempty area id required')
        names.add(key)
        name = a.get('name', key)
        if not isinstance(name, str) or not 1 <= len(name) <= 120:
            raise ValueError('area name: 1..120 characters')
        polygon = a.get('polygon')
        if not isinstance(polygon, list) or not 3 <= len(polygon) <= 64:
            raise ValueError('polygon: 3..64 points')
        polygon = [point(p) for p in polygon]
        edges = list(zip(polygon, polygon[1:]+polygon[:1]))
        area = abs(sum(p[0]*q[1]-q[0]*p[1] for p,q in edges))/2
        if area < 1e-6 or len({tuple(p) for p in polygon}) != len(polygon):
            raise ValueError('degenerate polygon')
        for i,(p,q) in enumerate(edges):
            for j,(r,s) in enumerate(edges):
                if j > i+1 and not (i == 0 and j == len(edges)-1) and Line('',tuple(p),tuple(q)).crossing(r,s) is not None:
                    raise ValueError('self-intersecting polygon')
        item = {'id':key,'name':name,'polygon':polygon}
        for k,d in [('enabled',True),('stationary',False)]:
            if not isinstance(a.get(k,d),bool):raise ValueError(f'{k}: boolean required')
            item[k]=a.get(k,d)
        for k in ['direction','line']:
            v=a.get(k)
            if v is not None:
                if not isinstance(v,list) or len(v)!=2:raise ValueError(f'{k}: two points required')
                v=[point(p) for p in v]
                if math.dist(*v)<.001:raise ValueError(f'{k}: points too close')
            item[k]=v
        item['angle_tolerance']=number(a.get('angle_tolerance',60),1,180,'angle_tolerance')
        item['stationary_max']=number(a.get('stationary_max',.02),0,5,'stationary_max')
        speed=a.get('speed')
        if speed is not None:
            if not isinstance(speed,dict) or set(speed)!={'min','max'}:raise ValueError('speed: min/max required')
            speed={k:number(v,0,10,'speed') for k,v in speed.items()}
            if speed['max']<speed['min']:raise ValueError('speed max below min')
        item['speed']=speed
        if item['stationary'] and (item['direction'] or speed):
            raise ValueError('stationary mode cannot combine direction or speed interval')
        out['areas'].append(item)
    return out


DEFAULT = validate({'version':1,'areas':[]})


class RegionEvaluator:
    """Fresh per run; bounded per-person history. Unknown motion never excludes."""
    def __init__(self, config=None):
        self.config=validate(config or DEFAULT)
        self.history={}
        self.last={}
        self.epochs={}
        self.decisions={}
        self.resets=[]

    def evaluate(self,t,persons):
        self.resets=[]
        result={}
        active=[a for a in self.config['areas'] if a['enabled']]
        for tid,box,frame in persons:
            w,h=frame.width,frame.height
            px,py=foot_point(box);p=(px/w,py/h)
            prev=self.last.get(tid)
            # A discontinuity is evidence against retaining old identity, not proof of a new person.
            if prev and (t<=prev[0] or t-prev[0]>self.config['max_gap'] or
                         math.dist(p,prev[1])>max(.25,3*(box[3]-box[1])/h)):
                self.history.pop(tid,None);self.epochs[tid]=self.epochs.get(tid,0)+1
                self.resets.append(tid);prev=None
            hist=self.history.setdefault(tid,deque(maxlen=600))
            hist.append((t,p))
            while len(hist)>1 and hist[1][0]<t-self.config['motion_window']:hist.popleft()
            dt=t-hist[0][0]
            known=len(hist)>=3 and dt>=self.config['min_observation']
            vx=(p[0]-hist[0][1][0])*w/h/dt if known else None
            vy=(p[1]-hist[0][1][1])/dt if known else None
            # Path speed prevents back-and-forth movement from looking stationary.
            distance=sum(math.hypot((q[1][0]-r[1][0])*w/h,q[1][1]-r[1][1]) for r,q in zip(hist,list(hist)[1:]))
            speed=distance/dt if known else None
            states=[]
            for a in active:
                inside=Zone(a['id'],tuple(map(tuple,a['polygon']))).contains(p)
                direction=intensity=standing='off'
                if a['direction']:
                    direction='unclear'
                    if known and math.hypot(vx,vy)>.01:
                        u,v=a['direction'];dx=(v[0]-u[0])*w/h;dy=v[1]-u[1]
                        cos=(vx*dx+vy*dy)/(math.hypot(vx,vy)*math.hypot(dx,dy))
                        direction='match' if math.degrees(math.acos(max(-1,min(1,cos))))<=a['angle_tolerance'] else 'mismatch'
                if a['speed']:
                    intensity='unclear' if not known else ('match' if a['speed']['min']<=speed<=a['speed']['max'] else 'mismatch')
                if a['stationary']:
                    standing='unclear' if not known else ('match' if speed<=a['stationary_max'] else 'mismatch')
                crossing=None
                if a['line'] and prev:
                    f=Line(a['id'],*map(tuple,a['line'])).crossing(prev[1],p)
                    if f is not None:crossing=prev[0]+f*(t-prev[0])
                rules=[direction,intensity,standing]
                relevance='irrelevant' if not inside or 'mismatch' in rules else ('unclear' if 'unclear' in rules else 'relevant')
                states.append({'area_id':a['id'],'inside':inside,'direction':direction,'intensity':intensity,
                               'stationary':standing,'crossed_at':crossing,'relevance':relevance})
            relevance='relevant' if not active or any(s['relevance']=='relevant' for s in states) else ('unclear' if any(s['relevance']=='unclear' for s in states) else 'irrelevant')
            result[tid]={'relevance':relevance,'areas':states,'speed':speed,'velocity':[vx,vy] if known else None,
                         'point':p,'epoch':self.epochs.get(tid,0),'media_time':t}
            self.last[tid]=(t,p)
        # Never reuse old epochs; discard only bounded movement history.
        for tid in list(self.history):
            if t-self.last[tid][0]>120:self.history.pop(tid,None)
        self.decisions=result
        return copy.deepcopy(result)
