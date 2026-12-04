import streamlit as st


def show_case_comparison(P1, P2, T1, mass_flow, efficiency, results):
    """Save and compare two unique cases within this current activity."""

    st.subheader("Case Comparison")

    st.write(
        "Choose conditions in the sidebar, then save  "
        "as Case A or Case B. Saving again replaces that case."
    )

    st.caption(
        "Saved cases are stored only for this current session."
    )

    # Capture the current inputs and calculated results.
    current_case = {
        "Absolute inlet pressure, P1 (kPa)": P1,
        "Absolute outlet pressure, P2 (kPa)": P2,
        "P2/P1": P2 / P1,
        "Inlet temperature, T1 (K)": T1,
        "Mass flow rate (kg/s)": mass_flow,
        "Isentropic efficiency (%)": efficiency * 100,
        "Ideal outlet temperature, T2a (K)": results["T2a"],
        "Actual outlet temperature, T2 (K)": results["T2"],
        "Specific work input (kJ/kg)": results["specific_work"],
        "Shaft-power input (kW)": results["power"],
    }

    #  storage for each case
    if "comparison_case_a" not in st.session_state:
        st.session_state["comparison_case_a"] = None

    if "comparison_case_b" not in st.session_state:
        st.session_state["comparison_case_b"] = None

    button_a, button_b, button_clear = st.columns(3)

    with button_a:
        if st.button("Save as Case A"):
            st.session_state["comparison_case_a"] = current_case.copy()
            st.success("Case A saved.")

    with button_b:
        if st.button("Save as Case B"):
            st.session_state["comparison_case_b"] = current_case.copy()
            st.success("Case B saved.")

    with button_clear:
        if st.button("Clear cases"):
            st.session_state["comparison_case_a"] = None
            st.session_state["comparison_case_b"] = None

    case_a = st.session_state["comparison_case_a"]
    case_b = st.session_state["comparison_case_b"]

    # Show the saved cases.
    if case_a is not None or case_b is not None:
        table = {"Parameter": list(current_case.keys())}

        if case_a is not None:
            table["Case A"] = [
                f"{value:.2f}" for value in case_a.values()
            ]

        if case_b is not None:
            table["Case B"] = [
                f"{value:.2f}" for value in case_b.values()
            ]

        st.table(table)

    # Calculation of power difference when both cases exist
    if case_a is not None and case_b is not None:
        power_a = case_a["Shaft-power input (kW)"]
        power_b = case_b["Shaft-power input (kW)"]

        difference = power_b - power_a
        percent_diff = 100 * difference / power_a

        st.write(
            f"Power difference (Case B minus Case A): "
            f"{difference:+.2f} kW "
            f"({percent_diff:+.2f}% relative to Case A)."
        )

        st.caption(
            "A negative difference means Case B should have less power. "
            "Compare your saved inputs before interpreting the cause."
        )

    else:
        st.info("Save Case A and Case B to compare power requirements.")
