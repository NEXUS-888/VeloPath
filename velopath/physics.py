"""
Physics and kinematics engine for pitch velocity, flight time, and movement break calculation.
"""
from math import exp
from typing import List, Tuple
import numpy as np

# diameter (in), drag k (1/in): the ball slows by k * v^2, k = rho * Cd * A / (2 m)
BALLS = {
    "baseball": (2.9, 1.54e-4),
    "softball": (3.82, 2.1e-4),
    "cricket": (2.83, 1.36e-4),
    "tennis": (2.6, 4.95e-4),  # light and fuzzy: loses about a third of its speed over a cricket pitch
}


def ball_spec(ball_type: str, distance_ft: float) -> Tuple[float, float]:
    """(diameter, drag k) from the ball the user chose, else from what is played at that distance."""
    if 40.0 <= distance_ft < 44.0:
        return BALLS["softball"]  # yellow balls included
    if ball_type in ("tennis_cricket", "tennis", "yellow"):
        return BALLS["tennis"]
    if ball_type in ("cricket", "leather_cricket", "red", "pink_cricket") or 56.0 <= distance_ft < 59.5:
        return BALLS["cricket"]
    return BALLS["baseball"]


def calculate_velocity_kmh(velocity_mph: float) -> float:
    """Convert velocity from MPH to km/h."""
    return round(float(velocity_mph * 1.60934), 1)


def calculate_advanced_velocity(
    distance_ft: float,
    elapsed_frames: float,
    fps: float,
    ball_type: str = "baseball"
) -> dict:
    """
    Release and plate speed from flight time under quadratic air drag (dv/dt = -k v^2, solved exactly).
    Accounts for:
    1. Pitcher release extension (e.g. 5.5 ft for regulation baseball).
    2. Drag of the ball actually thrown (see BALLS).
    The tracked flight is assumed to run from release to the glove/bat; a track that misses either
    end overstates speed, which is why the pipeline reports the +-1-frame error alongside it.
    
    Args:
        distance_ft: Presumed mound/bowler to plate/crease distance (e.g. 60.5, 58.0, 46.0, 43.0, 35.0).
        elapsed_frames: Number of elapsed frames between first and last tracked detection.
        fps: Video frames per second.
        ball_type: 'auto', 'baseball', 'tennis_cricket', ...; decides the drag (see ball_spec).
        
    Returns:
        Dictionary with:
            release_velocity_mph: Estimated speed at release point (MPH).
            release_velocity_kmh: Speed at release point (km/h).
            plate_velocity_mph: Estimated speed crossing the plate (MPH).
            plate_velocity_kmh: Speed crossing the plate (km/h).
            avg_velocity_mph: Average velocity over the flight (MPH).
            flight_time_ms: Total physical flight time (ms).
            effective_distance_ft: Release-to-plate distance used (ft).
            sport: Detected sport category based on distance.
    """
    if elapsed_frames <= 0 or fps <= 0 or distance_ft <= 0:
        raise ValueError("Inputs must be strictly positive.")

    # Determine sport category and nominal flight tunnel distance (subtracting release extension)
    if distance_ft >= 59.5:
        # MLB / High School / College Baseball (60.5 ft rubber to plate)
        # Pitcher release extension: ~5.5 ft (ball released 55.0 ft from plate)
        nominal_flight_dist = 55.0
        sport = "baseball"
    elif 56.0 <= distance_ft < 59.5:
        # Cricket: bowling crease to popping crease is 58.0 ft
        nominal_flight_dist = 58.0
        sport = "cricket"
    elif 50.0 <= distance_ft < 56.0:
        # Intermediate / Pony mounds (50 and 54 ft): ~5 ft release extension
        nominal_flight_dist = distance_ft - 5.0
        sport = "youth_baseball"
    elif 44.0 <= distance_ft < 50.0:
        # Little League / Youth Baseball (46.0 ft rubber to plate)
        nominal_flight_dist = 42.0
        sport = "youth_baseball"
    elif 40.0 <= distance_ft < 44.0:
        # Softball Fastpitch (43.0 ft rubber to plate)
        nominal_flight_dist = 40.0
        sport = "softball"
    else:
        # Casual throw / park / backyard (e.g. 30 - 38 ft)
        nominal_flight_dist = distance_ft
        sport = "casual_throw"

    effective_dist_ft = nominal_flight_dist
    time_s = elapsed_frames / float(fps)

    # Raw average velocity in feet per second
    v_avg_fps = effective_dist_ft / max(0.01, time_s)
    v_avg_mph = v_avg_fps * (3600.0 / 5280.0)

    # v falls as exp(-k x), so t = (exp(k D) - 1) / (k v_release)
    kd = ball_spec(ball_type, distance_ft)[1] * effective_dist_ft * 12.0
    v_release = v_avg_mph * (exp(kd) - 1.0) / kd
    release_mph = round(float(v_release), 1)
    plate_mph = round(float(v_release * exp(-kd)), 1)
    avg_mph = round(float(v_avg_mph), 1)

    # Full flight time in ms (actual measured elapsed time)
    full_flight_time_ms = round(float(time_s * 1000.0), 1)

    return {
        "release_velocity_mph": release_mph,
        "release_velocity_kmh": calculate_velocity_kmh(release_mph),
        "plate_velocity_mph": plate_mph,
        "plate_velocity_kmh": calculate_velocity_kmh(plate_mph),
        "avg_velocity_mph": avg_mph,
        "avg_velocity_kmh": calculate_velocity_kmh(avg_mph),
        "flight_time_ms": full_flight_time_ms,
        "effective_distance_ft": round(float(effective_dist_ft), 1),
        "sport": sport
    }


