import math
import csv
import io
import streamlit as st
import plotly.graph_objects as go
from compressor_model import calculate_compressor


BLUE = "#38bdf8"
ORANGE = "#fb923c"
GREEN = "#34d399"


def gauge_svg(label, value, unit, limit=None, inverse=False, motion=True, compact=False):
    """Needle gauges show calculated states, not measured sensor data."""
    upper = 100.0 if inverse else max(1.25 * value, 1.25 * (limit or value), 1.0)
    start = 0.0
    steps = [(0.6, "#f87171"), (0.8, "#fbbf24"), (1.0, GREEN)] if inverse else (
        [(0.8 * limit / upper, GREEN), (limit / upper, "#fbbf24"), (1.0, "#f87171")]
        if limit else [(1.0, BLUE)]
    )
    arcs = []
    for finish, color in steps:
        a, b = math.pi * (1-start), math.pi * (1-finish)
        x1, y1 = 150+100*math.cos(a), 140-100*math.sin(a)
        x2, y2 = 150+100*math.cos(b), 140-100*math.sin(b)
        arcs.append(f'<path d="M{x1},{y1} A100,100 0 0,1 {x2},{y2}" fill="none" stroke="{color}" stroke-width="13"/>')
        start = finish
    angle = 180 * min(max(value / upper, 0), 1)
    animation = f'<animateTransform attributeName="transform" type="rotate" from="0 150 140" to="{angle} 150 140" dur="0.6s" fill="freeze"/>' if motion else ''
    state = "LOW" if inverse and value < 60 else "CAUTION" if inverse and value < 80 else "WITHIN TARGET" if inverse else (
        "ABOVE LIMIT" if limit and value > limit else "NEAR LIMIT" if limit and value >= 0.8*limit else "WITHIN LIMIT" if limit else "STATE VALUE"
    )
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 245" role="img" aria-label="{label}: {value:.2f} {unit}">
    <rect width="300" height="245" rx="18" fill="#10263b"/>
    <g font-family="Arial,sans-serif" text-anchor="middle" fill="#e2e8f0">
    <text x="150" y="24" font-size="15">{label}</text>{''.join(arcs)}
    <g transform="rotate({0 if motion else angle} 150 140)"><line x1="150" y1="140" x2="61" y2="140" stroke="white" stroke-width="4"/>{animation}</g>
    <circle cx="150" cy="140" r="7" fill="white"/>
    <text x="150" y="177" font-size="27" font-weight="bold">{value:.2f} {unit}</text>
    <text x="150" y="204" font-size="12">{state}</text>
    <text x="35" y="154" font-size="10">0</text><text x="265" y="154" font-size="10">{upper:g}</text>
    <text x="150" y="227" font-size="11">{'Target: 80% or higher' if inverse else f'Demo limit: {limit:g} {unit}' if limit else 'No equipment rating assumed'}</text>
    </g></svg>'''
    if compact:
        # Use the same gauge, with larger type and its limit note in the legend.
        import re
        svg = re.sub(r'<text x="150" y="227".*?</text>', '', svg)
        svg = svg.replace('0 0 300 245', '0 0 300 215')
        svg = svg.replace('height="245"', 'height="215"')
        svg = svg.replace('font-size="15"', 'font-size="18"')
        svg = svg.replace('font-size="27"', 'font-size="30"')
    return svg


def show_dashboard(P1, P2, T1, mass_flow, efficiency, results):
    """Live here means updated operating points, not a time-history simulation."""
    st.subheader("Live Operating Dashboard")
    motion = not st.session_state.get("reduce_motion", False)
    items = [
        ("Inlet pressure P1", P1, "kPa", None, False),
        ("Outlet pressure P2", P2, "kPa", None, False),
        ("Inlet temperature T1", T1, "K", None, False),
        ("Outlet temperature T2", results["T2"], "K", 600.0, False),
        ("Shaft-power input", results["power"], "kW", 30.0, False),
        ("Isentropic efficiency", efficiency*100, "%", None, True),
    ]
    for offset in (0, 3):
        columns = st.columns(3)
        for column, item in zip(columns, items[offset:offset+3]):
            with column:
                st.image(gauge_svg(*item, motion=motion), width="stretch")
    columns = st.columns(3)
    columns[0].metric("P2/P1", f"{P2/P1:.2f}")
    columns[1].metric("Temperature rise T2 - T1", f"{results['T2']-T1:.2f} K")
    columns[2].metric("Mass flow", f"{mass_flow:.2f} kg/s")
    st.caption("Calculated steady-state values; all pressures are absolute. Green = within the chosen demonstration limit, amber = 80–100% of it, red = above it. Efficiency bands: below 60%, 60–80%, and 80–100%. These are educational targets, not equipment safety ratings. Gauge scales expand to keep the selected values visible.")


def compressor_svg(P1, P2, T1, T2, mass_flow, power, running=True, motion=True):
    """Illustrative centrifugal-compressor cutaway; not an internal flow solution."""
    active = running and motion
    blades = ''.join(
        f'<path d="M22,-8 C58,-18 79,-47 72,-82 Q104,-62 108,-32 Q74,-4 24,9 Z" transform="rotate({i*40})" fill="url(#bladeMetal)" stroke="#e2e8f0" stroke-width="1.4"/>'
        for i in range(9)
    )
    rotation = '<animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="2.4s" repeatCount="indefinite"/>' if active else ''
    bolts = ''.join(
        f'<circle cx="{445+149*math.cos(a):.2f}" cy="{302+149*math.sin(a):.2f}" r="5.5" fill="#d8e0eb" stroke="#46556b" stroke-width="2"/>'
        for a in [math.radians(deg) for deg in (40,80,120,160,200,240,280)]
    )
    fins = ''.join(f'<line x1="{x}" y1="391" x2="{x}" y2="468" stroke="#071e2c" stroke-width="5"/>' for x in range(728,916,16))
    shaft_motion = '<animate attributeName="stroke-dashoffset" from="0" to="-20" dur="0.7s" repeatCount="indefinite"/>' if active else ''
    paths=[]
    still=[(90,302),(155,302),(220,302),(285,302),(350,302),(414,302),(465,272),(491,234),(532,202),(590,173),(660,161),(735,161),(810,161),(885,161),(950,161)]
    if running:
        for i in range(15):
            lane=(-8,0,8)[i%3]
            path=f'M70,{302+lane} L425,{302+lane} Q453,{302+lane} 467,{270+lane} Q495,{211+lane} 565,{185+lane} Q615,{159+lane} 665,{161+lane} L974,{161+lane}'
            movement=f'<animateMotion path="{path}" dur="3.4s" begin="{-i*3.4/15:.3f}s" repeatCount="indefinite"/><animate attributeName="fill" values="#38bdf8;#38bdf8;#c084fc;#fb923c;#fb923c" keyTimes="0;0.35;0.5;0.65;1" dur="3.4s" begin="{-i*3.4/15:.3f}s" repeatCount="indefinite"/>' if active else ''
            x,y=(0,0) if active else still[i]
            paths.append(f'<circle cx="{x}" cy="{y}" r="4.7" fill="{BLUE if i<6 else ORANGE}">{movement}</circle>')
    inlet=f'P1 = {P1:.1f} kPa abs | T1 = {T1:.2f} K' if running else 'Inlet state: not evaluated'
    outlet=f'P2 = {P2:.1f} kPa abs | T2 = {T2:.2f} K' if running else 'Outlet state: not evaluated'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 610" width="1100" height="610" role="img" aria-label="Illustrative centrifugal-compressor cutaway with volute housing, inlet eye, impeller and motor">
    <defs>
      <linearGradient id="housing" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#587185"/><stop offset="0.4" stop-color="#283c50"/><stop offset="1" stop-color="#102436"/></linearGradient>
      <linearGradient id="bladeMetal" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#f1f5f9"/><stop offset="0.45" stop-color="#9eafc0"/><stop offset="1" stop-color="#465b72"/></linearGradient>
      <linearGradient id="inletPipe" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#8fa7b9"/><stop offset="0.25" stop-color="#365569"/><stop offset="0.6" stop-color="#16374b"/><stop offset="1" stop-color="#7295ac"/></linearGradient>
      <linearGradient id="motorMetal" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#348788"/><stop offset="0.5" stop-color="#14555e"/><stop offset="1" stop-color="#0b303d"/></linearGradient>
      <linearGradient id="shaftMetal" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#eef2f6"/><stop offset="0.5" stop-color="#8b9db1"/><stop offset="1" stop-color="#dbe5ef"/></linearGradient>
      <linearGradient id="warmPipe"><stop stop-color="#7c3b20"/><stop offset="1" stop-color="#c7692b"/></linearGradient>
    </defs>
    <rect width="1100" height="610" rx="24" fill="#081827"/>
    <g font-family="Arial,sans-serif" fill="#e2e8f0">
      <text x="32" y="37" font-size="23" font-weight="bold">ILLUSTRATIVE COMPRESSOR CUTAWAY</text>
      <rect x="885" y="14" width="185" height="33" rx="16" fill="{'#064e3b' if running else '#334155'}"/>
      <text x="977" y="36" text-anchor="middle" font-size="14" fill="{'#6ee7b7' if running else '#cbd5e1'}">{'RUNNING' if running else 'STOPPED'}</text>
      <text x="32" y="76" font-size="17" fill="{BLUE}">INLET AIR</text>
      <text x="32" y="102" font-size="16">{inlet}</text>
      <text x="735" y="76" font-size="17" fill="{ORANGE}">COMPRESSED DISCHARGE</text>
      <text x="735" y="102" font-size="16">{outlet}</text>

      <!-- Mounting bed and cast housing feet -->
      <path d="M280,514 L977,514 L1000,532 L263,532 Z" fill="#263b4b" stroke="#52697e" stroke-width="2"/>
      <path d="M346,434 L375,434 L391,512 L327,512 Z M514,434 L540,434 L565,512 L500,512 Z" fill="url(#housing)" stroke="#7b91a6" stroke-width="2"/>
      <rect x="737" y="476" width="46" height="38" rx="4" fill="#1c5b64"/><rect x="875" y="476" width="46" height="38" rx="4" fill="#1c5b64"/>

      <!-- Curved volute housing and tangential discharge connection -->
      <path d="M591,195 C624,232 627,289 610,341 C584,425 512,476 427,466 C331,456 268,387 277,293 C286,196 365,137 454,144 C500,145 542,163 571,185 L638,121 L989,121 L989,202 L638,202 Q612,196 591,195 Z" fill="url(#housing)" stroke="#8da4b9" stroke-width="5"/>
      <path d="M570,184 Q617,161 657,161 L983,161" fill="none" stroke="#172d3d" stroke-width="61"/>
      <path d="M570,184 Q617,161 657,161 L983,161" fill="none" stroke="url(#warmPipe)" stroke-width="46"/>
      <rect x="957" y="111" width="18" height="102" rx="3" fill="#607b90" stroke="#b4c3d1" stroke-width="2"/>
      <circle cx="966" cy="124" r="3" fill="#142b3c"/><circle cx="966" cy="201" r="3" fill="#142b3c"/>
      <polygon points="1017,161 993,148 993,174" fill="{ORANGE}"/>
      <line x1="981" y1="161" x2="1004" y2="161" stroke="{ORANGE}" stroke-width="4"/>
      <text x="795" y="243" text-anchor="middle" font-size="14" fill="#b9c8d6">Outlet discharge pipe</text>
      <path d="M795,227 L795,204" stroke="#6b8297" fill="none"/>

      <!-- Front cover is cut away to expose the impeller -->
      <circle cx="445" cy="302" r="137" fill="#112a3b" stroke="#a1b1c1" stroke-width="3"/>
      <circle cx="445" cy="302" r="126" fill="#162f43" stroke="#bf8053" stroke-width="13"/>
      {bolts}
      <text x="238" y="178" font-size="14" fill="#b9c8d6">Volute housing</text>
      <path d="M328,182 L345,192" stroke="#94a3b8" fill="none"/>

      <!-- Shaft, coupling and motor are a schematic projected view -->
      <path d="M533,365 L711,441" stroke="#0a1420" stroke-width="24"/>
      <path d="M533,365 L711,441" stroke="url(#shaftMetal)" stroke-width="15"/>
      <path d="M578,384 L700,436" stroke="#60768c" stroke-width="8" stroke-dasharray="4 16">{shaft_motion}</path>
      <g transform="translate(665 421) rotate(23)"><rect x="-20" y="-16" width="39" height="32" rx="5" fill="#ba8d4b" stroke="#f3d19a" stroke-width="2"/><path d="M-10,-14 V14 M2,-14 V14 M13,-14 V14" stroke="#6b512d" stroke-width="3"/></g>
      <text x="620" y="476" text-anchor="middle" font-size="13" fill="#cbd5e1">Drive shaft &amp; coupling</text>

      <rect x="705" y="382" width="224" height="96" rx="18" fill="url(#motorMetal)" stroke="#6b9eaa" stroke-width="3"/>
      <ellipse cx="708" cy="430" rx="25" ry="48" fill="#23616b" stroke="#85b3bc" stroke-width="3"/>
      {fins}
      <ellipse cx="929" cy="430" rx="24" ry="48" fill="#123d49" stroke="#739ba7" stroke-width="3"/>
      <ellipse cx="929" cy="430" rx="15" ry="35" fill="#0b2534" stroke="#496f82"/>
      <path d="M923,401 V459 M932,398 V462 M940,407 V453" stroke="#7094a5" stroke-width="2"/>
      <rect x="779" y="358" width="65" height="27" rx="4" fill="#256371" stroke="#79a6b0" stroke-width="2"/>
      <rect x="778" y="411" width="65" height="28" rx="3" fill="#a5bfc9"/>
      <text x="810" y="430" text-anchor="middle" font-size="11" fill="#153342">MOTOR</text>
      <text x="817" y="342" text-anchor="middle" font-size="15" fill="#b9c8d6">Electric motor</text>

      <!-- Rotating impeller; no RPM or detailed blade physics is calculated -->
      <g transform="translate(445 302)"><g>{blades}{rotation}</g><circle r="31" fill="url(#bladeMetal)" stroke="#e2e8f0" stroke-width="2"/><circle r="18" fill="#0d4560" stroke="{BLUE}" stroke-width="3"/><circle r="5" fill="#cbd5e1"/></g>
      <text x="449" y="490" text-anchor="middle" font-size="14" fill="#cbd5e1">Impeller visible through cutaway</text>

      <!-- Axial inlet is shown schematically from the left toward the eye -->
      <path d="M67,274 L350,274 Q387,274 418,288 L418,316 Q387,329 350,329 L67,329 Z" fill="url(#inletPipe)" stroke="#84a5ba" stroke-width="3"/>
      <path d="M70,302 L417,302" stroke="#0c4a6e" stroke-width="31"/>
      <rect x="73" y="264" width="17" height="75" rx="3" fill="#718ea5" stroke="#bdd2de" stroke-width="2"/>
      <circle cx="81" cy="275" r="3" fill="#0f2b3d"/><circle cx="81" cy="328" r="3" fill="#0f2b3d"/>
      <path d="M130,302 L187,302" stroke="{BLUE}" stroke-width="3"/><polygon points="201,302 185,293 185,311" fill="{BLUE}"/>
      <text x="169" y="372" text-anchor="middle" font-size="14" fill="#cbd5e1">Axial inlet to impeller eye</text>
      <path d="M171,352 L171,333" stroke="#6b8297" fill="none"/>
      {''.join(paths)}
      <text x="1008" y="277" text-anchor="end" font-size="16" fill="{ORANGE}">{f'{mass_flow:.2f} kg/s' if running else 'No through-flow'}</text>
      <text x="79" y="406" font-size="16" fill="{BLUE}">{f'{mass_flow:.2f} kg/s' if running else 'No through-flow'}</text>
      <text x="550" y="566" text-anchor="middle" font-size="21" fill="{GREEN}">{f'Shaft-power input = {power:.2f} kW' if running else 'Start to evaluate operating conditions'}</text>
      <text x="550" y="594" text-anchor="middle" font-size="12" fill="#94a3b8">Adiabatic model | Schematic projected view; geometry, motion and internal color progression are illustrative.</text>
    </g></svg>'''



