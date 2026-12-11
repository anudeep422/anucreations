import numpy as np
import pytest

from susthira import compose, generate
from susthira.theory import diatonic_chord, get_scale, midi, note_to_pc, voice_chord


def test_theory_basics():
    assert midi("C", 4) == 60
    assert note_to_pc("Bb") == 10
    major = get_scale("major")
    assert [diatonic_chord(major, 0, d).symbol for d in range(7)] == ["C", "Dm", "Em", "F", "G", "Am", "Bdim"]
    assert get_scale("mohanam") is get_scale("bhupali")       # Carnatic alias
    v = voice_chord(diatonic_chord(major, 0, 0), 55, 72)
    assert all(p % 12 in (0, 4, 7) for p in v) and 55 <= min(v) and max(v) <= 72


@pytest.mark.parametrize("raga", ["yaman", "bhupali", "bhairav", "malkauns"])
def test_meditation_stays_in_raga(raga):
    piece = compose("meditation", seed=5, raga=raga, tonic="D", minutes=1)
    allowed = {(note_to_pc("D") + i) % 12 for i in get_scale(raga).intervals}
    for t in piece.tracks:
        if t.name in ("lead", "piano"):
            assert t.notes and all(n.pitch % 12 in allowed for n in t.notes)


@pytest.mark.parametrize("minutes", [1, 3, 5])
def test_song_length_follows_request(minutes):
    piece = compose("song", seed=2, mood="happy", minutes=minutes)
    assert abs(piece.length_seconds - minutes * 60) < max(25, minutes * 60 * 0.2)


def test_same_seed_same_music():
    a = compose("song", seed=9, minutes=1)
    b = compose("song", seed=9, minutes=1)
    c = compose("song", seed=10, minutes=1)
    notes = lambda p: [(n.pitch, round(n.start, 4)) for t in p.tracks for n in t.notes]  # noqa: E731
    assert notes(a) == notes(b) and notes(a) != notes(c)


def test_render_levels():
    r = generate("song", seed=1, minutes=0.5)
    assert r.audio.ndim == 2 and r.audio.shape[1] == 2
    peak_db = 20 * np.log10(np.abs(r.audio).max())
    from susthira.mixer import PRESETS
    ceiling = PRESETS["song"]["ceiling_db"]
    assert ceiling - 0.6 < peak_db <= ceiling + 0.01           # limiter ceilingFS


@pytest.mark.parametrize("minutes", [2, 3, 6])
def test_relaxing_length_and_key(minutes):
    piece = compose("relaxing", seed=4, key="B", scale="minor", minutes=minutes, second_voice="flute")
    assert abs(piece.length_seconds - minutes * 60) < 30
    allowed = {(note_to_pc("B") + i) % 12 for i in get_scale("minor").intervals}
    assert all(n.pitch % 12 in allowed for t in piece.tracks for n in t.notes)
    assert {t.name for t in piece.tracks} >= {"piano_rh", "piano_lh", "strings", "second_voice"}


def test_kids_melody_is_singable_and_in_key():
    piece = compose("kids", seed=5, key="C", minutes=1.5)
    mel = [n.pitch for n in piece.track("melody").notes]
    assert max(mel) - min(mel) <= 16                         # small, singable range
    allowed = {i for i in get_scale("major").intervals}      # C major
    assert all(n.pitch % 12 in allowed for t in piece.tracks if t.name != "drums" for n in t.notes)
    assert abs(piece.length_seconds - 90) < 20


@pytest.mark.parametrize("minutes", [1.5, 2, 4])
def test_adventure_orchestra(minutes):
    piece = compose("adventure", seed=8, key="D", minutes=minutes)
    assert abs(piece.length_seconds - minutes * 60) < 30
    allowed = {(note_to_pc("D") + i) % 12 for i in get_scale("harmonic_minor").intervals} | {note_to_pc("C")}
    assert all(n.pitch % 12 in allowed for t in piece.tracks if t.name != "perc" for n in t.notes)
    assert {"horns", "celli", "timpani", "low_brass"} <= {t.name for t in piece.tracks}


def test_playlist_joins_pieces_with_chapters(tmp_path):
    import soundfile as sf
    from susthira.playlist import make_playlist

    res = make_playlist("kids", total_minutes=2.5, piece_minutes=(0.6, 0.8), seed=3, crossfade=2.0,
                        out=tmp_path / "pl", mp3=False, progress=lambda *_: None)
    audio, sr = sf.read(res.wav)
    assert abs(len(audio) / sr - res.seconds) < 0.01
    assert len(res.chapters) >= 2 and res.chapters[0].start == 0
    assert all(b.start - a.start > 10 for a, b in zip(res.chapters, res.chapters[1:]))   # YouTube chapter rule
    assert res.tracklist.read_text().startswith("00:00 ")
    assert len({c.title for c in res.chapters}) == len(res.chapters)


