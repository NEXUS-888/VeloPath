"""
Finds the ball in a pitch video: YOLO detections, camera motion, path selection and refinement along the path.
"""
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple, Callable
from itertools import chain, islice
import os
import cv2
import numpy as np
from scipy.interpolate import interp1d


@dataclass
class TrajectoryPoint:
    """Represents the ball centroid at a given frame."""
    frame_idx: int
    x: float
    y: float
    conf: float = 1.0
    radius: float = 10.0


def interpolate_missing_frames(
    points: List[TrajectoryPoint],
    start_frame: int,
    end_frame: int
) -> List[TrajectoryPoint]:
    """
    Fills in missed detection frames using cubic or linear spline interpolation.
    """
    if not points:
        return []

    frame_map = {}
    for p in points:
        if p.frame_idx not in frame_map or p.conf > frame_map[p.frame_idx].conf:
            frame_map[p.frame_idx] = p
            
    sorted_frames = sorted(frame_map.keys())
    if len(sorted_frames) == 1:
        single = frame_map[sorted_frames[0]]
        return [
            TrajectoryPoint(frame_idx=f, x=single.x, y=single.y, conf=0.5, radius=single.radius)
            for f in range(start_frame, end_frame + 1)
        ]

    target_frames = np.arange(start_frame, end_frame + 1)
    known_frames = np.array(sorted_frames, dtype=float)
    known_x = np.array([frame_map[f].x for f in sorted_frames], dtype=float)
    known_y = np.array([frame_map[f].y for f in sorted_frames], dtype=float)

    try:
        from scipy.interpolate import PchipInterpolator
        if len(known_frames) >= 3:
            f_x = PchipInterpolator(known_frames, known_x, extrapolate=True)
            f_y = PchipInterpolator(known_frames, known_y, extrapolate=True)
        else:
            f_x = interp1d(known_frames, known_x, kind="linear", fill_value="extrapolate")
            f_y = interp1d(known_frames, known_y, kind="linear", fill_value="extrapolate")
    except Exception:
        f_x = interp1d(known_frames, known_x, kind="linear", fill_value="extrapolate")
        f_y = interp1d(known_frames, known_y, kind="linear", fill_value="extrapolate")

    interp_x = f_x(target_frames)
    interp_y = f_y(target_frames)

    result = []
    for f, x, y in zip(target_frames, interp_x, interp_y):
        int_f = int(f)
        if int_f in frame_map:
            result.append(frame_map[int_f])
        else:
            result.append(TrajectoryPoint(frame_idx=int_f, x=float(x), y=float(y), conf=0.6, radius=0.0))  # size not measured

    return result


def open_at(video_path: str, frame: int) -> cv2.VideoCapture:
    """The video, ready to read `frame`. Steps there one by one: jumping (CAP_PROP_POS_FRAMES) lands a few frames
    off in phone videos with a variable frame rate."""
    cap = cv2.VideoCapture(video_path)
    for _ in range(frame):
        if not cap.grab():
            break
    return cap


def predict_at(hits: List[tuple], f: int, k: int = 6) -> Tuple[float, float]:
    """Ball (x, y) at frame f from a quadratic through the k hits nearest in time. Local, so it follows
    paths that perspective bends, and extrapolates past the ends from the freshest hits."""
    near = sorted(hits, key=lambda h: abs(h[0] - f))[:k]
    t = [h[0] - f for h in near]  # centred on f: the constant term is the answer
    fit = np.polyfit(t, [h[1:3] for h in near], min(2, len(near) - 1))[-1]
    return float(fit[0]), float(fit[1])


def still_flying(hits: List[tuple], f: int, x: float, y: float, px: float, py: float) -> bool:
    """False when the ball stayed where it last was although the path (px, py) moves on: it is held or caught.
    Judged against the ball's own speed, so it holds at any frame rate."""
    n = min(hits, key=lambda h: abs(h[0] - f))
    ahead = np.array([px - n[1], py - n[2]])
    if np.hypot(x - px, y - py) < 0.25 * n[4]:
        return True  # where it should be (at the top of the arc a ball hardly moves in the picture)
    return float(ahead @ (x - n[1], y - n[2])) >= 0.3 * float(ahead @ ahead)  # progress along the path, not jitter


def same_ball(a: float, b: float) -> bool:
    """Box widths a and b in nearby frames can belong to one ball."""
    return 1 / 1.8 < max(1.0, a) / max(1.0, b) < 1.8


def pitch_motion(flight: List[tuple], fps: float) -> float:
    """How far the ball travels in its own widths, plus how much it grows or shrinks (flying along the view).
    0 when it is too slow for a pitch: 12 widths a second sideways is 2 mph, i.e. a person or a hand."""
    size = [max(1.0, float(h[4])) if len(h) > 4 else 1.0 for h in flight]
    travel = np.hypot(flight[-1][1] - flight[0][1], flight[-1][2] - flight[0][2]) / np.median(size)
    depth = abs(np.log2(np.mean(size[-3:]) / np.mean(size[:3])))
    # one doubling per second is a far faster ball than one width per second, hence the larger weight for speed
    return 0.0 if travel + 10.0 * depth < 12.0 * (flight[-1][0] - flight[0][0]) / fps else float(travel + 5.0 * depth)


