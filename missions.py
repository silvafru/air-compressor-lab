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