def test_sample_name_parsing():
    from susthira.samplelib import parse_name
    assert parse_name("VlnEns_susVib_A2_v1.wav") == (45, 1)
    assert parse_name("BKCtbss_SusVib_A#0_v3_rr1.wav") == (22, 3)
    assert parse_name("LLVln_ArcoVib_A3_f.wav")[0] == 57
    assert parse_name("JHPiano_NoSus_Close_C4_vl2_rr1.wav") == (60, 2)


def test_real_samples_when_installed():
    from susthira.samplelib import INSTRUMENT_MAP, get_sampler
    s = get_sampler()
    if s is None:
        pytest.skip("sample library not installed")
    import numpy as np
    from susthira.samplelib import SR, detect_pitch
    for inst in ("piano", "strings", "french_horn", "flute"):
        keys = INSTRUMENT_MAP[inst][0]
        y = s.render_note(keys, 64, 90, 1.0, {})
        f0 = detect_pitch(y, SR)
        assert f0 and abs(69 + 12 * np.log2(f0 / 440) - 64) < 0.5, inst
    long = s.render_note(INSTRUMENT_MAP["slow_strings"][0], 60, 80, 20.0, INSTRUMENT_MAP["slow_strings"][1])
    assert len(long) >= 20 * SR                                   # sustained notes loop
    assert np.abs(long[int(15 * SR):int(16 * SR)]).max() > 0.01


def test_midi_carries_meter_key_and_raga(tmp_path):
    import mido
    from susthira.export import save_midi

    save_midi(compose("adventure", seed=8, key="D", minutes=1.5), tmp_path / "a.mid")
    save_midi(compose("meditation", seed=7, raga="yaman", tonic="C#", minutes=1), tmp_path / "m.mid")
    a, m = (mido.MidiFile(tmp_path / n).tracks[0] for n in ("a.mid", "m.mid"))
    ts = [x for x in a if x.type == "time_signature"][0]
    assert (ts.numerator, ts.denominator) == (6, 8)
    assert abs([x.tempo for x in a if x.type == "set_tempo"][0] - 60e6 / 108) < 2   # 216 eighths = 108 quarters
    assert [x.key for x in a if x.type == "key_signature"] == ["Dm"]
    assert [x.text for x in m if x.type == "text"] == ["susthira:key=C#;scale=kalyani"]   # Studio's name for Yaman


@pytest.mark.parametrize("minutes", [1.5, 2.5, 4])
def test_fusion_style(minutes):
    piece = compose("fusion", seed=21, key="E", minutes=minutes)
    assert abs(piece.length_seconds - minutes * 60) < 30
    raga = {(note_to_pc("E") + i) % 12 for i in get_scale("keeravani").intervals}
    for name in ("sitar", "west"):
        notes = piece.track(name).notes
        long_notes = [n for n in notes if n.duration > 0.3]          # grace notes may sit outside
        assert long_notes and all(n.pitch % 12 in raga for n in long_notes)
    assert {"tanpura", "sitar", "guitar", "drums"} <= {t.name for t in piece.tracks}


def test_scenes_and_picture_loading(tmp_path):
    from PIL import Image
    from susthira.scenes import H, W, STYLE_SCENES, scenes_for
    from susthira.video import load_images

    for style in STYLE_SCENES:
        im = scenes_for(style, 1, seed=3)[0]
        assert im.size == (W, H) and len(set(im.resize((32, 18)).getdata())) > 20   # a real picture, not flat
    Image.new("RGB", (800, 1200), (200, 10, 10)).save(tmp_path / "tall.jpg")
    (tmp_path / "notes.txt").write_text("not a picture")
    pics = load_images(tmp_path)
    assert len(pics) == 1 and pics[0].size == (W, H)                                 # cropped to 16:9


@pytest.mark.parametrize("kind", ["rain", "rain_thunder", "waves"])
def test_nature_sounds_continue_smoothly(kind):
    import numpy as np
    from susthira.nature import make_nature
    sr = 44100
    g = make_nature(kind, sr, 3)
    a = np.concatenate([g.render(sr * 2) for _ in range(10)])           # 20 s in 2-second chunks
    steps = np.abs(np.diff(a, axis=0)).max(axis=1)
    joints = steps[[i * 2 * sr - 1 for i in range(1, 10)]]
    assert np.isfinite(a).all() and a.std() > 0
    assert joints.max() <= np.percentile(steps, 99.99)                  # no clicks where chunks meet


