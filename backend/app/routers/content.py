from __future__ import annotations

import json
import sqlite3
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.db.database import db_session
from app.models.schemas import ExerciseCreate, ExerciseVersionCreate

router = APIRouter(prefix="/api/v1/content", tags=["Phase 3: Content Foundation & Skill Graph"])


@router.get("/curriculum")
def get_curriculum_tree() -> dict[str, Any]:
                                                                               
    with db_session() as conn:
        stages = [dict(r) for r in conn.execute("SELECT * FROM stages ORDER BY order_index").fetchall()]
        modules = [dict(r) for r in conn.execute("SELECT * FROM modules ORDER BY order_index").fetchall()]
        lessons = [dict(r) for r in conn.execute("SELECT * FROM lessons ORDER BY order_index").fetchall()]
        exercises = [dict(r) for r in conn.execute("SELECT * FROM exercises ORDER BY code, version").fetchall()]

    ex_by_lesson: dict[str, list[dict[str, Any]]] = {}
    for ex in exercises:
        parsed_ex = {
            "id": ex["id"],
            "lesson_id": ex["lesson_id"],
            "code": ex["code"],
            "title": ex["title"],
            "exercise_type": ex["exercise_type"],
            "difficulty": ex["difficulty"],
            "tempo_bpm": ex["tempo_bpm"],
            "time_signature": ex["time_signature"],
            "target_notes": json.loads(ex["target_notes_json"]),
            "skill_ids": json.loads(ex["skill_ids_json"]),
            "instructions": ex["instructions"],
            "scoring_rules": json.loads(ex["scoring_rules_json"]),
            "version": ex["version"],
            "status": ex["status"],
        }
        if ex["lesson_id"]:
            ex_by_lesson.setdefault(ex["lesson_id"], []).append(parsed_ex)

    les_by_module: dict[str, list[dict[str, Any]]] = {}
    for les in lessons:
        les_by_module.setdefault(les["module_id"], []).append(
            {
                "id": les["id"],
                "code": les["code"],
                "title": les["title"],
                "objectives": json.loads(les["objectives_json"]),
                "content_markdown": les["content_markdown"],
                "skill_ids": json.loads(les["skill_ids_json"]),
                "concept_ids": json.loads(les["concept_ids_json"]),
                "version": les["version"],
                "status": les["status"],
                "exercises": ex_by_lesson.get(les["id"], []),
            }
        )

    mod_by_stage: dict[str, list[dict[str, Any]]] = {}
    for m in modules:
        mod_by_stage.setdefault(m["stage_id"], []).append(
            {
                "id": m["id"],
                "code": m["code"],
                "title": m["title"],
                "description": m["description"],
                "prerequisite_skill_ids": json.loads(m["prerequisite_skill_ids_json"]),
                "version": m["version"],
                "status": m["status"],
                "lessons": les_by_module.get(m["id"], []),
            }
        )

    tree = [
        {
            "id": s["id"],
            "code": s["code"],
            "title": s["title"],
            "description": s["description"],
            "version": s["version"],
            "status": s["status"],
            "modules": mod_by_stage.get(s["id"], []),
        }
        for s in stages
    ]
    return {"stages": tree}


@router.get("/graph")
def get_skill_concept_graph(skill_id: str | None = Query(default=None)) -> dict[str, Any]:
                                                                                                       
    with db_session() as conn:
        skills = [dict(r) for r in conn.execute("SELECT * FROM skills").fetchall()]
        concepts = [
            {
                "id": r["id"],
                "domain": r["domain"],
                "title": r["title"],
                "definition": r["definition"],
                "examples": json.loads(r["examples_json"]),
                "misconceptions": json.loads(r["misconceptions_json"]),
                "tags": json.loads(r["tags_json"]),
                "version": r["version"],
                "status": r["status"],
            }
            for r in conn.execute("SELECT * FROM knowledge_concepts").fetchall()
        ]
        if skill_id:
            edges = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM knowledge_relations WHERE source_id = ? OR target_id = ?",
                    (skill_id, skill_id),
                ).fetchall()
            ]
        else:
            edges = [dict(r) for r in conn.execute("SELECT * FROM knowledge_relations").fetchall()]

    return {"skills": skills, "concepts": concepts, "relations": edges}


