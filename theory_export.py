"""Explain the current compressor calculation and export a results snapshot.

The physical model remains in compressor_model.py. ReportLab is imported only
when exporting, so theory and the rest of the app can run before it is installed.
"""

from datetime import datetime, timezone
from io import BytesIO
from math import isclose
from compressor_model import calculate_compressor
from lab_config import (
    RATIO_RANGE, TEMPERATURE_CAUTION, TEMPERATURE_LIMIT,
    POWER_CAUTION, POWER_LIMIT, celsius, validate_profile,
)


CP = 1.005  # kJ/(kg*K), matching the existing compressor model
K = 1.4


def make_snapshot(P1, P2, T1, mass_flow, efficiency, results=None):
    """Validate inputs and use the existing model as the numerical authority."""
    validate_profile(P1, P2, T1, mass_flow, efficiency)
    calculated = calculate_compressor(P1, P2, T1, mass_flow, efficiency)
    if results is not None:
        for name, value in calculated.items():
            if not isclose(results[name], value, rel_tol=1e-10, abs_tol=1e-10):
                raise ValueError("Results do not match the current inputs. Start again before exporting.")
    data = dict(P1=P1, P2=P2, T1=T1, mass_flow=mass_flow,
                efficiency=efficiency, **calculated)
    data["pressure_ratio"] = P2 / P1
    data["temperature_rise"] = data["T2"] - T1
    data["mass_residual"] = mass_flow - mass_flow
    data["energy_residual"] = data["power"] + mass_flow*CP*T1 - mass_flow*CP*data["T2"]
    data["temperature_ok"] = data["T2"] <= TEMPERATURE_LIMIT
    data["power_ok"] = data["power"] <= POWER_LIMIT
    data["temperature_status"] = "ABOVE LIMIT" if not data["temperature_ok"] else "NEAR LIMIT" if data["T2"] >= TEMPERATURE_CAUTION else "WITHIN LIMIT"
    data["power_status"] = "ABOVE LIMIT" if not data["power_ok"] else "NEAR LIMIT" if data["power"] >= POWER_CAUTION else "WITHIN LIMIT"
    return data


def calculation_steps(data):
    """Each step contains its equation, numeric substitution and meaning."""
    d = data
    return [
        (
            "1. Outlet-to-inlet pressure ratio",
            r"\frac{P_2}{P_1}",
            rf"\frac{{{d['P2']:.6g}}}{{{d['P1']:.6g}}}={d['pressure_ratio']:.4f}",
            "Use absolute pressures in matching units. The ratio is dimensionless.",
        ),
        (
            "2. Ideal isentropic outlet temperature",
            r"T_{2a}=T_1\left(\frac{P_2}{P_1}\right)^{(k-1)/k}",
            rf"T_{{2a}}={d['T1']:.6g}\left(\frac{{{d['P2']:.6g}}}{{{d['P1']:.6g}}}\right)^{{(1.4-1)/1.4}}={d['T2a']:.2f}\ \mathrm{{K}}",
            "T2a is the ideal isentropic reference. The full exponent is used; 0.286 is its rounded form.",
        ),
        (
            "3. Actual outlet temperature",
            r"\eta_c=\frac{T_{2a}-T_1}{T_2-T_1}\quad\Rightarrow\quad T_2=T_1+\frac{T_{2a}-T_1}{\eta_c}",
            rf"T_2={d['T1']:.6g}+\frac{{{d['T2a']:.6g}-{d['T1']:.6g}}}{{{d['efficiency']:.6g}}}={d['T2']:.2f}\ \mathrm{{K}}",
            "Efficiency is ideal work input divided by actual work input. At fixed pressure conditions, lower efficiency requires more work and gives a higher outlet temperature.",
        ),
        (
            "4. Specific work input",
            r"w_{\mathrm{in}}=h_2-h_1=c_p(T_2-T_1)",
            rf"w_{{\mathrm{{in}}}}=1.005({d['T2']:.6g}-{d['T1']:.6g})={d['specific_work']:.2f}\ \mathrm{{kJ/kg}}",
            "The steady-flow energy balance gives work per kilogram. No heat transfer or changes in kinetic/potential energy are included.",
        ),
        (
            "5. Shaft-power input",
            r"\dot W_{\mathrm{in}}=\dot m\,w_{\mathrm{in}}=\dot m\,c_p(T_2-T_1)",
            rf"\dot W_{{\mathrm{{in}}}}={d['mass_flow']:.6g}({d['specific_work']:.6g})={d['power']:.2f}\ \mathrm{{kW}}",
            "Mass flow in kg/s times work in kJ/kg gives kJ/s, or kW. This is compressor shaft power, not motor electrical consumption.",
        ),
        (
            "6. Temperature rise",
            r"\Delta T=T_2-T_1",
            rf"\Delta T={d['T2']:.6g}-{d['T1']:.6g}={d['temperature_rise']:.2f}\ \mathrm{{K}}",
            "This is the inlet-to-outlet temperature change, not a calculated temperature profile inside the machine.",
        ),
    ]