def test_generate_with_rain_keeps_loudness():
    import numpy as np
    import pyloudnorm as pyln
    r = generate("kids", seed=2, minutes=0.5, nature="rain")
    from susthira.mixer import PRESETS
    assert abs(pyln.Meter(r.sample_rate).integrated_loudness(r.audio.astype(float)) - PRESETS["kids"]["target_lufs"]) < 0.5
    assert np.abs(r.audio[: r.sample_rate // 2]).max() > 0                # rain is there before the music
    assert r.piece.settings["nature"] == "rain"


def test_long_song_form_has_variety():
    from susthira.styles.song import _form_names
    names = _form_names(round(5 * 60 / (4 * 60 / 78)))                 # 5 minutes at 78 BPM
    assert names[0] == "intro" and names[-1] == "outro" and "bridge" in names and "break" in names
    assert names.index("break") > names.index("chorus")                 # interlude after the first chorus
    assert names[-2] == "chorus"                                        # ends on a big chorus
    p = compose("song", seed=27, mood="romantic", tonic="D", minutes=5)
    assert abs(p.length_seconds - 300) < 20


def test_shiva_mantra_in_raga_and_telugu_title():
    from susthira.video import _runs
    piece = compose("shiva", seed=1, key="C#", minutes=5)
    assert abs(piece.length_seconds - 300) < 25
    raga = {(note_to_pc("C#") + i) % 12 for i in get_scale("shivaranjani").intervals}
    lead = [n for n in piece.track("bansuri").notes if n.duration > 0.3]
    assert lead and all(n.pitch % 12 in raga for n in lead)
    assert {"tanpura", "om", "conch", "bell", "drums"} <= {t.name for t in piece.tracks}
    assert _runs("ఓం నమః శివాయ · Om") == [("ఓం నమః శివాయ ", True), ("· Om", False)]


def test_432_hz_tuning():
    import numpy as np
    r = generate("meditation", seed=4, raga="bhupali", tonic="A", minutes=1, tuning=432, piano=False, bowls=False)
    x = r.audio[5 * r.sample_rate:45 * r.sample_rate].mean(1)
    sp = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / r.sample_rate)
    band = (f > 200) & (f < 230)
    assert abs(f[band][np.argmax(sp[band])] - 216.0) < 1.0               # A3 at A4 = 432 Hz
    assert r.piece.settings["tuning"] == 432.0


@pytest.mark.parametrize("minutes", [2, 3, 5])
def test_fantasy_style(minutes):
    piece = compose("fantasy", seed=7, key="C", minutes=minutes)
    assert abs(piece.length_seconds - minutes * 60) < 30 and piece.meter == 3
    allowed = {(note_to_pc("C") + i) % 12 for i in get_scale("harmonic_minor").intervals} | {note_to_pc("A#")}
    assert all(n.pitch % 12 in allowed for t in piece.tracks if t.instrument != "taiko" for n in t.notes)
    assert {"cello_solo", "ostinato", "war_drums", "choir"} <= {t.name for t in piece.tracks}


def test_hall_reverb_is_natural():
    import numpy as np
    from susthira.mixer import hall_impulse
    ir = hall_impulse(44100, 2.8, 0.6)
    energy = (ir ** 2).sum(axis=1)
    early, late = energy[: 44100 // 2].sum(), energy[int(2.5 * 44100):].sum()
    assert np.allclose((ir ** 2).sum(axis=0), 1.0, atol=1e-3)            # unit energy per ear
    assert late < early * 0.01                                            # tail dies away
    assert abs(np.corrcoef(ir[:, 0], ir[:, 1])[0, 1]) < 0.3               # different in each ear (wide)


def test_village_style_and_vintage():
    import numpy as np
    piece = compose("village", seed=3, key="D", minutes=3)
    assert abs(piece.length_seconds - 180) < 30 and piece.meter == 6
    raga = {(note_to_pc("D") + i) % 12 for i in get_scale("bhupali").intervals}
    assert all(n.pitch % 12 in raga for n in piece.track("bansuri").notes)
    r = generate("village", seed=3, minutes=0.6, vintage=True)
    assert r.piece.settings["vintage"] is True and np.isfinite(r.audio).all()