def flight_score(flight: Optional[List[tuple]], fps: float) -> float:
    """0-20: how much a path looks like a pitch. On real clips correct tracks score 9-20; background, bats
    and arms stay under 8 once followed to both ends."""
    if not flight or len(flight) < 4:
        return 0.0
    seen = len(flight) / (flight[-1][0] - flight[0][0] + 1)
    return min(20.0, pitch_motion(flight, fps)) * min(1.0, (len(flight) - 3) / 5.0) * seen  # few or sparse hits prove little


def trim_stopped(flight: List[tuple]) -> List[tuple]:
    """Drops the ends where the ball no longer travels (in the glove, or still in the hand), keeping its first
    frame there. Hits in a glove jitter by a pixel or two, so each one alone can look like a slow ball."""
    for _ in range(2):  # the end, then the start
        end = flight[-1]
        spot = max(2.0, 0.35 * end[4])
        k = len(flight)
        while k > 1 and np.hypot(flight[k - 1][1] - end[1], flight[k - 1][2] - end[2]) <= spot:
            k -= 1
        before = flight[max(0, k - 6):k + 1]
        if k < len(flight) - 1 and len(before) >= 4:
            speed = np.hypot(before[-1][1] - before[0][1], before[-1][2] - before[0][2]) / abs(before[-1][0] - before[0][0])
            if speed * abs(end[0] - flight[k][0]) > 2.5 * spot:
                flight = flight[:k + 1]
        flight = flight[::-1]
    return flight


