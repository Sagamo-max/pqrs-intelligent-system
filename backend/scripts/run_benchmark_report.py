#!/usr/bin/env python3
"""
Evaluación completa del banco de pruebas sintético de SmartPQRS (120 solicitudes)
persistiendo cada radicación en PostgreSQL (claimants, tickets, ai_audits) a través
del flujo real del backend (sanitize_text + classify_ticket_text + SLA Ley 1755)
y generando la evidencia auditable en backend/reports/:

  1. benchmark_resultados_120.json
  2. benchmark_detalle_120.csv
  3. INFORME_VALIDACION_BANCO_PQRS.md
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent

# Cargar variables de entorno explícitamente desde backend/.env
load_dotenv(BACKEND_DIR / ".env", override=False)

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app.models  # noqa: E402, F401
import app.models.audit_attempt  # noqa: E402, F401
from app.core.config import settings  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.models.area import Area  # noqa: E402
from app.models.audit import AIAudit  # noqa: E402
from app.models.audit_attempt import AIAuditAttempt  # noqa: E402
from app.models.claimant import Claimant  # noqa: E402
from app.models.ticket import Ticket  # noqa: E402
from app.schemas.ticket import ClaimantCreate  # noqa: E402
from app.services.claimant_service import get_or_create_claimant  # noqa: E402
from app.services.sanitizer_service import _PRESIDIO_AVAILABLE  # noqa: E402
from app.services.ticket_service import create_ticket  # noqa: E402

DATASET_PATH = ROOT_DIR / "data" / "banco_pruebas" / "banco_pqrs_sintetico.json"
REPORTS_DIR = BACKEND_DIR / "reports"
BENCHMARK_DOC_PREFIX = "BENCH-"

CATEGORY_MAP = {
    "PETICIÓN": "PETITION",
    "PETICION": "PETITION",
    "QUEJA": "COMPLAINT",
    "RECLAMO": "CLAIM",
    "SUGERENCIA": "SUGGESTION",
}
PRIORITY_MAP = {
    "ALTA": "HIGH",
    "MEDIA": "MEDIUM",
    "BAJA": "LOW",
}
CATEGORIES_ORDER = ("PETITION", "COMPLAINT", "CLAIM", "SUGGESTION")
PETITION_SUBTYPES = {"PETITION", "INFORMATION_REQUEST", "CONSULTATION"}

FATAL_ERROR_TYPES = {
    "AuthenticationError",
    "PermissionDeniedError",
    "NotFoundError",
    "BadRequestError",
}

PII_DETECTION_PATTERNS: dict[str, re.Pattern[str]] = {
    "email": re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"),
    "phone": re.compile(
        r"(?<!\w)(?:\+?57[\s.\-]?)?(?:3\d{2}|60[1-8])[\s.\-]?\d{3}[\s.\-]?\d{4}\b"
    ),
    "cedula": re.compile(r"\b\d{1,3}(?:[.,]\d{3}){2,3}\b|\b\d{7,10}\b"),
    "nit": re.compile(r"\b\d{3}[.,]?\d{3}[.,]?\d{3}-\d\b"),
    "address": re.compile(
        r"(?i)\b(?:calle|carrera|cra\.?|cll\.?|avenida|av\.?|transversal|diagonal)"
        r"\s+\d+[a-zA-Z]?\s*(?:#|no\.?|nro\.?)\s*\d+\s*-\s*\d+\b"
    ),
}

# 20 perfiles PII colombianos sintéticos (5 por cada una de las 4 categorías)
PII_SAMPLE_PROFILES = [
    ("Carlos Andrés Martínez", "1.020.456.789", "900.456.123-4", "3104567890", "carlos.martinez@correo.co", "Calle 45 # 12-34"),
    ("María Fernanda López", "1032456789", "800.123.456-7", "3157891234", "maria.lopez@empresa.com.co", "Carrera 15 # 82-19"),
    ("Juan Pablo Rodríguez", "79.854.321", "901.234.567-8", "3006549870", "juan.rodriguez@gmail.com", "Avenida 19 # 104-22"),
    ("Laura Camila Gómez", "52.987.654", "890.345.678-1", "3203214567", "laura.gomez@outlook.com", "Diagonal 23 # 45-67"),
    ("Diego Alejandro Torres", "1.018.234.567", "900.789.012-3", "3112223344", "diego.torres@yahoo.es", "Transversal 60 # 18-09"),
    ("Valentina Castro Ruiz", "1.098.765.432", "800.987.654-2", "3168889900", "valentina.castro@mail.co", "Calle 72 # 10-45"),
    ("Santiago Morales Díaz", "80.123.456", "901.555.444-9", "3014445566", "santiago.morales@proton.me", "Carrera 7 # 32-16"),
    ("Ana Sofía Vargas", "1.045.678.901", "890.111.222-5", "3189990011", "ana.vargas@hotmail.com", "Avenida 68 # 24-50"),
    ("Felipe Ramírez Ospina", "71.234.567", "900.333.666-0", "3127778899", "felipe.ramirez@servicios.co", "Calle 100 # 19-61"),
    ("Paula Andrea Herrera", "1.014.567.890", "800.444.555-6", "3145556677", "paula.herrera@dominio.org", "Carrera 50 # 38-20"),
    ("Andrés Mauricio Silva", "1.075.321.654", "901.666.777-3", "3041112233", "andres.silva@company.com", "Calle 26 # 69-76"),
    ("Camila Andrea Rojas", "53.123.789", "890.222.333-8", "3173334455", "camila.rojas@correo.com", "Carrera 11 # 93-52"),
    ("Sebastián Mejía Correa", "1.037.654.321", "900.888.999-1", "3196667788", "sebastian.mejia@net.co", "Avenida 30 # 45-12"),
    ("Natalia Pérez Cardona", "1.088.123.456", "800.654.321-4", "3028887766", "natalia.perez@gmail.com", "Diagonal 40 # 15-28"),
    ("Julián Esteban Navarro", "98.654.321", "901.777.888-2", "3134443322", "julian.navarro@empresa.co", "Transversal 12 # 8-40"),
    ("Daniela Ortiz Molina", "1.026.789.123", "890.999.000-7", "3215554433", "daniela.ortiz@mail.com", "Calle 53 # 27-14"),
    ("Mateo Giraldo Restrepo", "1.152.345.678", "900.112.233-5", "3009998877", "mateo.giraldo@correo.co", "Carrera 43 # 34-15"),
    ("Juliana Sánchez Peña", "1.010.222.333", "800.223.344-6", "3151110099", "juliana.sanchez@outlook.com", "Avenida 80 # 52-30"),
    ("Nicolás Duarte Acosta", "79.444.555", "901.334.455-8", "3162223311", "nicolas.duarte@yahoo.com", "Calle 127 # 45-18"),
    ("Gabriela Moreno Vélez", "1.061.777.888", "890.445.566-9", "3184445522", "gabriela.moreno@gmail.com", "Carrera 65 # 10-25"),
]


def _get_git_output(args: list[str], default: str = "unknown") -> str:
    try:
        return subprocess.check_output(
            ["git", *args],
            cwd=str(ROOT_DIR),
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except Exception:
        return default


def _detect_regex_pii(text: str) -> dict[str, list[str]]:
    findings: dict[str, list[str]] = {}
    for label, pattern in PII_DETECTION_PATTERNS.items():
        matches = pattern.findall(text)
        if matches:
            findings[label] = matches
    return findings


def _inject_synthetic_pii(
    texto: str, profile: tuple[str, str, str, str, str, str]
) -> tuple[str, dict[str, str]]:
    name, cedula, nit, phone, email, address = profile
    modified = texto

    modified = re.sub(r"NIT\s+XXX\.XXX\.XXX-X", f"NIT {nit}", modified)
    modified = re.sub(r"C\.C\.\s+XXX", f"C.C. {cedula}", modified)
    modified = re.sub(
        r"teléfono\s+XXX-XXXXXXX", f"teléfono {phone}", modified, flags=re.IGNORECASE
    )
    modified = re.sub(
        r"correo electrónico registrado\s+XXX",
        f"correo electrónico registrado {email}",
        modified,
        flags=re.IGNORECASE,
    )
    modified = re.sub(
        r"(?i)\b(?:calle|carrera|avenida|transversal|diagonal)\s+XX\s*#\s*XX-XX\b",
        address,
        modified,
    )
    modified = f"{modified}\n\nAtentamente,\n{name}"

    injected = {
        "person_name": name,
        "cedula": cedula if cedula in modified else "",
        "nit": nit if nit in modified else "",
        "phone": phone if phone in modified else "",
        "email": email if email in modified else "",
        "address": address if address in modified else "",
    }
    return modified, {k: v for k, v in injected.items() if v}


def _select_pii_indices(records: list[dict[str, Any]]) -> dict[str, int]:
    """Selecciona 5 registros por cada una de las 4 categorías para inyección PII."""
    selected: dict[str, int] = {}
    counts: Counter[str] = Counter()
    profile_idx = 0
    for rec in records:
        cat = CATEGORY_MAP[rec["categoria_correcta"]]
        if counts[cat] < 5:
            selected[rec["id"]] = profile_idx
            counts[cat] += 1
            profile_idx += 1
        if len(selected) == 20:
            break
    return selected


def _cleanup_previous_benchmark_rows() -> tuple[int, int]:
    """Elimina registros de corridas previas identificados por BENCH-%."""
    with SessionLocal() as db:
        claimants = db.scalars(
            select(Claimant).where(Claimant.document_number.like(f"{BENCHMARK_DOC_PREFIX}%"))
        ).all()
        if not claimants:
            return 0, 0

        claimant_ids = [c.id for c in claimants]
        tickets = db.scalars(
            select(Ticket).where(Ticket.claimant_id.in_(claimant_ids))
        ).all()
        deleted_tickets = len(tickets)
        for t in tickets:
            db.delete(t)
        db.flush()

        deleted_claimants = len(claimants)
        for c in claimants:
            db.delete(c)
        db.commit()
        return deleted_claimants, deleted_tickets


def _percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * p
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_vals[int(k)]
    return sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f)


def _normalize_to_4_classes(ticket_type_val: str) -> str:
    """Homologa subtipos legales de derecho de petición (Ley 1755) a PETITION."""
    if ticket_type_val in PETITION_SUBTYPES:
        return "PETITION"
    return ticket_type_val


def compute_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(rows)
    per_category: dict[str, dict[str, Any]] = {}

    for cat in CATEGORIES_ORDER:
        tp = sum(1 for r in rows if r["expected_category"] == cat and r["predicted_category_4class"] == cat)
        fp = sum(1 for r in rows if r["expected_category"] != cat and r["predicted_category_4class"] == cat)
        fn = sum(1 for r in rows if r["expected_category"] == cat and r["predicted_category_4class"] != cat)
        support = sum(1 for r in rows if r["expected_category"] == cat)

        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

        per_category[cat] = {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "support": support,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1_score": round(f1, 4),
        }

    macro_f1 = sum(per_category[c]["f1_score"] for c in CATEGORIES_ORDER) / len(CATEGORIES_ORDER)
    macro_precision = sum(per_category[c]["precision"] for c in CATEGORIES_ORDER) / len(CATEGORIES_ORDER)
    macro_recall = sum(per_category[c]["recall"] for c in CATEGORIES_ORDER) / len(CATEGORIES_ORDER)

    correct_4class = sum(1 for r in rows if r["category_correct_4class"])
    correct_strict = sum(1 for r in rows if r["category_correct_strict"])

    clear_rows = [r for r in rows if not r["es_caso_ambiguo"]]
    ambiguous_rows = [r for r in rows if r["es_caso_ambiguo"]]

    accuracy_clear = (
        sum(1 for r in clear_rows if r["category_correct_4class"]) / len(clear_rows)
        if clear_rows
        else 0.0
    )
    accuracy_ambiguous = (
        sum(1 for r in ambiguous_rows if r["category_correct_4class"]) / len(ambiguous_rows)
        if ambiguous_rows
        else 0.0
    )

    priority_correct = sum(1 for r in rows if r["priority_correct"])
    area_correct = sum(1 for r in rows if r["area_correct"])

    confusion_matrix: dict[str, dict[str, int]] = {}
    for real_cat in CATEGORIES_ORDER:
        confusion_matrix[real_cat] = {col: 0 for col in CATEGORIES_ORDER}
        for r in rows:
            if r["expected_category"] == real_cat:
                pred = r["predicted_category_4class"]
                if pred in confusion_matrix[real_cat]:
                    confusion_matrix[real_cat][pred] += 1

    llm_latencies_ms = sorted(
        r["llm_latency_ms"] for r in rows if r["llm_latency_ms"] is not None
    )
    llm_latencies_s = [ms / 1000.0 for ms in llm_latencies_ms]

    e2e_latencies_ms = sorted(r["e2e_latency_ms"] for r in rows)
    e2e_latencies_s = [ms / 1000.0 for ms in e2e_latencies_ms]

    tokens_list = [r["tokens_used"] for r in rows if r["tokens_used"] is not None]
    sources = Counter(r["classification_source"] for r in rows)
    raw_predicted_types = Counter(r["predicted_category_raw"] for r in rows)

    pii_all_leaks = sum(1 for r in rows if r["pii_leak_detected"])
    pii_20_rows = [r for r in rows if r["has_injected_pii"]]
    pii_20_leaks = sum(1 for r in pii_20_rows if r["pii_leak_detected"])

    return {
        "total_records": total,
        "clear_records": len(clear_rows),
        "ambiguous_records": len(ambiguous_rows),
        "per_category": per_category,
        "macro_precision": round(macro_precision, 4),
        "macro_recall": round(macro_recall, 4),
        "macro_f1": round(macro_f1, 4),
        "accuracy_global": round(correct_4class / total if total else 0.0, 4),
        "correct_category_count": correct_4class,
        "accuracy_strict_enum": round(correct_strict / total if total else 0.0, 4),
        "correct_strict_count": correct_strict,
        "raw_predicted_types": dict(raw_predicted_types),
        "accuracy_clear": round(accuracy_clear, 4),
        "correct_clear_count": sum(1 for r in clear_rows if r["category_correct_4class"]),
        "accuracy_ambiguous": round(accuracy_ambiguous, 4),
        "correct_ambiguous_count": sum(1 for r in ambiguous_rows if r["category_correct_4class"]),
        "priority_accuracy": round(priority_correct / total if total else 0.0, 4),
        "correct_priority_count": priority_correct,
        "area_accuracy": round(area_correct / total if total else 0.0, 4),
        "correct_area_count": area_correct,
        "confusion_matrix": confusion_matrix,
        "confusion_columns": list(CATEGORIES_ORDER),
        "latency_llm": {
            "avg_s": round(statistics.mean(llm_latencies_s), 4) if llm_latencies_s else 0.0,
            "min_s": round(min(llm_latencies_s), 4) if llm_latencies_s else 0.0,
            "p50_s": round(_percentile(llm_latencies_s, 0.50), 4),
            "p95_s": round(_percentile(llm_latencies_s, 0.95), 4),
            "max_s": round(max(llm_latencies_s), 4) if llm_latencies_s else 0.0,
            "avg_ms": round(statistics.mean(llm_latencies_ms), 2) if llm_latencies_ms else 0.0,
            "min_ms": min(llm_latencies_ms) if llm_latencies_ms else 0,
            "p50_ms": round(_percentile(llm_latencies_ms, 0.50), 2),
            "p95_ms": round(_percentile(llm_latencies_ms, 0.95), 2),
            "max_ms": max(llm_latencies_ms) if llm_latencies_ms else 0,
        },
        "latency_e2e": {
            "avg_s": round(statistics.mean(e2e_latencies_s), 4) if e2e_latencies_s else 0.0,
            "min_s": round(min(e2e_latencies_s), 4) if e2e_latencies_s else 0.0,
            "p50_s": round(_percentile(e2e_latencies_s, 0.50), 4),
            "p95_s": round(_percentile(e2e_latencies_s, 0.95), 4),
            "max_s": round(max(e2e_latencies_s), 4) if e2e_latencies_s else 0.0,
        },
        "tokens": {
            "total_tokens": sum(tokens_list),
            "avg_tokens_per_request": round(statistics.mean(tokens_list), 2) if tokens_list else 0.0,
            "requests_with_tokens": len(tokens_list),
        },
        "sources": dict(sources),
        "pii_120": {
            "total_evaluated": total,
            "leaked_cases": pii_all_leaks,
            "leak_rate_pct": round((pii_all_leaks / total * 100.0) if total else 0.0, 4),
        },
        "pii_20": {
            "total_evaluated": len(pii_20_rows),
            "leaked_cases": pii_20_leaks,
            "leak_rate_pct": round((pii_20_leaks / len(pii_20_rows) * 100.0) if pii_20_rows else 0.0, 4),
        },
    }


def _render_markdown_report(
    metadata: dict[str, Any],
    db_counts: dict[str, Any],
    metrics: dict[str, Any],
    rows: list[dict[str, Any]],
) -> str:
    macro_f1 = metrics["macro_f1"]
    avg_lat_s = metrics["latency_llm"]["avg_s"]
    pii_120_rate = metrics["pii_120"]["leak_rate_pct"]
    pii_20_rate = metrics["pii_20"]["leak_rate_pct"]

    f1_ok = "CUMPLE" if macro_f1 >= 0.80 else "NO CUMPLE"
    lat_ok = "CUMPLE" if avg_lat_s < 6.0 else "NO CUMPLE"
    pii_ok = "CUMPLE" if (pii_120_rate == 0.0 and pii_20_rate == 0.0) else "NO CUMPLE"

    lines: list[str] = [
        "# Informe de Validación — Banco de Pruebas Sintético SmartPQRS (120 Solicitudes)",
        "",
        "## 1. Metadatos de Ejecución y Trazabilidad en PostgreSQL",
        "",
        f"- **Fecha y hora (UTC):** `{metadata['executed_at_utc']}`",
        f"- **Commit evaluado:** `{metadata['git_commit']}` (rama `{metadata['git_branch']}`)",
        f"- **Proveedor / Modelo IA:** `{metadata['ai_provider']}` / `{metadata['ai_model_name']}`",
        f"- **Motor de sanitización:** Presidio + spaCy `es_core_news_md` (`_PRESIDIO_AVAILABLE={metadata['presidio_available']}`)",
        f"- **Total de solicitudes evaluadas:** `{metrics['total_records']}` (`{metrics['clear_records']}` claras, `{metrics['ambiguous_records']}` ambiguas)",
        f"- **Distribución por fuente (`ai_audits.classification_source`):** `{metrics['sources']}`",
        f"- **Conteo de tipos crudos devueltos por el LLM (`suggested_type`):** `{metrics['raw_predicted_types']}`",
        "",
        "### Persistencia Real Verificada en PostgreSQL",
        "",
        "| Tabla | Filas del Benchmark (`BENCH-%`) | Total en Base de Datos |",
        "|---|---:|---:|",
        f"| `claimants` | **{db_counts['benchmark_claimants']}** | {db_counts['total_claimants']} |",
        f"| `tickets` (PQRS radicadas) | **{db_counts['benchmark_tickets']}** | {db_counts['total_tickets']} |",
        f"| `ai_audits` | **{db_counts['benchmark_ai_audits']}** | {db_counts['total_ai_audits']} |",
        "",
        "> **Nota metodológica sobre subtipos Ley 1755:** El esquema del backend distingue `INFORMATION_REQUEST` y `CONSULTATION` como subtipos legales de `PETITION`. Para la matriz 4×4 y el F1 macro de las 4 categorías del banco (`PETITION`, `COMPLAINT`, `CLAIM`, `SUGGESTION`), ambos subtipos se homologan a `PETITION`; también se reporta el accuracy estricto por enum literal.",
        "",
        "## 2. Resumen de Cumplimiento frente al Plan de Trabajo",
        "",
        "| Criterio de Aceptación | Meta del Plan | Resultado Obtenido | Estado |",
        "|---|---|---|---|",
        f"| F1-score macro promedio (4 categorías) | `>= 0.80` | **`{macro_f1:.4f}`** (`{macro_f1 * 100:.2f}%`) | **{f1_ok}** |",
        f"| Latencia promedio LLM (`ai_audits.latency_ms`) | `< 6.0 s` | **`{avg_lat_s:.3f} s`** (`{metrics['latency_llm']['avg_ms']:.1f} ms`) | **{lat_ok}** |",
        f"| Tasa de fuga de PII (Ley 1581 — 120 PQRS + 20 con PII) | `0.0%` | **`{pii_120_rate:.2f}%`** (120) / **`{pii_20_rate:.2f}%`** (20 con PII) | **{pii_ok}** |",
        "",
        "### Indicadores Complementarios de Exactitud",
        "",
        "| Métrica | Resultado | Detalle |",
        "|---|---|---|",
        f"| **Accuracy global (4 categorías homologadas)** | **`{metrics['accuracy_global'] * 100:.2f}%`** | {metrics['correct_category_count']} / {metrics['total_records']} |",
        f"| **Accuracy estricto (enum literal sin homologar)** | **`{metrics['accuracy_strict_enum'] * 100:.2f}%`** | {metrics['correct_strict_count']} / {metrics['total_records']} |",
        f"| **Accuracy en casos claros** | **`{metrics['accuracy_clear'] * 100:.2f}%`** | {metrics['correct_clear_count']} / {metrics['clear_records']} |",
        f"| **Accuracy en casos ambiguos (~25%)** | **`{metrics['accuracy_ambiguous'] * 100:.2f}%`** | {metrics['correct_ambiguous_count']} / {metrics['ambiguous_records']} |",
        f"| **Precisión en prioridad** | **`{metrics['priority_accuracy'] * 100:.2f}%`** | {metrics['correct_priority_count']} / {metrics['total_records']} |",
        f"| **Precisión en área/dependencia** | **`{metrics['area_accuracy'] * 100:.2f}%`** | {metrics['correct_area_count']} / {metrics['total_records']} |",
        "",
        "## 3. Desempeño por Categoría PQRS",
        "",
        "| Categoría | Soporte | TP | FP | FN | Precisión | Exhaustividad (Recall) | F1-score |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for cat in CATEGORIES_ORDER:
        m = metrics["per_category"][cat]
        lines.append(
            f"| `{cat}` | {m['support']} | {m['tp']} | {m['fp']} | {m['fn']} | "
            f"{m['precision']:.4f} | {m['recall']:.4f} | **{m['f1_score']:.4f}** |"
        )
    lines.append(
        f"| **PROMEDIO MACRO** | **{metrics['total_records']}** | — | — | — | "
        f"**{metrics['macro_precision']:.4f}** | **{metrics['macro_recall']:.4f}** | **{metrics['macro_f1']:.4f}** |"
    )

    cols = metrics["confusion_columns"]
    header = "| Real \\\\ Predicho | " + " | ".join(f"`{c}`" for c in cols) + " |"
    sep = "|---|" + "|".join("---:" for _ in cols) + "|"
    lines.extend(["", "## 4. Matriz de Confusión (4×4)", "", header, sep])
    for real_cat in CATEGORIES_ORDER:
        row_counts = [str(metrics["confusion_matrix"][real_cat][c]) for c in cols]
        lines.append(f"| **`{real_cat}`** | " + " | ".join(row_counts) + " |")

    lat = metrics["latency_llm"]
    e2e = metrics["latency_e2e"]
    tok = metrics["tokens"]
    lines.extend(
        [
            "",
            "## 5. Rendimiento Técnico y Consumo de Tokens",
            "",
            "| Métrica | Valor LLM (`ai_audits.latency_ms`) | End-to-End (incluye sanitización + BD) |",
            "|---|---|---|",
            f"| Latencia promedio | `{lat['avg_s']:.3f} s` (`{lat['avg_ms']:.1f} ms`) | `{e2e['avg_s']:.3f} s` |",
            f"| Latencia mínima | `{lat['min_s']:.3f} s` (`{lat['min_ms']} ms`) | `{e2e['min_s']:.3f} s` |",
            f"| Mediana (p50) | `{lat['p50_s']:.3f} s` (`{lat['p50_ms']:.1f} ms`) | `{e2e['p50_s']:.3f} s` |",
            f"| Percentil 95 (p95) | `{lat['p95_s']:.3f} s` (`{lat['p95_ms']:.1f} ms`) | `{e2e['p95_s']:.3f} s` |",
            f"| Latencia máxima | `{lat['max_s']:.3f} s` (`{lat['max_ms']} ms`) | `{e2e['max_s']:.3f} s` |",
            "",
            f"- **Total de tokens consumidos:** `{tok['total_tokens']}`",
            f"- **Promedio de tokens por solicitud:** `{tok['avg_tokens_per_request']}`",
            "",
            "## 6. Seguridad y Cumplimiento Ley 1581 de 2012 (Sanitización PII)",
            "",
            "| Evaluación | Registros evaluados | Casos con fuga | Tasa de fuga |",
            "|---|---:|---:|---:|",
            f"| Banco completo persistido (`ai_audits.sanitized_text`) | {metrics['pii_120']['total_evaluated']} | {metrics['pii_120']['leaked_cases']} | **{metrics['pii_120']['leak_rate_pct']:.2f}%** |",
            f"| Subconjunto de 20 casos con PII colombiano inyectado (cédula, NIT, teléfono, correo, dirección, nombre) | {metrics['pii_20']['total_evaluated']} | {metrics['pii_20']['leaked_cases']} | **{metrics['pii_20']['leak_rate_pct']:.2f}%** |",
        ]
    )

    pii_leaked_rows = [r for r in rows if r["has_injected_pii"] and r["pii_leak_detected"]]
    if pii_leaked_rows:
        lines.extend(["", "### Detalle de fugas detectadas en el subconjunto PII", ""])
        for item in pii_leaked_rows:
            lines.append(
                f"- **{item['id']}** (`{item['expected_category']}`, ticket `{item['tracking_number']}`): "
                f"literales=`{item['pii_literal_leaks']}`, regex=`{item['pii_regex_findings']}`"
            )

    failed_rows = [r for r in rows if not r["category_correct_4class"]]
    lines.extend(
        [
            "",
            f"## 7. Análisis Cualitativo de Casos Fallidos en Categoría ({len(failed_rows)} de {metrics['total_records']})",
            "",
        ]
    )
    if not failed_rows:
        lines.append("No se presentaron errores de clasificación de categoría en los 120 registros evaluados.")
    else:
        for r in failed_rows:
            ambig_tag = "Ambiguo" if r["es_caso_ambiguo"] else "Claro"
            excerpt = r["original_text"].replace("\n", " ").strip()
            if len(excerpt) > 450:
                excerpt = excerpt[:447] + "..."
            lines.extend(
                [
                    f"### {r['id']} (`{r['tracking_number']}`, {ambig_tag}) — Esperado: `{r['expected_category']}` | Predicho: `{r['predicted_category_raw']}`",
                    f"- **Prioridad (Esperada / Predicha):** `{r['expected_priority']}` / `{r['predicted_priority']}` | **Área (Esperada / Predicha):** `{r['expected_area']}` / `{r['predicted_area']}`",
                    f"- **Justificación de etiqueta de referencia:** {r['justificacion_etiqueta']}",
                    f"- **Justificación generada por el LLM (`decision_justification`):** {r['decision_justification']}",
                    f"- **Extracto del texto:** {excerpt}",
                    "",
                ]
            )

    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Ejecuta el benchmark de 120 PQRS contra sanitizer, LLM y PostgreSQL reales."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Opcional: limitar a los primeros N registros (0 = todos los 120).",
    )
    args = parser.parse_args()

    if not DATASET_PATH.is_file():
        print(f"ERROR: No se encontró el dataset en {DATASET_PATH}", file=sys.stderr)
        return 1

    with DATASET_PATH.open("r", encoding="utf-8") as fh:
        all_records: list[dict[str, Any]] = json.load(fh)

    pii_index_map = _select_pii_indices(all_records)
    records = all_records[: args.limit] if (args.limit and args.limit > 0) else all_records

    print(
        f"Iniciando benchmark SmartPQRS con persistencia PostgreSQL: {len(records)} registros | "
        f"Modelo={settings.AI_MODEL_NAME} | Provider={settings.AI_PROVIDER} | "
        f"Presidio={_PRESIDIO_AVAILABLE}",
        flush=True,
    )

    deleted_claimants, deleted_tickets = _cleanup_previous_benchmark_rows()
    if deleted_claimants or deleted_tickets:
        print(
            f"[Cleanup] Eliminados registros previos del benchmark: "
            f"claimants={deleted_claimants}, tickets={deleted_tickets}",
            flush=True,
        )

    injected_by_id: dict[str, dict[str, str]] = {}
    meta_by_doc: dict[str, dict[str, Any]] = {}
    t_global_start = time.perf_counter()

    for idx, rec in enumerate(records, start=1):
        rec_id = rec["id"]
        doc_number = f"{BENCHMARK_DOC_PREFIX}{rec_id}"

        has_pii = rec_id in pii_index_map
        if has_pii:
            profile = PII_SAMPLE_PROFILES[pii_index_map[rec_id]]
            texto_a_radicar, injected_values = _inject_synthetic_pii(
                rec["texto_solicitud"], profile
            )
            injected_by_id[rec_id] = injected_values
            claimant_name = profile[0]
            claimant_email = profile[4]
            claimant_phone = profile[3]
        else:
            texto_a_radicar = rec["texto_solicitud"]
            injected_by_id[rec_id] = {}
            claimant_name = f"Ciudadano Benchmark {rec_id}"
            claimant_email = f"bench.{rec_id.lower()}@benchmark.smartpqrs.local"
            claimant_phone = "3000000000"

        claimant_payload = ClaimantCreate(
            full_name=claimant_name,
            document_type="CC",
            document_number=doc_number,
            email=claimant_email,
            phone=claimant_phone,
        )

        t0 = time.perf_counter()
        with SessionLocal() as db:
            claimant = get_or_create_claimant(db=db, claimant_data=claimant_payload)
            ticket = create_ticket(
                db=db,
                free_text=texto_a_radicar,
                claimant_id=claimant.id,
            )
            audit = db.scalar(
                select(AIAudit)
                .where(AIAudit.ticket_id == ticket.id)
                .order_by(AIAudit.created_at.desc())
            )
            last_attempt = db.scalar(
                select(AIAuditAttempt)
                .where(AIAuditAttempt.ticket_id == ticket.id)
                .order_by(AIAuditAttempt.attempt_number.desc())
            )
        e2e_s = time.perf_counter() - t0
        e2e_ms = round(e2e_s * 1000.0, 2)

        if idx == 1 and audit and audit.classification_source != "openai" and last_attempt:
            if last_attempt.error_type in FATAL_ERROR_TYPES:
                print(
                    f"ABORTADO en {rec_id}: error fatal de API "
                    f"({last_attempt.error_type}): {last_attempt.error_message}",
                    file=sys.stderr,
                )
                return 2

        meta_by_doc[doc_number] = {
            "rec": rec,
            "has_injected_pii": has_pii,
            "injected_values": injected_by_id[rec_id],
            "e2e_latency_ms": e2e_ms,
            "e2e_latency_s": round(e2e_s, 4),
        }

        if idx % 10 == 0 or idx == len(records):
            elapsed_total = time.perf_counter() - t_global_start
            source_label = audit.classification_source if audit else "unknown"
            pred_label = audit.suggested_type.value if audit else "N/A"
            llm_ms = audit.latency_ms if audit and audit.latency_ms is not None else e2e_ms
            print(
                f"[{idx}/{len(records)}] {rec_id} -> {ticket.tracking_number} | "
                f"Pred={pred_label} ({source_label}) | LLM={llm_ms} ms | "
                f"Transcurrido={elapsed_total:.1f}s",
                flush=True,
            )

    # Extraer métricas directamente desde PostgreSQL (claimants, tickets, ai_audits, areas)
    rows: list[dict[str, Any]] = []
    with SessionLocal() as db:
        db_tickets = db.scalars(
            select(Ticket)
            .join(Ticket.claimant)
            .where(Claimant.document_number.like(f"{BENCHMARK_DOC_PREFIX}%"))
            .options(
                joinedload(Ticket.claimant),
                joinedload(Ticket.area),
                joinedload(Ticket.ai_audit),
            )
            .order_by(Claimant.document_number.asc())
        ).all()

        benchmark_claimants = db.scalar(
            select(func.count(Claimant.id)).where(
                Claimant.document_number.like(f"{BENCHMARK_DOC_PREFIX}%")
            )
        )
        benchmark_tickets = db.scalar(
            select(func.count(Ticket.id))
            .join(Ticket.claimant)
            .where(Claimant.document_number.like(f"{BENCHMARK_DOC_PREFIX}%"))
        )
        benchmark_ai_audits = db.scalar(
            select(func.count(AIAudit.id))
            .join(AIAudit.ticket)
            .join(Ticket.claimant)
            .where(Claimant.document_number.like(f"{BENCHMARK_DOC_PREFIX}%"))
        )
        total_claimants = db.scalar(select(func.count(Claimant.id)))
        total_tickets = db.scalar(select(func.count(Ticket.id)))
        total_ai_audits = db.scalar(select(func.count(AIAudit.id)))

        for t in db_tickets:
            doc_number = t.claimant.document_number
            info = meta_by_doc[doc_number]
            rec = info["rec"]
            audit = t.ai_audit
            assert audit is not None, f"Ticket {t.id} sin AIAudit"

            expected_cat = CATEGORY_MAP[rec["categoria_correcta"]]
            expected_prio = PRIORITY_MAP[rec["prioridad_correcta"]]
            expected_area = rec["dependencia_correcta"]

            pred_raw = t.ticket_type.value
            pred_4class = _normalize_to_4_classes(pred_raw)
            pred_prio = t.priority.value
            pred_area = t.area.code if t.area else audit.suggested_area_code

            sanitized_text = audit.sanitized_text or ""
            literal_leaks = {
                k: v for k, v in info["injected_values"].items() if v in sanitized_text
            }
            regex_findings = _detect_regex_pii(sanitized_text)
            pii_leak_detected = bool(literal_leaks or regex_findings)

            rows.append(
                {
                    "id": rec["id"],
                    "claimant_id": str(t.claimant_id),
                    "ticket_id": str(t.id),
                    "ai_audit_id": str(audit.id),
                    "tracking_number": t.tracking_number,
                    "filing_date": t.filing_date.isoformat(),
                    "due_date": t.due_date.isoformat() if t.due_date else None,
                    "needs_sla_validation": bool(t.needs_sla_validation),
                    "es_caso_ambiguo": bool(rec["es_caso_ambiguo"]),
                    "has_injected_pii": info["has_injected_pii"],
                    "original_text": audit.original_text,
                    "sanitized_text": sanitized_text,
                    "expected_category": expected_cat,
                    "predicted_category_raw": pred_raw,
                    "predicted_category_4class": pred_4class,
                    "category_correct_4class": pred_4class == expected_cat,
                    "category_correct_strict": pred_raw == expected_cat,
                    "expected_priority": expected_prio,
                    "predicted_priority": pred_prio,
                    "priority_correct": pred_prio == expected_prio,
                    "expected_area": expected_area,
                    "predicted_area": pred_area,
                    "area_correct": pred_area == expected_area,
                    "ai_model": audit.ai_model,
                    "provider": audit.provider,
                    "classification_source": audit.classification_source,
                    "decision_justification": audit.decision_justification,
                    "justificacion_etiqueta": rec["justificacion_etiqueta"],
                    "confidence": audit.confidence,
                    "tokens_used": audit.tokens_used,
                    "llm_latency_ms": audit.latency_ms,
                    "e2e_latency_ms": info["e2e_latency_ms"],
                    "e2e_latency_s": info["e2e_latency_s"],
                    "pii_leak_detected": pii_leak_detected,
                    "pii_literal_leaks": literal_leaks,
                    "pii_regex_findings": regex_findings,
                }
            )

    db_counts = {
        "benchmark_claimants": int(benchmark_claimants or 0),
        "benchmark_tickets": int(benchmark_tickets or 0),
        "benchmark_ai_audits": int(benchmark_ai_audits or 0),
        "total_claimants": int(total_claimants or 0),
        "total_tickets": int(total_tickets or 0),
        "total_ai_audits": int(total_ai_audits or 0),
    }

    metrics = compute_metrics(rows)
    metadata = {
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": _get_git_output(["rev-parse", "--short", "HEAD"]),
        "git_branch": _get_git_output(["branch", "--show-current"]),
        "ai_provider": settings.AI_PROVIDER,
        "ai_model_name": settings.AI_MODEL_NAME,
        "presidio_available": _PRESIDIO_AVAILABLE,
        "dataset_path": str(DATASET_PATH.relative_to(ROOT_DIR)),
        "total_wall_time_s": round(time.perf_counter() - t_global_start, 2),
    }

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    json_path = REPORTS_DIR / "benchmark_resultados_120.json"
    csv_path = REPORTS_DIR / "benchmark_detalle_120.csv"
    md_path = REPORTS_DIR / "INFORME_VALIDACION_BANCO_PQRS.md"

    with json_path.open("w", encoding="utf-8") as fh:
        json.dump(
            {
                "metadata": metadata,
                "postgresql_counts": db_counts,
                "metrics": metrics,
                "results": rows,
            },
            fh,
            ensure_ascii=False,
            indent=2,
        )

    csv_columns = [
        "id",
        "tracking_number",
        "ticket_id",
        "claimant_id",
        "ai_audit_id",
        "filing_date",
        "due_date",
        "needs_sla_validation",
        "es_caso_ambiguo",
        "has_injected_pii",
        "expected_category",
        "predicted_category_raw",
        "predicted_category_4class",
        "category_correct_4class",
        "category_correct_strict",
        "expected_priority",
        "predicted_priority",
        "priority_correct",
        "expected_area",
        "predicted_area",
        "area_correct",
        "ai_model",
        "provider",
        "classification_source",
        "llm_latency_ms",
        "e2e_latency_ms",
        "tokens_used",
        "pii_leak_detected",
        "decision_justification",
        "justificacion_etiqueta",
        "sanitized_text",
        "original_text",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=csv_columns)
        writer.writeheader()
        for r in rows:
            writer.writerow({col: r[col] for col in csv_columns})

    md_content = _render_markdown_report(metadata, db_counts, metrics, rows)
    with md_path.open("w", encoding="utf-8") as fh:
        fh.write(md_content)

    print("\n=== RESUMEN FINAL (DESDE POSTGRESQL) ===", flush=True)
    print(
        f"Filas persistidas benchmark -> claimants={db_counts['benchmark_claimants']}, "
        f"tickets={db_counts['benchmark_tickets']}, ai_audits={db_counts['benchmark_ai_audits']}",
        flush=True,
    )
    print(f"Macro F1 (4 clases): {metrics['macro_f1']:.4f} (meta >= 0.80)", flush=True)
    print(
        f"Accuracy Global: {metrics['accuracy_global'] * 100:.2f}% "
        f"(estricto enum: {metrics['accuracy_strict_enum'] * 100:.2f}%)",
        flush=True,
    )
    print(
        f"Latencia Promedio LLM: {metrics['latency_llm']['avg_s']:.3f} s "
        f"(meta < 6.0 s)",
        flush=True,
    )
    print(
        f"Fuga PII -> 120: {metrics['pii_120']['leak_rate_pct']:.2f}% | "
        f"20 PII: {metrics['pii_20']['leak_rate_pct']:.2f}%",
        flush=True,
    )
    print(f"Reportes generados en: {REPORTS_DIR}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
