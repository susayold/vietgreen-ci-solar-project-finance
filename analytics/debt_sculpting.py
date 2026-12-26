"""Debt sizing and forward roll-forward helpers."""

from __future__ import annotations

from math import isfinite


def annuity_factor(rate, periods):
    if periods <= 0:
        return 0.0
    if abs(rate) < 1e-12:
        return float(periods)
    return (1.0 - (1.0 + rate) ** (-periods)) / rate


def backward_capacity(cfads, rate, sculpting_dscr):
    """Size debt by reverse-solving DSCR-constrained debt service."""
    if not isfinite(rate) or rate < 0 or not isfinite(sculpting_dscr) or sculpting_dscr <= 0:
        raise ValueError("Expected a nonnegative rate and a positive DSCR")
    flows = [float(value) for value in cfads]
    if not all(map(isfinite, flows)):
        raise ValueError("Non-finite CFADS")
    closing = 0.0
    for cash in reversed(flows):
        service = max(0.0, cash) / sculpting_dscr
        # No capitalized interest. Both current interest and the residual
        # principal carried into the next period must be affordable.
        opening = (closing + service) / (1.0 + rate)
        closing = min(opening, service / rate) if rate else opening
    schedule = forward_rebuild(closing, flows, rate, sculpting_dscr)
    return closing, [row["debt_service"] for row in schedule]


def forward_rebuild(initial_debt, cfads, rate, sculpting_dscr):
    """Rebuild interest, principal and closing balance period by period."""
    debt = float(initial_debt)
    if not isfinite(debt) or debt < 0 or not isfinite(rate) or rate < 0:
        raise ValueError("Debt and rate must be finite and nonnegative")
    if not isfinite(sculpting_dscr) or sculpting_dscr <= 0:
        raise ValueError("DSCR must be finite and positive")
    rows = []
    for cash in cfads:
        cash = float(cash)
        if not isfinite(cash):
            raise ValueError("Non-finite CFADS")
        if debt <= 1e-8:
            rows.append(
                {"opening": 0.0, "interest": 0.0, "principal": 0.0, "debt_service": 0.0, "closing": 0.0, "dscr": None}
            )
            continue
        max_service = debt * (1.0 + rate)
        target_service = max(0.0, cash) / sculpting_dscr
        debt_service = min(target_service, max_service)
        interest = debt * rate
        principal = max(0.0, min(debt, debt_service - interest))
        closing = max(0.0, debt - principal)
        rows.append(
            {
                "opening": debt,
                "interest": interest,
                "principal": principal,
                "debt_service": interest + principal,
                "closing": closing,
                "dscr": cash / (interest + principal) if interest + principal else None,
            }
        )
        debt = closing
    return rows


def discounted_value(values, rate):
    return sum(float(value) / ((1.0 + rate) ** index) for index, value in enumerate(values, start=1))


def coverage_ratio(cfads, debt_service):
    values = [float(value) for value in cfads]
    services = [float(value) for value in debt_service]
    if len(values) != len(services):
        raise ValueError("CFADS and debt service must cover identical periods")
    if not all(map(isfinite, values)) or any(not isfinite(x) or x < 0 for x in services):
        raise ValueError("Invalid CFADS or debt service")
    return min((cash / service for cash, service in zip(values, services) if service > 0), default=0.0)


def facility_limits(cfads, capex, terms, rate, llcr_rate=None, plcr_rate=None):
    """Return supportable principal before the leverage ceiling and its repayment schedule."""
    def term(key, default):
        value = terms.get(key)
        return float(default if value in (None, "") else value)

    years = term("debt_tenor_years", 10)
    if not years.is_integer() or not 1 <= years <= len(cfads):
        raise ValueError("Debt tenor must be a whole number within the cash flow horizon")
    tenor = int(years)
    sizing = term("sizing_dscr", 1.30)
    sculpting = term("sculpting_dscr", sizing)
    covenant = term("minimum_covenant_dscr", 1.20)
    llcr = term("llcr_floor", 1.35)
    plcr = term("plcr_floor", 1.25)
    leverage = term("leverage_cap", 0.65)
    capex = float(capex)
    if not isfinite(capex) or capex < 0 or not 0 <= leverage <= 1:
        raise ValueError("Invalid capex or leverage ceiling")
    if not all(isfinite(x) and x > 0 for x in (sizing, sculpting, covenant, llcr, plcr)):
        raise ValueError("Coverage requirements must be positive and finite")
    loan_rate = rate if llcr_rate is None else float(llcr_rate)
    project_rate = rate if plcr_rate is None else float(plcr_rate)
    if not all(isfinite(x) and x >= 0 for x in (rate, loan_rate, project_rate)):
        raise ValueError("Debt and coverage discount rates must be finite and nonnegative")
    flows = [float(x) for x in cfads]
    if not all(map(isfinite, flows)):
        raise ValueError("Non-finite project cash flow")
    loan = flows[:tenor]
    # Sizing may be more conservative than the contractual payment schedule.
    # The schedule must still amortize under both sculpting and covenant limits.
    service_target = max(sculpting, covenant)
    dscr_limit, _ = backward_capacity(loan, rate, max(sizing, service_target))
    caps = {
        "DSCR": dscr_limit,
        "LLCR": discounted_value(loan, loan_rate) / llcr,
        "PLCR": discounted_value(flows, project_rate) / plcr,
    }
    support = max(0.0, min(caps.values()))
    caps["LEVERAGE"] = capex * leverage
    debt = min(support, caps["LEVERAGE"])
    schedule = forward_rebuild(debt, loan, rate, service_target)
    if schedule[-1]["closing"] > max(1e-6, debt * 1e-10):
        raise ValueError("Debt outstanding at maturity")
    return {
        "debt": debt, "rate": rate, "tenor": tenor,
        "dscr_cap": caps["DSCR"], "llcr_cap": caps["LLCR"],
        "plcr_cap": caps["PLCR"], "leverage_cap": caps["LEVERAGE"],
        "cash_flow_capacity": support, "schedule": schedule,
        "binding_cap": min(caps, key=caps.get),
    }
