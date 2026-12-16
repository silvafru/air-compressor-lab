import math
import csv
import io
import streamlit as st
import plotly.graph_objects as go
from compressor_model import calculate_compressor
from lab_config import (
    P1_RANGE, T1_RANGE, MASS_FLOW_RANGE, EFFICIENCY_RANGE, RATIO_RANGE,
    TEMPERATURE_CAUTION, TEMPERATURE_LIMIT, POWER_CAUTION, POWER_LIMIT,
    celsius, validate_profile,
)


BLUE = "#38bdf8"
ORANGE = "#fb923c"
GREEN = "#34d399"


def gauge_svg(label, value, unit, limit=None, inverse=False, motion=True, compact=False):
    """Needle gauges show calculated states, not measured sensor data."""
    # Keep a stable scale inside the chosen profile so needles show input changes.
    if inverse:
        upper = 100.0
    else:
        scale = (1.25*limit if limit else
                 1.25*P1_RANGE[1] if unit == "kPa" and "P1" in label else
                 1.25*P1_RANGE[1]*RATIO_RANGE[1] if unit == "kPa" else
                 1.10*T1_RANGE[1] if unit == "K" else max(1.25*value, 1.0))
        upper = max(scale, 1.10*value, 1.0)
    start = 0.0
    caution = (TEMPERATURE_CAUTION if unit == "K" else POWER_CAUTION if unit == "kW" else 0.8*limit) if limit else None
    steps = [(0.6, "#f87171"), (0.8, "#fbbf24"), (1.0, GREEN)] if inverse else (
        [(caution / upper, GREEN), (limit / upper, "#fbbf24"), (1.0, "#f87171")]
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
        "ABOVE LIMIT" if limit and value > limit else "NEAR LIMIT" if limit and value >= caution else "WITHIN LIMIT" if limit else "STATE VALUE"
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
        ("Outlet temperature T2", results["T2"], "K", TEMPERATURE_LIMIT, False),
        ("Shaft-power input", results["power"], "kW", POWER_LIMIT, False),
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
    st.caption("Calculated steady-state values; all pressures are absolute. Green = below the teaching caution threshold; amber = caution; red = above the teaching warning threshold. Efficiency bands: below 60%, 60–80%, and 80–100%. These are educational targets, not equipment safety ratings. Gauge scales expand to keep the selected values visible.")


def compressor_svg(P1, P2, T1, T2, mass_flow, power, running=True, motion=True):
    """Illustrative projected cutaway with axial inlet and radial impeller.

    Geometry, particle motion, rotor speed and intermediate colors are visual
    explanations, not additional results from the steady-state model.
    """
    active = running and motion

    def point(radius, angle, height=0):
        return 450 + radius*math.cos(angle), 448 + 0.43*radius*math.sin(angle) - height

    def path(points):
        return 'M' + ' L'.join(f'{x:.2f},{y:.2f}' for x, y in points) + ' Z'

    def curve(points, move=True):
        """Smooth a projected edge using cubic segments through its samples."""
        result = f'M{points[0][0]:.2f},{points[0][1]:.2f}' if move else ''
        for i in range(len(points)-1):
            before = points[max(0, i-1)]
            start, end = points[i], points[i+1]
            after = points[min(len(points)-1, i+2)]
            c1 = (start[0]+(end[0]-before[0])/6, start[1]+(end[1]-before[1])/6)
            c2 = (end[0]-(after[0]-start[0])/6, end[1]-(after[1]-start[1])/6)
            result += f' C{c1[0]:.2f},{c1[1]:.2f} {c2[0]:.2f},{c2[1]:.2f} {end[0]:.2f},{end[1]:.2f}'
        return result

    def rotor_frame(phase):
        # Curved, thick-edged vanes retain the same illustrative rotation cycle.
        blades = []
        for index in range(12):
            angle = index*math.tau/12 + phase
            lower, upper, edge = [], [], []
            for sample in range(17):
                radius = 27 + 130*sample/16
                turn = angle - 0.83*(radius/157)**1.45
                hub_height = 126*(1-radius/170)**1.7
                blade_height = 18 + 20*math.sin(math.pi*radius/170)
                lower.append(point(radius, turn, hub_height))
                upper.append(point(radius, turn, hub_height+blade_height))
                edge.append(point(radius, turn+0.018, hub_height+blade_height-0.7))
            light = (math.cos(angle-2.2)+1)/2
            color = f'#{int(8+23*light):02x}{int(72+62*light):02x}{int(132+70*light):02x}'
            face = curve(lower) + f' L{upper[-1][0]:.2f},{upper[-1][1]:.2f}' + curve(upper[::-1], False) + ' Z'
            lip = curve(upper) + f' L{edge[-1][0]:.2f},{edge[-1][1]:.2f}' + curve(edge[::-1], False) + ' Z'
            blade = f'<path d="{face}" fill="{color}" stroke="#15547e" stroke-width="0.9"/>'
            blade += f'<path d="{face}" fill="url(#bladeSheen)"/>'
            blade += f'<path d="{lip}" fill="url(#bladeEdge)" stroke="#60a8d0" stroke-width="0.35"/>'
            blade += f'<path d="{curve(lower)}" fill="none" stroke="#0e507e" stroke-width="1.6" opacity=".65"/>'
            blades.append((math.sin(angle-0.35), blade))
        rear = ''.join(blade for depth,blade in sorted(blades) if depth < 0)
        front = ''.join(blade for depth,blade in sorted(blades) if depth >= 0)
        return f'''<path d="M290,451 A160,68 0 0,0 610,451 L610,461 A160,68 0 0,1 290,461 Z" fill="#104d7a" stroke="#184d67" stroke-width="1.5"/>
        <ellipse cx="450" cy="451" rx="160" ry="68" fill="url(#blueDisk)" stroke="#408eb8" stroke-width="1.7"/>
        <ellipse cx="450" cy="451" rx="154" ry="65" fill="none" stroke="#86c5e4" stroke-width=".65" opacity=".65"/>
        {rear}
        <path d="M423,331 Q420,387 305,448 Q450,503 595,448 Q480,387 477,331 Z" fill="url(#blueHub)"/>
        {front}
        <path d="M428,331 L428,355 Q450,373 472,355 L472,331 Z" fill="url(#blueHub)" stroke="#206a99" stroke-width=".8"/>
        <ellipse cx="450" cy="331" rx="22" ry="8" fill="#398fc0" stroke="#74bee2" stroke-width="1"/>
        <path d="M435,304 L435,331 Q450,342 465,331 L465,304 Z" fill="url(#blueHub)" stroke="#206a99" stroke-width=".7"/>
        <ellipse cx="450" cy="304" rx="15" ry="6" fill="#58abd5" stroke="#83c7e5" stroke-width=".8"/>
        <path d="M441,265 L441,305 Q450,311 459,305 L459,265 Z" fill="url(#blueHub)"/>
        <ellipse cx="450" cy="265" rx="9" ry="3.8" fill="#59acd5"/>
        <path d="M443,269 L443,301" stroke="#81cae9" stroke-width="1.1" opacity=".8"/>
        <ellipse cx="450" cy="331" rx="20" ry="6.5" fill="none" stroke="#126397" stroke-width=".7"/>'''

    def rounded_volute():
        """Shade a sectioned toroidal casting; dimensions are illustrative."""
        patches = []
        # Remove the front sector so that the diffuser and impeller stay visible.
        for i in range(120):
            a0 = math.radians(135 + 270*i/120)
            a1 = math.radians(135 + 270*(i+1)/120)
            for j in range(32):
                b0, b1 = math.pi*j/32, math.pi*(j+1)/32
                points = []
                for angle, section in ((a0,b0),(a1,b0),(a1,b1),(a0,b1)):
                    radius = 246+43*math.cos(section)
                    points.append((450+radius*math.cos(angle),
                                   445+0.43*radius*math.sin(angle)-43*math.sin(section)))
                angle, section = (a0+a1)/2, (b0+b1)/2
                nx, ny, nz = math.cos(section)*math.cos(angle), math.cos(section)*math.sin(angle), math.sin(section)
                # Cull faces pointing away from the projected camera.
                if ny + .43*nz <= 0:
                    continue
                diffuse = max(0, -.42*nx-.32*ny+.84*nz)
                reflection = max(0, -.28*nx-.18*ny+.94*nz)**20
                brightness = .52+.45*diffuse+.20*reflection
                color = '#'+''.join(f'{min(249,int(base*brightness)):02x}' for base in (222,224,211))
                depth = (246+43*math.cos(section))*math.sin(angle) + .43*43*math.sin(section)
                patches.append((depth,
                    f'<path d="{path(points)}" fill="{color}" stroke="{color}" stroke-width=".55" stroke-linejoin="round"/>'))
        return ''.join(face for _,face in sorted(patches))

    volute_finish = rounded_volute()
    case_bolts = []
    for angle in (190, 220, 250, 280, 310, 340):
        a = math.radians(angle)
        x, y = 450+263*math.cos(a), 445+113*math.sin(a)-11
        case_bolts.append(f'<ellipse cx="{x:.2f}" cy="{y:.2f}" rx="5.5" ry="3.3" fill="#697778" stroke="#e5e5d8" stroke-width="1.1"/><path d="M{x-2:.2f},{y:.2f} H{x+2:.2f}" stroke="#273d45" stroke-width="1.5"/>')
    outlet_bolts = []
    for angle in (40,90,140,220,270,320):
        a = math.radians(angle)
        x, y = 831+31*math.cos(a), 425+77*math.sin(a)
        outlet_bolts.append(f'<ellipse cx="{x:.2f}" cy="{y:.2f}" rx="3.2" ry="4.4" fill="#6c797a" stroke="#e0e1d4" stroke-width="1"/><ellipse cx="{x:.2f}" cy="{y:.2f}" rx="1.2" ry="2" fill="#344b53"/>')

    if active:
        # A 30-degree blade-pitch cycle gives seamless projected rotation.
        # SMIL is self-contained; no external scripts, assets or RPM model.
        frames = []
        count = 18
        for frame in range(count):
            phase = -frame/count * math.tau/12
            frames.append(
                f'<g opacity="{1 if frame == 0 else 0}">'
                f'<animate attributeName="opacity" values="1;0;0" keyTimes="0;{1/count:.8f};1" '
                f'calcMode="discrete" dur="1.2s" begin="{-frame*1.2/count:.8f}s" repeatCount="indefinite"/>'
                f'{rotor_frame(phase)}</g>'
            )
        rotor = ''.join(frames)
    else:
        rotor = rotor_frame(0)

    particles = []
    if running:
        for index in range(20):
            lane = (-30, -10, 12, 32)[index % 4]
            flow = (f'M{450+lane},217 L{450+lane},319 '
                    f'Q{458+lane},382 {534+lane},414 '
                    f'Q640,454 722,432 L1046,432')
            if active:
                movement = (
                    f'<animateMotion path="{flow}" dur="3.6s" begin="{-index*3.6/20:.3f}s" repeatCount="indefinite"/>'
                    f'<animate attributeName="fill" values="#38bdf8;#38bdf8;#a78bfa;#fb923c;#fb923c" '
                    f'keyTimes="0;0.3;0.55;0.7;1" dur="3.6s" begin="{-index*3.6/20:.3f}s" repeatCount="indefinite"/>'
                )
                particles.append(f'<circle r="4.1" fill="#38bdf8">{movement}</circle>')
            else:
                still = [(420,233),(440,268),(462,298),(482,335),(497,371),
                         (535,414),(578,432),(620,439),(665,438),(709,432),
                         (753,432),(800,432),(848,432),(891,432),(933,432),
                         (978,432),(1026,432),(427,304),(470,251),(553,401)]
                x,y = still[index]
                particles.append(f'<circle cx="{x}" cy="{y}" r="4.1" fill="{BLUE if index < 5 or index > 16 else ORANGE}"/>')

    inlet = f'P1 = {P1:.1f} kPa abs | T1 = {T1:.2f} K' if running else 'Inlet state: not evaluated'
    outlet = f'P2 = {P2:.1f} kPa abs | T2 = {T2:.2f} K' if running else 'Outlet state: not evaluated'
    power_text = f'Shaft-power input = {power:.2f} kW' if running else 'Start to evaluate operating conditions'
    flow_text = f'Mass flow = {mass_flow:.2f} kg/s' if running else 'No through-flow'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 750" width="1100" height="750" role="img" aria-label="Centrifugal compressor cutaway: top axial inlet, blue impeller, radial diffuser, ported shroud, grey volute and right outlet pipe">
    <defs>
      <linearGradient id="castMetal" x1="0" y1="0" x2="1" y2="0.8"><stop stop-color="#8d9995"/><stop offset=".22" stop-color="#eeeee0"/><stop offset=".42" stop-color="#c5c9bb"/><stop offset=".63" stop-color="#8a9590"/><stop offset=".84" stop-color="#d5d7c9"/><stop offset="1" stop-color="#596a6c"/></linearGradient>
      <linearGradient id="wallMetal" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#707877"/><stop offset=".35" stop-color="#c6c9c1"/><stop offset=".75" stop-color="#a2a69f"/><stop offset="1" stop-color="#5d6668"/></linearGradient>
      <linearGradient id="pipeMetal" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#e3e2d4"/><stop offset=".32" stop-color="#c3c5bd"/><stop offset=".68" stop-color="#929a97"/><stop offset="1" stop-color="#5e6b6f"/></linearGradient>
      <linearGradient id="cutMetal" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#c2c6c0"/><stop offset="1" stop-color="#8a9494"/></linearGradient>
      <linearGradient id="innerMetal" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#4c595d"/><stop offset="1" stop-color="#bac3bd"/></linearGradient>
      <linearGradient id="blueHub" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#176295"/><stop offset=".4" stop-color="#46a6d9"/><stop offset=".65" stop-color="#237db5"/><stop offset="1" stop-color="#114d80"/></linearGradient>
      <linearGradient id="blueDisk" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#48a5d7"/><stop offset="1" stop-color="#116297"/></linearGradient>
      <linearGradient id="outletAir"><stop stop-color="#e7a26e"/><stop offset="1" stop-color="#b7592c"/></linearGradient>
      <linearGradient id="bladeSheen" x1="0" y1="0" x2="1" y2=".6"><stop stop-color="#a1dcf4" stop-opacity=".43"/><stop offset=".38" stop-color="#e2f6ff" stop-opacity=".12"/><stop offset=".58" stop-color="#08365f" stop-opacity=".05"/><stop offset="1" stop-color="#00254b" stop-opacity=".36"/></linearGradient>
      <linearGradient id="bladeEdge" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#c5edfa"/><stop offset=".5" stop-color="#6db8dd"/><stop offset="1" stop-color="#235f91"/></linearGradient>
      <linearGradient id="polishedSteel" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#5b6c70"/><stop offset=".3" stop-color="#e9eee5"/><stop offset=".48" stop-color="#fffef0"/><stop offset=".7" stop-color="#9ba79f"/><stop offset="1" stop-color="#586b6e"/></linearGradient>
      <pattern id="cutHatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><line x1="0" y1="0" x2="0" y2="8" stroke="#657379" stroke-width="1" opacity=".35"/></pattern>
      <clipPath id="exposedFlow"><rect x="365" y="208" width="170" height="178"/><ellipse cx="450" cy="440" rx="220" ry="103"/><path d="M625,405 L1058,405 L1058,459 L625,459 Z"/></clipPath>
    </defs>
    <rect width="1100" height="750" rx="24" fill="#081827"/>
    <g font-family="Arial,sans-serif">
      <text x="30" y="40" fill="#e2e8f0" font-size="24" font-weight="bold">CENTRIFUGAL COMPRESSOR CUTAWAY</text>
      <rect x="918" y="17" width="151" height="34" rx="17" fill="{'#065f46' if running else '#334155'}"/>
      <text x="993" y="40" fill="{'#a7f3d0' if running else '#cbd5e1'}" font-size="15" text-anchor="middle">{'RUNNING' if running else 'STOPPED'}</text>
      <text x="32" y="79" fill="{BLUE}" font-size="17">INLET AIR</text>
      <text x="32" y="107" fill="#e2e8f0" font-size="17">{inlet}</text>
      <text x="704" y="79" fill="{ORANGE}" font-size="17">COMPRESSED DISCHARGE</text>
      <text x="704" y="107" fill="#e2e8f0" font-size="17">{outlet}</text>
      <text x="32" y="124" fill="#94a3b8" font-size="12">{f'Inlet temperature: {celsius(T1):.2f} °C' if running else ''}</text>
      <text x="704" y="124" fill="#94a3b8" font-size="12">{f'Outlet temperature: {celsius(T2):.2f} °C (before cooling)' if running else ''}</text>
      <rect x="25" y="132" width="1050" height="520" rx="18" fill="#081827"/>
      <ellipse cx="473" cy="593" rx="280" ry="28" fill="#020b13" opacity=".65"/>

      <!-- Grey tangential outlet, flange and an exposed passage window. -->
      <path d="M654,353 Q719,320 786,358 L849,375 L849,487 L770,499 Q707,502 664,469 Z" fill="url(#castMetal)" stroke="#7b8788" stroke-width="2.5"/>
      <path d="M830,367 L1054,397 L1054,514 L830,484 Z" fill="url(#pipeMetal)" stroke="#727f81" stroke-width="2"/>
      <ellipse cx="831" cy="425" rx="38" ry="86" fill="url(#castMetal)" stroke="#a0aaa7" stroke-width="3"/>
      <ellipse cx="840" cy="426" rx="26" ry="70" fill="url(#wallMetal)" stroke="#d3d5ca" stroke-width="3"/>
      <path d="M851,367 L1054,397 L1054,514 L851,484 Z" fill="url(#pipeMetal)" stroke="#727f81" stroke-width="2"/>
      <path d="M859,410 L1048,420 L1048,452 L859,443 Z" fill="url(#outletAir)" stroke="#77827f" stroke-width="2"/>
      <ellipse cx="1054" cy="456" rx="8" ry="58" fill="#47575b" stroke="#c3cac4" stroke-width="3"/>
      <path d="M1017,432 H1044" stroke="#ffbd86" stroke-width="3"/><polygon points="1049,432 1037,426 1037,438" fill="#ffbd86"/>

      <path d="M859,372 L1049,401" fill="none" stroke="#f2f0df" stroke-width="3" opacity=".7"/>
      <path d="M859,481 L1048,509" fill="none" stroke="#4e6065" stroke-width="3" opacity=".65"/>
      <ellipse cx="831" cy="425" rx="36" ry="84" fill="none" stroke="#ececdf" stroke-width="1.5"/>
      <ellipse cx="840" cy="426" rx="28" ry="72" fill="none" stroke="#6b7a7c" stroke-width="1.2"/>
      {''.join(outlet_bolts)}

      <!-- Volute: rear shell and the two front sides of a sectioned casting. -->
      <path d="M178,430 C177,340 291,286 450,286 C609,286 724,345 724,430 L724,482 C724,546 653,592 573,609 L573,538 C643,515 678,478 678,433 C678,368 578,329 450,329 C322,329 222,368 222,433 C222,478 257,515 327,538 L327,609 C240,592 178,544 178,482 Z" fill="url(#castMetal)" stroke="#7b8687" stroke-width="3"/>
      <path d="M178,461 C184,514 239,552 327,573 L327,585 C243,566 186,530 178,483 Z M573,573 C656,551 714,516 724,461 L724,484 C716,532 659,568 573,585 Z" fill="#697579"/>
      <path d="M178,485 C190,537 246,576 327,593 M573,593 C655,574 712,539 724,485" fill="none" stroke="#e0e0d2" stroke-width="5"/>
      <g>{volute_finish}</g>
      <g>{''.join(case_bolts)}</g>
      <ellipse cx="450" cy="436" rx="226" ry="106" fill="url(#innerMetal)" stroke="#697779" stroke-width="3"/>

      <!-- The vaneless radial diffuser surrounds the impeller exit. -->
      <path d="M220,445 A230,108 0 1,0 680,445 A230,108 0 1,0 220,445 M283,445 A167,75 0 1,0 617,445 A167,75 0 1,0 283,445" fill="url(#castMetal)" fill-rule="evenodd" stroke="#697d82" stroke-width="1.5"/>
      <path d="M225,446 A225,103 0 0,0 675,446" fill="none" stroke="#e9e8dc" stroke-width="5"/>

      <path d="M226,443 A224,102 0 0,1 674,443" fill="none" stroke="#465b61" stroke-width="5"/>
      <path d="M231,445 A219,98 0 0,1 669,445" fill="none" stroke="#f1f0e2" stroke-width="1.7"/>
      <path d="M279,449 A171,78 0 0,0 621,449" fill="none" stroke="#435e6a" stroke-width="3"/>
      <path d="M276,447 A174,80 0 0,0 624,447" fill="none" stroke="#d8dfd7" stroke-width="1"/>

      <!-- Lower cutaway faces reveal the section thickness. -->
      <path d="M246,479 Q278,510 327,525 L327,607 L285,592 L285,540 Q251,521 230,493 Z M654,479 Q622,510 573,525 L573,607 L615,592 L615,540 Q649,521 670,493 Z" fill="url(#cutMetal)" stroke="#6a777b" stroke-width="2"/>
      <path d="M246,479 Q278,510 327,525 L327,607 L285,592 L285,540 Q251,521 230,493 Z M654,479 Q622,510 573,525 L573,607 L615,592 L615,540 Q649,521 670,493 Z" fill="url(#cutHatch)"/>

      <!-- Upper axial inlet is cut open at the front to reveal the rotor. -->
      <path d="M328,207 L328,324 Q337,364 370,378 L370,253 L365,207 Z M572,207 L572,324 Q563,364 530,378 L530,253 L535,207 Z" fill="url(#wallMetal)" stroke="#6c777b" stroke-width="2.5"/>
      <path d="M328,207 A122,43 0 0,1 572,207 L535,207 A85,28 0 0,0 365,207 Z" fill="url(#castMetal)" stroke="#7b8787" stroke-width="2"/>
      <path d="M365,207 Q450,174 535,207 L535,308 Q450,276 365,308 Z" fill="url(#innerMetal)"/>
      <path d="M328,251 Q334,267 365,276 L365,293 Q333,284 328,269 M572,251 Q566,267 535,276 L535,293 Q567,284 572,269" fill="none" stroke="#e1e1d5" stroke-width="7"/>
      <path d="M348,264 L348,328 Q350,340 361,345 M552,264 L552,328 Q550,340 539,345" fill="none" stroke="#3e4b50" stroke-width="9" stroke-linecap="round"/>
      <path d="M355,264 L355,323 Q355,333 365,335 M545,264 L545,323 Q545,333 535,335" fill="none" stroke="#dadccf" stroke-width="4"/>

      <path d="M330,211 L330,247 Q334,261 345,265 L345,321 Q346,334 358,339 L358,367 L366,372 L366,389 L349,382 Q337,375 336,361 L336,277 Q325,270 322,256 L322,214 Z" fill="url(#cutMetal)" stroke="#697779" stroke-width="1.5"/>
      <path d="M570,211 L570,247 Q566,261 555,265 L555,321 Q554,334 542,339 L542,367 L534,372 L534,389 L551,382 Q563,375 564,361 L564,277 Q575,270 578,256 L578,214 Z" fill="url(#cutMetal)" stroke="#697779" stroke-width="1.5"/>
      <path d="M329,214 L329,244 M571,214 L571,244" stroke="#f0f0df" stroke-width="2"/>
      <path d="M348,275 V320 Q348,332 359,336 M552,275 V320 Q552,332 541,336" fill="none" stroke="#e4e6d9" stroke-width="2"/>
      <path d="M365,209 Q450,181 535,209" fill="none" stroke="#dee2d5" stroke-width="2.5"/>
      <path d="M366,216 Q450,188 534,216" fill="none" stroke="#2c434d" stroke-width="1.8" opacity=".7"/>
      <path d="M369,288 Q450,262 531,288 M369,293 Q450,268 531,293" fill="none" stroke="#697e7f" stroke-width="1.2" opacity=".8"/>

      <!-- Projected rotor frames turn the blue radial blades about the inlet axis. -->
      {rotor}
      <!-- The sectioned sidewalls partly cover the outermost blade roots. -->
      <path d="M328,289 L347,296 L347,367 L364,376 L364,401 L347,394 Q332,386 328,365 Z M572,289 L553,296 L553,367 L536,376 L536,401 L553,394 Q568,386 572,365 Z" fill="url(#cutMetal)" stroke="#6e797c" stroke-width="2"/>
      <g clip-path="url(#exposedFlow)">{''.join(particles)}</g>

      <!-- Component labels follow the supplied reference layout. -->
      <g font-size="20" fill="#e2e8f0" stroke="none">
        <text x="450" y="157" text-anchor="middle">Inlet</text>
        <text x="58" y="358">Volute</text>
        <text x="754" y="209">Ported shroud</text>
        <text x="393" y="634">Impeller</text>
        <text x="739" y="574">Radial diffuser</text>
        <text x="921" y="609">Outlet pipe</text>
      </g>
      <g stroke="#94a3b8" stroke-width="1.8" fill="none" stroke-linecap="round">
        <path d="M450,169 L450,193"/>
        <path d="M122,364 L201,414"/>
        <path d="M744,215 L557,316"/>
        <path d="M445,614 L451,491"/>
        <path d="M730,563 L632,485"/>
        <path d="M973,587 L1000,476"/>
      </g>
      <text x="32" y="686" fill="{BLUE}" font-size="19">{flow_text}</text>
      <text x="1068" y="686" text-anchor="end" fill="{GREEN}" font-size="22">{power_text}</text>
      <text x="550" y="724" text-anchor="middle" fill="#94a3b8" font-size="13">Illustrative cutaway | Rotation, flow paths and color progression are schematic; speed and internal states are not calculated.</text>
    </g></svg>'''



def show_compressor_diagram(P1, P2, T1, T2, mass_flow, power, running=True):
    """Displays compressor and current operating conditions."""
    st.image(compressor_svg(P1, P2, T1, T2, mass_flow, power, running,
                           not st.session_state.get("reduce_motion", False)), width="stretch")
    st.caption("Illustrative axial inlet, radial impeller/diffuser and volute outlet. Blue-to-orange particles show the flow direction; their motion and color progression are schematic.")


def build_sweep(mode, P1, P2, T1, mass_flow, efficiency):
    """Sample only inside the chosen profile, holding the other inputs fixed."""
    validate_profile(P1, P2, T1, mass_flow, efficiency)
    selected = {"Outlet pressure": P2, "Efficiency": efficiency*100,
                "Mass flow": mass_flow, "Inlet temperature": T1, "Inlet pressure": P1}[mode]
    if mode == "Efficiency":
        low, high, axis = EFFICIENCY_RANGE[0]*100, EFFICIENCY_RANGE[1]*100, "Isentropic efficiency (%)"
    elif mode == "Mass flow":
        low, high = MASS_FLOW_RANGE
        axis = "Mass flow rate (kg/s)"
    elif mode == "Inlet temperature":
        low, high = T1_RANGE
        axis = "Inlet temperature (K)"
    elif mode == "Inlet pressure":
        low, high = max(P1_RANGE[0], P2/RATIO_RANGE[1]), min(P1_RANGE[1], P2/RATIO_RANGE[0])
        axis = "Inlet pressure (kPa absolute)"
    else:
        low, high, axis = P1*RATIO_RANGE[0], P1*RATIO_RANGE[1], "Outlet pressure (kPa absolute)"
    xs = sorted(set([low+(high-low)*i/60 for i in range(61)]+[selected]))
    rows = []
    varied = {"Outlet pressure": "P2", "Efficiency": "efficiency", "Mass flow": "mass_flow",
              "Inlet temperature": "T1", "Inlet pressure": "P1"}[mode]
    for x in xs:
        inputs = dict(P1=P1, P2=P2, T1=T1, mass_flow=mass_flow, efficiency=efficiency)
        inputs[varied] = x/100 if mode == "Efficiency" else x
        validate_profile(**inputs)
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
    st.caption("Diamonds mark the current sidebar setting. Each curve compares separate steady operating conditions inside the 1.1–3.0 stage-ratio teaching profile. Temperature axes use Kelvin.")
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
                ("Outlet temperature T2", results["T2"], "K", TEMPERATURE_LIMIT, False),
                ("Shaft-power input", results["power"], "kW", POWER_LIMIT, False),
                ("Isentropic efficiency", efficiency*100, "%", None, True),
            ]
            motion = not st.session_state.get("reduce_motion", False)
            for offset in (0, 2, 4):
                for column, item in zip(st.columns(2), items[offset:offset+2]):
                    with column:
                        st.image(gauge_svg(*item, motion=motion, compact=True), width="stretch")
            st.caption(f"Teaching thresholds: T2 {TEMPERATURE_LIMIT:g} K ({celsius(TEMPERATURE_LIMIT):.2f} °C); power {POWER_LIMIT:g} kW. Efficiency target: 80% or higher.")
            st.caption(f"Inlet: {celsius(T1):.2f} °C; outlet: {celsius(results['T2']):.2f} °C.")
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
    st.caption(f"Discharge temperature is before cooling: {celsius(results['T2']):.2f} °C." if running else "Start to evaluate the discharge state.")
    st.caption("Gauges and the compressor share the full available width. Use the image fullscreen control or expanded visuals below for a closer look. On phones, the columns may stack.")
    with st.expander("Gauge colors & interpretation"):
        st.caption(f"Temperature: caution at {TEMPERATURE_CAUTION:g} K ({celsius(TEMPERATURE_CAUTION):.2f} °C), warning above {TEMPERATURE_LIMIT:g} K ({celsius(TEMPERATURE_LIMIT):.2f} °C). Power: caution at {POWER_CAUTION:g} kW, warning above {POWER_LIMIT:g} kW. These are chosen teaching thresholds, not equipment ratings.")
        st.caption("Calculated steady-state values; pressures are absolute. Green = below the teaching caution threshold; amber = caution; red = above the teaching warning threshold. Efficiency bands: below 60%, 60–80%, and 80–100%. Blue gauges indicate state values with no equipment rating assumed. Scales expand to keep values visible. These are educational targets, not equipment safety ratings.")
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