def trim_windup(flight: List[tuple], fps: float) -> List[tuple]:
    """Drops the start while the ball is still swung by the hand: there its path turns several times more sharply
    than gravity (135 ball widths/s2) can bend it. Only turning counts: flying away from the camera also looks like
    braking, but in a straight line. Only the first third is searched, as a bounce or the bat turns the ball too."""
    p = np.array([h[:3] for h in flight], dtype=float)
    bend = np.zeros(len(p))
    for i in range(2, len(p) // 3 + 1):
        a, b, c = p[max(0, i - 4)], p[i], p[min(len(p) - 1, i + 4)]
        v, w = (b - a)[1:] / (b - a)[0], (c - b)[1:] / (c - b)[0]
        sideways = abs(v[0] * w[1] - v[1] * w[0]) / max(1e-6, np.hypot(*w))
        bend[i] = sideways / ((c - a)[0] / 2) * fps ** 2 / (135.0 * max(1.0, flight[i][4]))
    return flight[int(np.argmax(bend)):] if bend.size and bend.max() > 4.0 else flight


def select_flight(hits: List[tuple], width: int, height: int, fps: float = 30.0,
                  tries: int = 20) -> Optional[List[tuple]]:
    """
    Picks the ball flight among per-frame detection hits (frame, x, y, conf, size), whatever the camera angle.
    Hits that stay at one spot are background. Paths start from three hits in line, grow hit by hit
    in both directions, and are scored by how much the ball travels (in ball widths) and changes size, not by how
    long they last: a ball carried in a hand lasts longer than a pitch.
    Returns one hit per frame, sorted by frame, or None.
    """
    if len(hits) < 4:
        return None
    hits = sorted(hits)
    h = np.asarray([p[:3] for p in hits], dtype=float)
    size = np.asarray([max(1.0, float(p[4])) if len(p) > 4 else 1.0 for p in hits])
    t, xy = h[:, 0], h[:, 1:3]
    tol = max(4.0, 0.006 * max(width, height))
    min_disp = 0.05 * min(width, height)
    max_gap = max(4, round(fps / 15))

    def background(i):
        near = slice(*np.searchsorted(t, (t[i] - fps, t[i] + fps + 1)))  # over a long clip every busy spot fills up
        same = t[near][np.hypot(*(xy[near] - xy[i]).T) < 0.4 * size[i]]
        return np.ptp(same) > 0.5 * fps and np.unique(same).size >= 5
    idx = np.array([i for i in range(len(h)) if not background(i)], dtype=int)
    by_frame: dict = {}
    for i in idx:
        by_frame.setdefault(int(t[i]), []).append(i)
    if len(by_frame) < 4:
        return None

    def grow(run):
        for step in (1, -1):
            last = None
            while True:
                end = max(run, key=lambda i: step * t[i])
                if end != last:
                    last, f, path = end, int(t[end]), [(t[i], *xy[i], 1.0, size[i]) for i in run]
                f += step
                if abs(f - t[end]) > max_gap:
                    break
                if f not in by_frame:
                    continue
                (px, py), (qx, qy) = predict_at(path, f), predict_at(path, f - step)
                speed = np.hypot(px - qx, py - qy)
                near = [(np.hypot(xy[i, 0] - px, xy[i, 1] - py), i) for i in by_frame[f] if same_ball(size[i], size[end])]
                if near and min(near)[0] < max(tol, 0.5 * speed) and still_flying(path, f, *xy[min(near)[1]], px, py):
                    run = run + [min(near)[1]]
        return sorted(run, key=lambda i: t[i])

    def score(run):
        travel = np.hypot(*(xy[run[-1]] - xy[run[0]]))
        first, last = size[run[:3]].mean(), size[run[-3:]].mean()
        still = travel < min_disp and max(first, last) < 1.5 * min(first, last)
        return 0.0 if still else flight_score([hits[i] for i in run], fps)

    def seeds():
        """Three hits of steady size, at most max_gap frames apart, that nearly line up at one speed: the `tries`
        straightest and closest in time from every frame, so a long busy clip is searched as well as a short one."""
        frames = sorted(by_frame)
        for n, f in enumerate(frames):
            found = []
            for m in range(n + 1, len(frames)):
                g = frames[m]
                if g - f > max_gap:
                    break
                i, j = (v.ravel() for v in np.meshgrid(by_frame[f], by_frame[g], indexing="ij"))
                ok = np.abs(np.log(size[i] / size[j])) < np.log(1.8)
                i, j = i[ok], j[ok]
                for h_ in frames[m + 1:m + 1 + max_gap]:
                    if h_ - g > max_gap:
                        break
                    k = np.asarray(by_frame[h_])
                    ahead = xy[j] + (xy[j] - xy[i]) * (h_ - g) / (g - f)
                    speed = np.hypot(*(xy[j] - xy[i]).T) / (g - f)
                    miss = np.hypot(*(ahead[:, None] - xy[k][None]).transpose(2, 0, 1))
                    ok = (miss < np.maximum(2 * tol, 0.5 * speed)[:, None]) & (np.abs(np.log(size[j][:, None] / size[k][None])) < np.log(1.8))
                    p, q = np.nonzero(ok)
                    bend = (miss[p, q] + 1.0) / (speed[p] + tol) * (h_ - f)
                    found += [(bend[n_], i[p[n_]], j[p[n_]], k[q[n_]]) for n_ in np.argsort(bend)[:tries]]
            yield from (s[1:] for s in sorted(found)[:tries])

    best, best_score, grown = None, 0.0, []
    for s in map(np.array, seeds()):
        if any(g.issuperset(s.tolist()) for g in grown):
            continue
        local = idx[np.abs(t[idx] - np.median(t[s])) <= 1.5 * max_gap]
        err = np.hypot(*(np.stack([np.polyval(np.polyfit(t[s], xy[s, k], 2), t[local]) for k in (0, 1)]) - xy[local].T))
        one_per_frame: dict = {}
        for i in local[np.argsort(err)][:np.count_nonzero(err < tol)]:
            one_per_frame.setdefault(int(t[i]), i)
        if len(one_per_frame) < 4:
            continue
        run = grow(list(one_per_frame.values()))
        grown.append(set(run))
        if score(run) > best_score:
            best, best_score = run, score(run)
    return [hits[i] for i in best] if best else None


class PitchTracker:
    """
    Tracks one pitch per video from release to catch (or bat); see track_video for the steps.
    """
    def __init__(self, model_path: Optional[str] = None):
        self.model = None
        self.device, self.device_name = "cpu", "CPU"

        try:
            from velopath.model_manager import resolve_model_path, get_acceleration_device
            self.device, self.device_name = get_acceleration_device()
            device_name = self.device_name
            if model_path is None:
                model_path = resolve_model_path(auto_download=True)
        except Exception as e:
            device_name = "CPU (Fallback)"
            print(f"[PitchTracker] Note on model manager: {e}")

        if self.device == "cpu":
            try:
                import torch
                if hasattr(torch, "set_num_threads"):
                    torch.set_num_threads(os.cpu_count() or 4)
            except Exception:
                pass
                
        if model_path and os.path.exists(model_path):
            try:
                from ultralytics import YOLO
                self.model = YOLO(model_path)
                if self.device == "0":
                    try:
                        self.model.to("cuda")
                    except Exception:
                        pass
                print(f"[PitchTracker] Loaded model weights from: {model_path}")
                print(f"[PitchTracker] Compute acceleration: {device_name}")
            except Exception as e:
                print(f"[PitchTracker] Note: Could not load YOLO: {e}")

        # hybrid: if the small fast model is present it scans whole frames; the big model above gets the windows it leaves empty
        self.scan_model = None
        try:
            from velopath.model_manager import resolve_small_model_path
            small = resolve_small_model_path()
            if small:
                from ultralytics import YOLO
                self.scan_model = YOLO(small, task="detect")
                if self.device == "0":
                    try:
                        self.scan_model.to("cuda")
                    except Exception:
                        pass
                print(f"[PitchTracker] Fast scan model: {small}")
        except Exception as e:
            print(f"[PitchTracker] Note: small scan model not used: {e}")

    @staticmethod
    def _class_ids(model, *names) -> Optional[List[int]]:
        """Class numbers of the given names in a YOLO model, or None when it has none of them."""
        return [int(k) for k, v in getattr(model, "names", {}).items() if str(v).lower() in names] or None

    def detect_color_motion_ball(
        self,
        frame: np.ndarray,
        prev_frame: Optional[np.ndarray],
        corridor: Tuple[float, float, float, float],
        ball_type: str = "auto",
        prev_frame2: Optional[np.ndarray] = None,
        return_all: bool = False,
        max_candidates: int = 6
    ) -> Any:
        """
        Detects bright yellow/neon tennis balls, white baseballs, red leather cricket balls,
        and hot pink training balls using adaptive HSV filtering, multi-frame differencing,
        and shape/streak-fit scoring.
        Returns: (cx, cy, radius, confidence) or None (or List of candidates if return_all=True).
        """
        if frame is None or prev_frame is None:
            return [] if return_all else None
        h, w = frame.shape[:2]
        c_x1, c_x2, c_y1, c_y2 = corridor
        roi_x1 = max(0, int(c_x1))
        roi_x2 = min(w, int(c_x2))
        roi_y1 = max(0, int(c_y1))
        roi_y2 = min(h, int(c_y2))
        if roi_x2 <= roi_x1 or roi_y2 <= roi_y1:
            return [] if return_all else None

        roi = frame[roi_y1:roi_y2, roi_x1:roi_x2]
        prev_roi = prev_frame[roi_y1:roi_y2, roi_x1:roi_x2]
        prev_roi2 = prev_frame2[roi_y1:roi_y2, roi_x1:roi_x2] if prev_frame2 is not None else None

        # Multi-frame motion difference inside corridor ROI
        diff1 = cv2.absdiff(roi, prev_roi)
        diff_gray1 = cv2.cvtColor(diff1, cv2.COLOR_BGR2GRAY)
        _, diff_thresh1 = cv2.threshold(diff_gray1, 18, 255, cv2.THRESH_BINARY)
        if prev_roi2 is not None:
            diff2 = cv2.absdiff(roi, prev_roi2)
            diff_gray2 = cv2.cvtColor(diff2, cv2.COLOR_BGR2GRAY)
            _, diff_thresh2 = cv2.threshold(diff_gray2, 18, 255, cv2.THRESH_BINARY)
            diff_thresh = cv2.bitwise_and(diff_thresh1, diff_thresh2)  # AND keeps only the ball at t (OR adds ghosts)
        else:
            diff_thresh = diff_thresh1

        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

        # 1. Optic-yellow / neon tennis / training ball mask (tolerant to motion blur and daylight)
        mask_yellow = cv2.inRange(hsv, (20, 50, 60), (55, 255, 255))

        # 2. High-brightness white/light baseball mask (saturation up to 75 allows grass-tinted motion blur)
        mask_white = cv2.inRange(hsv, (0, 0, 140), (180, 75, 255))

        # 3. Red / Terracotta leather cricket ball mask (wraps around 0/180)
        mask_red1 = cv2.inRange(hsv, (0, 30, 35), (18, 255, 255))
        mask_red2 = cv2.inRange(hsv, (165, 30, 35), (180, 255, 255))
        mask_red = cv2.bitwise_or(mask_red1, mask_red2)

        # 4. Hot Pink / Magenta cricket training ball mask
        mask_pink = cv2.inRange(hsv, (140, 30, 45), (178, 255, 255))

        # Build candidate masks based on ball_type
        if ball_type in ["pink", "pink_cricket", "training"]:
            colored_masks = [mask_pink]
            allow_white = False
        elif ball_type in ["red", "cricket", "leather_cricket"]:
            colored_masks = [mask_red]
            allow_white = False
        elif ball_type in ["tennis_cricket", "tennis", "yellow"]:
            colored_masks = [mask_yellow]
            allow_white = False
        elif ball_type == "baseball":
            colored_masks = []
            allow_white = True
        else:  # auto: check saturated chromatic balls first, only fallback to white if none found
            colored_masks = [mask_pink, mask_red, mask_yellow]
            allow_white = True

        # Resolution-adaptive area and radius limits
        scale = max(1.0, (w * h) / (640.0 * 360.0))
        sqrt_scale = float(np.sqrt(scale))
        min_area = max(8, int(2.5 * sqrt_scale))
        max_area = int(min(25000.0, 2500.0 * scale))
        min_r = max(2.5, 0.8 * sqrt_scale)
        max_r = max(35.0, 18.0 * sqrt_scale)

        def eval_contours(cnts):
            c_found = []
            for c in cnts:
                area = cv2.contourArea(c)
                if min_area <= area <= max_area:
                    perimeter = cv2.arcLength(c, True)
                    rx, ry, rw, rh = cv2.boundingRect(c)
                    aspect = max(rw, rh) / max(1.0, min(rw, rh))
                    thickness = min(rw, rh)
                    is_circ = (perimeter > 0) and ((4.0 * np.pi * area / (perimeter * perimeter)) >= 0.14)
                    is_streak = (aspect >= 1.6) and (thickness <= 14.0 * sqrt_scale)
                    if is_circ or is_streak:
                        (cx, cy), r = cv2.minEnclosingCircle(c)
                        if min_r <= r <= max_r or (is_streak and thickness >= min_r):
                            if (1.0 * sqrt_scale) <= r <= (14.0 * sqrt_scale):
                                size_fit = 1.0
                            else:
                                target_mid = 5.0 * sqrt_scale
                                size_fit = 1.0 / (1.0 + abs(r - target_mid) / (1.0 * target_mid))
                            area_bonus = min(2.5, max(0.5, (area / (min_area * 3.5)) ** 0.5))
                            shape_score = min(1.0, (4.0 * np.pi * area / (perimeter * perimeter))) if is_circ else 0.75
                            score = shape_score * size_fit * area_bonus
                            c_found.append((cx + roi_x1, cy + roi_y1, r, score))
            return c_found

        candidates = []
        for c_mask in colored_masks:
            masked = cv2.bitwise_and(c_mask, diff_thresh)
            cnts, _ = cv2.findContours(masked, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            candidates.extend(eval_contours(cnts))

        # Evaluate white mask when allowed
        if allow_white:
            masked = cv2.bitwise_and(mask_white, diff_thresh)
            cnts, _ = cv2.findContours(masked, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            candidates.extend(eval_contours(cnts))

        if candidates:
            candidates.sort(key=lambda item: item[3], reverse=True)
            if return_all:
                res_all = []
                for item in candidates[:max_candidates]:
                    c_conf = min(0.70, 0.35 + item[3] * 0.35)
                    res_all.append((item[0], item[1], item[2], c_conf))
                return res_all
            best = candidates[0]
            conf = min(0.70, 0.35 + best[3] * 0.35)
            return (best[0], best[1], best[2], conf)
        return [] if return_all else None

    def _yolo_hits(self, model, img, classes, imgsz: int, conf: float, ox: float = 0.0, oy: float = 0.0) -> List[tuple]:
        """Returns (cx, cy, conf, width, cls) for every box YOLO finds in img, in full-frame coordinates."""
        kwargs = {"conf": conf, "verbose": False, "imgsz": imgsz}
        if classes is not None:
            kwargs["classes"] = classes
        try:
            # half precision is faster on NVIDIA cards, but the GTX 16 series returns NaNs with it
            half = self.device == "0" and "GTX 16" not in getattr(self, "device_name", "")
            res = model.predict(img, device=self.device, half=half, **kwargs)[0].boxes
        except (RuntimeError, ValueError) as e:  # out of GPU memory, driver reset, GPU gone: finish the clip on the CPU
            if self.device == "cpu":
                raise
            print(f"[PitchTracker] {self.device_name} failed ({e}); continuing on the CPU.")
            self.device, self.device_name = "cpu", "CPU"
            res = model.predict(img, device="cpu", half=False, **kwargs)[0].boxes
        return [((b[0] + b[2]) / 2.0 + ox, (b[1] + b[3]) / 2.0 + oy, float(c), float(b[2] - b[0]), int(k))
                for b, c, k in zip(res.xyxy.tolist(), res.conf.tolist(), res.cls.tolist())]

    @staticmethod
    def _camera_step(before, frame):
        """(small grey picture, (dx, dy), change): how far the background moved since the picture `before`, and the
        largest brightness change. The shift is the median of nine tiles, so a pitcher walking past the lens
        (or the ball itself) is not taken for camera motion."""
        s = 320.0 / max(frame.shape[:2])
        now = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), None, fx=s, fy=s, interpolation=cv2.INTER_AREA).astype(np.float32)
        if before is None:
            return now, (0.0, 0.0), 255.0
        th, tw = now.shape[0] // 3, now.shape[1] // 3
        window = cv2.createHanningWindow((tw, th), cv2.CV_32F)
        shifts = []
        for y in range(0, 3 * th, th):
            for x in range(0, 3 * tw, tw):
                a, b = before[y:y + th, x:x + tw], now[y:y + th, x:x + tw]
                shifts.append(cv2.phaseCorrelate(a, b, window)[0] if min(a.std(), b.std()) > 4 else None)
        shifts = [v for v in shifts if v]  # plain sky or grass tells nothing
        dx, dy = np.median(shifts, axis=0) if len(shifts) >= 3 else (0.0, 0.0)
        return now, (dx / s, dy / s), float(np.abs(now - before).max())

    def _motion_hits(self, video_path, lo: int, hi: int, stride: int, ball_type: str, cam) -> List[tuple]:
        """Colour/motion candidates over the whole frame, for balls the model does not know. The earlier frames are
        shifted by the camera motion `cam` first, or every edge in a handheld video counts as moving."""
        cap = open_at(video_path, lo)
        hits, earlier = [], []  # earlier: the last two (frame number, frame), newest first
        for f in range(lo, hi):
            ret, frame = cap.read()
            if not ret or frame is None:
                break
            if f % stride == 0:
                h, w = frame.shape[:2]
                prev, prev2 = ([cv2.warpAffine(im, np.float32([[1, 0, cam[f, 0] - cam[g, 0]], [0, 1, cam[f, 1] - cam[g, 1]]]), (w, h),
                                               borderMode=cv2.BORDER_REPLICATE) for g, im in earlier] + [None, None])[:2]
                hits += [(f, x, y, c, 2.0 * r) for x, y, r, c in self.detect_color_motion_ball(
                    frame, prev, (0, w, 0, h), ball_type, prev2, return_all=True, max_candidates=20)]
                earlier = [(f, frame)] + earlier[:1]
        cap.release()
        return hits

    def _ball_in_window(self, f, frame, px, py, model, classes, win):
        """Yields ball candidates (f, x, y, conf, width) in a native-resolution window around (px, py), one list per
        model: the small one first, enlarged 2x (it sees far balls the big one misses), then the big one."""
        h, w = frame.shape[:2]
        x1 = int(min(max(0, px - win / 2), max(0, w - win)))
        y1 = int(min(max(0, py - win / 2), max(0, h - win)))
        for m, size in ((getattr(self, "scan_model", None), 2 * win), (model, win)):
            if m is not None:
                yield [(f, x, y, c, bw) for x, y, c, bw, _ in
                       self._yolo_hits(m, frame[y1:y1 + win, x1:x1 + win], classes, size, 0.05, x1, y1)]

    @staticmethod
    def _gate(width, height) -> float:
        return 2.0 * max(4.0, 0.006 * max(width, height))

    def _refine_flight(self, video_path, model, classes, flight, width, height, total_frames, win=320, fps=30.0, cam=None, scan=None, frames=None, moving=()):
        """Walks from the middle of the flight out to the release and to the catch, re-detecting the ball at native
        resolution in a small window around the predicted path. Where the models are blind (ball in front of a wall
        or a goal bar) the ball's own picture is matched instead; a match only counts between two model hits, so it
        can bridge a gap but never extend the flight. `cam` is the camera offset per frame (hits exclude it) and
        `scan` every full-frame hit, tried before the models are run again. `frames` lists the video frames to use when
        some are skipped; hits, cam and scan are then numbered by position in that list. `moving` are colour/motion
        hits, used where the models see nothing: a ball they do not know would lose the ends of its flight."""
        gate, pad = self._gate(width, height), max(6, round(fps / 10))
        frames = list(range(total_frames)) if frames is None else frames
        cam = np.zeros((len(frames), 2)) if cam is None else cam
        by_frame: dict = {}
        for h in scan or flight:
            by_frame.setdefault(int(h[0]), []).append(h)
        k = len(flight) // 4 if len(flight) >= 8 else 0  # the ends of the scan may be the hand or the glove: re-check them
        hits, matched = list(flight[k:len(flight) - k]), {}
        start = int(hits[0][0])
        patch = None

        def cut(frame, x, y, r):
            x, y = int(round(x)), int(round(y))
            return frame[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1]

        def look(f, frame):
            """True: the model sees the ball; False: only its picture matches; None: lost."""
            nonlocal patch
            ox, oy = cam[f]
            known = next((h for h in hits if h[0] == f), None)
            if known is None:
                last = min(hits, key=lambda h: abs(h[0] - f))
                guesses = [predict_at(hits, f)]
                gx, gy = predict_at(hits + list(matched.values()), f)
                if abs(f - last[0]) > 2:  # blind for a while: the matches may know better where it went
                    guesses.append((gx, gy))
                outside = not hits[0][0] < f < hits[-1][0]
                sure = (0.3 if abs(f - last[0]) > 2 else 0.1) if outside else 0.05  # going on after a gap takes a clear hit

                def fits(h):
                    return (h[3] >= sure and same_ball(h[4], last[4]) and distance(h) <= gate
                            and not (outside and not still_flying(hits, f, h[1], h[2], *nearest(h))))

                def nearest(h):
                    return min(guesses, key=lambda g: np.hypot(h[1] - g[0], h[2] - g[1]))

                def distance(h):
                    return np.hypot(h[1] - nearest(h)[0], h[2] - nearest(h)[1])

                def candidates():
                    yield by_frame.get(f, [])
                    for found in self._ball_in_window(f, frame, gx + ox, gy + oy, model, classes, win):
                        yield [(f, x - ox, y - oy, c, w) for _, x, y, c, w in found]
                    yield [h for h in moving if h[0] == f]
                known = next((min(ok, key=distance) for ok in ([h for h in c if fits(h)] for c in candidates()) if ok), None)
                if known is not None:
                    hits.append(known)
                    hits.sort()
            if known is not None:
                r = max(3, int(round(0.4 * known[4])))
                patch = (cut(frame, known[1] + ox, known[2] + oy, r), r, known[4])
                return True
            tpl, r, size = patch
            area = cut(frame, gx + ox, gy + oy, r + int(gate / 2))
            if min(area.shape[:2]) < 2 * r + 1 or tpl.shape[:2] != (2 * r + 1, 2 * r + 1):
                return None
            _, val, _, (mx, my) = cv2.minMaxLoc(cv2.matchTemplate(area, tpl, cv2.TM_CCOEFF_NORMED))
            if not val >= 0.65:  # NaN on a plain patch
                return None
            x0, y0 = (max(0, int(round(v)) - r - int(gate / 2)) for v in (gx + ox, gy + oy))
            matched[f] = (f, float(x0 + mx + r - ox), float(y0 + my + r - oy), 0.5 * float(val), size)
            return False

        def walk(frames, step):
            lost = 0
            for f, frame in frames:
                state = look(f, frame)
                lost = 0 if state else lost + (1 if state is None else 0)
                end = hits[-1][0] if step > 0 else hits[0][0]
                if lost > pad or (f - end) * step > 3 * pad:
                    return

        def read(a, b):
            at = frames[a]
            cap = open_at(video_path, at)
            try:
                for f in range(a, b):
                    while at < frames[f] and cap.grab():
                        at += 1
                    ret, frame = cap.read()
                    at += 1
                    if not ret or frame is None:
                        return
                    yield f, frame
            finally:
                cap.release()

        # videos only decode forwards: keep up to 300 MB of frames before the start for the walk back
        chunk = max(pad, int(3e8 // (width * height * 3)))

        def read_back(b):
            while b > 0:
                a = max(0, b - chunk)
                yield from reversed(list(read(a, b)))
                b = a
        base = max(0, start - chunk)
        video = read(base, len(frames))
        before = list(islice(video, start - base))
        first = next(video, None)
        if first:
            walk(chain([first], video), 1)
            look(*first)  # the picture of the ball where the walk back begins
            walk(chain(reversed(before), read_back(base)), -1)
        video.close()
        got, kept = {h[0] for h in hits}, []
        for f, m in sorted(matched.items()):  # matches were made looking one way: check them against both sides
            around = [h for h in hits if h[0] < f][-3:] + [h for h in hits if h[0] > f][:3]
            if f not in got and hits[0][0] < f < hits[-1][0]:
                x, y = predict_at(around, f)
                if np.hypot(m[1] - x, m[2] - y) <= max(3.0, 0.5 * m[4]):
                    kept.append(m)
        return trim_windup(trim_stopped(sorted(hits + kept)), fps)

    def track_video(
        self,
        video_path: str,
        conf_thresh: float = 0.15,
        ball_type: str = "auto",
        perspective: str = "auto",
        progress_callback: Optional[Callable[[float], None]] = None,
        mode: str = "baseball",
        time_window: Optional[Tuple[float, float]] = None,
    ) -> Tuple[List[TrajectoryPoint], float, Tuple[int, int]]:
        """
        1. Scan: YOLO on every frame (every second one in long high frame rate clips), and how far the camera
           moved: everything below works relative to the background, so a shaky phone is not a moving ball.
        2. Select: the path that moves most like a pitched ball (select_flight).
        3. Refine: native-resolution windows along the path fill gaps and recover the true ends.
        Returns measured ball centres from first to last flight frame, gaps filled by PCHIP.
        """
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise FileNotFoundError(f"Could not open video: {video_path}")
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        # only the user-marked pitch is searched: cost scales with the window, not the clip
        lo, hi = 0, total_frames
        if time_window:
            lo = max(0, min(total_frames, int(time_window[0] * fps)))
            hi = max(lo, min(total_frames, int(np.ceil(time_window[1] * fps)) + 1))
            cap.release()
            cap = open_at(video_path, lo)
        n = float(max(1, hi - lo))

        raw_persp = (perspective or "auto").lower().strip()
        is_normal = (mode or "baseball").lower().strip() in ["normal", "general"] or raw_persp in ["normal", "general"]
        # "normal" only means no strike zone: the ball is found the same way (the generic YOLO missed most throws)
        model = self.model
        classes = self._class_ids(model, "baseball", "ball", "sports ball")
        scanner = getattr(self, "scan_model", None) or model
        # home plate rides along in the ball scan for free; it anchors the strike zone (pipeline)
        plate_cls = None if is_normal else (self._class_ids(scanner, "homeplate") or [None])[0]
        scan_classes = classes + [plate_cls] if classes is not None and plate_cls is not None else classes
        # full-frame scan only seeds the flight; _refine_flight restores native resolution.
        # The small model was trained at 1280 and is cheap enough to scan there.
        scan_sz = 1280 if scanner is not model else 640
        stride = 1 if hi - lo <= 300 or fps < 50 else 2

        yolo_hits, plates = [], []
        cam, change, before = np.zeros((hi + 1, 2)), np.full(hi + 1, 255.0), None  # camera offset in px, picture change
        for f in range(lo, hi if model is not None else lo):
            ret, frame = cap.read()
            if not ret or frame is None:
                break
            before, (dx, dy), change[f] = self._camera_step(before, frame)
            cam[f:] += (dx, dy)
            if f % stride == 0:
                for x, y, c, w, k in self._yolo_hits(scanner, frame, scan_classes, scan_sz, conf_thresh):
                    if k == plate_cls:
                        plates.append((x, y, w))
                    else:
                        yolo_hits.append((f, x, y, c, w))
            if progress_callback:
                progress_callback(0.8 * (f - lo) / n)
        cap.release()
        # (cx, cy, width) of the plate; a few hits required so one stray box can't place the zone
        self.last_plate = tuple(float(v) for v in np.median(plates, axis=0)) if len(plates) >= 3 else None

        # Work in picture numbers and background coordinates. Some files repeat pictures (50 fps footage saved at
        # 60 fps): the ball seems to stop and jump, unless every picture counts once.
        repeat = [change[f] < 0.25 * np.median(change[max(lo, f - 6):f + 7]) for f in range(lo, hi)]
        frames = [f for f, r in zip(range(lo, hi), repeat) if not r]
        number = {f: i for i, f in enumerate(frames)}

        def settle(hits):
            return [(number[f], x - cam[f, 0], y - cam[f, 1], c, w) for f, x, y, c, w in hits if f in number]

        def in_picture(flight):
            return [(frames[i], x + cam[frames[i], 0], y + cam[frames[i], 1], c, w) for i, x, y, c, w in flight]

        def find(moving=()):
            """The best flight followed to both ends. A person, bat or glove can look like a pitch for a few frames; the
            whole path gives it away, so unless it is clearly a pitch the next best ones are tried too."""
            scan, moving, best = settle(yolo_hits), settle(moving), None
            hits = scan + moving
            for _ in range(3):
                flight = select_flight(hits, width, height, fps)
                if not flight:
                    break
                if model is None:
                    return flight
                whole = self._refine_flight(video_path, model, classes, flight, width, height, hi, fps=fps,
                                            cam=cam[frames], scan=scan, frames=frames, moving=moving)
                if pitch_motion(in_picture(whole), fps) and flight_score(whole, fps) > flight_score(best, fps):
                    best = whole  # moves against the background and in the picture: neither shake nor zoom fakes both
                if flight_score(best, fps) >= 10.0:
                    break
                used = set(whole) | set(flight)
                hits = [h for h in hits if h not in used]
            return best

        flight = find()
        if not flight and model is not None and max(width, height) > 1.5 * scan_sz:
            # ball can shrink below YOLO's reach at 640 on HD/portrait frames: one slower 1280 pass
            # (every other frame) before trusting colour/motion, which latches onto arms and sleeves
            cap = open_at(video_path, lo)
            for f in range(lo, hi):
                if progress_callback:
                    progress_callback(0.8 + 0.15 * (f - lo) / n)
                if f % 2 and cap.grab():
                    continue
                ret, frame = cap.read()
                if not ret or frame is None:
                    break
                yolo_hits += [(f, x, y, c, w) for x, y, c, w, _ in self._yolo_hits(model, frame, classes, 1280, conf_thresh)]
            cap.release()
            flight = find()
        if flight_score(flight, fps) < 10.0:
            # the model alone is not convincing, or saw only part of the flight (too few frames: speed too high): add
            # what moves. That includes arms, so ask for a clear path, and give no answer rather than a made-up one
            moved = find(self._motion_hits(video_path, lo, hi, stride, ball_type, cam))
            weak = flight_score(flight, fps) < 8.0
            if flight_score(moved, fps) >= 10.0 and (weak or moved[0][0] <= flight[0][0] and flight[-1][0] <= moved[-1][0]):
                flight = moved  # a fair path may be extended, not swapped for another one (an arm can score higher)
            elif weak:
                flight = None
        if progress_callback:
            progress_callback(1.0)

        if not flight:
            self.last_resolved_perspective = "normal" if is_normal else raw_persp
            return [], fps, (width, height)

        flight = in_picture(flight)
        dx, dy = flight[-1][1] - flight[0][1], flight[-1][2] - flight[0][2]
        if is_normal:
            self.last_resolved_perspective = "normal"
        elif raw_persp != "auto":
            self.last_resolved_perspective = raw_persp
        else:
            grow = np.mean([h[4] for h in flight[-3:]]) / max(1.0, np.mean([h[4] for h in flight[:3]]))
            if grow <= 1 / 1.5 or grow >= 1.5:  # ball shrinks flying away / grows flying toward the camera
                self.last_resolved_perspective = "behind_pitcher" if grow < 1 else "behind_catcher"
            else:
                self.last_resolved_perspective = "broadcast" if abs(dx) > abs(dy) else ("behind_catcher" if dy > 0 else "behind_pitcher")

        points = [TrajectoryPoint(frame_idx=int(f), x=float(x), y=float(y), conf=float(c), radius=float(w) / 2.0)
                  for f, x, y, c, w in flight]
        return interpolate_missing_frames(points, points[0].frame_idx, points[-1].frame_idx), fps, (width, height)
