package com.pianointelligence.app.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private data class PianoKeySpec(
    val midi: Int,
    val label: String,
    val isBlack: Boolean,
    val whiteSlotIndex: Int
)

/**
 * Phase 2: Responsive Compose Piano Keyboard (1 octave + high C, shiftable by octave).
 * Highlights both currently pressed MIDI keys and target/scale guide notes.
 */
@Composable
fun PianoKeyboardView(
    baseOctaveMidi: Int = 60, // C4 by default
    activeNotes: Set<Int>,
    highlightedNotes: Set<Int>,
    showLabels: Boolean = true,
    onNotePress: (Int) -> Unit,
    modifier: Modifier = Modifier
) {
    val octaveNum = (baseOctaveMidi / 12) - 1
    val whiteKeys = listOf(
        PianoKeySpec(baseOctaveMidi + 0, "C$octaveNum", false, 0),
        PianoKeySpec(baseOctaveMidi + 2, "D$octaveNum", false, 1),
        PianoKeySpec(baseOctaveMidi + 4, "E$octaveNum", false, 2),
        PianoKeySpec(baseOctaveMidi + 5, "F$octaveNum", false, 3),
        PianoKeySpec(baseOctaveMidi + 7, "G$octaveNum", false, 4),
        PianoKeySpec(baseOctaveMidi + 9, "A$octaveNum", false, 5),
        PianoKeySpec(baseOctaveMidi + 11, "B$octaveNum", false, 6),
        PianoKeySpec(baseOctaveMidi + 12, "C${octaveNum + 1}", false, 7)
    )
    val blackKeys = listOf(
        PianoKeySpec(baseOctaveMidi + 1, "C#", true, 1),
        PianoKeySpec(baseOctaveMidi + 3, "D#", true, 2),
        PianoKeySpec(baseOctaveMidi + 6, "F#", true, 4),
        PianoKeySpec(baseOctaveMidi + 8, "G#", true, 5),
        PianoKeySpec(baseOctaveMidi + 10, "A#", true, 6)
    )

    BoxWithConstraints(
        modifier = modifier
            .fillMaxWidth()
            .height(210.dp)
            .clip(RoundedCornerShape(14.dp))
            .background(Color(0xFF0F172A))
            .padding(6.dp)
    ) {
        val whiteWidth = maxWidth / whiteKeys.size
        val blackWidth = whiteWidth * 0.64f

        // White keys layer
        Row(
            modifier = Modifier.fillMaxSize(),
            horizontalArrangement = Arrangement.spacedBy(2.dp)
        ) {
            whiteKeys.forEach { key ->
                val isActive = key.midi in activeNotes
                val isTarget = key.midi in highlightedNotes
                val bgColor = when {
                    isActive -> Color(0xFF38BDF8)
                    isTarget -> Color(0xFFD1FAE5)
                    else -> Color(0xFFF8FAFC)
                }
                Box(
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxHeight()
                        .clip(RoundedCornerShape(bottomStart = 8.dp, bottomEnd = 8.dp))
                        .background(bgColor)
                        .border(
                            width = if (isTarget) 2.dp else 1.dp,
                            color = if (isTarget) Color(0xFF10B981) else Color(0xFFCBD5E1),
                            shape = RoundedCornerShape(bottomStart = 8.dp, bottomEnd = 8.dp)
                        )
                        .clickable { onNotePress(key.midi) },
                    contentAlignment = Alignment.BottomCenter
                ) {
                    if (showLabels) {
                        Column(
                            modifier = Modifier.padding(bottom = 10.dp),
                            horizontalAlignment = Alignment.CenterHorizontally
                        ) {
                            Text(
                                text = key.label,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (isActive) Color.White else Color(0xFF1E293B)
                            )
                        }
                    }
                }
            }
        }

        // Black keys overlay
        blackKeys.forEach { key ->
            val isActive = key.midi in activeNotes
            val isTarget = key.midi in highlightedNotes
            val bgColor = when {
                isActive -> Color(0xFF0284C7)
                isTarget -> Color(0xFF059669)
                else -> Color(0xFF1E293B)
            }
            val xOffset = (whiteWidth * key.whiteSlotIndex) - (blackWidth / 2f)
            Box(
                modifier = Modifier
                    .offset(x = xOffset)
                    .width(blackWidth)
                    .fillMaxHeight(0.58f)
                    .clip(RoundedCornerShape(bottomStart = 6.dp, bottomEnd = 6.dp))
                    .background(bgColor)
                    .border(
                        width = 1.dp,
                        color = Color(0xFF020617),
                        shape = RoundedCornerShape(bottomStart = 6.dp, bottomEnd = 6.dp)
                    )
                    .clickable { onNotePress(key.midi) },
                contentAlignment = Alignment.BottomCenter
            ) {
                if (showLabels) {
                    Text(
                        text = key.label,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = MaterialTheme.colorScheme.onPrimary,
                        modifier = Modifier.padding(bottom = 8.dp)
                    )
                }
            }
        }
    }
}
