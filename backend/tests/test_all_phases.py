import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


class TestPhases4To11EndToEnd(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test_all_phases.db"
        os.environ["PIANO_DB_PATH"] = str(self.db_path)
                                                                                       
        os.environ["ZAI_GATEWAY_URL"] = "http://127.0.0.1:59999"
        self.app = create_app()
        self.client_cm = TestClient(self.app)
        self.client = self.client_cm.__enter__()
        self.learner_id = self.client.post(
            "/api/v1/learners",
            json={"display_name": "Full Loop Pianist", "goals": ["Master C Major & Ode to Joy"]},
        ).json()["id"]

    def tearDown(self) -> None:
        self.client_cm.__exit__(None, None, None)
        os.environ.pop("PIANO_DB_PATH", None)
        os.environ.pop("ZAI_GATEWAY_URL", None)
        self._tmp.cleanup()

    def test_phases_4_5_6_learner_model_discovery_and_adaptive_loop(self) -> None:
                                                                                
        diag = self.client.get(f"/api/v1/intelligence/learners/{self.learner_id}/diagnostic").json()
        self.assertIsNotNone(diag["diagnostic_exercise"])

                                                                                                  
        ses_id = self.client.post(
            "/api/v1/sessions",
            json={"learner_id": self.learner_id, "exercise_id": "ex_middle_c_v1", "tempo_bpm": 60},
        ).json()["id"]
        self.client.post(
            f"/api/v1/sessions/{ses_id}/events",
            json={
                "events": [
                    {"timestamp_ms": 1000, "note_midi": 60, "velocity": 85, "event_type": "note_on"},
                    {"timestamp_ms": 2000, "note_midi": 60, "velocity": 85, "event_type": "note_on"},
                    {"timestamp_ms": 3000, "note_midi": 60, "velocity": 85, "event_type": "note_on"},
                    {"timestamp_ms": 4000, "note_midi": 60, "velocity": 85, "event_type": "note_on"},
                ]
            },
        )
        self.client.post(f"/api/v1/sessions/{ses_id}/complete")

                                                                  
        skills = {s["skill_id"]: s for s in self.client.get(f"/api/v1/intelligence/learners/{self.learner_id}/skills").json()["skills"]}
        self.assertGreater(skills["skill_middle_c"]["mastery_estimate"], 0.45)
        self.assertLess(skills["skill_middle_c"]["uncertainty"], 0.85)

                                                        
        corr = self.client.post(
            f"/api/v1/intelligence/learners/{self.learner_id}/corrections",
            json={"skill_id": "skill_middle_c", "reported_mastery": 0.9, "note": "I already know Middle C well."},
        )
        self.assertEqual(corr.status_code, 200)
        mem = self.client.post(
            f"/api/v1/intelligence/learners/{self.learner_id}/memories",
            json={"memory_type": "preference", "content": "Prefer 10-minute evening sessions"},
        )
        self.assertEqual(mem.status_code, 201)

                                                                  
        rec = self.client.post(f"/api/v1/intelligence/learners/{self.learner_id}/recommend").json()
        self.assertIn("rationale", rec)
        resp = self.client.post(f"/api/v1/intelligence/recommendations/{rec['id']}/respond", json={"response": "accepted"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["learner_response"], "accepted")

    def test_phases_7_8_tutor_and_content_critic_validation(self) -> None:
                                         
        tutor = self.client.post(
            "/api/v1/agents/tutor",
            json={"learner_id": self.learner_id, "question": "How do I smooth out the thumb-under on C Major scale?"},
        )
        self.assertEqual(tutor.status_code, 200)
        self.assertIn("1-2-3-1-2-3-4-5", tutor.json()["reply"])

                                                                                 
        good = self.client.post(
            "/api/v1/generation/bridge-exercise",
            json={
                "target_skill_id": "skill_c_major_scale",
                "title": "Thumb-Under E4 to F4 Micro-Bridge",
                "tempo_bpm": 60,
                "target_notes": [
                    {"midi": 64, "beat": 0.0, "duration_beats": 1.0, "hand": "right"},
                    {"midi": 65, "beat": 1.0, "duration_beats": 1.0, "hand": "right"},
                ],
                "instructions": "Pass thumb cleanly from E4 to F4.",
            },
        )
        self.assertEqual(good.status_code, 201)
        self.assertTrue(good.json()["validation_report"]["passed"])
        promo = self.client.post(
            f"/api/v1/generation/artifacts/{good.json()['id']}/promote",
            json={"new_state": "experimental"},
        )
        self.assertEqual(promo.status_code, 200)

                                                                   
        bad = self.client.post(
            "/api/v1/generation/bridge-exercise",
            json={
                "target_skill_id": "skill_c_major_scale",
                "title": "Broken Pitch",
                "tempo_bpm": 60,
                "target_notes": [{"midi": 200, "beat": 0.0}],
                "instructions": "Invalid note",
            },
        )
        self.assertFalse(bad.json()["validation_report"]["passed"])
        blocked = self.client.post(
            f"/api/v1/generation/artifacts/{bad.json()['id']}/promote",
            json={"new_state": "established"},
        )
        self.assertEqual(blocked.status_code, 400)

    def test_phases_9_10_11_evolution_coevolution_and_midi_export(self) -> None:
                                                       
        gap = self.client.post(
            "/api/v1/evolution/gaps",
            json={"learner_id": self.learner_id, "gap_type": "curriculum_bridge", "skill_id": "skill_c_major_scale", "description": "Needs slower crossover bridge"},
        )
        self.assertEqual(gap.status_code, 201)
        exp = self.client.post(
            "/api/v1/evolution/experiments",
            json={"hypothesis": "Slower tempo ladder improves timing", "strategy_name": "metronome_ladder"},
        ).json()
        rb = self.client.post(
            f"/api/v1/evolution/experiments/{exp['id']}/evaluate",
            json={"baseline_value": 0.85, "variant_value": 0.78},
        ).json()
        self.assertEqual(rb["status"], "rolled_back")

                                                  
        self.client.post(
            "/api/v1/coevolution/interventions",
            json={
                "learner_id": self.learner_id,
                "skill_id": "skill_c_major_scale",
                "teaching_method": "metronome_ladder",
                "immediate_score": 0.88,
                "retention_score": 0.91,
            },
        )
        summary = self.client.get(f"/api/v1/coevolution/learners/{self.learner_id}/strategies").json()
        self.assertEqual(summary["strategies"][0]["teaching_method"], "metronome_ladder")

                                                                            
        creative = self.client.get("/api/v1/creative/prompt", params={"key": "C Major"}).json()
        self.assertEqual(len(creative["chords"]), 4)
        midi_resp = self.client.get("/api/v1/creative/exercises/ex_ode_to_joy_v1/midi")
        self.assertEqual(midi_resp.status_code, 200)
        self.assertEqual(midi_resp.headers["content-type"], "audio/midi")
        self.assertTrue(midi_resp.content.startswith(b"MThd"))
        self.assertIn(b"MTrk", midi_resp.content)


if __name__ == "__main__":
    unittest.main()
