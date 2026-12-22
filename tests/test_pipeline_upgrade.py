"""Measurement and compute upgrades: true plate crossing, ball-specific drag, mound distance in 3D, slow motion, CPU / GPU choice."""
import types

import cv2
import numpy as np
import pytest

from test_abs_call import H, W, blank_video, flight, run  # noqa: F401  (fixture)
from test_geometry3d import F, G, _blank_video, make_camera, taps
from velopath import launcher, model_manager
from velopath.geometry3d import camera_from_taps, fit_pitch_3d, zone_box
from velopath.physics import calculate_advanced_velocity, classify_pitch_type
from velopath.pipeline import rerender_pitch
from velopath.strike_zone import StrikeZone, evaluate_pitch
from velopath.tracker import PitchTracker


# ---- strike zone ----
def test_corner_call_uses_the_round_ball():
    zone = StrikeZone(0, 0, 170, 200)  # 10 px/in, ball radius 14.5px
    assert evaluate_pitch((170 + 10, 200 + 10), zone).is_strike  # 14.1px from the corner: touches
    assert not evaluate_pitch((170 + 12, 200 + 12), zone).is_strike  # 17px away, inside a square buffer only


@pytest.mark.parametrize("point,margin", [((85, 100), 9.95), ((170, 100), 1.45), ((190, 100), -0.55)])
def test_margin_says_how_close_the_call_was(point, margin):
    assert evaluate_pitch(point, StrikeZone(0, 0, 170, 200)).margin_in == pytest.approx(margin, abs=0.06)


def fly(project, x_at_plate, y_at_plate, mph=80.0, fps=120.0, start=660.0, stop=-40.0, ball=2.9):
    """Gravity + drag flight crossing the plate's front edge at (x, y); tracked until it is caught behind the plate."""
    vz = -mph * 17.6
    drag = 1.54e-4 * vz * vz
    T = (-vz - np.sqrt(vz * vz - 2 * drag * start)) / drag
    p0 = np.array([-15.0, 70.0, start])
    a = np.array([0.0, -G, drag])
    v0 = np.array([(x_at_plate - p0[0]) / T, (y_at_plate - p0[1] + 0.5 * G * T * T) / T, vz])
    out = []
    for i in range(300):
        p = p0 + v0 * (i / fps) + 0.5 * a * (i / fps) ** 2
        if p[2] < stop:
            break
        (u, v), Z = project(p)
        out.append({"frame": i, "x": float(u), "y": float(v), "d": float(F * ball / Z)})
    return out


@pytest.mark.parametrize("x,y,call", [(0, 30, "STRIKE"), (0, 21, "STRIKE"), (0, 16, "BALL"), (13, 30, "BALL"), (0, 42, "BALL")])
def test_3d_call_is_made_at_the_plate_not_at_the_glove(tmp_path, x, y, call):
    project = make_camera(tilt_deg=5.0)
    plate, rubber = taps(project)
    video = str(tmp_path / "v.mp4")
    traj = fly(project, x, y)
    _blank_video(video, 1920, 1080, 120, len(traj) + 2)
    res = rerender_pitch(video, str(tmp_path / "o.mp4"), traj, 60.5, None, max_dimension=None,
                         plate_corners=[list(map(float, p)) for p in plate], rubber_corners=[list(map(float, p)) for p in rubber])
    assert res["measurement"] == "3d" and res["call"] == call
    assert (res["plate_x_in"], res["plate_z_in"]) == pytest.approx((x, y), abs=1.5)
    u, v = project((x, y, 0))[0]
    assert (res["plate_crossing"]["x"], res["plate_crossing"]["y"]) == pytest.approx((u, v), abs=12)


def test_zone_box_follows_the_tilted_camera():
    project = make_camera(tilt_deg=8.0)
    box = zone_box(camera_from_taps(*taps(project), (1920, 1080)), 72.0)
    top, bottom = project((0, 0.535 * 72, 0))[0][1], project((0, 0.27 * 72, 0))[0][1]
    assert (box.y_min, box.y_max) == pytest.approx((top, bottom), abs=6)


