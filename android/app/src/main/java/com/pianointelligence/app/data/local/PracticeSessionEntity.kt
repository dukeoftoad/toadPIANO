package com.pianointelligence.app.data.local

import androidx.room.Entity
import androidx.room.PrimaryKey

   
                                                                        
                                                                           
                                                          
   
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
