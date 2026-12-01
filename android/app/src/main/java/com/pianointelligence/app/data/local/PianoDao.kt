package com.pianointelligence.app.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

   
                                                                            
   
@Dao
interface PianoDao {

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertSession(session: PracticeSessionEntity)

    @Query("SELECT * FROM practice_sessions ORDER BY completedAtMs DESC LIMIT :limit")
    suspend fun recentSessions(limit: Int): List<PracticeSessionEntity>

    @Query("SELECT * FROM practice_sessions ORDER BY completedAtMs DESC")
    fun observeSessions(): Flow<List<PracticeSessionEntity>>

    @Query("SELECT COUNT(*) FROM practice_sessions")
    suspend fun sessionCount(): Int

    @Upsert
    suspend fun upsertSkillState(state: SkillStateEntity)

    @Query("SELECT * FROM skill_states WHERE skillId = :skillId")
    suspend fun skillState(skillId: String): SkillStateEntity?

    @Query("SELECT * FROM skill_states ORDER BY updatedAtMs DESC")
    fun observeSkillStates(): Flow<List<SkillStateEntity>>
}
