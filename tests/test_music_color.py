from dataclasses import replace
import json

import numpy as np
import pytest

from lightsd.music.bundle import load_bundle
from lightsd.music.color import hue_offsets, validate_policy, vary_colors
from lightsd.music.transport import Transport
from .test_music import make_bundle

POLICY=dict(period_s=11,blend_s=5,hue_range=.065,spatial_depth=.28)


def test_color_variation_preserves_darkness_saturation_and_brightness():
    rng=np.random.default_rng(831)
    pixels=rng.integers(0,256,(1000,3),dtype=np.uint8)
    pixels[:4]=[(0,0,0),(140,140,140),(255,8,60),(20,220,160)]
    for seconds in (0,3,11,11.1,240,490):
        out=vary_colors(pixels,seconds,POLICY,42)
        np.testing.assert_array_equal(out.max(axis=1),pixels.max(axis=1))
        np.testing.assert_allclose(out.min(axis=1),pixels.min(axis=1),atol=1)
        np.testing.assert_array_equal(out[:2],pixels[:2])
    differences=[np.mean(np.abs(vary_colors(pixels,t,POLICY,42).astype(int)-pixels.astype(int)))
                 for t in (0,11,22,33,44)]
    assert max(differences)>5


def test_live_noise_is_bounded_smooth_and_repeatable_in_any_read_order():
    for t in np.arange(0,60,.17):
        offsets=hue_offsets(t,100,POLICY,42)
        assert np.max(np.abs(offsets))<=POLICY['hue_range']
        # No discontinuity at random-keyframe changes, including period edges.
        delta=hue_offsets(t+.001,100,POLICY,42)-offsets
        assert np.max(np.abs(delta))<.00005
    pixels=np.tile([240,25,80],(100,1))
    first=vary_colors(pixels,13,POLICY,123)
    vary_colors(pixels,100,POLICY,123)
    np.testing.assert_array_equal(first,vary_colors(pixels,13,POLICY,123))
    assert not np.array_equal(first,vary_colors(pixels,13,POLICY,987))
    assert not np.array_equal(first,vary_colors(pixels,13+247.74,POLICY,123))


def test_bundle_validates_policy_and_legacy_playback_is_unchanged(tmp_path):
    path=make_bundle(tmp_path)
    manifest=path/'manifest.json'
    meta=json.loads(manifest.read_text())
    for invalid in (None,{},dict(POLICY,hue_range=1),dict(POLICY,period_s=True),
                    dict(POLICY,blend_s=15),dict(POLICY,hue_range=float('nan'))):
        manifest.write_text(json.dumps({**meta,'color_variation':invalid}))
        with pytest.raises(ValueError,match='color variation'):
            load_bundle(path)
    manifest.write_text(json.dumps(meta))
    bundle=load_bundle(path)
    bundle=replace(bundle,lights=bundle.lights.copy())
    bundle.lights[:]=[230,30,110]
    plain=Transport(bundle)
    colored=Transport(replace(bundle,manifest={**bundle.manifest,'color_variation':POLICY}))
    colored.color_seed=42
    assert not plain.status()['color_variation'] and colored.status()['color_variation']
    assert plain.pixels(4800)==bundle.lights[6].tobytes()
    assert colored.pixels(4800)!=plain.pixels(4800)
    np.testing.assert_array_equal(plain.mix(4800),colored.mix(4800))
    assert colored.pixels(4800)!=colored.pixels(4800+len(bundle.audio)*7)
