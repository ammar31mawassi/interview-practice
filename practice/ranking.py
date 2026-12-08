"""Explainable ranking with role relevance ahead of employer evidence."""

from datetime import date

from .catalog import EVIDENCE_TYPES, STALE_DAYS, associations_for, candidates, employer_key, tags

EVIDENCE_WEIGHT = {"employer-published": 4, "candidate-reported": 2, "inferred": 0, "unknown": 0}
GENERIC = {"programming", "algorithms", "data-structures"}
FORMAT_TAGS = {"sql": "sql", "system-design": "system-design", "debugging": "debugging"}


def report_score(report, today):
    weight = EVIDENCE_WEIGHT[report["evidence_type"]]
    if not weight:
        return 0
    age = (today - date.fromisoformat(report["report_date"])).days if report["report_date"] else None
    return weight * 2 + (2 if age is not None and age <= 180 else 1 if age is not None and age <= STALE_DAYS else 0)


def report_details(reports, employer, today):
    relevant = []
    bonus = 0
    for report in sorted(reports, key=lambda x: (x["employer_key"] != employer, -report_score(x, today), x["id"])):
        same = report["employer_key"] == employer
        relevant.append({field: report[field] for field in (
            "employer", "evidence_type", "source_url", "report_date", "notes"
        )} | {"relationship": "posting-employer" if same else "other-employer",
              "quality_label": EVIDENCE_TYPES[report["evidence_type"]]})
        if same:
            bonus = max(bonus, report_score(report, today))
    return relevant, bonus


def rank(db, job, today):
    has = {layer: set(job[layer]) for layer in ("required", "preferred", "mentioned", "inferred_topics")}
    employer = employer_key(db, job["employer"])
    stated_formats = set(job["interview_formats"])
    job_languages = set(job["languages"])
    coding_languages = job_languages - {"sql"}
    core_languages = (has["required"] | has["mentioned"]) & job_languages
    format_tags = {FORMAT_TAGS[fmt] for fmt in stated_formats if fmt in FORMAT_TAGS}
    pool = candidates(db, set().union(*has.values(), format_tags))
    reports = associations_for(db, [item["id"] for item in pool])
    target = {"entry": "easy", "senior": "hard"}.get(job["seniority"], "medium")
    ranked = []
    for item in pool:
        skills = tags(item)
        item_languages = set(item["languages"])
        language_fit = job_languages & item_languages
        actual_languages = item_languages - {"sql"}
        if item["language_scope"] == "specific":
            if actual_languages and coding_languages and not actual_languages & coding_languages:
                continue
            if (item_languages == {"sql"} and coding_languages and "sql" not in job_languages
                    and "sql" not in format_tags and "sql" not in has["inferred_topics"]):
                continue
        matches = {layer: sorted(available & skills) for layer, available in has.items()}
        direct, preferred, mentioned, inferred = (set(matches[layer]) for layer in has)
        format_match = stated_formats & set(item["formats"])
        feature_formats = {fmt for fmt, tag in FORMAT_TAGS.items() if fmt in stated_formats and tag in skills}
        format_match |= feature_formats
        if not (direct or preferred or mentioned or inferred or feature_formats):
            continue
        primary = item["primary_topic"]
        # Exact specialized matches should win over a generic requirement or language match.
        specialized = direct - item_languages - GENERIC
        primary_match = primary in specialized or primary in format_tags
        related_topics = set(item["topics"]) - GENERIC - item_languages
        inferred_role_fit = bool((inferred | mentioned) & related_topics)
        if direct or feature_formats:
            sql_match = "sql" in direct and item_languages == {"sql"}
            tier = 4 if specialized or feature_formats or sql_match else 3
        elif mentioned or preferred:
            tier = 2
        else:
            tier = 1
        if (tier == 1 and item["language_scope"] == "specific" and actual_languages and not language_fit
                and not inferred_role_fit and not format_match):
            continue
        evidence, company_bonus = report_details(reports.get(item["id"], []), employer, today)
        role_strength = (
            8 * min(len(specialized), 3) + 6 * primary_match + 4 * min(len(direct - specialized), 2)
            + 5 * bool(format_match) + 3 * min(len(mentioned - direct - preferred), 2)
            + 3 * inferred_role_fit + 4 * (primary in inferred and primary in related_topics)
            + 5 * bool(language_fit & has["required"])
        )
        difficulty = 2 if item["difficulty"] == target else int(item["difficulty"] != "unknown")
        tie = min(len(preferred - direct), 2) * 2 + 2 * bool(language_fit) + difficulty
        diversity = direct | preferred | mentioned | inferred | {primary}
        ranked.append({
            **item, "matches": matches, "matching_interview_formats": sorted(format_match),
            "matching_languages": sorted(language_fit), "employer_evidence": evidence,
            "score": {"relevance_tier": tier, "role_strength": role_strength, "company_evidence": company_bonus,
                      "tie_breakers": tie},
            "coverage": diversity,
        })

    # Avoid repeatedly selecting exercises on the same explicit skill or primary topic.
    # A new matched primary topic can advance a near tie, but a lower tier never wins on evidence.
    result = []
    covered = set()
    primary_counts = {}
    # Keep both halves of a mixed SQL/programming posting represented when possible.
    needs = []
    if "sql" in core_languages and core_languages - {"sql"}:
        needs = [{"sql"}, (has["required"] & coding_languages) or core_languages - {"sql"}]
        needs = [need for need in needs if any(need.intersection(item["languages"]) for item in ranked)]
    while ranked and len(result) < 5:
        def order(item):
            primary = item["primary_topic"]
            repeats = primary_counts.get(primary, 0)
            explicit = (set(item["matches"]["required"]) | set(item["matches"]["mentioned"]))
            novel = min(2, len((explicit - GENERIC) - covered))
            score = item["score"]
            language_coverage = any(need.intersection(item["languages"]) for need in needs)
            adjustment = 3 * novel - 9 * repeats + 6 * language_coverage
            return (-score["relevance_tier"], -(score["role_strength"] + adjustment),
                    -score["company_evidence"], -score["tie_breakers"], item["id"])

        eligible = ranked
        if needs and 5 - len(result) <= len(needs):
            eligible = [item for item in ranked if any(need.intersection(item["languages"]) for need in needs)]
        chosen = min(eligible, key=order)
        ranked.remove(chosen)
        primary = chosen["primary_topic"]
        key = order(chosen)
        chosen["score"]["diversity_adjustment"] = -key[1] - chosen["score"]["role_strength"]
        primary_counts[primary] = primary_counts.get(primary, 0) + 1
        covered.update(chosen.pop("coverage"))
        needs = [need for need in needs if not need.intersection(chosen["languages"])]
        result.append(chosen)
    return result
