import streamlit as st
from math import isclose
from lab_config import (
    RATIO_RANGE, TEMPERATURE_LIMIT, POWER_LIMIT, MISSION_PRESSURE,
    MISSION_FLOW, MISSION_POWER, MISSION_TEMPERATURE, celsius,
)


def evaluate_mission(P1, P2, T1, mass_flow, results):
    """Assess the current case, including the fixed mission inlet state."""
    return {
        "Inlet pressure = 100 kPa absolute": isclose(P1, 100, rel_tol=0, abs_tol=1e-6),
        "Inlet temperature = 300 K": isclose(T1, 300, rel_tol=0, abs_tol=1e-6),
        f"Stage ratio {RATIO_RANGE[0]:g}–{RATIO_RANGE[1]:g}": RATIO_RANGE[0]-1e-10 <= P2/P1 <= RATIO_RANGE[1]+1e-10,
        f"Outlet pressure >= {MISSION_PRESSURE:g} kPa absolute": P2 >= MISSION_PRESSURE,
        f"Mass flow >= {MISSION_FLOW:.2f} kg/s": mass_flow >= MISSION_FLOW,
        f"Power input <= {MISSION_POWER:g} kW": results["power"] <= MISSION_POWER,
        f"Actual outlet temperature <= {MISSION_TEMPERATURE:g} K": results["T2"] <= MISSION_TEMPERATURE,
    }


def show_mission(P1, P2, T1, mass_flow, results):
    """Check whether operating conditions meet the mission."""
    st.subheader("Mission: Match the Air Supply Requirements")
    st.write("Supply air at the required pressure and mass flow while meeting the chosen power and temperature targets.")
    st.markdown(
        f"**Required inlet conditions:** 100 kPa absolute and 300 K (26.85 °C).\n\n"
        f"**Mission targets:**\n"
        f"- Absolute outlet pressure: at least **{MISSION_PRESSURE:g} kPa**\n"
        f"- Mass flow: at least **{MISSION_FLOW:.2f} kg/s**\n"
        f"- Shaft-power input: no more than **{MISSION_POWER:g} kW**\n"
        f"- Actual outlet temperature: no more than **{MISSION_TEMPERATURE:g} K ({celsius(MISSION_TEMPERATURE):.2f} °C)**\n"
        f"- Stay inside the **{RATIO_RANGE[0]:g}–{RATIO_RANGE[1]:g}** stage-ratio teaching range."
    )
    st.caption("These challenge targets are deliberately stricter than the dashboard warning thresholds. They are not equipment ratings.")
    # Keep mission inlet conditions consistent.
    if not (isclose(P1, 100, rel_tol=0, abs_tol=1e-6) and isclose(T1, 300, rel_tol=0, abs_tol=1e-6)):
        st.warning("To attempt this challenge, set inlet temperature to 300 K and inlet pressure to 100 kPa absolute.")
        return
    st.write("Adjust outlet pressure, mass flow and efficiency, then click Check Mission.")
    if st.button("Check Mission"):
        checks = evaluate_mission(P1, P2, T1, mass_flow, results)
        values = [f"{P1:.2f} kPa", f"{T1:.2f} K", f"{P2/P1:.2f}",
                  f"{P2:.2f} kPa", f"{mass_flow:.2f} kg/s",
                  f"{results['power']:.2f} kW", f"{results['T2']:.2f} K ({celsius(results['T2']):.2f} °C)"]
        st.table({"Requirement": list(checks), "Current value": values,
                  "Result": ["PASS" if passed else "FAIL" for passed in checks.values()]})
        if all(checks.values()):
            st.success("Mission complete! All targets are met!")
        else:
            st.warning("Mission incomplete. Adjust conditions and try again!")
            st.info("At fixed inlet conditions and outlet pressure, increasing isentropic efficiency reduces shaft-power input and outlet temperature. Keep the pressure and flow supply targets satisfied.")