def show_compressor_diagram(P1, P2, T1, T2, mass_flow, power, running=True):
    """Displays compressor and current operating conditions."""
    st.image(compressor_svg(P1, P2, T1, T2, mass_flow, power, running,
                           not st.session_state.get("reduce_motion", False)), width="stretch")
    st.caption("The shaft and particles illustrate operation. Blue and orange identify inlet and outlet states.")


def _show_pressure_ratio_plots(P1, P2, T1, mass_flow, efficiency):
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
        name="Ideal isentropic outlet",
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


def build_sweep(mode, P1, P2, T1, mass_flow, efficiency):
    """Generate independent steady operating points using the existing model."""
    selected = {"Outlet pressure": P2, "Efficiency": efficiency*100,
                "Mass flow": mass_flow, "Inlet temperature": T1, "Inlet pressure": P1}[mode]
    if mode == "Efficiency":
        low, high, axis = min(40.0, selected), 100.0, "Isentropic efficiency (%)"
    elif mode == "Mass flow":
        low, high, axis = min(0.01, selected), max(0.25, selected), "Mass flow rate (kg/s)"
    elif mode == "Inlet temperature":
        low, high, axis = min(280.0, selected), max(320.0, selected), "Inlet temperature (K)"
    elif mode == "Inlet pressure":
        low, high, axis = min(80.0, P1, P2*0.5), min(max(120.0, P1), P2*0.999), "Inlet pressure (kPa absolute)"
        high = max(high, P1)
    else:
        low, high, axis = min(P1*1.01, P2), max(P1*8, P2), "Outlet pressure (kPa absolute)"
    xs = sorted(set([low+(high-low)*i/60 for i in range(61)]+[selected]))
    rows = []
    for x in xs:
        inputs = dict(P1=P1, P2=P2, T1=T1, mass_flow=mass_flow, efficiency=efficiency)
        inputs[{"Outlet pressure":"P2", "Efficiency":"efficiency", "Mass flow":"mass_flow", "Inlet temperature":"T1", "Inlet pressure":"P1"}[mode]] = x/100 if mode=="Efficiency" else x
        case = calculate_compressor(**inputs)
        rows.append(dict(x=x, **inputs, **case))
    return axis, selected, rows


