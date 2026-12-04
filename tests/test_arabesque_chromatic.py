import numpy as np

from animations import arabesque_midnight_aurora as original
from animations import arabesque_chromatic_night as revised
from lightsd.sdk import SDK


def test_original_choreography_and_palette_surprise_are_preserved():
    assert revised.ATTACKS==original.ATTACKS
    assert revised.MELODY==original.MELODY
    assert revised.CHORDS==original.CHORDS
    assert revised.BEAT_TIMES==original.BEAT_TIMES
    assert revised.DURATION==original.DURATION
    assert revised.LIGHT_SCORE==original.LIGHT_SCORE
    assert len(revised.PALETTES)==8
    for beat in (5,30,75,110,160,190,220,250,300,350,380,405,420):
        assert revised.scene_mix(revised.time_at(beat))==original.scene_mix(original.time_at(beat))
    # Several genuinely different warm/cool pairings rather than global dimming.
    colors=np.array([revised.palette(cue['start']+2,100,kind,731)[0][50]
                     for kind,cue in enumerate(revised.LIGHT_SCORE)])
    assert np.ptp(colors,axis=0).min()>150
    alternatives=[np.array(revised.palette(40,100,1,seed)) for seed in range(731,747)]
    assert max(np.mean(np.abs(a-alternatives[0])) for a in alternatives)>20


def test_phrase_palette_changes_are_continuous_and_keep_dark_space():
    for kind,cue in enumerate(revised.LIGHT_SCORE):
        for index in (1,2,3):
            beat=cue['start']+16*index
            a=np.array(revised.palette(beat-.00001,100,kind,731))
            b=np.array(revised.palette(beat+.00001,100,kind,731))
            assert np.max(np.abs(a-b))<.005
    for n in (20,100):
        sdk=SDK(n)
        for beat in (24,80,130,168,196,230,252,330,352,382,407,419):
            t=revised.time_at(beat)
            a=original.render(t,1/60,n,sdk,original.PARAMS)
            b=revised.render(t,1/60,n,sdk,revised.PARAMS)
            # Color variation stays inside the existing silhouettes.
            assert np.array_equal(a.max(axis=1)>0,b.max(axis=1)>0)
            assert b.max()>40
        for t in (0,revised.DURATION):
            assert not revised.render(t,1/60,n,sdk,revised.PARAMS).any()
