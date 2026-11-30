"""Fail-closed editorial evidence contracts for the three studio pipelines.

Synthetic CI fixtures are exempt from public-source URL checks but remain clearly
labelled synthetic and non-publishable. Live dossiers must carry traceable sources.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from urllib.parse import urlparse
from typing import Any


TREND_STATUSES = {"confirmed", "developing", "analysis", "disputed"}
CASE_STATUSES = {"allegation", "investigation", "charged", "charge", "trial", "convicted", "conviction", "acquitted", "appeal", "overturned", "unresolved", "unknown"}
PRIMARY_TYPES = {
    "court_record", "official_statement", "official_document",
    "court", "official", "primary", "primary_source",
}
HISTORY_PRIMARY_TYPES = PRIMARY_TYPES | {
    "academic", "scholarly", "museum_archive", "archive", "museum",
}


def _refs(item: dict[str, Any]) -> list[str]:
    value = item.get("source_ids") or item.get("sources") or item.get("source_id") or []
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    result = []
    for item_ref in value:
        if isinstance(item_ref, dict):
            item_ref = item_ref.get("id")
        if item_ref is not None and str(item_ref).strip():
            result.append(str(item_ref).strip())
    return result


def _source_index(
    sources: Any,
    *,
    synthetic: bool,
    require_published: bool = False,
    max_age_days: int = 14,
) -> tuple[dict[str, dict[str, str]], list[str]]:
    errors: list[str] = []
    if not isinstance(sources, list) or len(sources) < 2:
        return {}, ["at least two sources are required"]
    index: dict[str, dict[str, str]] = {}
    today = datetime.now(timezone.utc).date()
    for number, source in enumerate(sources, start=1):
        if not isinstance(source, dict):
            errors.append(f"source {number} must be an object")
            continue
        sid = str(source.get("id") or "").strip()
        if not sid or sid in index:
            errors.append(f"source {number} must have a unique non-empty id")
            continue
        publisher = str(source.get("publisher") or source.get("title") or "").strip()
        source_type = str(
            source.get("type") or source.get("source_type") or source.get("kind") or ""
        ).strip().lower()
        if synthetic:
            index[sid] = {
                "domain": f"synthetic-{sid}",
                "publisher": publisher or sid,
                "type": source_type,
            }
            continue
        url = str(source.get("url") or "").strip()
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.hostname:
            errors.append(f"source {sid}: URL must be a valid HTTPS URL")
            continue
        if not publisher:
            errors.append(f"source {sid}: publisher is required")
        if not source_type:
            errors.append(f"source {sid}: source type is required")
        if require_published:
            raw_date = source.get("published_at") or source.get("publication_date")
            try:
                published = date.fromisoformat(str(raw_date)[:10])
            except (TypeError, ValueError):
                errors.append(f"source {sid}: published_at must be an ISO date")
            else:
                age = (today - published).days
                if age < 0:
                    errors.append(f"source {sid}: publication date is in the future")
                elif age > max_age_days:
                    errors.append(f"source {sid}: stale source ({age} days old)")
        domain = parsed.hostname.lower()
        if domain.startswith("www."):
            domain = domain[4:]
        index[sid] = {"domain": domain, "publisher": publisher, "type": source_type}
    if not synthetic and len({item["domain"] for item in index.values()}) < 2:
        errors.append("sources must cover at least two independent domains")
    if not synthetic and len({item["publisher"].lower() for item in index.values()}) < 2:
        errors.append("sources must represent at least two independent publishers")
    return index, errors


def _reference_errors(
    refs: list[str],
    index: dict[str, dict[str, str]],
    label: str,
    *,
    synthetic: bool,
    min_sources: int = 2,
    require_primary: bool = False,
) -> list[str]:
    errors: list[str] = []
    unique = list(dict.fromkeys(refs))
    minimum = 1 if synthetic else min_sources
    if len(unique) < minimum:
        errors.append(f"{label} needs at least {minimum} source reference(s)")
    missing = [ref for ref in unique if ref not in index]
    if missing:
        errors.append(f"{label} references unknown source IDs: {', '.join(missing)}")
    if not synthetic:
        known = [ref for ref in unique if ref in index]
        domains = {index[ref]["domain"] for ref in known}
        publishers = {index[ref]["publisher"].lower() for ref in known}
        if len(domains) < min_sources:
            errors.append(f"{label} needs {min_sources} independent source domains")
        if len(publishers) < min_sources:
            errors.append(f"{label} needs {min_sources} independent publishers")
        if require_primary and not any(index[ref]["type"] in PRIMARY_TYPES for ref in unique):
            errors.append(f"{label} must cite a primary legal/official source")
    return errors


def validate_dossier(studio: str, dossier: Any) -> list[str]:
    """Return all evidence-contract violations for a studio dossier."""
    if not isinstance(dossier, dict):
        return ["research dossier must be a JSON object"]
    synthetic = dossier.get("synthetic") is True
    errors: list[str] = []

    if studio == "trendscope":
        for key in ("topic", "sources", "claims"):
            if not dossier.get(key):
                errors.append(f"missing required field: {key}")
        if not synthetic:
            if not dossier.get("editorial_angle"):
                errors.append("editorial_angle is required")
            try:
                discovered = datetime.fromisoformat(
                    str(dossier.get("discovery_timestamp", "")).replace("Z", "+00:00")
                )
                if discovered.tzinfo is None:
                    raise ValueError("timezone missing")
                if discovered.date() > datetime.now(timezone.utc).date():
                    raise ValueError("future timestamp")
            except ValueError:
                errors.append("discovery_timestamp must be a non-future timezone-aware ISO-8601 timestamp")
        index, source_errors = _source_index(
            dossier.get("sources"), synthetic=synthetic,
            require_published=not synthetic, max_age_days=14,
        )
        errors.extend(source_errors)
        claims = dossier.get("claims")
        if not isinstance(claims, list) or not claims:
            errors.append("at least one sourced claim is required")
        else:
            for number, claim in enumerate(claims, start=1):
                if not isinstance(claim, dict):
                    errors.append(f"claim {number} must be an object")
                    continue
                if not str(claim.get("text") or claim.get("claim") or "").strip():
                    errors.append(f"claim {number} needs non-empty text")
                status = str(claim.get("status") or "").lower()
                if status not in TREND_STATUSES:
                    errors.append(f"claim {number} has invalid status {status!r}")
                errors.extend(_reference_errors(
                    _refs(claim), index, f"claim {number}", synthetic=synthetic,
                    min_sources=2,
                ))
        return errors

    if studio == "true-crime":
        for key in ("case_title", "sources", "allegations"):
            if not dossier.get(key):
                errors.append(f"missing required field: {key}")
        if not synthetic:
            for key in ("jurisdiction", "case_status", "as_of_date", "timeline"):
                if not dossier.get(key):
                    errors.append(f"missing required field: {key}")
            if dossier.get("case_status") not in CASE_STATUSES:
                errors.append("case_status must state the current legal status")
            try:
                date.fromisoformat(str(dossier.get("as_of_date", "")))
            except ValueError:
                errors.append("as_of_date must be an ISO date")
        index, source_errors = _source_index(dossier.get("sources"), synthetic=synthetic)
        errors.extend(source_errors)
        if not synthetic and not any(item["type"] in PRIMARY_TYPES for item in index.values()):
            errors.append("at least one court or official primary source is required")
        allegations = dossier.get("allegations")
        if not isinstance(allegations, list) or not allegations:
            errors.append("at least one allegation/claim is required")
        else:
            for number, item in enumerate(allegations, start=1):
                if not isinstance(item, dict):
                    errors.append(f"allegation {number} must be an object")
                    continue
                status = str(item.get("status") or "").lower()
                if status not in CASE_STATUSES:
                    errors.append(f"allegation {number} has unlabelled legal status")
                refs = _refs(item)
                errors.extend(_reference_errors(
                    refs, index, f"allegation {number}", synthetic=synthetic,
                    min_sources=2, require_primary=(status == "conviction"),
                ))
        if dossier.get("victims_protected") is not True:
            errors.append("victim protection not confirmed")
        if dossier.get("minors_protected") is not True:
            errors.append("minor protection not confirmed")
        if dossier.get("sensational") is not False:
            errors.append("sensational framing must be explicitly rejected")
        if not synthetic:
            timeline = dossier.get("timeline")
            if not isinstance(timeline, list) or not timeline:
                errors.append("timeline must contain dated, sourced events")
            else:
                for number, event in enumerate(timeline, start=1):
                    if not isinstance(event, dict):
                        errors.append(f"timeline event {number} must be an object")
                        continue
                    if not str(event.get("date") or "").strip() or not str(event.get("event") or "").strip():
                        errors.append(f"timeline event {number} needs date and event")
                    errors.extend(_reference_errors(
                        _refs(event), index, f"timeline event {number}",
                        synthetic=False, min_sources=1,
                    ))
        return errors

    if studio == "deep-history":
        for key in ("topic", "timeline", "sources", "narrator"):
            if not dossier.get(key):
                errors.append(f"missing required field: {key}")
        index, source_errors = _source_index(dossier.get("sources"), synthetic=synthetic)
        errors.extend(source_errors)
        if not synthetic and not any(item["type"] in HISTORY_PRIMARY_TYPES for item in index.values()):
            errors.append("at least one primary, academic or archival source is required")
        timeline = dossier.get("timeline")
        if not isinstance(timeline, list) or len(timeline) < 4:
            errors.append("timeline must contain at least four dated events")
        else:
            orders = []
            for number, event in enumerate(timeline, start=1):
                if not isinstance(event, dict):
                    errors.append(f"timeline event {number} must be an object")
                    continue
                try:
                    orders.append(int(event.get("order")))
                except (TypeError, ValueError):
                    errors.append(f"timeline event {number} needs a numeric order")
                if not str(event.get("year") or event.get("date") or "").strip():
                    errors.append(f"timeline event {number} needs a year/date label")
                if not str(event.get("event") or "").strip():
                    errors.append(f"timeline event {number} needs an event description")
                errors.extend(_reference_errors(
                    _refs(event), index, f"timeline event {number}",
                    synthetic=synthetic, min_sources=2,
                ))
            if orders and (orders != sorted(orders) or len(set(orders)) != len(orders)):
                errors.append("timeline order must be strictly increasing")
        narrator = dossier.get("narrator")
        if not isinstance(narrator, dict) or not str(narrator.get("name") or "").strip():
            errors.append("a stable narrator name is required")
        return errors

    return [f"unknown studio dossier contract: {studio}"]


def validate_script_references(studio: str, script: Any, dossier: dict[str, Any]) -> list[str]:
    """Ensure every live script scene/chapter traces back to dossier sources."""
    if not isinstance(script, dict):
        return ["script must be a JSON object"]
    if script.get("synthetic") is True or dossier.get("synthetic") is True:
        return []
    sources = dossier.get("sources")
    index, errors = _source_index(
        sources, synthetic=False, require_published=(studio == "trendscope"),
        max_age_days=14,
    )
    if errors:
        return errors
    if studio == "deep-history":
        items = script.get("chapters")
        label = "chapter"
        min_sources = 1
    else:
        items = script.get("scenes")
        label = "scene"
        min_sources = 2
    if not isinstance(items, list) or not items:
        return [f"script must contain at least one {label}"]
    for number, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            errors.append(f"{label} {number} must be an object")
            continue
        errors.extend(_reference_errors(
            _refs(item), index, f"{label} {number}", synthetic=False,
            min_sources=min_sources,
        ))
        if studio == "true-crime" and str(item.get("status") or "").lower() not in CASE_STATUSES:
            errors.append(f"scene {number} must preserve its legal/evidentiary status")
    return errors
