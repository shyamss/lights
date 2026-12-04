"""Bounded, smooth color variation on the audio clock; shapes and intensity survive."""
from __future__ import annotations

import math

import numpy as np


def validate_policy(policy):
    if not isinstance(policy, dict) or set(policy) != {'period_s','blend_s','hue_range','spatial_depth'}:
        raise ValueError('color variation requires period_s, blend_s, hue_range, spatial_depth')
    limits = {'period_s':(6,60),'blend_s':(1,30),'hue_range':(0,.12),'spatial_depth':(0,.4)}
    for name,(low,high) in limits.items():
        value=policy[name]
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not low<=value<=high:
            raise ValueError(f'invalid color variation {name}')
    if policy['blend_s']>policy['period_s']:
        raise ValueError('color variation blend must not exceed its period')


def random_unit(seed, index):
    """Stateless noise: stable under pause, retries and out-of-order preview reads."""
    value=(int(seed)+int(index)*0x9e3779b9)&0xffffffff
    value=((value^(value>>16))*0x7feb352d)&0xffffffff
    value=((value^(value>>15))*0x846ca68b)&0xffffffff
    return (value^(value>>16))/0xffffffff


def hue_offsets(seconds, n, policy, seed):
    seconds=max(0,float(seconds))
    interval=int(seconds//policy['period_s'])
    elapsed=seconds-interval*policy['period_s']
    k=min(1,elapsed/policy['blend_s'])
    k=k*k*(3-2*k)
    before=random_unit(seed,interval)*2-1
    after=random_unit(seed,interval+1)*2-1
    drift=before*(1-k)+after*k
    depth=policy['spatial_depth']
    wave=np.sin(np.linspace(0,2*np.pi,n)+seconds*.045+random_unit(seed,812)*2*np.pi)
    return policy['hue_range']*((1-depth)*drift+depth*wave)


def vary_colors(pixels, seconds, policy, seed):
    rgb=np.clip(np.asarray(pixels,dtype=np.float32),0,255)
    value=rgb.max(axis=1)
    delta=value-rgb.min(axis=1)
    saturation=delta/np.maximum(value,1)
    divisor=np.maximum(delta,1e-8)
    red,green,blue=rgb.T
    hue=np.select([value==red,value==green],[(green-blue)/divisor,2+(blue-red)/divisor],
                  default=4+(red-green)/divisor)/6
    # Pearl/neutral accents keep their identity; saturated colors discover new shades.
    hue=(hue+hue_offsets(seconds,len(rgb),policy,seed)*np.clip((saturation-.08)/.45,0,1))%1
    channels=np.clip(np.abs(((hue[:,None]+np.array([0,2/3,1/3]))%1)*6-3)-1,0,1)
    out=value[:,None]*(1-saturation[:,None]+saturation[:,None]*channels)
    return np.rint(np.clip(out,0,255)).astype(np.uint8)
