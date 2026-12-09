def standing(attended: int, conducted: int, threshold: int = 75) -> dict:
    if conducted == 0:
        return {"attended": 0, "conducted": 0, "percentage": None,
                "required": 0, "shortfall": 0, "remaining": 0, "at_risk": False}
    
    # round half-up to one decimal, using integers only
    tenths = (attended * 1000 + conducted // 2) // conducted
    percentage = tenths / 10.0
    
    # integer ceiling of threshold% of conducted
    required = (threshold * conducted + 99) // 100
    shortfall = max(0, required - attended)
    remaining = max(0, conducted - required) if percentage >= threshold else 0
    
    return {"attended": attended, "conducted": conducted,
            "percentage": percentage, "required": required,
            "shortfall": shortfall, "remaining": remaining,
            "at_risk": percentage < threshold}