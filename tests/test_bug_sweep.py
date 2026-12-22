"""Regressions from the full bug sweep: each of these crashed or gave a wrong answer before."""
import socket
import subprocess

import cv2
import numpy as np
import pytest

from velopath import launcher
from velopath.physics import calculate_advanced_velocity
from velopath.pipeline import rerender_pitch
from velopath.renderer import PitchRenderer, output_size
from velopath.scorebook import Game
from velopath.server import ensure_seekable
from velopath.strike_zone import PitchCallResult, StrikeZone

TRAJ = [{"frame": i, "x": 40 + 4 * i, "y": 40 + 2 * i} for i in range(2, 12)]


def make_clip(path, w, h, *codec, n=15):
    import imageio_ffmpeg
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
           "-s", f"{w}x{h}", "-r", "30", "-i", "-", *codec]
    with open(path, "wb") if codec[-1] == "-" else open(subprocess.os.devnull, "wb") as out:
        subprocess.run(cmd + ([] if codec[-1] == "-" else [str(path)]), input=np.full((n, h, w, 3), 60, np.uint8).tobytes(),
                       stdout=out, check=True)
    return str(path)


def frame_count(path):
    cap, n = cv2.VideoCapture(str(path)), 0
    while cap.read()[0]:
        n += 1
    cap.release()
    return n


@pytest.mark.parametrize("box", [(-30, 60, 40, 120), (60, -30, 120, 40), (290, 200, 350, 270), (400, 60, 460, 120)])
def test_zone_partly_or_fully_off_the_frame_draws_what_is_visible(box):
    frame = np.full((240, 320, 3), 60, np.uint8)
    out = PitchRenderer().draw_strike_zone(frame, StrikeZone(*box))
    assert out.shape == (240, 320, 3)
    assert (out != 60).any() == (box[0] < 320)


def test_strike_is_drawn_green_and_ball_red():
    for is_strike, channel in ((True, 1), (False, 2)):  # BGR
        call = PitchCallResult(is_strike, "STRIKE" if is_strike else "BALL", 1, 1, 0, 0, 9, 9, 0)
        b, g, r = PitchRenderer().draw_strike_zone(np.zeros((240, 320, 3), np.uint8), StrikeZone(60, 60, 120, 120), call)[60, 70]
        assert max((b, g, r)) == (b, g, r)[channel]
        assert not is_strike or b > r  # #00E676, not yellow-green


@pytest.mark.parametrize("call", ["STRIKE", "BALL", "BALL TRACKED"])
@pytest.mark.parametrize("width", [160, 270, 360])
def test_badge_fits_narrow_portrait_video(width, call):
    frame = np.zeros((480, width, 3), np.uint8)
    assert PitchRenderer().draw_minimal_badge(frame, 100.5, PitchCallResult(True, call, 1, 1, 0, 0, 9, 9, 0), "Ball Flight").any()


def test_odd_sized_video_renders(tmp_path):
    assert output_size(853, 480, 1920) == (852, 480)
    clip = make_clip(tmp_path / "odd.mp4", 213, 121, "-c:v", "libx264", "-pix_fmt", "yuv444p")
    res = rerender_pitch(clip, str(tmp_path / "out.mp4"), TRAJ, 60.5, None)
    assert res["video_resolution"] == {"width": 212, "height": 120}
    assert frame_count(tmp_path / "out.mp4") == 15


def test_failed_encode_is_an_error_not_a_broken_video(tmp_path):
    clip = make_clip(tmp_path / "a.mp4", 160, 120, "-pix_fmt", "yuv420p")
    with pytest.raises(RuntimeError, match="encod"):
        rerender_pitch(clip, str(tmp_path / "out.notaformat"), TRAJ, 60.5, None)


def test_browser_recording_without_length_becomes_usable(tmp_path):
    """MediaRecorder / piped WebM has no duration: OpenCV reports a negative frame count and nothing was tracked or drawn."""
    clip = make_clip(tmp_path / "rec.webm", 160, 120, "-c:v", "libvpx", "-deadline", "realtime", "-f", "webm", "-")
    assert cv2.VideoCapture(clip).get(cv2.CAP_PROP_FRAME_COUNT) <= 0
    ensure_seekable(clip)
    assert cv2.VideoCapture(clip).get(cv2.CAP_PROP_FRAME_COUNT) > 0 and frame_count(clip) == 15


def test_ensure_seekable_leaves_normal_and_broken_files_alone(tmp_path):
    clip = make_clip(tmp_path / "a.mp4", 160, 120, "-pix_fmt", "yuv420p")
    before = open(clip, "rb").read()
    ensure_seekable(clip)
    assert open(clip, "rb").read() == before
    (tmp_path / "junk.mp4").write_bytes(b"not a video")
    ensure_seekable(str(tmp_path / "junk.mp4"))
    assert (tmp_path / "junk.mp4").read_bytes() == b"not a video"


def test_log_records_the_final_count_of_strikeouts_and_walks():
    g = Game()
    for kind in ["strike"] * 3 + ["ball"] * 4:
        g.pitch(kind)
    assert [(e["balls"], e["strikes"]) for e in g.log] == [(0, 1), (0, 2), (0, 3), (1, 0), (2, 0), (3, 0), (4, 0)]
    assert g.log[2]["outs"] == 1 and g.count == (0, 0)


def test_third_out_is_logged_in_the_half_inning_it_ended():
    g = Game()
    for _ in range(9):
        g.pitch("strike")
    assert (g.inning, g.top) == (1, False)
    assert (g.log[-1]["inning"], g.log[-1]["top"], g.log[-1]["outs"]) == (1, True, 3)


def test_undo_history_does_not_copy_the_log_every_pitch():
    g = Game()
    for _ in range(3):
        g.pitch("foul")
    assert all("log" not in h for h in g.history)
    g.undo()
    assert len(g.log) == 2
    old = g.dump()
    old["history"] = [{**h, "log": g.log[:i]} for i, h in enumerate(old["history"])]  # games saved by earlier versions
    for h in old["history"]:
        h.pop("log_len")
    loaded = Game.load(old)
    loaded.undo()
    assert len(loaded.log) == 1


@pytest.mark.parametrize("mound,flight", [(54.0, 49.0), (50.0, 45.0)])
def test_intermediate_mounds_subtract_the_release_extension(mound, flight):
    assert calculate_advanced_velocity(mound, 30, 60)["effective_distance_ft"] == flight


def test_launcher_never_kills_another_program_on_the_port(monkeypatch):
    killed = []
    monkeypatch.setattr(launcher.subprocess, "run", lambda *a, **k: killed.append(a))
    with socket.socket() as s:  # some other app, not VeloPath
        s.bind(("127.0.0.1", 0))
        s.listen()
        port = s.getsockname()[1]
        assert launcher.check_and_free_port(port) != port
    assert killed == []