def performance_figures(mode, P1, P2, T1, mass_flow, efficiency):
    """Build both plots and CSV rows from the same current model inputs."""
    source_mode = "Outlet pressure" if mode == "P2/P1" else mode
    axis, selected, rows = build_sweep(source_mode, P1, P2, T1, mass_flow, efficiency)
    if mode == "P2/P1":
        axis = "P2/P1"
        selected = P2/P1
        for row in rows:
            row["x"] = row["P2"]/row["P1"]
    xs = [row["x"] for row in rows]
    current = calculate_compressor(P1, P2, T1, mass_flow, efficiency)
    temp = go.Figure()
    for key, name, color, dash in [("T2a", "Ideal isentropic outlet", BLUE, "dash"),
                                    ("T2", "Actual outlet", ORANGE, "solid")]:
        temp.add_trace(go.Scatter(x=xs, y=[row[key] for row in rows], mode="lines",
                                 name=name, line=dict(color=color, dash=dash)))
        temp.add_trace(go.Scatter(x=[selected], y=[current[key]], mode="markers",
                                 name=f"Selected {name}", showlegend=False,
                                 marker=dict(color=color, size=10, symbol="diamond")))
    power = go.Figure(go.Scatter(x=xs, y=[row["power"] for row in rows], mode="lines",
                                name="Shaft power", line=dict(color=GREEN)))
    power.add_trace(go.Scatter(x=[selected], y=[current["power"]], mode="markers",
                              name="Selected case", showlegend=False,
                              marker=dict(color=GREEN, size=10, symbol="diamond")))
    temp.update_layout(xaxis_title=axis, yaxis_title="Outlet temperature (K)", hovermode="x unified")
    power.update_layout(xaxis_title=axis, yaxis_title="Shaft-power input (kW)", hovermode="x unified")
    fixed = {"Outlet pressure": "P2", "Efficiency": "efficiency", "Mass flow": "mass_flow",
             "Inlet temperature": "T1", "Inlet pressure": "P1"}[source_mode]
    descriptions = {"P1": f"P1={P1:g} kPa absolute", "P2": f"P2={P2:g} kPa absolute",
                    "T1": f"T1={T1:g} K", "mass_flow": f"mass flow={mass_flow:g} kg/s",
                    "efficiency": f"efficiency={efficiency*100:g}%"}
    held = "; ".join(value for key, value in descriptions.items() if key != fixed)
    return temp, power, rows, held