# ---- physics ----
def test_little_league_mound_is_measured_in_3d_with_its_own_distance(tmp_path):
    def project(p, cam=make_camera()):
        return cam(p)
    rubber_z = 46 * 12 - 17.0
    plate = [project((s * 8.5, 0, 0))[0] for s in (-1, 1)]
    rubber = [project((s * 9.0, 10, rubber_z))[0] for s in (-1, 1)]  # Little League rubber is 18in wide
    traj = fly(project, 0, 28, mph=55.0, start=rubber_z - 48)
    video = str(tmp_path / "v.mp4")
    _blank_video(video, 1920, 1080, 120, len(traj) + 2)
    res = rerender_pitch(video, str(tmp_path / "o.mp4"), traj, 46.0, None, max_dimension=None,
                         plate_corners=[list(map(float, p)) for p in plate], rubber_corners=[list(map(float, p)) for p in rubber])
    assert res["measurement"] == "3d" and res["velocity_mph"] == pytest.approx(55.0, abs=2.5)


def test_bad_3d_fit_is_refused():
    project = make_camera()
    cam = camera_from_taps(*taps(project), (1920, 1080))
    rng = np.random.default_rng(1)
    n = 30
    assert fit_pitch_3d(range(n), rng.uniform(200, 900, (n, 2)), np.full(n, 12.0), 60, cam) is None


def test_light_balls_lose_more_speed():
    loss = {}
    for ball in ("auto", "tennis_cricket"):
        v = calculate_advanced_velocity(58.0, 30, 60, ball)
        loss[ball] = 1 - v["plate_velocity_mph"] / v["release_velocity_mph"]
    assert 0.07 < loss["auto"] < 0.11 and 0.25 < loss["tennis_cricket"] < 0.35
    # a yellow softball is still a softball
    assert calculate_advanced_velocity(43.0, 30, 60, "tennis_cricket") == calculate_advanced_velocity(43.0, 30, 60, "auto")


def test_drag_matches_the_flight_it_came_from():
    """Speed, distance and time must agree: integrating the drag law over the flight gives the measured time back."""
    v = calculate_advanced_velocity(60.5, 27, 60)
    x, speed, t, dt = 0.0, v["release_velocity_mph"] * 17.6, 0.0, 1e-5
    while x < 660:
        x += speed * dt
        speed -= 1.54e-4 * speed ** 2 * dt
        t += dt
    assert t == pytest.approx(27 / 60, rel=0.003) and speed / 17.6 == pytest.approx(v["plate_velocity_mph"], abs=0.15)


@pytest.mark.parametrize("mph,rise,side,name", [(93, 16, 7, "Four-seam"), (60, 14, -6, "Four-seam"), (91, 6, 15, "Sinker"),
                                                (88, 7, -2, "Cutter"), (84, 1, -5, "Slider"), (80, 1, -15, "Sweeper"), (76, -12, -8, "Curveball")])
def test_pitch_names_follow_movement(mph, rise, side, name):
    assert classify_pitch_type(mph, -rise, side) == name


def test_slow_motion_speed_uses_the_real_capture_rate(blank_video, tmp_path):  # noqa: F811
    traj = [{"frame": 5 + i, "x": 40 + 20 * i, "y": 200} for i in range(15)]
    slow = rerender_pitch(blank_video, str(tmp_path / "a.mp4"), traj, 60.5, None, max_dimension=None)
    real = rerender_pitch(blank_video, str(tmp_path / "b.mp4"), traj, 60.5, None, max_dimension=None, capture_fps=240)
    assert real["velocity_mph"] == pytest.approx(8 * slow["velocity_mph"], rel=0.01)  # file says 30 fps
    assert (real["fps"], real["capture_fps"]) == (30.0, 240)
    assert run(blank_video, tmp_path, flight(320, 240), None, capture_fps=240)["flight_time_ms"] == pytest.approx(14 / 240 * 1000, abs=0.1)


# ---- compute ----
class _Cuda:
    def __init__(self, works=True, name="NVIDIA GeForce RTX 3050 Laptop GPU"):
        self.works, self.name = works, name

    def install(self, monkeypatch):
        import torch
        monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
        monkeypatch.setattr(torch.cuda, "get_device_name", lambda i=0: self.name)

        def zeros(*a, **k):
            if not self.works:
                raise RuntimeError("no kernel image is available for execution on the device")
            return np.zeros(1)
        monkeypatch.setattr(torch, "zeros", zeros)


