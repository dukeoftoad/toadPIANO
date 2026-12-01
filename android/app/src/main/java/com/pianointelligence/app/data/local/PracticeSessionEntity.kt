package com.pianointelligence.app.data.local

import androidx.room.Entity
import androidx.room.PrimaryKey

/**
 * Phase 1/2: One completed, scored practice run captured on the device.
 * Mirrors the backend `practice_sessions` table so a future sync layer can
 * replay this append-only log without schema translation.
 */
@Entity(tableName = "practice_sessions")
data class PracticeSessionEntity(
    @PrimaryKey val id: String,
    val exerciseId: String,
    val exerciseTitle: String,
    val sourceDevice: String,
    val tempoBpm: Int,
    val noteAccuracy: Double,
    val timingAccuracy: Double,
    val avgOffsetMs: Double,
    val feedback: String,
    val completedAtMs: Long
)
