package com.pianointelligence.app.data.local

import androidx.room.Entity
import androidx.room.PrimaryKey

/**
 * Phase 4: Persisted Learner Intelligence snapshot for a single skill.
 * Offline mirror of the backend learner model: mastery, uncertainty,
 * evidence count and the transparent learner-correction note.
 */
@Entity(tableName = "skill_states")
data class SkillStateEntity(
    @PrimaryKey val skillId: String,
    val masteryEstimate: Double,
    val uncertainty: Double,
    val evidenceCount: Int,
    val overrideNote: String?,
    val updatedAtMs: Long
)