def test_gpu_is_used_only_if_it_can_really_compute(monkeypatch):
    monkeypatch.delenv("VELOPATH_DEVICE", raising=False)
    _Cuda().install(monkeypatch)
    assert model_manager.get_acceleration_device() == ("0", "NVIDIA GeForce RTX 3050 Laptop GPU")
    _Cuda(works=False).install(monkeypatch)
    assert model_manager.get_acceleration_device()[0] == "cpu"


def test_cpu_can_be_forced(monkeypatch):
    _Cuda().install(monkeypatch)
    monkeypatch.setenv("VELOPATH_DEVICE", "cpu")
    assert model_manager.get_acceleration_device() == ("cpu", "CPU")


@pytest.mark.parametrize("error", [RuntimeError("CUDA out of memory"), ValueError("Invalid CUDA 'device=0' requested")])  # Ultralytics raises the latter when the GPU is gone
def test_gpu_failure_mid_clip_continues_on_the_cpu(error):
    used = []

    class Model:
        def predict(self, img, device=None, **kw):
            used.append((device, kw.get("half", False)))
            if device == "0":
                raise error
            t = types.SimpleNamespace(tolist=lambda: [])
            return [types.SimpleNamespace(boxes=types.SimpleNamespace(xyxy=t, conf=t, cls=t))]

    t = PitchTracker.__new__(PitchTracker)
    t.device, t.device_name = "0", "NVIDIA GeForce RTX 3050"
    img = np.zeros((64, 64, 3), np.uint8)
    t._yolo_hits(Model(), img, None, 64, 0.1)
    t._yolo_hits(Model(), img, None, 64, 0.1)
    assert used == [("0", True), ("cpu", False), ("cpu", False)] and (t.device, t.device_name) == ("cpu", "CPU")


def test_motion_scan_runs_only_when_the_model_finds_no_flight(tmp_path, monkeypatch):
    from test_abs_call import _FakeModel
    path = str(tmp_path / "v.mp4")
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), 30, (W, H))
    for _ in range(30):
        out.write(np.zeros((H, W, 3), np.uint8))
    out.release()
    full_frame = []
    orig = PitchTracker.detect_color_motion_ball

    def spy(self, frame, prev, box, *a, **k):
        if box == (0, W, 0, H):
            full_frame.append(1)
        return orig(self, frame, prev, box, *a, **k)

    monkeypatch.setattr(PitchTracker, "detect_color_motion_ball", spy)
    t = PitchTracker.__new__(PitchTracker)
    t.model, t.device, t._normal_model = _FakeModel(), "cpu", None
    assert t.track_video(path)[0] and full_frame == []
    t.model = None
    t.track_video(path)
    assert len(full_frame) == 30


@pytest.mark.parametrize("gpu,index", [("NVIDIA GeForce RTX 3050", "cu126"), ("NVIDIA GeForce GTX 1060", "cu126"), ("NVIDIA GeForce RTX 5070", "cu128")])
def test_gpu_install_replaces_a_cpu_build(monkeypatch, gpu, index):
    cmds, ok = [], iter([False, True])
    monkeypatch.setattr(launcher, "nvidia_gpu_name", lambda: gpu)
    monkeypatch.setattr(launcher, "cuda_works", lambda: next(ok))
    monkeypatch.setattr(launcher.subprocess, "check_call", lambda c, **k: cmds.append(c))
    launcher.ensure_gpu_torch()
    assert len(cmds) == 1 and "--force-reinstall" in cmds[0] and cmds[0][-1].endswith(index)


def test_gpu_setup_does_nothing_without_an_nvidia_gpu_or_when_it_already_works(monkeypatch):
    monkeypatch.setattr(launcher.subprocess, "check_call", lambda *a, **k: pytest.fail("must not install"))
    monkeypatch.setattr(launcher, "cuda_works", lambda: False)
    monkeypatch.setattr(launcher, "nvidia_gpu_name", lambda: "")
    launcher.ensure_gpu_torch()
    monkeypatch.setattr(launcher, "cuda_works", lambda: True)
    monkeypatch.setattr(launcher, "nvidia_gpu_name", lambda: "NVIDIA GeForce RTX 3050")
    launcher.ensure_gpu_torch()
