import streamlit as st
from compressor_model import calculate_compressor
from visuals import show_integrated_dashboard
from compare_AB import show_case_comparison
from missions import show_mission, show_troubleshooting
from validation import show_validation
from theory_export import show_theory_and_export
from lab_config import (
    DEFAULTS, PROFILE_VERSION, P1_RANGE, T1_RANGE, MASS_FLOW_RANGE,
    EFFICIENCY_RANGE, RATIO_RANGE, TEMPERATURE_LIMIT, POWER_LIMIT,
    celsius, validate_profile,
)


st.set_page_config(
    page_title="Air Compressor Virtual Lab",
    layout="wide",
)

# Store input defaults and equipment state for the controls.
# Migrate an open session once, before creating widgets with the new bounds.
if st.session_state.get("operating_profile_version") != PROFILE_VERSION:
    for key, value in DEFAULTS.items():
        st.session_state[key] = value
    st.session_state["compressor_running"] = False
    st.session_state.pop("loaded_fault", None)
    st.session_state["operating_profile_version"] = PROFILE_VERSION

for key, value in DEFAULTS.items():
    st.session_state.setdefault(key, value)
st.session_state.setdefault("compressor_running", False)


def set_running(running):
    st.session_state["compressor_running"] = running


def reset_compressor():
    for key, value in DEFAULTS.items():
        st.session_state[key] = value

    st.session_state["compressor_running"] = False
    st.session_state.pop("loaded_fault", None)


def show_saved_cases():
    st.subheader("Saved Case Comparison")

    case_a = st.session_state.get("comparison_case_a")
    case_b = st.session_state.get("comparison_case_b")

    if case_a is None and case_b is None:
        st.info("No cases saved yet. Start the compressor to save cases.")
        return

    saved_case = case_a if case_a is not None else case_b
    table = {"Parameter": list(saved_case.keys())}

    if case_a is not None:
        table["Case A"] = [
            f"{value:.2f}" for value in case_a.values()
        ]

    if case_b is not None:
        table["Case B"] = [
            f"{value:.2f}" for value in case_b.values()
        ]

    st.table(table)

    st.caption(
        "Saved cases are previous records and may use the earlier teaching profile."
    )


st.title("Air Compressor Virtual Lab")

st.write(
    "Explore how operating conditions affect the outlet "
    "temperature and power requirement of an air compressor."
)

with st.expander("About the compressor model"):
    st.info(
        "Model: steady-state, adiabatic compression of ideal-gas air "
        "with constant specific heats and negligible changes in "
        "potential and kinetic energy."
    )
    st.write(
        "The default is a 2:1 pressure ratio. The selected teaching envelope is "
        "1.1:1–3:1, with inlet pressure 80–120 kPa absolute and inlet temperature "
        "280–320 K. This is an illustrative single-stage example, not a validated "
        "performance map for a specific compressor. Discharge temperature is before cooling."
    )
    st.caption(
        "Pressure-ratio context: Atlas Copco describes approximately 3:1 for the "
        "single-stage centrifugal air compressors in its introductory guide. "
        "The other ranges and warning thresholds are selected lab settings."
    )
    st.markdown("[Pressure-ratio reference](https://www.atlascopco.com/en-ae/compressors/air-compressor-blog/discover-the-benefits-of-centrifugal-compressors)")
    st.markdown("[Compressor-equation reference](https://www.grc.nasa.gov/www/K-12/BGP/compth.html)")

st.sidebar.checkbox("Reduce animation", key="reduce_motion", help="Show static gauges and internal schematic without moving particles or shaft.")

st.sidebar.header("Equipment Controls")

st.sidebar.button(
    "Start Compressor",
    on_click=set_running,
    args=(True,),
)

st.sidebar.button(
    "Stop Compressor",
    on_click=set_running,
    args=(False,),
)

st.sidebar.button(
    "Reset Inputs",
    on_click=reset_compressor,
)

st.sidebar.caption(
    "Reset restores default inputs and stops compressor. "
    "Saved cases are kept."
)

# Sidebar controls shared by all tabs
st.sidebar.header("System Conditions")

P1 = st.sidebar.number_input(
    "Absolute inlet pressure, P1 (kPa)",
    min_value=P1_RANGE[0],
    max_value=P1_RANGE[1],
    key="input_P1",
    step=10.0,
)

P2 = st.sidebar.number_input(
    "Absolute outlet pressure, P2 (kPa)",
    min_value=P1_RANGE[0],
    max_value=P1_RANGE[1]*RATIO_RANGE[1],
    key="input_P2",
    step=10.0,
)

T1 = st.sidebar.number_input(
    "Inlet temperature, T1 (K)",
    min_value=T1_RANGE[0],
    max_value=T1_RANGE[1],
    key="input_T1",
    step=10.0,
)

