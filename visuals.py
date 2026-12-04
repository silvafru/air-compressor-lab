import streamlit as st
import plotly.graph_objects as go
from compressor_model import calculate_compressor

def show_compressor_diagram(P1, P2, T1, T2, mass_flow, power):
    """Displays compressor and current operating conditions."""

    diagram = f"""
    <svg viewBox="0 0 800 300" width="100%" height="300"
         xmlns="http://www.w3.org/2000/svg"
         role="img" aria-label="Air compressor system diagram">

        <rect width="800" height="300" rx="15" fill="#f1f5f9"/>

        <!-- Compressor body -->
        <rect x="290" y="75" width="220" height="120"
              rx="15" fill="#dbeafe" stroke="#1e40af"
              stroke-width="3"/>

        <g font-family="Arial, sans-serif" fill="#172554"
           text-anchor="middle">
            <text x="400" y="125" font-size="23">COMPRESSOR</text>
            <text x="400" y="155" font-size="16">Adiabatic</text>
            <text x="400" y="180" font-size="16">Heat transfer = 0</text>
        </g>

        <!-- Inlet airflow arrow -->
        <line x1="70" y1="135" x2="270" y2="135"
              stroke="#2563eb" stroke-width="7"/>
        <polygon points="290,135 267,122 267,148" fill="#2563eb"/>

        <!-- Outlet airflow arrow -->
        <line x1="510" y1="135" x2="710" y2="135"
              stroke="#c2410c" stroke-width="7"/>
        <polygon points="730,135 707,122 707,148" fill="#c2410c"/>

        <!-- Shaft-power input arrow -->
        <line x1="400" y1="250" x2="400" y2="215"
              stroke="#15803d" stroke-width="7"/>
        <polygon points="400,195 387,218 413,218" fill="#15803d"/>

        <!-- Moving dots illustrate airflow direction -->
        <circle cx="70" cy="135" r="6"
                fill="white" stroke="#2563eb" stroke-width="2">
            <animate attributeName="cx"
                     from="70" to="265"
                     dur="2s" repeatCount="indefinite"/>
        </circle>

        <circle cx="510" cy="135" r="6"
                fill="white" stroke="#c2410c" stroke-width="2">
            <animate attributeName="cx"
                     from="515" to="705"
                     dur="2s" repeatCount="indefinite"/>
        </circle>
        
        <!-- Operating-condition labels -->
        <g font-family="Arial, sans-serif" fill="#172554"
           text-anchor="middle" font-size="18">
            <text x="160" y="55">INLET AIR</text>
            <text x="160" y="85">P1 = {P1:.1f} kPa absolute</text>
            <text x="160" y="110">T1 = {T1:.2f} K</text>

            <text x="640" y="55">OUTLET AIR</text>
            <text x="640" y="85">P2 = {P2:.1f} kPa absolute</text>
            <text x="640" y="110">T2 = {T2:.2f} K</text>

            <text x="160" y="180">{mass_flow:.2f} kg/s</text>
            <text x="640" y="180">{mass_flow:.2f} kg/s</text>

            <text x="400" y="280">
                Shaft-power input = {power:.2f} kW
            </text>
        </g>
    </svg>
    """

    st.image(diagram.strip(), width="stretch")


def show_performance_plots(P1, P2, T1, mass_flow, efficiency):
    """Compare steady operating conditions as outlet pressure varies."""

    # Generate 61 outlet pressures.
    # Extend the range if needed to include the selected outlet pressure.
    maximum_pressure = max(8.0 * P1, P2)

    outlet_pressures = [
        1.01 * P1 + (maximum_pressure - 1.01 * P1) * i / 60
        for i in range(61)
    ]

    ideal_temperatures = []
    actual_temperatures = []
    powers = []

    # Use the same thermodynamic model for every plotted condition.
    for outlet_pressure in outlet_pressures:
        case = calculate_compressor(
            P1=P1,
            P2=outlet_pressure,
            T1=T1,
            mass_flow=mass_flow,
            efficiency=efficiency,
        )

        ideal_temperatures.append(case["T2a"])
        actual_temperatures.append(case["T2"])
        powers.append(case["power"])

    pressure_ratios = [outlet_pressure / P1
                       for outlet_pressure in outlet_pressures]

    # Outlet-temperature graph.
    temperature_plot = go.Figure()

    temperature_plot.add_trace(go.Scatter(
        x=pressure_ratios,
        y=ideal_temperatures,
        mode="lines",
        name="Model isentropic outlet",
        line=dict(color="#2563eb", dash="dash"),
    ))

    temperature_plot.add_trace(go.Scatter(
        x=pressure_ratios,
        y=actual_temperatures,
        mode="lines",
        name="Actual outlet",
        line=dict(color="#c2410c"),
    ))

    temperature_plot.update_layout(
        title="Outlet Temperature vs. P2/P1",
        xaxis_title="P2/P1",
        yaxis_title="Outlet temperature (K)",
        hovermode="x unified",
    )

    # Compressor-power graph.
    power_plot = go.Figure()

    power_plot.add_trace(go.Scatter(
        x=pressure_ratios,
        y=powers,
        mode="lines",
        name="Actual shaft-power input",
        line=dict(color="#15803d"),
    ))

    power_plot.update_layout(
        title="Compressor Power vs. P2/P1",
        xaxis_title="P2/P1",
        yaxis_title="Shaft-power input (kW)",
    )

    st.subheader("Performance Plots")

    st.caption(
        f"Outlet pressure varies while P1 = {P1:.1f} kPa absolute, "
        f"T1 = {T1:.1f} K, mass flow = {mass_flow:.2f} kg/s, "
        f"and efficiency = {efficiency * 100:.0f}% remain fixed. "
        "Each point represents a separate steady operating condition."
    )

    st.plotly_chart(temperature_plot, width="stretch")
    st.plotly_chart(power_plot, width="stretch")
