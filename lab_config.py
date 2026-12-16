"""Shared teaching settings; these are not a particular machine's ratings."""
from math import isfinite

PROFILE_VERSION = "single_stage_2_to_1_v1"
DEFAULTS = {
    "input_P1": 100.0,
    "input_P2": 200.0,
    "input_T1": 300.0,
    "input_mass_flow": 0.10,
    "input_efficiency": 80,
}
P1_RANGE = (80.0, 120.0)       # kPa absolute
T1_RANGE = (280.0, 320.0)      # K
MASS_FLOW_RANGE = (0.01, 0.25) # kg/s; an illustrative capacity range
EFFICIENCY_RANGE = (0.50, 1.0) # Low values deliberately allow fault exercises.
RATIO_RANGE = (1.1, 3.0)       # Selected single-stage teaching envelope
TEMPERATURE_CAUTION = 400.0   # K (126.85 deg C), chosen teaching threshold
TEMPERATURE_LIMIT = 425.0     # K (151.85 deg C), chosen teaching threshold
POWER_CAUTION = 10.0          # kW, chosen teaching threshold
POWER_LIMIT = 12.0            # kW, chosen teaching threshold
MISSION_PRESSURE = 200.0      # kPa absolute
MISSION_FLOW = 0.10           # kg/s
MISSION_POWER = 7.5           # kW, a challenge target, not an equipment rating
MISSION_TEMPERATURE = 375.0   # K (101.85 deg C), challenge target


def celsius(temperature):
    return temperature - 273.15


def validate_profile(P1, P2, T1, mass_flow, efficiency):
    """Reject inputs outside the selected UI envelope; never clip results."""
    if not all(isfinite(x) for x in (P1, P2, T1, mass_flow, efficiency)):
        raise ValueError("Inputs must be finite numbers.")
    for name, value, bounds in (
        ("Absolute inlet pressure (kPa)", P1, P1_RANGE),
        ("Inlet temperature (K)", T1, T1_RANGE),
        ("Mass flow (kg/s)", mass_flow, MASS_FLOW_RANGE),
        ("Efficiency as a fraction", efficiency, EFFICIENCY_RANGE),
    ):
        if value < bounds[0]-1e-10 or value > bounds[1]+1e-10:
            raise ValueError(f"{name} must be between {bounds[0]:g} and {bounds[1]:g} in this teaching profile.")
    ratio = P2/P1
    if ratio < RATIO_RANGE[0]-1e-10 or ratio > RATIO_RANGE[1]+1e-10:
        raise ValueError(
            f"This single-stage teaching profile uses P2/P1 from {RATIO_RANGE[0]:g} to {RATIO_RANGE[1]:g}. "
            f"At P1={P1:g} kPa absolute, set P2 between {P1*RATIO_RANGE[0]:g} "
            f"and {P1*RATIO_RANGE[1]:g} kPa absolute."
        )
