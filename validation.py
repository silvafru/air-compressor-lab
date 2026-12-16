import streamlit as st
from compressor_model import calculate_compressor
from lab_config import celsius


# Fixed numerical benchmarks, separate from the current sidebar conditions.
REFERENCE_CASES = {
    "Default 2:1 numerical benchmark": {
        "inputs": dict(P1=100.0, P2=200.0, T1=300.0, mass_flow=0.10, efficiency=0.80),
        "expected": {"T2a": 365.70, "T2": 382.13, "specific_work": 82.54, "power": 8.25},
    },
    "Legacy 5:1 numerical benchmark": {
        "inputs": dict(P1=100.0, P2=500.0, T1=300.0, mass_flow=0.10, efficiency=0.80),
        "expected": {"T2a": 475.15, "T2": 518.93, "specific_work": 220.03, "power": 22.00},
    },
}


def reference_errors(name):
    case = REFERENCE_CASES[name]
    calculated = calculate_compressor(**case["inputs"])
    return calculated, {key: abs(calculated[key]-value) for key, value in case["expected"].items()}


def _show_reference(name):
    case = REFERENCE_CASES[name]
    inputs, expected = case["inputs"], case["expected"]
    st.write(f"Fixed conditions: P1={inputs['P1']:g} kPa absolute, P2={inputs['P2']:g} kPa absolute, T1={inputs['T1']:g} K, mass flow={inputs['mass_flow']:.2f} kg/s, efficiency={inputs['efficiency']*100:g}%.")
    calculated, errors = reference_errors(name)
    st.table({
        "Quantity": ["Ideal outlet temperature (K)", "Actual outlet temperature (K)", "Specific work input (kJ/kg)", "Power input (kW)"],
        "Reference answer": [f"{value:.2f}" for value in expected.values()],
        "Calculated answer": [f"{calculated[key]:.2f}" for key in expected],
        "Absolute difference": [f"{errors[key]:.4f}" for key in expected],
        "Check": ["PASS" if errors[key] <= 0.01 else "FAIL" for key in expected],
    })
    st.caption(f"Actual outlet temperature: {celsius(calculated['T2']):.2f} °C. Reference answers are rounded to two decimal places; each numerical check allows 0.01 in its own units.")


def show_validation(T1, mass_flow, results):
    """Display numerical reference checks and conservation balances."""
    st.subheader("Reference Example Check")
    _show_reference("Default 2:1 numerical benchmark")
    with st.expander("Legacy high-ratio mathematical check (5:1)"):
        st.caption("This preserves the earlier worked example as a numerical check only. It is outside the current 1.1–3.0 teaching profile and is not a default or approved equipment operating point.")
        _show_reference("Legacy 5:1 numerical benchmark")
    st.subheader("Current Mass & Energy Balances")
    # Steady, single-inlet/single-outlet flow with no leaking occurring.
    mass_in = mass_flow
    mass_out = mass_flow
    mass_residual = mass_in-mass_out
    # Enthalpies use the same constant-cp reference: h = cp*T.
    cp = 1.005
    h1 = cp*T1
    h2 = cp*results["T2"]
    # Adiabatic energy balance.
    energy_in = results["power"]+mass_in*h1
    energy_out = mass_out*h2
    energy_residual = energy_in-energy_out
    st.table({
        "Balance": ["Mass (kg/s)", "Energy (kW)"],
        "Total entering": [f"{mass_in:.6f}", f"{energy_in:.6f}"],
        "Total leaving": [f"{mass_out:.6f}", f"{energy_out:.6f}"],
        "Residual: entering minus leaving": [f"{mass_residual:.3e}", f"{energy_residual:.3e}"],
        "Check": ["PASS" if abs(mass_residual) <= 1e-9 else "FAIL", "PASS" if abs(energy_residual) <= 1e-8 else "FAIL"],
    })
    st.caption("Residual tolerances: 1e-9 kg/s for mass and 1e-8 kW for energy. Small residuals can arise from floating-point rounding.")
    st.info("These checks show numerical and internal consistency, not experimental validation. Equal mass flows are imposed by the steady-state no-leakage assumption; the energy check uses the same constant-cp model equations.")