# Troubleshooting challenges extend the original supply mission.
FAULTS = {
    "Excessive outlet temperature": {
        "inputs": (100.0, 200.0, 300.0, 0.10, 50),
        "diagnosis": "Low isentropic efficiency",
        "minimum_efficiency": 0.80,
    },
    "Low compressor efficiency": {
        "inputs": (100.0, 200.0, 300.0, 0.10, 60),
        "diagnosis": "Low isentropic efficiency",
        "minimum_efficiency": 0.80,
    },
    "Excessive power consumption": {
        "inputs": (100.0, 200.0, 300.0, 0.20, 80),
        "diagnosis": "High mass flow increases shaft-power demand",
        "minimum_efficiency": 0.80,
    },
    "Insufficient air supply": {
        "inputs": (100.0, 200.0, 300.0, 0.05, 80),
        "diagnosis": "Insufficient mass flow",
        "minimum_efficiency": 0.80,
    },
}


def load_fault(name):
    keys = ("input_P1", "input_P2", "input_T1", "input_mass_flow", "input_efficiency")
    for key, value in zip(keys, FAULTS[name]["inputs"]):
        st.session_state[key] = value
    st.session_state["compressor_running"] = True
    st.session_state["loaded_fault"] = name


def evaluate_repair(name, P1, P2, T1, mass_flow, efficiency, results):
    """Engineering checks use the current case, not a stored pass flag."""
    return {
        "Inlet pressure = 100 kPa absolute": isclose(P1, 100, abs_tol=1e-6, rel_tol=0),
        "Inlet temperature = 300 K": isclose(T1, 300, abs_tol=1e-6, rel_tol=0),
        f"Stage ratio {RATIO_RANGE[0]:g}–{RATIO_RANGE[1]:g}": RATIO_RANGE[0]-1e-10 <= P2/P1 <= RATIO_RANGE[1]+1e-10,
        f"Outlet pressure >= {MISSION_PRESSURE:g} kPa absolute": P2 >= MISSION_PRESSURE,
        f"Mass flow >= {MISSION_FLOW:.2f} kg/s": mass_flow >= MISSION_FLOW,
        "Efficiency >= 80%": efficiency >= FAULTS[name]["minimum_efficiency"],
        f"Actual outlet temperature <= {TEMPERATURE_LIMIT:g} K": results["T2"] <= TEMPERATURE_LIMIT,
        f"Shaft-power input <= {POWER_LIMIT:g} kW": results["power"] <= POWER_LIMIT,
    }


def show_troubleshooting(P1, P2, T1, mass_flow, efficiency, results):
    st.subheader("Fault Diagnosis & Repair")
    st.write("Load a simulated fault, inspect the dashboard, choose its cause, and correct the operating inputs in the sidebar. These scenarios change specified inputs; no mechanical fault physics is inferred.")
    name = st.selectbox("Troubleshooting scenario", list(FAULTS), key="fault_selection")
    st.button("Load selected fault", on_click=load_fault, args=(name,))
    if st.session_state.get("loaded_fault") != name:
        st.info("Click Load selected fault to begin this scenario.")
        return
    st.caption(
        f"Repair targets: P1=100 kPa absolute, T1=300 K, P2 at least {MISSION_PRESSURE:g} kPa absolute, "
        f"stage ratio {RATIO_RANGE[0]:g}–{RATIO_RANGE[1]:g}, mass flow at least {MISSION_FLOW:.2f} kg/s, "
        f"efficiency at least 80%, outlet temperature at most {TEMPERATURE_LIMIT:g} K "
        f"({celsius(TEMPERATURE_LIMIT):.2f} °C), power at most {POWER_LIMIT:g} kW. Educational targets only."
    )
    diagnosis = st.selectbox("Diagnose the loaded fault", ["Choose a cause", "Low isentropic efficiency", "High mass flow increases shaft-power demand", "Insufficient mass flow"], key="diagnosis_"+name)
    if st.button("Check diagnosis and repair"):
        correct = diagnosis == FAULTS[name]["diagnosis"]
        st.success("Diagnosis matches the loaded scenario.") if correct else st.warning("Reconsider which input was changed when the fault was loaded.")
        if results is None:
            st.warning("Start the compressor with valid inputs before checking the repair.")
            return
        checks = evaluate_repair(name, P1, P2, T1, mass_flow, efficiency, results)
        st.table({"Repair requirement": list(checks), "Result": ["PASS" if value else "FAIL" for value in checks.values()]})
        if correct and all(checks.values()):
            st.success("Fault resolved: diagnosis and all repair targets pass.")
        else:
            st.warning("Repair not complete. Use the failed requirements to guide your next adjustment.")
        st.caption("Adjusting efficiency represents restoring an assumed performance parameter, not physically repairing real equipment. Results clear when inputs change; click Check again to reassess.")
