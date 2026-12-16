"""THERMODYNAMICS PROJECT: Steady-state, adiabatic air compressor model."""


from math import isfinite

def calculate_compressor(P1, P2, T1, mass_flow, efficiency):

    if not all(isfinite(value) for value in (P1, P2, T1, mass_flow, efficiency)):
        raise ValueError("Inputs must be finite numbers.")

    # Makes sure operating conditions are valid for air compressor model calculations.
    if P1 <= 0 or P2 <= 0:
        raise ValueError("Absolute pressures should be positive.")

    if P2 <= P1:
        raise ValueError("Outlet pressure needs to be greater than inlet pressure.")

    if T1 <= 0:
        raise ValueError("Inlet temperature must be a positive measurement in Kelvin.")

    if mass_flow <= 0:
        raise ValueError("Mass flow rate should be positive.")

    if not 0 < efficiency <= 1:
        raise ValueError("Efficiency has to be greater than 0 and no more than 1.")

    # Constant air properties.
    cp = 1.005  # UNITS kJ/(kg*K)
    k = 1.4    # Specif. heat ratio

    # Ideal isentropic outlet temperature.
    T2a = T1 * (P2 / P1) ** ((k - 1) / k)

    # Actual outlet temperature.
    T2 = T1 + (T2a - T1) / efficiency

    # Specific work input & shaft power input.
    specific_work = cp * (T2 - T1)       # kJ/kg
    power = mass_flow * specific_work   # kW

    return {"T2a": T2a, "T2": T2, "specific_work": specific_work, "power": power}

    #Wrote extra piece of code to test/confirm code calculation accuracy.
if __name__ == "__main__":
    results = calculate_compressor(P1=100, P2=200, T1=300, mass_flow=0.10, efficiency=0.80)

    print("Air Compressor: Default 2:1 Test Example")
    print(f"Ideal outlet temperature: {results['T2a']:.2f} K")
    print(f"Actual outlet temperature: {results['T2']:.2f} K")
    print(f"Specific work input: {results['specific_work']:.2f} kJ/kg")
    print(f"Compressor power input: {results['power']:.2f} kW")
