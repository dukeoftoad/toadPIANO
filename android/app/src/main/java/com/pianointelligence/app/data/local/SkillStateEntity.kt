package com.pianointelligence.app.data.local

import androidx.room.Entity
import androidx.room.PrimaryKey

   
                                                                       
                                                                     
                                                              
   
@Entity(tableName = "skill_states")
data class SkillStateEntity(
    @PrimaryKey val skillId: String,
    val masteryEstimate: Double,
    val uncertainty: Double,
    val evidenceCount: Int,
    val overrideNote: String?,
    val updatedAtMs: Long
)