def build_results_pdf(data):
    """Return an in-memory PDF of the current case; no temporary user files."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, leftMargin=44,
                            rightMargin=44, topMargin=38, bottomMargin=40,
                            title="Air Compressor - Operating Results",
                            author="Air Compressor Virtual Lab")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="SmallNote", fontName="Helvetica", fontSize=8,
                              leading=11, spaceAfter=5, textColor=colors.HexColor("#475569")))
    styles.add(ParagraphStyle(name="SectionLabel", fontName="Helvetica-Bold", fontSize=10,
                              leading=13, spaceBefore=8, spaceAfter=5, alignment=TA_LEFT))
    story = [Paragraph("Air Compressor Virtual Lab", styles["Title"]),
             Paragraph("Operating conditions and calculated results", styles["Heading2"]),
             Paragraph("Generated "+datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")+
                       ". Snapshot of the current valid running case.", styles["SmallNote"])]

    def add_table(title, rows):
        story.append(Paragraph(title, styles["SectionLabel"]))
        cells = [[Paragraph(str(a), styles["SmallNote"]), Paragraph(str(b), styles["SmallNote"])] for a,b in rows]
        table = Table(cells, colWidths=[325,199], hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#f1f5f9")),
            ("GRID",(0,0),(-1,-1),0.4,colors.HexColor("#cbd5e1")),
            ("VALIGN",(0,0),(-1,-1),"TOP"),
            ("LEFTPADDING",(0,0),(-1,-1),8),
            ("TOPPADDING",(0,0),(-1,-1),4),
            ("BOTTOMPADDING",(0,0),(-1,-1),1),
        ]))
        story.append(table)

    d=data
    add_table("1. Operating inputs", [
        ("Absolute inlet pressure P1",f"{d['P1']:.4g} kPa"),
        ("Absolute outlet pressure P2",f"{d['P2']:.4g} kPa"),
        ("Inlet temperature T1",f"{d['T1']:.4g} K ({celsius(d['T1']):.2f} deg C)"),
        ("Air mass flow rate",f"{d['mass_flow']:.4g} kg/s"),
        ("Compressor isentropic efficiency",f"{d['efficiency']*100:.2f}%"),
    ])
    add_table("2. Calculated results", [
        ("P2/P1",f"{d['pressure_ratio']:.4f}"),
        ("Ideal isentropic outlet temperature T2a",f"{d['T2a']:.2f} K ({celsius(d['T2a']):.2f} deg C)"),
        ("Actual outlet temperature T2",f"{d['T2']:.2f} K ({celsius(d['T2']):.2f} deg C)"),
        ("Temperature rise T2 - T1",f"{d['temperature_rise']:.2f} K"),
        ("Specific work input",f"{d['specific_work']:.2f} kJ/kg"),
        ("Required compressor shaft-power input",f"{d['power']:.2f} kW"),
    ])
    add_table("3. Educational operating-limit status", [
        (f"Stage ratio {RATIO_RANGE[0]:g} to {RATIO_RANGE[1]:g}", "WITHIN TEACHING RANGE"),
        (f"Outlet temperature <= {TEMPERATURE_LIMIT:g} K ({celsius(TEMPERATURE_LIMIT):.2f} deg C)", d["temperature_status"]),
        (f"Shaft-power input <= {POWER_LIMIT:g} kW", d["power_status"]),
    ])
    story.append(Spacer(1,7))
    story.append(Paragraph(f"These are selected teaching thresholds, not manufacturer safety ratings. Temperature caution begins at {TEMPERATURE_CAUTION:g} K; power caution at {POWER_CAUTION:g} kW. They differ from the stricter supply-mission targets. This snapshot does not certify mission success or troubleshooting completion.",styles["SmallNote"]))
    story.append(Paragraph("4. Assumptions and interpretation",styles["SectionLabel"]))
    story.append(Paragraph("Single steady-state, adiabatic compressor; ideal-gas air; constant cp = 1.005 kJ/(kg K) and k = 1.40; no leakage; negligible kinetic and potential energy changes. Shaft-work input is positive. Motor electrical losses, startup dynamics and internal flow profiles are not modeled.",styles["SmallNote"]))
    story.append(Paragraph("Values are simulation predictions, not measurements. The cutaway drawing is illustrative. Discharge temperature is before cooling. Calculations retain unrounded intermediate values. The selected ranges are a teaching envelope, not a machine performance map. The model has not been validated against experimental compressor data.",styles["SmallNote"]))
    story.append(Paragraph(f"Internal balance residuals: mass = {d['mass_residual']:.3e} kg/s; energy = {d['energy_residual']:.3e} kW. Equal mass flow is imposed and the energy check uses the same model equations; these demonstrate consistency, not independent experimental validation.",styles["SmallNote"]))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica",8)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(44,24,"Air Compressor Virtual Lab | Single-compressor model")
        canvas.drawRightString(568,24,f"Page {document.page}")
        canvas.restoreState()

    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return buffer.getvalue()


def show_theory_and_export(P1, P2, T1, mass_flow, efficiency, results):
    """Render theory and download only for a valid current running case."""
    import streamlit as st

    st.subheader("Theory: From Inputs to Results")
    st.write("Follow the same equations used by the compressor model. T2a denotes the ideal isentropic outlet; T2 denotes the actual outlet.")
    if results is None:
        st.info("Start the compressor with valid inputs to view numerical substitutions and export a results PDF.")
        return
    data = make_snapshot(P1, P2, T1, mass_flow, efficiency, results)
    st.caption("Temperatures use Kelvin and pressures are absolute. cp = 1.005 kJ/(kg K), k = 1.40. Substitutions show up to six significant figures for readability; calculations retain full intermediate precision.")
    st.write(f"Actual outlet: {data['T2']:.2f} K = {celsius(data['T2']):.2f} °C, before any cooling.")
    for title, equation, substitution, explanation in calculation_steps(data):
        with st.expander(title, expanded=True):
            st.latex(equation)
            st.latex(substitution)
            st.write(explanation)

    st.subheader("Download Current Operating Results")
    st.write("Export this case's inputs, calculated outputs, assumptions and educational operating-limit status. The PDF records a snapshot, not the full project report or saved Cases A/B.")
    try:
        pdf = build_results_pdf(data)
    except ModuleNotFoundError as error:
        if error.name and error.name.startswith("reportlab"):
            st.warning("PDF export needs ReportLab. In the activated project Terminal, run: python -m pip install -r requirements.txt, then restart Streamlit.")
            return
        raise
    st.download_button("Download operating results (PDF)",data=pdf,
                       file_name="Air_Compressor_Operating_Results.pdf",
                       mime="application/pdf",key="download_operating_pdf",
                       on_click="ignore")
    st.caption("The download updates with the current inputs. Keep separate downloads if you want to retain different operating cases.")
