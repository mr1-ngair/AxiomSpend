import csv
import re
import unicodedata
from pathlib import Path

from pydantic import BaseModel, Field


AMOUNT_PATTERN = r"(?:\d{1,3}(?:[ ,\.]\d{3})+(?:[,.]\d+)?|\d+(?:[,.]\d+)?)(?:\s*[kK])?"
CAPACITY_PATTERN = r"(?:\d{1,3}(?:[ ,\.]\d{3})+|\d+(?:[,.]\d+)?)"


class ProcurementConstraints(BaseModel):
    max_budget: float | None = Field(default=None, gt=0)
    min_tech_capacity: float | None = Field(default=None, ge=0)
    min_reliability: float = Field(default=0.80, ge=0, le=1)
    categories: list[str] = Field(default_factory=list)
    reliability_defaulted: bool = True

    @property
    def missing_fields(self) -> list[str]:
        missing = []
        if self.max_budget is None:
            missing.append("max_budget (EUR)")
        if self.min_tech_capacity is None:
            missing.append("min_tech_capacity (tech units)")
        return missing


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _parse_amount(raw: str) -> float:
    value = re.sub(r"\s+", "", raw.lower())
    multiplier = 1.0
    if value.endswith("k"):
        multiplier = 1000.0
        value = value[:-1]

    has_comma = "," in value
    has_dot = "." in value
    if has_comma and has_dot:
        decimal_separator = "," if value.rfind(",") > value.rfind(".") else "."
        grouping_separator = "." if decimal_separator == "," else ","
        value = value.replace(grouping_separator, "")
        value = value.replace(decimal_separator, ".")
    elif has_comma or has_dot:
        separator = "," if has_comma else "."
        parts = value.split(separator)
        if len(parts) > 1 and all(len(group) == 3 for group in parts[1:]):
            value = "".join(parts)
        else:
            value = parts[0] + "." + "".join(parts[1:])

    return float(value) * multiplier


def _catalog_categories() -> list[str]:
    catalog_path = Path(__file__).parent / "data" / "market_offers.csv"
    try:
        with catalog_path.open(encoding="utf-8", newline="") as catalog_file:
            return sorted({
                row["category"].strip()
                for row in csv.DictReader(catalog_file)
                if row.get("category", "").strip()
            })
    except OSError:
        return []


def _extract_categories(text: str, available_categories: list[str]) -> list[str]:
    normalized_text = _normalize(text)
    matched = []
    for category in available_categories:
        normalized_category = _normalize(category)
        aliases = [normalized_category]
        if normalized_category == "cyber":
            aliases.extend(("cybersecurity", "cybersecurite"))
        if any(
            re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", normalized_text)
            for alias in aliases
        ):
            matched.append(category)
    return matched or list(available_categories)


def parse_prompt(
    text: str,
    available_categories: list[str] | None = None,
) -> ProcurementConstraints:
    normalized = _normalize(text)
    amount_match = re.search(
        rf"(?<![\w])(?P<amount>{AMOUNT_PATTERN})\s*"
        r"(?:eur(?:os?)?\b|€)",
        normalized,
        flags=re.IGNORECASE,
    )
    capacity_match = re.search(
        rf"(?:(?:minimum|min|at\s+least|>=?)\s*(?:of\s*)?)?"
        rf"(?P<capacity>{CAPACITY_PATTERN})\s*"
        r"(?:tech(?:nical)?\s*units?|units?|units?\s+techniques?|"
        r"unites?\s+techniques?|technical\s+units?|capacities|capacity)",
        normalized,
        flags=re.IGNORECASE,
    )

    max_budget = _parse_amount(amount_match.group("amount")) if amount_match else None
    min_capacity = (
        float(capacity_match.group("capacity").replace(",", ".").replace(" ", ""))
        if capacity_match
        else None
    )

    if max_budget is not None and max_budget <= 0:
        raise ValueError("Invalid field: max_budget (EUR) must be greater than 0.")
    if max_budget is None and min_capacity is None:
        raise ValueError(
            "The brief could not be parsed. Missing fields: max_budget (EUR), "
            "min_tech_capacity (tech units)."
        )

    reliability_patterns = (
        rf"(?P<value>\d+(?:[,.]\d+)?)\s*(?P<percent>%)?"
        r"\s*\b(?:reliability|fiabilite)\b",
        rf"\b(?:reliability|fiabilite)\b.{{0,40}}?"
        r"(?P<value>\d+(?:[,.]\d+)?)\s*(?P<percent>%)?",
    )
    reliability_match = None
    for pattern in reliability_patterns:
        reliability_match = re.search(pattern, normalized, flags=re.IGNORECASE)
        if reliability_match:
            break
    if reliability_match:
        raw_reliability = reliability_match.group("value")
        percent_marked = bool(reliability_match.groupdict().get("percent"))
    else:
        bare_percent = re.search(
            r"(?P<value>\d+(?:[,.]\d+)?)\s*(?P<percent>%)",
            normalized,
        )
        bare_decimal = re.search(
            r"(?P<value>(?<![\w.])0[,.]\d+(?![\w.]))",
            normalized,
        )
        raw_reliability = (
            bare_percent.group("value")
            if bare_percent
            else bare_decimal.group("value") if bare_decimal else None
        )
        percent_marked = bool(
            bare_percent and bare_percent.groupdict().get("percent")
        )

    reliability_defaulted = raw_reliability is None
    min_reliability = 0.80
    if raw_reliability is not None:
        parsed_reliability = float(raw_reliability.replace(",", "."))
        min_reliability = (
            parsed_reliability / 100
            if percent_marked or parsed_reliability > 1
            else parsed_reliability
        )
        if not 0 <= min_reliability <= 1:
            min_reliability = 0.80
            reliability_defaulted = True

    categories = _extract_categories(
        normalized,
        available_categories if available_categories is not None else _catalog_categories(),
    )
    return ProcurementConstraints(
        max_budget=max_budget,
        min_tech_capacity=min_capacity,
        min_reliability=min_reliability,
        categories=categories,
        reliability_defaulted=reliability_defaulted,
    )
