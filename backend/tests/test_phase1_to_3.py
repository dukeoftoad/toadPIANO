import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


class TestPianoIntelligencePhases1To3(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test_piano.db"
        os.environ["PIANO_DB_PATH"] = str(self.db_path)
        self.app = create_app()
        self.client_cm = TestClient(self.app)
        self.client = self.client_cm.__enter__()

    def tearDown(self) -> None:
        self.client_cm.__exit__(None, None, None)
        os.environ.pop("PIANO_DB_PATH", None)
        self._tmp.cleanup()

    def test_phase1_health_and_learner_persistence(self) -> None:
        resp = self.client.get("/api/v1/health")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["status"], "ok")
        self.assertIn("phase_3_content_foundation", body["phases_enabled"])

        created = self.client.post(
            "/api/v1/learners",
            json={"display_name": "Solo Pianist", "goals": ["Play Beethoven Ode to Joy"], "preferences": {"metronome": True}},
        )
        self.assertEqual(created.status_code, 201)
        learner_id = created.json()["id"]

        fetched = self.client.get(f"/api/v1/learners/{learner_id}")
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json()["display_name"], "Solo Pianist")

    def test_phase2_midi_capture_scoring_and_evidence(self) -> None:
        learner_id = self.client.post(
            "/api/v1/learners", json={"display_name": "MIDI Tester"}
        ).json()["id"]

        # Start Middle C 4-note drill at 60 BPM (1000 ms per beat)
        session = self.client.post(
            "/api/v1/sessions",
            json={
                "learner_id": learner_id,
                "exercise_id": "ex_middle_c_v1",
                "source_device": "USB-MIDI-Piano",
                "tempo_bpm": 60,
            },
        )
        self.assertEqual(session.status_code, 201)
        session_id = session.json()["id"]

        # Send 4 accurate C4 note_on events spaced ~1000 ms apart
        events = [
            {"timestamp_ms": 1000, "note_midi": 60, "velocity": 90, "event_type": "note_on"},
            {"timestamp_ms": 2020, "note_midi": 60, "velocity": 88, "event_type": "note_on"},
            {"timestamp_ms": 2990, "note_midi": 60, "velocity": 92, "event_type": "note_on"},
            {"timestamp_ms": 4010, "note_midi": 60, "velocity": 85, "event_type": "note_on"},
        ]
        ingest = self.client.post(f"/api/v1/sessions/{session_id}/events", json={"events": events})
        self.assertEqual(ingest.status_code, 200)
        self.assertEqual(ingest.json()["ingested_count"], 4)

        analysis_resp = self.client.post(f"/api/v1/sessions/{session_id}/complete")
        self.assertEqual(analysis_resp.status_code, 200)
        analysis = analysis_resp.json()
        self.assertEqual(analysis["note_accuracy"], 1.0)
        self.assertEqual(analysis["timing_accuracy"], 1.0)
        self.assertEqual(analysis["missed_notes"], [])
        self.assertEqual(analysis["extra_notes"], [])

        # Verify structured evidence was logged for linked skills
        ev_resp = self.client.get(f"/api/v1/learners/{learner_id}/evidence")
        self.assertEqual(ev_resp.status_code, 200)
        evidence = ev_resp.json()["evidence"]
        self.assertGreaterEqual(len(evidence), 2)
        self.assertEqual(evidence[0]["observed_outcome"], "mastered_attempt")

    def test_phase2_chord_scoring_with_missed_and_extra_notes(self) -> None:
        learner_id = self.client.post("/api/v1/learners", json={"display_name": "Chord Tester"}).json()["id"]
        session_id = self.client.post(
            "/api/v1/sessions",
            json={"learner_id": learner_id, "exercise_id": "ex_c_triad_v1", "tempo_bpm": 60},
        ).json()["id"]

        # Play C4+E4 (miss G4 in chord), then C4, E4, G4, plus wrong F#4 (66)
        events = [
            {"timestamp_ms": 500, "note_midi": 60, "velocity": 80, "event_type": "note_on"},
            {"timestamp_ms": 515, "note_midi": 64, "velocity": 80, "event_type": "note_on"},
            {"timestamp_ms": 2500, "note_midi": 60, "velocity": 80, "event_type": "note_on"},
            {"timestamp_ms": 3500, "note_midi": 64, "velocity": 80, "event_type": "note_on"},
            {"timestamp_ms": 4500, "note_midi": 67, "velocity": 80, "event_type": "note_on"},
            {"timestamp_ms": 4700, "note_midi": 66, "velocity": 70, "event_type": "note_on"},
        ]
        self.client.post(f"/api/v1/sessions/{session_id}/events", json={"events": events})
        analysis = self.client.post(f"/api/v1/sessions/{session_id}/complete").json()
        self.assertEqual(analysis["missed_notes"], [67])
        self.assertEqual(analysis["extra_notes"], [66])
        self.assertAlmostEqual(analysis["note_accuracy"], 5 / 6, places=3)

    def test_phase3_content_library_graph_and_versioning(self) -> None:
        # 1. Curriculum tree
        curr = self.client.get("/api/v1/content/curriculum").json()
        self.assertEqual(len(curr["stages"]), 3)

        # 2. Skill/Concept graph prerequisite lookup
        graph = self.client.get("/api/v1/content/graph", params={"skill_id": "skill_c_major_scale"}).json()
        self.assertGreaterEqual(len(graph["skills"]), 8)
        self.assertGreaterEqual(len(graph["relations"]), 2)

        # 3. Practice kits & public-domain repertoire
        kits = self.client.get("/api/v1/content/practice-kits").json()["practice_kits"]
        rep = self.client.get("/api/v1/content/repertoire").json()["repertoire"]
        self.assertEqual(len(kits), 3)
        self.assertEqual(len(rep), 3)

        # 4. Authoring & immutable semantic versioning
        v2 = self.client.post(
            "/api/v1/content/exercises/EX-MIDDLE-C/versions",
            json={"new_version": "1.1.0", "tempo_bpm": 80, "status": "published"},
        )
        self.assertEqual(v2.status_code, 201)
        self.assertEqual(v2.json()["previous_version"], "1.0.0")
        self.assertEqual(v2.json()["version"], "1.1.0")


if __name__ == "__main__":
    unittest.main()
