"""Failures found on real clips (2026-12-22), each reproduced with synthetic data."""
import numpy as np
import cv2

from velopath.tracker import select_flight, trim_windup
from test_tracker import _BlobYolo, _bare_tracker, _write_clip


def _frames(flight):
    return [h[0] for h in flight or []]


def test_fixed_objects_do_not_hide_the_pitch():
    """4K clip: five background objects 'detected' in every frame drowned a pitch seen in every frame."""
    fixed = [(f, x, y, 0.6, 60.0) for f in range(240) for x, y in ((3398, 1781), (1795, 1196), (2658, 220), (530, 1227), (3502, 463))]
    pitch = [(f, 1901 + 1100 * (1 - np.exp(-(f - 114) / 18)), 459 + 25 * (f - 114), 0.8, 130.0 * np.exp(-(f - 114) / 30)) for f in range(114, 150)]
    hand = [(f, 2440 - 0.5 * (f - 190), 1210 - 0.12 * (f - 190) ** 2, 0.7, 34.0) for f in range(190, 238)]
    got = _frames(select_flight(sorted(fixed + pitch + hand), 3840, 2160, fps=60))
    assert got and got[0] <= 116 and got[-1] >= 147 and got[-1] < 190


def test_a_walking_person_is_not_a_pitch():
    """'test real world': a white glove on a moving batter crossed 9 ball widths in a second and was reported."""
    glove = [(f, 313 - 1.25 * (f - 412), 368 + 2.4 * (f - 412), 0.85, 10.0) for f in range(412, 443)]
    assert select_flight(glove, 478, 850, fps=30) is None


