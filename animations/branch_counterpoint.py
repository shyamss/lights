"""A branch-aware composer example: each output has its own spatial score."""
import numpy as np

META = {"name": "branch_counterpoint", "audio": False,
        "description": "Independent traveling comets, opening flame gates and orbiting jewels on named branches"}
PARAMS = {"speed": 1.0}
MUSICAL_CONTEXT = {"purpose": "Branch authoring and simulation example; shared clock, independent movements"}
LIGHT_SCORE = [{"scene": "counterpoint", "relation": "Each named branch has its own spatial behavior, palette and phase."}]


def render(t,dt,n,sdk,params):
    out=sdk.canvas()
    clock=t*params['speed']
    for j,branch in enumerate(sdk.branches.values()):
        u=branch.u
        if j%3==0:
            head=.5-.5*np.cos(clock*.8+j)
            direction=1 if np.sin(clock*.8+j)>=0 else -1
            behind=(head-u)*direction
            tail=np.where((behind>=0)&(behind<.22),(1-np.clip(behind/.22,0,1))**2,0)
            core=np.clip(1-np.abs(u-head)*max(branch.n,1)/1.5,0,1)
            mask=np.maximum(core,tail*.5)
            colors=np.array([18,200,160])*(1-u[:,None])+np.array([245,170,30])*u[:,None]
        elif j%3==1:
            local=(u*3+clock*.06)%1
            width=.08+.32*(.5+.5*np.sin(clock*.65+j))
            mask=np.clip(1-np.abs(np.abs(local-.5)-width)/.045,0,1)
            colors=np.array([240,45,22])*(1-u[:,None])+np.array([245,190,30])*u[:,None]
        else:
            mask=np.zeros(branch.n)
            for k in range(3):
                center=.5+.46*np.sin(clock*.35+k*2.1)
                mask=np.maximum(mask,np.clip(1-np.abs(u-center)*branch.n/1.2,0,1))
            colors=np.array([155,25,230])*(1-u[:,None])+np.array([35,180,245])*u[:,None]
        branch.paint(out,mask[:,None]*colors)
    return np.clip(out,0,255).astype(np.uint8)