def show_performance_plots(P1, P2, T1, mass_flow, efficiency, compact=False):
    """Live parameter exploration; no invented historical or time-series values."""
    st.subheader("Performance Explorer" if compact else "Live Performance Explorer")
    mode = st.selectbox("Vary one input", ["P2/P1", "Outlet pressure", "Efficiency", "Mass flow",
                                         "Inlet temperature", "Inlet pressure"], key="sweep_mode")
    temp, power, rows, held = performance_figures(mode, P1, P2, T1, mass_flow, efficiency)
    if compact:
        quantity = st.selectbox("Show graph", ["Outlet temperatures", "Shaft power"], key="dashboard_graph")
        figures = [temp if quantity == "Outlet temperatures" else power]
    else:
        temp.update_layout(title=f"Outlet temperatures vs. {mode.lower()}")
        power.update_layout(title=f"Shaft power vs. {mode.lower()}")
        figures = [temp, power]
    for figure in figures:
        figure.update_layout(margin=dict(l=45, r=12, t=45, b=55), height=340 if compact else 400,
                             legend=dict(orientation="h", y=1.2, font=dict(size=10)),
                             font=dict(size=12))
        if not compact:
            figure.update_layout(
                height=440, margin=dict(l=55, r=20, t=65, b=100),
                legend=dict(orientation="h", x=0, y=-0.22,
                            xanchor="left", yanchor="top", font=dict(size=12)),
            )
        st.plotly_chart(figure, width="stretch")
    st.caption("Diamonds mark the current sidebar setting. Each curve compares separate steady operating conditions.")
    with st.expander("Graph details & CSV"):
        st.caption("Held fixed: " + held + ".")
        st.caption("Curves may include conditions above the educational operating limits. Such points illustrate the model and are not equipment operating recommendations.")
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        st.download_button("Download this sweep (CSV)", buffer.getvalue(),
                           file_name="compressor_parameter_sweep.csv", mime="text/csv",
                           key="dashboard_sweep_csv", on_click="ignore")