def _textured(w, h, seed=1):
    rng = np.random.default_rng(seed)
    return cv2.resize(rng.integers(0, 160, (h // 16, w // 16, 3), np.uint8), (w, h), interpolation=cv2.INTER_CUBIC)


def _write(path, frames, fps=30):
    h, w = frames[0].shape[:2]
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    for f in frames:
        out.write(f)
    out.release()


def test_shaky_camera_does_not_turn_a_fixed_object_into_a_pitch(tmp_path):
    """Handheld phone: a white spot on the wall moves with the camera shake and was reported as the pitch."""
    big = _textured(840, 560)
    cv2.circle(big, (400, 300), 6, (255, 255, 255), -1)
    shake = [(int(60 + 40 * np.sin(f / 9)), int(60 + 30 * np.sin(f / 13))) for f in range(60)]
    clip = str(tmp_path / "shake.mp4")
    _write(clip, [big[y:y + 360, x:x + 640] for x, y in shake])
    t = _bare_tracker(_BlobYolo((360, 640)))
    t._motion_hits = lambda *a, **k: []
    assert t.track_video(clip)[0] == []


def test_repeated_frames_do_not_break_the_path(tmp_path):
    """50 fps footage in a 60 fps file: every sixth frame shows the previous picture again."""
    back, frames, at, n = _textured(1280, 720) // 3, [], {}, 0
    for f in range(80):
        n += f % 6 != 0
        im = back.copy()
        if 25 <= f < 65:
            at[f] = (100 + 28 * (n - 21), 60 + 8 * (n - 21) + 0.25 * (n - 21) ** 2)
            cv2.circle(im, tuple(int(v) for v in at[f]), 9, (240, 240, 240), -1)
        frames.append(im)
    clip = str(tmp_path / "repeat.mp4")
    _write(clip, frames, 60)
    pts = {p.frame_idx: p for p in _bare_tracker(_BlobYolo((720, 1280))).track_video(clip)[0]}
    assert min(pts) <= 26 and max(pts) >= 63
    assert max(np.hypot(pts[f].x - x, pts[f].y - y) for f, (x, y) in at.items() if f % 6 and f in pts) < 3


def test_slow_motion_flight_is_followed_to_the_end(tmp_path):
    """120 fps: a flying ball moves 3 px per frame, which the old fixed limit took for a ball that had stopped."""
    path = {f: (100 + 1.5 * (f - 5), 200 + 3.0 * (f - 5)) for f in range(5, 90)}
    clip = str(tmp_path / "slow.mp4")
    _write_clip(clip, 720, 1280, path, 110)
    t = _bare_tracker(_BlobYolo((1280, 720)))
    got = t._refine_flight(clip, t.model, [2], [(f, *path[f], 0.9, 10.0) for f in range(5, 25)], 720, 1280, 110, fps=120.0)
    assert (got[0][0], got[-1][0]) == (5, 89)


def test_caught_ball_hits_from_the_scan_are_dropped(tmp_path):
    path = {f: (60 + 12 * (f - 5), 100 + 5 * (f - 5)) for f in range(5, 30)}
    held = {f: (path[29][0] + 1.0, path[29][1] + 1.0) for f in range(30, 36)}
    clip = str(tmp_path / "caught.mp4")
    _write_clip(clip, 640, 360, {**path, **held}, 50)
    t = _bare_tracker(_BlobYolo((360, 640)))
    seen = [(f, *{**path, **held}[f], 0.9, 10.0) for f in range(8, 36)]
    got = t._refine_flight(clip, t.model, [2], seen, 640, 360, 50)
    assert (got[0][0], got[-1][0]) == (5, 29)


def test_ball_lost_by_the_model_is_bridged_by_its_own_picture(tmp_path):
    """The model went blind for 11 frames while the ball crossed the goal bar; release was lost."""
    path = {f: (80 + 9 * (f - 5), 90 + 4 * (f - 5)) for f in range(5, 45)}
    clip = str(tmp_path / "blind.mp4")
    back = _textured(640, 360) // 3
    frames = []
    for f in range(55):
        im = back.copy()
        if f in path:
            cv2.circle(im, tuple(int(v) for v in path[f]), 7, (240, 240, 240), -1)
        frames.append(im)
    _write(clip, frames, 60)
    t = _bare_tracker(_BlobYolo((360, 640)))
    look = t._ball_in_window
    t._ball_in_window = lambda f, *a: [] if 10 <= f <= 20 else look(f, *a)
    seen = [(f, *path[f], 0.9, 14.0) for f in range(21, 45)]
    got = {h[0]: h for h in t._refine_flight(clip, t.model, [2], seen, 640, 360, 55, fps=60.0)}
    assert min(got) == 5 and set(range(5, 45)) == set(got)
    assert max(np.hypot(got[f][1] - path[f][0], got[f][2] - path[f][1]) for f in range(10, 21)) < 2.5


def test_long_30fps_clips_are_not_thinned_out(tmp_path):
    """Every second frame was skipped in any clip over 300 frames; at 30 fps that leaves 4-5 looks at a pitch."""
    seen = []

    class Count(_BlobYolo):
        def predict(self, img, **kw):
            seen.append(1)
            return super().predict(img, **kw)
    for fps, expect in ((30, 320), (120, 160)):
        clip = str(tmp_path / f"{fps}.mp4")
        _write(clip, [np.zeros((90, 160, 3), np.uint8)] * 320, fps)
        t = _bare_tracker(Count((90, 160)))
        t._motion_hits = lambda *a, **k: []
        seen.clear()
        t.track_video(clip)
        assert len(seen) == expect


def test_scattered_hits_give_no_answer_instead_of_a_made_up_pitch(tmp_path):
    """'test real world' f41-48: five unrelated hits happened to line up and became a pitch with a speed."""
    clip = str(tmp_path / "junk.mp4")
    at = {10: (60, 60), 11: (95, 75), 13: (165, 105), 15: (235, 135), 17: (305, 165)}
    _write_clip(clip, 640, 360, at, 40)
    t = _bare_tracker(_BlobYolo((360, 640)))
    assert t.track_video(clip)[0] == []


def test_motion_finds_the_pitch_when_the_model_only_sees_something_else(tmp_path):
    """Brown ball the model does not know, and a slow white thing it does: the ball must win."""
    back, frames = np.full((360, 640, 3), 90, np.uint8), []
    ball = {f: (100 + 22 * (f - 10), 80 + 3 * (f - 10) + 0.4 * (f - 10) ** 2) for f in range(10, 30)}
    for f in range(45):
        im = back.copy()
        if f in ball:
            cv2.circle(im, tuple(int(v) for v in ball[f]), 8, (30, 80, 170), -1)
        frames.append(im)
    clip = str(tmp_path / "brown.mp4")
    _write(clip, frames)

    class SeesOnlyWhite(_BlobYolo):
        def predict(self, img, **kw):
            return super().predict(np.where(img > 200, img, 0).astype(np.uint8), **kw)
    pts = _bare_tracker(SeesOnlyWhite((360, 640))).track_video(clip)[0]
    assert pts and pts[0].frame_idx <= 13 and pts[-1].frame_idx >= 27
    assert max(np.hypot(p.x - ball[p.frame_idx][0], p.y - ball[p.frame_idx][1]) for p in pts) < 8


def test_normal_mode_uses_the_same_ball_models(tmp_path):
    """Normal mode swapped in a generic model that missed 3 of 5 real throws the ball models follow."""
    path = {f: (40 + 15 * (f - 10), 60 + 6 * (f - 10)) for f in range(10, 41)}
    clip = str(tmp_path / "n.mp4")
    _write_clip(clip, 640, 360, path, 60)
    t = _bare_tracker(_BlobYolo((360, 640)))
    a, b = (t.track_video(clip, mode=m)[0] for m in ("baseball", "normal"))
    assert a == b and len(a) == 31


def test_frames_are_right_in_videos_where_jumping_is_not_exact(tmp_path, monkeypatch):
    """Variable frame rate phone clip: jumping to frame 141 landed on 144, so the wrong pictures were searched."""
    path = {f: (40 + 15 * (f - 10), 60 + 6 * (f - 10)) for f in range(10, 41)}
    clip = str(tmp_path / "vfr.mp4")
    _write_clip(clip, 640, 360, path, 60)
    real = cv2.VideoCapture

    class Inexact:
        def __init__(self, p):
            self.c = real(p)

        def set(self, prop, v):
            return self.c.set(prop, v + 3 if v else v)

        def __getattr__(self, name):
            return getattr(self.c, name)
    monkeypatch.setattr(cv2, "VideoCapture", Inexact)
    pts = _bare_tracker(_BlobYolo((360, 640))).track_video(clip, time_window=(0.2, 1.5))[0]
    assert (pts[0].frame_idx, pts[-1].frame_idx) == (10, 40)
    assert max(np.hypot(p.x - path[p.frame_idx][0], p.y - path[p.frame_idx][1]) for p in pts) < 2


def test_a_pitch_is_found_in_a_long_busy_clip():
    """Over 30 s of movement every spot had been hit five times, so the pitch was dropped as background."""
    rng = np.random.default_rng(1)
    noise = [(f, *rng.uniform((0, 0), (1080, 1920)), 0.7, rng.uniform(15, 80)) for f in range(900) for _ in range(20)]
    pitch = [(f, 300 + 12 * (f - 840), 500 + 20 * (f - 840), 0.7, 40 - 1.2 * (f - 840)) for f in range(840, 858)]
    got = _frames(select_flight(sorted(noise + pitch), 1080, 1920, fps=30))
    assert got and abs(got[0] - 840) <= 2 and abs(got[-1] - 857) <= 2


def test_motion_finds_a_ball_the_model_never_sees_with_a_shaky_camera(tmp_path):
    """Brown ball filmed by hand: every edge in the picture moved, and the ball was lost among them."""
    big = _textured(840, 560, seed=3)
    shake = [(int(60 + 40 * np.sin(f / 3)), int(60 + 30 * np.sin(f / 4))) for f in range(45)]
    ball = {f: (90 + 22 * (f - 10), 80 + 3 * (f - 10) + 0.4 * (f - 10) ** 2) for f in range(10, 30)}
    frames = []
    for f, (x, y) in enumerate(shake):
        im = big[y:y + 360, x:x + 640].copy()
        if f in ball:
            cv2.circle(im, tuple(int(v) for v in ball[f]), 9, (20, 60, 230), -1)
        frames.append(im)
    clip = str(tmp_path / "shaky_brown.mp4")
    _write(clip, frames)

    class Blind(_BlobYolo):
        def predict(self, img, **kw):
            return super().predict(np.zeros_like(img), **kw)
    seen = {}
    t = _bare_tracker(Blind((360, 640)))
    find = t._motion_hits
    t._motion_hits = lambda *a: seen.setdefault("hits", find(*a))
    t.track_video(clip)
    on_ball = {h[0] for h in seen["hits"] if h[0] in ball and np.hypot(h[1] - ball[h[0]][0], h[2] - ball[h[0]][1]) < 6}
    assert len(on_ball) >= 15


def test_the_arm_swing_before_release_is_cut_off():
    """120 fps clip: the ball was followed 9 frames back into the hand. Measured positions, release at f43."""
    swing = [(35, 195, 763), (36, 232, 747), (37, 248, 720), (38, 274, 697), (39, 298, 672), (40, 315, 654), (41, 333, 632), (42, 348, 621)]
    flight = [(43, 361, 614), (44, 372, 618), (45, 377, 620), (46, 381, 621), (47, 384, 621), (48, 388, 623), (49, 392, 626), (50, 396, 629),
              (51, 398, 632), (52, 401, 636), (53, 404, 638), (54, 406, 641), (55, 408, 645), (56, 410, 648), (57, 412, 651), (58, 414, 655),
              (59, 416, 658), (60, 417, 661), (61, 419, 665), (62, 420, 667), (63, 422, 671), (64, 423, 674), (65, 424, 678), (66, 425, 681)]
    hits = [(f, x, y, 0.8, 30.0) for f, x, y in swing + flight]
    assert abs(trim_windup(hits, 120)[0][0] - 43) <= 1
    assert trim_windup(hits[8:], 120) == hits[8:]


def test_a_lob_seen_over_its_top_is_not_cut():
    """Up, over the top and down again at 30 fps is all gravity: 135 ball widths a second, every second."""
    lob = [(f, 100 + 9 * f, 300 - 22 * f + 0.5 * 135 * 12 / 900 * f * f, 0.8, 12.0) for f in range(24)]
    assert trim_windup(lob, 30) == lob


def test_a_weak_path_does_not_stop_the_search_for_a_better_one(tmp_path):
    """'test real world' 5-8.5 s: a swinging bat was tried first and turned out weak; the pitch was never looked at."""
    bat = [(f, 100 + 40 * (f - 40), 300, 0.9, 10.0) for f in range(40, 50)]
    pitch = [(f, 60 + 8 * (f - 5), 60 + 4 * (f - 5), 0.9, 10.0) for f in range(5, 25)]
    clip = str(tmp_path / "two.mp4")
    _write_clip(clip, 640, 360, {}, 60)
    t = _bare_tracker(_BlobYolo((360, 640)))
    t._motion_hits = lambda *a, **k: sorted(bat + pitch)
    t._refine_flight = lambda video, model, classes, flight, *a, **k: flight[:5] if flight[0][0] >= 40 else flight
    got = t.track_video(clip)[0]
    assert got and (got[0].frame_idx, got[-1].frame_idx) == (5, 24)


def test_a_ball_found_by_motion_keeps_its_whole_flight(tmp_path):
    """'test real world': the model saw the brown ball only in mid-flight, so 11 of 18 frames were kept and the
    speed came out 60% too high (77.9 mph)."""
    ball = {f: (100 + 22 * (f - 10), 80 + 3 * (f - 10) + 0.4 * (f - 10) ** 2) for f in range(10, 30)}
    frames = []
    for f in range(45):
        im = np.full((360, 640, 3), 50, np.uint8)
        if f in ball:
            blue = 170 if 18 <= f <= 21 else 30  # the stand-in model sees only what is bright in blue
            cv2.circle(im, tuple(int(v) for v in ball[f]), 8, (blue, 80, 230), -1)
        frames.append(im)
    clip = str(tmp_path / "half.mp4")
    _write(clip, frames)
    pts = _bare_tracker(_BlobYolo((360, 640))).track_video(clip)[0]
    assert pts and pts[0].frame_idx <= 12 and pts[-1].frame_idx >= 28


def test_an_arm_does_not_replace_a_fair_path(tmp_path):
    """Portrait clip: the model followed the pitch, but a longer arm swing found by motion scored higher and won."""
    pitch = [(f, 60 + 4.5 * (f - 25), 60 + 2 * (f - 25), 0.9, 10.0) for f in range(25, 45)]
    arm = [(f, 60 + 25 * (f - 5), 300, 0.7, 10.0) for f in range(5, 22)]
    clip = str(tmp_path / "arm.mp4")
    _write_clip(clip, 640, 360, {f: (x, y) for f, x, y, *_ in pitch}, 60)
    t = _bare_tracker(_BlobYolo((360, 640)))
    t._motion_hits = lambda *a, **k: arm
    t._refine_flight = lambda video, model, classes, flight, *a, **k: flight
    got = t.track_video(clip)[0]
    assert got and got[0].frame_idx >= 24
