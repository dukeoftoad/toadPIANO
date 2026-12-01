package com.pianointelligence.app.scoring

import com.pianointelligence.app.content.TargetNote
import com.pianointelligence.app.midi.MidiNoteEvent
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

data class ExerciseScoreResult(
    val noteAccuracy: Double,
    val timingAccuracy: Double,
    val avgTimingOffsetMs: Double,
    val missedNotes: List<Int>,
    val extraNotes: List<Int>,
    val confidence: Double,
    val summaryFeedback: String
) {
    val combinedScore: Double
        get() = (noteAccuracy * 0.65) + (timingAccuracy * 0.35)
}

   
                                                                     
                                                                                                   
   
object ExerciseScoringEngine {
    fun score(
        targetNotes: List<TargetNote>,
        events: List<MidiNoteEvent>,
        tempoBpm: Int,
        timingToleranceMs: Double = 180.0
    ): ExerciseScoreResult {
        val noteOns = events.filter { it.isNoteOn && it.velocity > 0 }.sortedBy { it.timestampMs }

        if (targetNotes.isEmpty()) {
            return ExerciseScoreResult(0.0, 0.0, 0.0, emptyList(), noteOns.map { it.midiNote }, 0.0, "Exercise has no target notes.")
        }
        if (noteOns.isEmpty()) {
            return ExerciseScoreResult(
                0.0, 0.0, 0.0,
                targetNotes.map { it.midi },
                emptyList(),
                0.25,
                "No MIDI notes captured. Play the keys and tap Finish & Score."
            )
        }

        val msPerBeat = 60_000.0 / max(tempoBpm, 30)
        val firstBeat = targetNotes.minOf { it.beat }
        val anchorTs = noteOns.first().timestampMs

        val usedIndices = mutableSetOf<Int>()
        val missed = mutableListOf<Int>()
        val offsets = mutableListOf<Double>()
        var onTimeCount = 0

        val maxWindow = max(msPerBeat * 2.5, timingToleranceMs * 3.0)

        for (target in targetNotes) {
            val expectedMs = anchorTs + (target.beat - firstBeat) * msPerBeat
            var bestIdx: Int? = null
            var bestAbs = Double.POSITIVE_INFINITY
            var bestSigned = 0.0

            noteOns.forEachIndexed { idx, ev ->
                if (idx !in usedIndices && ev.midiNote == target.midi) {
                    val signed = ev.timestampMs - expectedMs
                    val absDiff = abs(signed)
                    if (absDiff < bestAbs) {
                        bestAbs = absDiff
                        bestSigned = signed
                        bestIdx = idx
                    }
                }
            }

            if (bestIdx != null && bestAbs <= maxWindow) {
                usedIndices.add(bestIdx!!)
                if (bestAbs <= timingToleranceMs) onTimeCount++
                offsets.add(bestSigned)
            } else {
                missed.add(target.midi)
            }
        }

        val extra = noteOns.mapIndexedNotNull { idx, ev -> if (idx !in usedIndices) ev.midiNote else null }
        val total = targetNotes.size.toDouble()
        val noteAcc = (total - missed.size) / total
        val timingAcc = onTimeCount / total
        val avgOffset = if (offsets.isNotEmpty()) offsets.average() else 0.0
        val noiseRatio = extra.size / total
        val confidence = max(0.35, min(0.98, 0.95 - 0.15 * min(noiseRatio, 3.0)))

        val feedback = when {
            noteAcc >= 0.95 && timingAcc >= 0.85 && extra.isEmpty() ->
                "Clean run! Accurate notes and steady timing—ready to raise tempo or advance."
            noteAcc >= 0.85 && timingAcc < 0.85 -> {
                val dir = when {
                    avgOffset < -30 -> "rushing"
                    avgOffset > 30 -> "dragging"
                    else -> "uneven"
                }
                "Strong pitch accuracy (${(noteAcc * 100).roundToInt()}%), but timing was $dir (${avgOffset.roundToInt()} ms avg)."
            }
            missed.isNotEmpty() ->
                "Matched ${(total - missed.size).toInt()}/${targetNotes.size} notes (${missed.size} missed, ${extra.size} extra). Slow down and lock in missed keys."
            else ->
                "Matched all target notes with ${extra.size} extra presses. Focus on clean finger lifts."
        }

        return ExerciseScoreResult(noteAcc, timingAcc, avgOffset, missed, extra, confidence, feedback)
    }
}
