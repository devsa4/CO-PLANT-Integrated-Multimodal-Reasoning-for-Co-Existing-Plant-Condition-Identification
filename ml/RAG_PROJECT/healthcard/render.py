"""Plain Markdown preview of the same JSON card returned to the client."""


def to_markdown(card: dict) -> str:
    assessment = card["assessment"]
    actions = card["actions"]
    out = [
        f"# Plant healthcard: {card['crop']}",
        f"{card['date']} · {card['status'].replace('_', ' ').upper()}",
        "\n## 1. Soil test results",
    ]
    if card.get("soil_results"):
        out += ["| Parameter | Result | Status |", "|---|---:|---|"]
        for result in card["soil_results"]:
            value = f"{result['value']:g} {result.get('unit', '')}".strip()
            out.append(f"| {result['name']} | {value} | {result['status'].title()} |")
        if card.get("soil_fertility_class"):
            out.append(f"\nOverall soil fertility: **{card['soil_fertility_class'].title()}**")
    else:
        out.append("No soil test results were provided.")
    out += ["\n## 2. Integrated AI assessment", assessment["disease"]]
    if card.get("soil_results"):
        limitations = assessment["soil_limitations"]
        if limitations:
            labels = []
            for item in limitations:
                name, _, status = item.partition(":")
                labels.append(f"{status.strip()} {_status_noun(name.strip())}")
            fertility = card.get("soil_fertility_class")
            summary = ", ".join(labels[:-1]) + (" and " if len(labels) > 1 else "") + labels[-1]
            prefix = f"Although the soil is classified as {fertility} overall, soil tests indicate " if fertility else "Soil test results indicate "
            out.append(prefix + summary + ".")
        else:
            out.append(f"Soil is classified as {card.get('soil_fertility_class', 'reported')} with no listed parameter limitations.")
    out.append(assessment["coexistence"])
    out.append("\n## 3. Identified concerns")
    out += [f"- **{item['title']}**: {item['note']}" for item in card["concerns"]] or ["None identified."]
    out.append("\n## 4. Recommended actions")
    for title, key in (
        ("Disease management", "disease_management"),
        ("Soil and nutrient management", "soil_nutrient_management"),
    ):
        out.append(f"\n**{title}**")
        out += [f"- {item}" for item in actions[key]] or ["- No grounded guidance available."]
    out += ["\n## 5. Follow-up and monitoring", card["follow_up"], "\n## 6. Knowledge sources"]
    for source in card["sources"]:
        details = [source["document"]]
        if source.get("organisation"):
            details.append(source["organisation"])
        if source.get("year"):
            details.append(str(source["year"]))
        if source.get("page") is not None:
            details.append(f"page {source['page']}")
        label = source["document"]
        if source.get("url"):
            label = f"[{label}]({source['url']})"
        details[0] = label
        out.append(f"- {', '.join(details)}: “{source['passage']}”")
    if not card["sources"]:
        out.append("No documents were used.")
    if card["missing_guidance"]:
        out += ["\n## Guidance not available", *[f"- {item}" for item in card["missing_guidance"]]]
    return "\n".join(out)


def _status_noun(name: str) -> str:
    if name.casefold() in {"ph", "soil ph"}:
        return "soil conditions"
    return f"{name.casefold()} availability"
