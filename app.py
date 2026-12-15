import streamlit as st
from compressor_model import calculate_compressor
from visuals import show_compressor_diagram, show_performance_plots, show_dashboard
from compare_AB import show_case_comparison
from missions import show_mission, show_troubleshooting
from validation import show_validation
from theory_export import show_theory_and_export


st.set_page_config(
    page_title="Air Compressor Virtual Lab",
    layout="wide",
)

# Store input defaults and equipment state for the controls.
DEFAULTS = {
    "input_P1": 100.0,
    "input_P2": 500.0,
    "input_T1": 300.0,
    "input_mass_flow": 0.10,
    "input_efficiency": 80,
}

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
        "Saved cases are previous records, not current operating results."
    )


st.title("Air Compressor Virtual Lab")

st.write(
    "Explore how operating conditions affect the outlet "
    "temperature and power requirement of an air compressor."
)

st.info(
    "Model: steady-state, adiabatic compression of ideal-gas air "
    "with constant specific heats and negligible changes in "
    "potential and kinetic energy."
)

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
    min_value=1.0,
    key="input_P1",
    step=10.0,
)

P2 = st.sidebar.number_input(
    "Absolute outlet pressure, P2 (kPa)",
    min_value=1.0,
    key="input_P2",
    step=10.0,
)

T1 = st.sidebar.number_input(
    "Inlet temperature, T1 (K)",
    min_value=1.0,
    key="input_T1",
    step=10.0,
)

mass_flow = st.sidebar.number_input(
    "Mass flow rate (kg/s)",
    min_value=0.01,
    key="input_mass_flow",
    step=0.01,
    format="%.2f",
)

efficiency_pct = st.sidebar.slider(
    "Compressor isentropic efficiency (%)",
    min_value=1,
    max_value=100,
    key="input_efficiency",
)

efficiency = efficiency_pct / 100.0

# Calculate results using separate thermo model
results = None

if st.session_state["compressor_running"]:
    try:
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
        st.success("Compressor running: steady-state results displayed.")
        
        #  operating limits for the compressor
        temperature_limit = 600.0  # units K
        power_limit = 30.0         # units kW

        st.caption(
            "Operating limits: outlet temperature "
            "600 K and shaft-power input 30 kW. "
            "These are educational demonstration limits, not manufacturer ratings."
        )

        if results["T2"] > temperature_limit:
            st.warning(
                "Outlet temperature exceeds 600 K demonstration "
                "limit. At fixed inlet conditions, reducing the outlet pressure "
                "or increasing efficiency lowers the outlet temperature."
            )

        if results["power"] > power_limit:
            st.warning(
                "Required power exceeds 30 kW limit. "
                "Increasing efficiency, reducing mass flow, or reducing "
                "outlet pressure can lower its power requirement."
            )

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
    if results is None:
        st.info("Compressor stopped or inputs invalid. No operating values are displayed.")
        show_compressor_diagram(P1, P2, T1, None, 0.0, 0.0, running=False)

    else:
        show_dashboard(P1, P2, T1, mass_flow, efficiency, results)
        st.subheader("Compressor System")

        show_compressor_diagram(
            P1=P1,
            P2=P2,
            T1=T1,
            T2=results["T2"],
            mass_flow=mass_flow,
            power=results["power"],
        )

        st.subheader("Simulation Results")
        col1, col2 = st.columns(2)

        with col1:
            st.metric(
                "Ideal outlet temperature",
                f"{results['T2a']:.2f} K",
            )

            st.metric(
                "Specific work input",
                f"{results['specific_work']:.2f} kJ/kg",
            )

        with col2:
            st.metric(
                "Actual outlet temperature",
                f"{results['T2']:.2f} K",
            )

            st.metric(
                "Compressor power input",
                f"{results['power']:.2f} kW",
            )

        st.caption(
            "Results update automatically when you change an input. "
            "All displayed pressures are absolute."
        )

        show_performance_plots(
            P1=P1,
            P2=P2,
            T1=T1,
            mass_flow=mass_flow,
            efficiency=efficiency,
        )

        with st.expander("Validation Checks"):
            show_validation(
                T1=T1,
                mass_flow=mass_flow,
                results=results,
            )

with comparison_tab:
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