def show_integrated_dashboard(P1, P2, T1, mass_flow, efficiency, results):
    """Fill the top row with gauges and the system; show full-width plots below."""
    running = results is not None
    st.subheader("Operating Dashboard")
    # The operating summary can wrap independently of the main panels.
    with st.container(horizontal=True, wrap=True, gap="small"):
        st.markdown("**RUNNING**" if running else "**STOPPED / INPUTS INVALID**")
        st.write(f"Pressure ratio: {P2/P1:.2f}")
        st.write(f"Selected mass flow: {mass_flow:.2f} kg/s")
        st.write(f"Selected efficiency: {efficiency*100:.0f}%")
    # Proportional columns use the entire available desktop width.
    gauge_panel, diagram_panel = st.columns([1, 1.9], gap="medium", border=True)
    with gauge_panel:
        st.subheader("Operating Gauges")
        if running:
            items = [
                ("Inlet pressure P1", P1, "kPa", None, False),
                ("Outlet pressure P2", P2, "kPa", None, False),
                ("Inlet temperature T1", T1, "K", None, False),
                ("Outlet temperature T2", results["T2"], "K", 600.0, False),
                ("Shaft-power input", results["power"], "kW", 30.0, False),
                ("Isentropic efficiency", efficiency*100, "%", None, True),
            ]
            motion = not st.session_state.get("reduce_motion", False)
            for offset in (0, 2, 4):
                for column, item in zip(st.columns(2), items[offset:offset+2]):
                    with column:
                        st.image(gauge_svg(*item, motion=motion, compact=True), width="stretch")
            st.caption("Demo limits: T2 600 K; power 30 kW. Efficiency target: 80% or higher.")
        else:
            st.info("Start with valid inputs to display operating gauges.")
    with diagram_panel:
        st.subheader("Compressor System")
        show_compressor_diagram(P1, P2, T1, results["T2"] if running else None,
                                mass_flow if running else 0.0, results["power"] if running else 0.0,
                                running=running)
        if running:
            col1, col2 = st.columns(2)
            col1.metric("Ideal outlet temperature", f"{results['T2a']:.2f} K")
            col2.metric("Actual outlet temperature", f"{results['T2']:.2f} K")
            col1.metric("Specific work input", f"{results['specific_work']:.2f} kJ/kg")
            col2.metric("Temperature rise T2 - T1", f"{results['T2']-T1:.2f} K")
        else:
            st.caption("No through-flow or operating results are displayed while stopped or invalid.")
    st.caption("Gauges and the compressor share the full available width. Use the image fullscreen control or expanded visuals below for a closer look. On phones, the columns may stack.")
    with st.expander("Gauge colors & interpretation"):
        st.caption("Calculated steady-state values; pressures are absolute. Green = within the selected demonstration limit, amber = 80–100% of it, red = above it. Efficiency bands: below 60%, 60–80%, and 80–100%. Blue gauges indicate state values with no equipment rating assumed. Scales expand to keep values visible. These are educational targets, not equipment safety ratings.")
    with st.expander("Expanded gauges & compressor diagram"):
        if running:
            show_dashboard(P1, P2, T1, mass_flow, efficiency, results)
        show_compressor_diagram(P1, P2, T1, results["T2"] if running else None,
                                mass_flow if running else 0.0, results["power"] if running else 0.0,
                                running=running)

    st.divider()
    if running:
        show_performance_plots(P1, P2, T1, mass_flow, efficiency, compact=False)
    else:
        st.subheader("Live Performance Explorer")
        st.info("Start with valid inputs to explore the performance curves.")