def calculate_pitch_break(
    trajectory_points: List[Tuple[float, float]],
    pixels_per_inch: float = 2.5
) -> Tuple[float, float]:
    """
    Calculate the horizontal and vertical pitch movement (break) relative to a
    hypothetical straight linear trajectory from release to plate.
    
    Args:
        trajectory_points: List of (x, y) coordinates from release to plate.
        pixels_per_inch: Spatial calibration factor.
        
    Returns:
        (horizontal_break_inches, vertical_break_inches)
    """
    if len(trajectory_points) < 3 or pixels_per_inch <= 0:
        return (0.0, 0.0)
        
    p_start = np.array(trajectory_points[0], dtype=np.float64)
    p_end = np.array(trajectory_points[-1], dtype=np.float64)
    
    # Linear baseline vector
    line_vec = p_end - p_start
    line_len = np.linalg.norm(line_vec)
    if line_len == 0:
        return (0.0, 0.0)
        
    # Calculate midpoint or maximum deviation
    # In pixel coordinates: x increases rightward, y increases downward
    mid_idx = len(trajectory_points) // 2
    actual_mid = np.array(trajectory_points[mid_idx], dtype=np.float64)
    
    # Expected linear position at this fraction of the flight
    fraction = mid_idx / (len(trajectory_points) - 1)
    linear_pos = p_start + fraction * line_vec
    
    deviation = actual_mid - linear_pos
    
    # Horizontal break: positive means breaking to the right, negative to the left
    horz_in = round(float(deviation[0] / pixels_per_inch), 1)
    # Vertical break: positive means breaking downward (drop), negative means rising
    vert_in = round(float(deviation[1] / pixels_per_inch), 1)
    
    return (horz_in, vert_in)


def classify_pitch_type(velocity_mph: float, vert_break_in: float, horz_break_in: float) -> str:
    """
    Pitch name from its spin movement in inches (vert_break_in: + = drop, gravity excluded).
    Movement decides, not speed: a 60 mph youth fastball rides like a 95 mph one, and an ordinary fastball
    runs 5-10in sideways. Speed only separates a sinker from a sweeper, which move alike (handedness is unknown).
    """
    rise, side = -vert_break_in, abs(horz_break_in)
    if rise >= 10.0:
        return "Four-seam"
    if rise <= -5.0:
        return "Curveball" if velocity_mph >= 45.0 else "Dropball"
    if side >= 10.0:
        return "Sinker" if velocity_mph >= 85.0 or rise >= 4.0 else "Sweeper"
    if rise >= 4.0:
        return "Cutter" if side < 5.0 else "Fastball"
    return "Fastball" if velocity_mph >= 90.0 else "Slider"
