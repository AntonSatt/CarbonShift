"""Convert carbon emissions to human-readable equivalencies.

Makes numbers relatable: "equivalent to driving X km" is more intuitive
than "Y grams of CO2e".
"""


def kg_co2_to_equivalencies(kg_co2: float) -> dict[str, str]:
    """Convert kg CO2e to various equivalencies.

    Sources: EPA Greenhouse Gas Equivalencies Calculator
    """
    return {
        "km_driven": f"{kg_co2 * 4.03:.1f} km driven by car",
        "smartphone_charges": f"{kg_co2 * 122:.0f} smartphone charges",
        "led_bulb_hours": f"{kg_co2 * 78:.0f} hours of LED bulb use",
        "tree_days": f"{kg_co2 / 0.060:.1f} days of a tree absorbing CO2",
        "flights_km": f"{kg_co2 / 0.255:.1f} km of economy flight",
    }