mass_flow = st.sidebar.number_input(
    "Mass flow rate (kg/s)",
    min_value=MASS_FLOW_RANGE[0],
    max_value=MASS_FLOW_RANGE[1],
    key="input_mass_flow",
    step=0.01,
    format="%.2f",
)

efficiency_pct = st.sidebar.slider(
    "Compressor isentropic efficiency (%)",
    min_value=int(EFFICIENCY_RANGE[0]*100),
    max_value=100,
    key="input_efficiency",
)

st.sidebar.caption("100% efficiency is an ideal reference; low efficiencies support fault exercises.")
efficiency = efficiency_pct / 100.0
st.sidebar.caption(
    f"Selected ratio: {P2/P1:.2f}. Teaching range: {RATIO_RANGE[0]:g}–{RATIO_RANGE[1]:g}. "
    f"For this inlet pressure, P2 must be {P1*RATIO_RANGE[0]:g}–{P1*RATIO_RANGE[1]:g} kPa absolute."
)
st.sidebar.caption(f"Inlet temperature: {celsius(T1):.2f} °C. Calculations use Kelvin.")

# Calculate results using separate thermo model
results = None

if st.session_state["compressor_running"]:
    try:
        validate_profile(P1, P2, T1, mass_flow, efficiency)
        results = calculate_compressor(
            P1=P1,
            P2=P2,
            T1=T1,
            mass_flow=mass_flow,
            efficiency=efficiency,
        )

    except ValueError as error:
        st.error(str(error))
        st.warning("Correct the inputs to display operating results.")


else:
    st.info(
        "Compressor stopped. Adjust your inputs, "
        "then click [Start Compressor]."
    )

st.caption(
    "Start and Stop select the state of operation. Values are steady-state predictions, not sensor measurements or time-history data. "
)

# Organize existing features and theory/export into the tabs
free_play_tab, comparison_tab, mission_tab, theory_tab = st.tabs(
    ["Free Play", "Case Comparison", "Mission", "Theory & PDF"]
)

with free_play_tab:
    show_integrated_dashboard(P1, P2, T1, mass_flow, efficiency, results)

    if results is not None:
        # Operating warnings are shared with the gauges, faults and PDF.
        st.caption(
            f"Teaching warning thresholds: outlet temperature {TEMPERATURE_LIMIT:g} K "
            f"({celsius(TEMPERATURE_LIMIT):.2f} °C), shaft power {POWER_LIMIT:g} kW. "
            "These are lab choices, not manufacturer safety ratings."
        )
        if results["T2"] > TEMPERATURE_LIMIT:
            st.warning(
                f"Outlet temperature {results['T2']:.2f} K ({celsius(results['T2']):.2f} °C) "
                f"exceeds the {TEMPERATURE_LIMIT:g} K teaching threshold. "
                "At fixed inlet conditions, reducing outlet pressure or increasing efficiency lowers it."
            )
        if results["power"] > POWER_LIMIT:
            st.warning(
                f"Required shaft power {results['power']:.2f} kW exceeds the {POWER_LIMIT:g} kW "
                "teaching threshold. Increasing efficiency, reducing mass flow, or reducing "
                "outlet pressure can lower the requirement."
            )
        with st.expander("Validation Checks"):
            show_validation(
                T1=T1,
                mass_flow=mass_flow,
                results=results,
            )

with comparison_tab:
    st.caption("Saved cases are historical snapshots and may include the earlier high-ratio profile. Compare their recorded inputs before interpreting differences.")
    if results is None:
        show_saved_cases()

    else:
        show_case_comparison(
            P1=P1,
            P2=P2,
            T1=T1,
            mass_flow=mass_flow,
            efficiency=efficiency,
            results=results,
        )

with mission_tab:
    supply_tab, fault_tab = st.tabs(["Supply Mission", "Troubleshooting"])
    with supply_tab:
        if results is None:
            st.info("Start the compressor with valid inputs to attempt the supply mission.")
        else:
            show_mission(P1=P1, P2=P2, T1=T1, mass_flow=mass_flow, results=results)
    with fault_tab:
        show_troubleshooting(P1, P2, T1, mass_flow, efficiency, results)


with theory_tab:
    show_theory_and_export(P1, P2, T1, mass_flow, efficiency, results)


# Reference equations are available below all tabs
with st.expander("Model Equations and Air Properties"):
    st.latex(
        r"T_{2a}=T_1\left(\frac{P_2}{P_1}\right)^{(k-1)/k}"
    )

    st.caption(
        "For k = 1.4, the exponent is approximately 0.286. "
        "Calculations use the full exponent."
    )

    st.latex(r"T_2=T_1+\frac{T_{2a}-T_1}{\eta_c}")
    st.latex(r"w_{\mathrm{in}}=c_p(T_2-T_1)")
    st.latex(r"\dot{W}_{\mathrm{in}}=\dot{m}c_p(T_2-T_1)")

    st.write("Air properties: cp = 1.005 kJ/(kg·K), k = 1.4.")
