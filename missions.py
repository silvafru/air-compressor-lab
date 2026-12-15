import streamlit as st
from math import isclose


def show_mission(P1, P2, T1, mass_flow, results):
    """Check whether operating conditions meet the mission."""

    st.subheader("Mission: Match the Air Supply Requirements")

    st.write(
        "Supply air at the required pressure and mass flow while "
        "keeping compressor power and outlet temperature within "
        "the given limits."
    )

    st.markdown(
        """
        **Required inlet conditions**
        - Absolute inlet pressure: **100 kPa**
        - Inlet temperature: **300 K**

        **Mission targets**
        - Absolute outlet pressure: **at least 500 kPa**
        - Mass flow rate: **at least 0.10 kg/s**
        - Shaft-power input: **no more than 20 kW**
        - Actual outlet temperature: **no more than 500 K**
        """
    )


    # Keep mission inlet conditions consistent.
    si_pressure = isclose(P1, 100.0, rel_tol=0, abs_tol=0.000001)
    si_temperature = isclose(T1, 300.0, rel_tol=0, abs_tol=0.000001)

    if not (si_pressure and si_temperature):
        st.warning(
            "To attempt this challege, set inlet temp to 300K and inlet pressure to "
            "100 kPa absolute."
        )
        return

    st.write(
        "Make changes to mass flow, outlet pressure, and efficiency"
        " then click [Check Mission]."
    )

    if st.button("Check Mission"):
        pressure_pass = P2 >= 500.0
        flow_pass = mass_flow >= 0.10
        power_pass = results["power"] <= 20.0
        temperature_pass = results["T2"] <= 500.0

        checks = [pressure_pass, flow_pass, power_pass, temperature_pass]

        st.table({
            "Requirement": [
                "Outlet pressure >= 500 kPa absolute",
                "Mass flow >= 0.10 kg/s",
                "Power input <= 20 kW",
                "Actual outlet temperature <= 500 K",
            ],
            "Current value": [
                f"{P2:.2f} kPa",
                f"{mass_flow:.2f} kg/s",
                f"{results['power']:.2f} kW",
                f"{results['T2']:.2f} K",
            ],
            "Result": [
                "PASS" if passed else "FAIL"
                for passed in checks
            ],
        })

        if all(checks):
            st.success(
                "Mission complete! All four targets are met!"
            )

        else:
            st.warning(
                "Mission incomplete. Adjust conditions and try again!"
            )

            if not pressure_pass:
                st.info("Increase outlet pressure to meet the supply target.")

            if not flow_pass:
                st.info("Increase mass flow to meet the required air supply.")

            if not power_pass or not temperature_pass:
                st.info(
                    "At fixed inlet conditions and outlet pressure, "
                    "increasing isentropic efficiency reduces "
                    "power input and outlet temperature."
                )


# Troubleshooting challenges extend the original supply mission.
FAULTS = {
    "Excessive outlet temperature": {
        "inputs": (100.0, 500.0, 300.0, 0.10, 50),
        "diagnosis": "Low isentropic efficiency",
        "minimum_efficiency": 0.80,
    },
    "Low compressor efficiency": {
        "inputs": (100.0, 500.0, 300.0, 0.10, 60),
        "diagnosis": "Low isentropic efficiency",
        "minimum_efficiency": 0.80,
    },
    "Excessive power consumption": {
        "inputs": (100.0, 500.0, 300.0, 0.20, 80),
        "diagnosis": "High mass flow increases shaft-power demand",
        "minimum_efficiency": 0.80,
    },
    "Insufficient air supply": {
        "inputs": (100.0, 500.0, 300.0, 0.05, 80),
        "diagnosis": "Insufficient mass flow",
        "minimum_efficiency": 0.80,
    },
}


def load_fault(name):
    keys = ("input_P1","input_P2","input_T1","input_mass_flow","input_efficiency")
    for key,value in zip(keys,FAULTS[name]["inputs"]):
        st.session_state[key]=value
    st.session_state["compressor_running"]=True
    st.session_state["loaded_fault"]=name


def evaluate_repair(name, P1, P2, T1, mass_flow, efficiency, results):
    """Engineering checks use the current case, not a stored pass flag."""
    return {
        "Inlet pressure = 100 kPa absolute": isclose(P1,100.0,abs_tol=1e-6,rel_tol=0),
        "Inlet temperature = 300 K": isclose(T1,300.0,abs_tol=1e-6,rel_tol=0),
        "Outlet pressure >= 500 kPa absolute": P2>=500,
        "Mass flow >= 0.10 kg/s": mass_flow>=0.10,
        "Efficiency >= 80%": efficiency>=FAULTS[name]["minimum_efficiency"],
        "Actual outlet temperature <= 600 K": results['T2']<=600,
        "Shaft-power input <= 30 kW": results['power']<=30,
    }


def show_troubleshooting(P1, P2, T1, mass_flow, efficiency, results):
    st.subheader("Fault Diagnosis & Repair")
    st.write("Load a simulated fault, inspect the dashboard, choose its cause, and correct the operating inputs in the sidebar. These scenarios change specified inputs; no mechanical fault physics is inferred.")
    name=st.selectbox("Troubleshooting scenario",list(FAULTS),key="fault_selection")
    st.button("Load selected fault",on_click=load_fault,args=(name,))
    if st.session_state.get("loaded_fault")!=name:
        st.info("Click Load selected fault to begin this scenario.")
        return
    st.caption("Repair targets: P1=100 kPa absolute, T1=300 K, P2 at least 500 kPa absolute, mass flow at least 0.10 kg/s, efficiency at least 80%, outlet temperature at most 600 K, power at most 30 kW. Educational targets only.")
    diagnosis=st.selectbox("Diagnose the loaded fault",["Choose a cause", "Low isentropic efficiency", "High mass flow increases shaft-power demand", "Insufficient mass flow"],key="diagnosis_"+name)
    if st.button("Check diagnosis and repair"):
        correct=diagnosis==FAULTS[name]['diagnosis']
        st.success("Diagnosis matches the loaded scenario.") if correct else st.warning("Reconsider which input was changed when the fault was loaded.")
        if results is None:
            st.warning("Start the compressor with valid inputs before checking the repair.")
            return
        checks=evaluate_repair(name,P1,P2,T1,mass_flow,efficiency,results)
        st.table({"Repair requirement":list(checks),"Result":["PASS" if value else "FAIL" for value in checks.values()]})
        if correct and all(checks.values()):
            st.success("Fault resolved: diagnosis and all repair targets pass.")
        else:
            st.warning("Repair not complete. Use the failed requirements to guide your next adjustment.")
        st.caption("Adjusting efficiency represents restoring an assumed performance parameter, not physically repairing real equipment. Results clear when inputs change; click Check again to reassess.")