@router.get("/practice-kits")
def list_practice_kits() -> dict[str, Any]:
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM practice_kits ORDER BY code").fetchall()
    return {
        "practice_kits": [
            {
                "id": r["id"],
                "code": r["code"],
                "title": r["title"],
                "description": r["description"],
                "target_skill_ids": json.loads(r["target_skill_ids_json"]),
                "exercise_ids": json.loads(r["exercise_ids_json"]),
                "tempo_ladder": json.loads(r["tempo_ladder_json"]),
                "version": r["version"],
                "status": r["status"],
            }
            for r in rows
        ]
    }


@router.get("/repertoire")
def list_repertoire() -> dict[str, Any]:
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM repertoire_items ORDER BY difficulty, title").fetchall()
    return {
        "repertoire": [
            {
                "id": r["id"],
                "code": r["code"],
                "title": r["title"],
                "composer": r["composer"],
                "style": r["style"],
                "difficulty": r["difficulty"],
                "key_signature": r["key_signature"],
                "tempo_bpm": r["tempo_bpm"],
                "sections": json.loads(r["sections_json"]),
                "prerequisite_skill_ids": json.loads(r["prerequisite_skill_ids_json"]),
                "midi_asset_ref": r["midi_asset_ref"],
                "licensing_notes": r["licensing_notes"],
                "version": r["version"],
                "status": r["status"],
            }
            for r in rows
        ]
    }


@router.post("/exercises", status_code=201)
def author_exercise(payload: ExerciseCreate) -> dict[str, Any]:
                                                                 
    ex_id = f"ex_{uuid.uuid4().hex[:10]}"
    try:
        with db_session() as conn:
            conn.execute(
                """INSERT INTO exercises
                   (id, lesson_id, code, title, exercise_type, difficulty, tempo_bpm, time_signature,
                    target_notes_json, skill_ids_json, instructions, scoring_rules_json, version, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    ex_id,
                    payload.lesson_id,
                    payload.code,
                    payload.title,
                    payload.exercise_type,
                    payload.difficulty,
                    payload.tempo_bpm,
                    payload.time_signature,
                    json.dumps([t.model_dump() for t in payload.target_notes]),
                    json.dumps(payload.skill_ids),
                    payload.instructions,
                    json.dumps(payload.scoring_rules),
                    payload.version,
                    payload.status,
                ),
            )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail=f"Exercise code/version already exists: {exc}") from exc

    return {"id": ex_id, "code": payload.code, "version": payload.version, "status": payload.status}


@router.post("/exercises/{code}/versions", status_code=201)
def create_exercise_version(code: str, payload: ExerciseVersionCreate) -> dict[str, Any]:
                                                                                                          
    with db_session() as conn:
        latest = conn.execute(
            "SELECT * FROM exercises WHERE code = ? ORDER BY rowid DESC LIMIT 1",
            (code,),
        ).fetchone()
        if not latest:
            raise HTTPException(status_code=404, detail=f"Exercise code '{code}' not found")

        new_id = f"ex_{uuid.uuid4().hex[:10]}"
        try:
            conn.execute(
                """INSERT INTO exercises
                   (id, lesson_id, code, title, exercise_type, difficulty, tempo_bpm, time_signature,
                    target_notes_json, skill_ids_json, instructions, scoring_rules_json, version, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    new_id,
                    latest["lesson_id"],
                    code,
                    payload.title or latest["title"],
                    latest["exercise_type"],
                    latest["difficulty"],
                    payload.tempo_bpm or latest["tempo_bpm"],
                    latest["time_signature"],
                    json.dumps([t.model_dump() for t in payload.target_notes]) if payload.target_notes is not None else latest["target_notes_json"],
                    latest["skill_ids_json"],
                    payload.instructions or latest["instructions"],
                    json.dumps(payload.scoring_rules) if payload.scoring_rules is not None else latest["scoring_rules_json"],
                    payload.new_version,
                    payload.status,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail=f"Version '{payload.new_version}' already exists for '{code}'") from exc

    return {"id": new_id, "code": code, "previous_version": latest["version"], "version": payload.new_version, "status": payload.status}
