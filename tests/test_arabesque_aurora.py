import numpy as np

from animations import arabesque_midnight_aurora as visual
from lightsd.sdk import SDK
from tools import arabesque_aurora as music


def test_complete_piano_score_and_expressive_performance():
    source,end=music.source_notes()
    notes,sections,duration=music.compose()
    assert len(source)==1448 and end==423
    assert len(notes)==len({(b,p) for b,l,p,h in source})==1444
    performed={(round(n.t,7),n.pitch) for n in notes}
    assert performed=={(round(music.beat_seconds(b),7),p) for b,l,p,h in source}
    assert music.PROGRAMS=={'piano':0}
    assert all(n.instrument=='piano' and 27<=n.velocity<=68 for n in notes)
    assert len({n.velocity for n in notes})>20
    assert 240<duration/48000<255
    assert duration==round(visual.DURATION*48000)
    assert sections[0]['start']==0 and sections[-1]['end']==duration
    assert all(a['end']==b['start'] for a,b in zip(sections,sections[1:]))
    for beat,pcs in ((418,{4,8,11}),(422,{4})):
        actual={n.pitch%12 for n in notes if abs(n.t-music.beat_seconds(beat))<1e-7}
        assert actual==pcs


def test_choreography_uses_real_score_and_shared_rubato():
    attacks,melody,chords=music.choreography_cues()
    np.testing.assert_allclose(visual.ATTACKS,attacks)
    np.testing.assert_allclose(visual.MELODY,melody)
    np.testing.assert_allclose(visual.CHORDS,chords)
    assert len(attacks)==1009 and len(melody)==217 and len(chords)==35
    source,_=music.source_notes()
    for beat in chords:
        pcs={p%12 for b,l,p,h in source if abs(b-beat)<1e-8}
        assert len(pcs)>=3
    assert min(np.diff(chords))>=4
    # Quarter-beat interpolation stays below 0.3 ms, well inside a 60 fps frame.
    for beat in np.arange(0,423,.125):
        assert abs(visual.time_at(beat)-music.beat_seconds(beat))<.0003
    assert visual.time_at(153)-visual.time_at(152)>visual.time_at(1)-visual.time_at(0)


def test_comets_traverse_and_have_readable_tails():
    positions=[visual.route(p,100) for p in np.arange(0,2,.01)]
    assert min(positions)==0 and max(positions)==99
    tail=visual.comet(np.arange(100),65,1,100,.20)
    assert tail[65]>tail[59]>tail[51]>tail[45]
    sdk=SDK(100)
    for beat in (32,80,130,160,198,230,256,310,360,380,405):
        a=visual.render(visual.time_at(beat+.13),1/60,100,sdk,visual.PARAMS).max(axis=1).astype(float)
        b=visual.render(visual.time_at(beat+1.93),1/60,100,sdk,visual.PARAMS).max(axis=1).astype(float)
        assert np.abs(a/max(a.sum(),1)-b/max(b.sum(),1)).sum()>.08
    # Hovering middle jewels leave most of the stage dark; the reprise opens wide.
    night=visual.render(visual.time_at(170),1/60,100,sdk,visual.PARAMS)
    broad=visual.render(visual.time_at(340),1/60,100,sdk,visual.PARAMS)
    assert np.count_nonzero(night.max(axis=1)<8)>50
    assert np.count_nonzero(broad.max(axis=1)>50)>90


def test_transition_easing_constellation_and_loop_seam():
    for cue in visual.LIGHT_SCORE[1:]:
        t=visual.time_at(cue['start'])
        before,after,k=visual.scene_mix(t)
        assert after==before+1 and abs(k-.5)<1e-8
    for n in (20,100):
        sdk=SDK(n)
        for beat in (2,24,72,112,160,194,232,256,320,352,382,410,419,422):
            t=visual.time_at(beat)
            frame=visual.render(t,1/60,n,sdk,visual.PARAMS)
            assert frame.shape==(n,3) and frame.dtype==np.uint8
            assert frame.max()>20
            visual.render(t+1,1/60,n,sdk,visual.PARAMS)
            np.testing.assert_array_equal(frame,visual.render(t,1/60,n,sdk,visual.PARAMS))
        assert not visual.render(0,1/60,n,sdk,visual.PARAMS).any()
        assert not visual.render(visual.DURATION,1/60,n,sdk,visual.PARAMS).any()
        final=visual.render(visual.time_at(422)+1,1/60,n,sdk,visual.PARAMS)
        late=visual.render(visual.DURATION-.2,1/60,n,sdk,visual.PARAMS)
        assert late.sum()<final.sum()*.02
