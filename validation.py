import streamlit as st
from compressor_model import calculate_compressor


def show_validation(T1, mass_flow, results):
    """Display reference checks and conservation balances."""

    st.subheader("Reference Example Check")

    st.write(
        "This check always uses reference conditions: "
        "P1 = 100 kPa absolute, P2 = 500 kPa absolute, "
        "T1 = 300 K, mass flow = 0.10 kg/s, "
        "and efficiency = 80%."
    )

    reference = calculate_compressor(P1=100, P2=500, T1=300, mass_flow=0.10, efficiency=0.80)

    expected = {
        "T2a": 475.15,
        "T2": 518.93,
        "specific_work": 220.03,
        "power": 22.00,
    }

    labels = [
        "Ideal outlet temperature (K)",
        "Actual outlet temperature (K)",
        "Specific work input (kJ/kg)",
        "Power input (kW)",
    ]

    errors = [
        abs(reference[key] - expected[key])
        for key in expected
    ]

    st.table({
        "Quantity": labels,
        "Reference answer": [
            f"{value:.2f}" for value in expected.values()
        ],
        "Calculated answer": [
            f"{reference[key]:.2f}" for key in expected
        ],
        "Absolute difference": [
            f"{error:.4f}" for error in errors
        ],
        "Check": [
            "PASS" if error <= 0.01 else "FAIL"
            for error in errors
        ],
    })

    st.caption(
        "Reference answers become rounded to two decimal places. "
        "Each check allows a 0.01 difference in its own units."
    )

    st.subheader("Current Mass & Energy Balances")

    # Steady, single-inlet/single-outlet flow with no leaking occuring
    mass_in = mass_flow
    mass_out = mass_flow
    mass_residual = mass_in - mass_out

    # Enthalpies use same constant-cp reference: h = cp*T
    cp = 1.005
    h1 = cp * T1
    h2 = cp * results["T2"]

    # Adiabatic energy balance:
    energy_in = results["power"] + mass_in * h1
    energy_out = mass_out * h2
    energy_residual = energy_in - energy_out

    st.table({
        "Balance": [
            "Mass (kg/s)",
            "Energy (kW)",
        ],
        "Total entering": [
            f"{mass_in:.6f}",
            f"{energy_in:.6f}",
        ],
        "Total leaving": [
            f"{mass_out:.6f}",
            f"{energy_out:.6f}",
        ],
        "Residual: entering minus leaving": [
            f"{mass_residual:.3e}",
            f"{energy_residual:.3e}",
        ],
        "Check": [
            "PASS" if abs(mass_residual) <= 1e-9 else "FAIL",
            "PASS" if abs(energy_residual) <= 1e-8 else "FAIL",
        ],
    })

    st.caption(
        "Residual tolerances: 1e-9 kg/s for mass and 1e-8 kW "
        "for energy. Very small measures can spawn from "
        "computer rounding accuracies."
    )

    st.info(
        "These conservation checks display internal consistency. "
        "Equal inlet and outlet mass flow is given by the "
        "steady-state, no-leakage model. The energy check uses "
        "the same assumptions of constant specific heat as the model. "
    )
