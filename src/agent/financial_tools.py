import json

def calculate_leverage_ratios(
    short_term_debt: float,
    long_term_debt: float,
    cash_and_equivalents: float,
    ebitda: float,
    unit_scale: str = "millions",
) -> dict:
    """Deterministic calculation of Total Debt, Net Debt, Gross Leverage, and Net Leverage."""

    if ebitda is None:
        return {
        "total_debt": total_debt,
        "net_debt": net_debt,
        "gross_debt_to_ebitda": None,
        "net_debt_to_ebitda": None,
        "note": "EBITDA was None; returned Total Debt and Net Debt only.",
        }

    if ebitda <= 0:
        return {
            "error": "EBITDA must be positive to compute meaningful leverage multiples.",
            "inputs": {
            "short_term_debt": short_term_debt,
            "long_term_debt": long_term_debt,
            "cash_and_equivalents": cash_and_equivalents,
            "ebitda": ebitda,
            "unit_scale": unit_scale,
            },
        }

    total_debt = short_term_debt + long_term_debt
    net_debt = total_debt - cash_and_equivalents
    gross_debt_to_ebitda = round(total_debt / ebitda, 2)
    net_debt_to_ebitda = round(net_debt / ebitda, 2)

    return {
        "formula": "Total Debt = ST Debt + LT Debt; Net Debt = Total Debt - Cash; Leverage = Debt / EBITDA",
        "unit_scale": unit_scale,
        "inputs": {
            "short_term_debt": short_term_debt,
            "long_term_debt": long_term_debt,
            "cash_and_equivalents": cash_and_equivalents,
            "ebitda": ebitda,
            "unit_scale": unit_scale,
        },
        "outputs": {
            "total_debt": round(total_debt, 2),
            "net_debt": round(net_debt, 2),
            "gross_debt_to_ebitda_x": gross_debt_to_ebitda,
            "net_debt_to_ebitda_x": net_debt_to_ebitda,
        },
    }

def calculate_coverage_and_liquidity(
    ebitda: float,
    interest_expense: float,
    current_assets: float | None = None,
    current_liabilities: float | None = None,
    unit_scale: str = "millions",
) -> dict:
    """Deterministic calculation of Interest Coverage Ratio and Current Ratio."""
    result = {
        "formula": "Interest Coverage = EBITDA / Interest Expense; Current Ratio = Current Assets / Current Liabilities",
        "unit_scale": unit_scale,
        "inputs": {
        "ebitda": ebitda,
        "interest_expense": interest_expense,
        "current_assets": current_assets,
        "current_liabilities": current_liabilities,
        },
        "outputs": {},
    }

    if interest_expense > 0:
        result["outputs"]["interest_coverage_x"] = round(ebitda / interest_expense, 2)
    else:
        result["outputs"]["interest_coverage_note"] = "Interest expense <= 0; coverage ratio not applicable."

    if current_assets is not None and current_liabilities is not None and current_liabilities > 0:
        result["outputs"]["current_ratio_x"] = round(current_assets / current_liabilities, 2)

    return result

# OpenAI Tool Definitions (Schemas exposed to the LLM)
TOOL_SCHEMAS = [
    {   
        "type": "function",
        "function": {
            "name": "calculate_leverage_ratios",
            "description": "Compute Total Debt, Net Debt, Gross Debt/EBITDA, and Net Debt/EBITDA from extracted filing numbers. Ensure all inputs use the exact same unit scale (e.g., all in millions).",
            "parameters": {
                "type": "object",
                "properties": {
                    "short_term_debt": {"type": "number", "description": "Current portion of debt / short-term borrowings (0 if none)"},
                    "long_term_debt": {"type": "number", "description": "Non-current long-term debt (and lease liabilities if included in total debt)"},
                    "cash_and_equivalents": {"type": "number", "description": "Cash and cash equivalents"},
                    "ebitda": {"type": "number", "description": "EBITDA or Adjusted EBITDA (or Operating Income + D&A)"},
                    "unit_scale": {"type": "string", "description": "Unit scale of inputs, e.g., 'millions' or 'thousands'"},
                },
                "required": ["short_term_debt", "long_term_debt", "cash_and_equivalents", "ebitda", "unit_scale"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_coverage_and_liquidity",
            "description": "Compute Interest Coverage Ratio (EBITDA / Interest Expense) and Current Ratio (Current Assets / Current Liabilities).",
            "parameters": {
                "type": "object",
                "properties": {
                "ebitda": {"type": "number", "description": "EBITDA or Operating Income"},
                "interest_expense": {"type": "number", "description": "Finance costs / interest expense as a positive number"},
                "current_assets": {"type": ["number", "null"], "description": "Total current assets if available"},
                "current_liabilities": {"type": ["number", "null"], "description": "Total current liabilities if available"},
                "unit_scale": {"type": "string", "description": "Unit scale of inputs, e.g., 'millions' or 'thousands'"},
                },
                "required": ["ebitda", "interest_expense", "unit_scale"],
            },
        },
    },
]

TOOL_REGISTRY = {
    "calculate_leverage_ratios": calculate_leverage_ratios,
    "calculate_coverage_and_liquidity": calculate_coverage_and_liquidity,
}

def execute_tool_call(tool_name: str, arguments_json: str) -> str:
    if tool_name not in TOOL_REGISTRY:
        return json.dumps({"error": f"Unknown tool: {tool_name}"})
    try:
        args = json.loads(arguments_json)
        result = TOOL_REGISTRY[tool_name](**args)
        return json.dumps(result)
    except Exception as e:
        return json.dumps({"error": f"Tool execution failed: {type(e).__name__}: {e}"})
