package com.pianointelligence.app.ui

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.media.MediaPlayer
import android.util.Base64
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.LibraryMusic
import androidx.compose.material.icons.filled.Piano
import androidx.compose.material.icons.filled.Timeline
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.pianointelligence.app.audio.MetronomeAndSynthEngine
import com.pianointelligence.app.content.Exercise
import com.pianointelligence.app.content.SeedContentRepository
import com.pianointelligence.app.data.local.PianoDao
import com.pianointelligence.app.data.local.PracticeSessionEntity
import com.pianointelligence.app.data.local.SkillStateEntity
import com.pianointelligence.app.data.remote.AiSearchHit
import com.pianointelligence.app.data.remote.AiToolsClient
import com.pianointelligence.app.data.remote.BackendApiClient
import com.pianointelligence.app.intelligence.LearnerIntelligenceEngine
import com.pianointelligence.app.intelligence.SkillMasteryState
import com.pianointelligence.app.midi.AndroidMidiController
import com.pianointelligence.app.midi.MidiNoteEvent
import com.pianointelligence.app.scoring.ExerciseScoreResult
import com.pianointelligence.app.scoring.ExerciseScoringEngine
import com.pianointelligence.app.ui.components.PianoKeyboardView
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.util.UUID
import kotlin.math.roundToInt

private enum class AppTab(val label: String) {
    PIANO("Piano"),
    LEARN("Learn"),
    PROGRESS("Progress"),
    TUTOR("Studio")
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun PianoIntelligenceApp(
    midiController: AndroidMidiController,
    audioEngine: MetronomeAndSynthEngine,
    dao: PianoDao,
    apiClient: BackendApiClient,
    aiClient: AiToolsClient
) {
    val scope = rememberCoroutineScope()
    var currentTab by remember { mutableStateOf(AppTab.PIANO) }

    // Active exercise & MIDI practice state (Phase 2)
    var activeExercise by remember { mutableStateOf(SeedContentRepository.exercises.first()) }
    var tempoBpm by remember { mutableIntStateOf(activeExercise.tempoBpm) }
    var baseOctaveMidi by remember { mutableIntStateOf(60) }
    var isCapturing by remember { mutableStateOf(false) }
    val capturedEvents = remember { mutableStateListOf<MidiNoteEvent>() }
    var lastScore by remember { mutableStateOf<ExerciseScoreResult?>(null) }
    var activeNotes by remember { mutableStateOf(setOf<Int>()) }
    var lastPlayedNoteLabel by remember { mutableStateOf("—") }

    // Learner Intelligence state (Phases 4–6)
    var skillStates by remember { mutableStateOf(LearnerIntelligenceEngine.initialSkillStates()) }
    var backendStatus by remember { mutableStateOf("Checking backend…") }

    // Tutor & Creative Studio state (Phases 7 & 11)
    var tutorQuestion by remember { mutableStateOf("") }
    var tutorReply by remember { mutableStateOf("Ask about fingering, chords, rhythm, or your next recommended step.") }
    var selectedCreativeIdx by remember { mutableIntStateOf(0) }

    // Z.ai AI Tools state (skills → agents → everything, via ai-gateway)
    var aiStatus by remember { mutableStateOf("Z.ai tools: checking…") }
    var aiChatInput by remember { mutableStateOf("") }
    var aiChatReply by remember { mutableStateOf("") }
    var aiBusy by remember { mutableStateOf(false) }
    var aiSearchHits by remember { mutableStateOf(listOf<AiSearchHit>()) }
    var aiAgentResult by remember { mutableStateOf("") }
    var aiImageBitmap by remember { mutableStateOf<Bitmap?>(null) }
    val aiPlayer = remember { mutableStateOf<MediaPlayer?>(null) }
    val context = LocalContext.current

    val midiState by midiController.connectionState.collectAsState()
    val isMetronomeRunning by audioEngine.isRunning.collectAsState()
    val currentBeat by audioEngine.currentBeat.collectAsState()

    // Check optional backend health + Z.ai tool availability on launch
    LaunchedEffect(Unit) {
        val health = apiClient.checkHealth()
        backendStatus = health.summary
    }

    LaunchedEffect(Unit) {
        aiStatus = aiClient.status()?.summary ?: "Z.ai tools offline — on-device intelligence active"
    }

    DisposableEffect(Unit) {
        onDispose { aiPlayer.value?.release() }
    }

    // Collect hardware + virtual MIDI events
    LaunchedEffect(Unit) {
        midiController.events.collect { event ->
            if (event.isNoteOn) {
                activeNotes = activeNotes + event.midiNote
                lastPlayedNoteLabel = "${event.noteName} (MIDI ${event.midiNote})"
                audioEngine.playMidiNote(event.midiNote)
                if (isCapturing) {
                    capturedEvents.add(event)
                }
                // Release visual highlight cleanly for touch presses
                scope.launch {
                    delay(240)
                    activeNotes = activeNotes - event.midiNote
                }
            } else {
                activeNotes = activeNotes - event.midiNote
            }
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("Piano Intelligence", fontWeight = FontWeight.Bold)
                        Text(
                            text = midiState.statusText,
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            )
        },
        bottomBar = {
            NavigationBar {
                NavigationBarItem(
                    selected = currentTab == AppTab.PIANO,
                    onClick = { currentTab = AppTab.PIANO },
                    icon = { Icon(Icons.Default.Piano, contentDescription = "Piano") },
                    label = { Text(AppTab.PIANO.label) }
                )
                NavigationBarItem(
                    selected = currentTab == AppTab.LEARN,
                    onClick = { currentTab = AppTab.LEARN },
                    icon = { Icon(Icons.Default.LibraryMusic, contentDescription = "Learn") },
                    label = { Text(AppTab.LEARN.label) }
                )
                NavigationBarItem(
                    selected = currentTab == AppTab.PROGRESS,
                    onClick = { currentTab = AppTab.PROGRESS },
                    icon = { Icon(Icons.Default.Timeline, contentDescription = "Progress") },
                    label = { Text(AppTab.PROGRESS.label) }
                )
                NavigationBarItem(
                    selected = currentTab == AppTab.TUTOR,
                    onClick = { currentTab = AppTab.TUTOR },
                    icon = { Icon(Icons.Default.AutoAwesome, contentDescription = "Studio") },
                    label = { Text(AppTab.TUTOR.label) }
                )
            }
        }
    ) { innerPadding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(horizontal = 16.dp, vertical = 12.dp)
        ) {
            when (currentTab) {
                AppTab.PIANO -> {
                    LazyColumn(verticalArrangement = Arrangement.spacedBy(14.dp)) {
                        item {
                            Card(modifier = Modifier.fillMaxWidth()) {
                                Column(
                                    modifier = Modifier.padding(16.dp),
                                    verticalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Text(activeExercise.title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                                    Text(activeExercise.instructions, style = MaterialTheme.typography.bodyMedium)
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Text("Last note: $lastPlayedNoteLabel", style = MaterialTheme.typography.labelLarge)
                                        Text("Captured: ${capturedEvents.size}", style = MaterialTheme.typography.labelMedium)
                                    }
                                }
                            }
                        }

                        // Metronome & Octave Controls
                        item {
                            Card(
                                modifier = Modifier.fillMaxWidth(),
                                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)
                            ) {
                                Column(
                                    modifier = Modifier.padding(14.dp),
                                    verticalArrangement = Arrangement.spacedBy(10.dp)
                                ) {
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Text("Metronome: $tempoBpm BPM", fontWeight = FontWeight.SemiBold)
                                        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                            repeat(4) { beatIdx ->
                                                val lit = isMetronomeRunning && currentBeat == beatIdx
                                                Box(
                                                    modifier = Modifier
                                                        .size(12.dp)
                                                        .clip(CircleShape)
                                                        .background(
                                                            if (lit) MaterialTheme.colorScheme.primary
                                                            else MaterialTheme.colorScheme.outline.copy(alpha = 0.35f)
                                                        )
                                                )
                                            }
                                        }
                                    }
                                    Slider(
                                        value = tempoBpm.toFloat(),
                                        onValueChange = { tempoBpm = it.roundToInt() },
                                        valueRange = 45f..160f
                                    )
                                    FlowRow(
                                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                                        verticalArrangement = Arrangement.spacedBy(8.dp)
                                    ) {
                                        FilledTonalButton(onClick = { audioEngine.toggleMetronome(tempoBpm) }) {
                                            Text(if (isMetronomeRunning) "Stop Metronome" else "Start Metronome")
                                        }
                                        OutlinedButton(onClick = { baseOctaveMidi = if (baseOctaveMidi == 60) 48 else 60 }) {
                                            Text(if (baseOctaveMidi == 60) "Octave: C4–C5" else "Octave: C3–C4")
                                        }
                                    }
                                }
                            }
                        }

                        // Interactive Keyboard
                        item {
                            val targetMidis = activeExercise.targetNotes.map { it.midi }.toSet()
                            PianoKeyboardView(
                                baseOctaveMidi = baseOctaveMidi,
                                activeNotes = activeNotes,
                                highlightedNotes = targetMidis,
                                onNotePress = { midi -> midiController.emitVirtualNote(midi, true) }
                            )
                        }

                        // Capture & Deterministic Scoring Controls
                        item {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(10.dp)
                            ) {
                                Button(
                                    modifier = Modifier.weight(1f),
                                    onClick = {
                                        if (!isCapturing) {
                                            capturedEvents.clear()
                                            lastScore = null
                                            isCapturing = true
                                        } else {
                                            isCapturing = false
                                            val result = ExerciseScoringEngine.score(
                                                targetNotes = activeExercise.targetNotes,
                                                events = capturedEvents.toList(),
                                                tempoBpm = tempoBpm
                                            )
                                            lastScore = result
                                            val nextStates = LearnerIntelligenceEngine.applyEvidence(skillStates, activeExercise, result)
                                            skillStates = nextStates
                                            scope.launch {
                                                dao.insertSession(
                                                    PracticeSessionEntity(
                                                        id = UUID.randomUUID().toString(),
                                                        exerciseId = activeExercise.id,
                                                        exerciseTitle = activeExercise.title,
                                                        sourceDevice = midiState.connectedDeviceName ?: "virtual_keyboard",
                                                        tempoBpm = tempoBpm,
                                                        noteAccuracy = result.noteAccuracy,
                                                        timingAccuracy = result.timingAccuracy,
                                                        avgOffsetMs = result.avgTimingOffsetMs,
                                                        feedback = result.summaryFeedback,
                                                        completedAtMs = System.currentTimeMillis()
                                                    )
                                                )
                                                activeExercise.skillIds.forEach { sid ->
                                                    nextStates[sid]?.let { st ->
                                                        dao.upsertSkillState(
                                                            SkillStateEntity(
                                                                skillId = st.skillId,
                                                                masteryEstimate = st.mastery,
                                                                uncertainty = st.uncertainty,
                                                                evidenceCount = st.evidenceCount,
                                                                overrideNote = st.overrideNote,
                                                                updatedAtMs = System.currentTimeMillis()
                                                            )
                                                        )
                                                    }
                                                }
                                            }
                                        }
                                    }
                                ) {
                                    Text(if (isCapturing) "Finish & Score" else "Start Practice Capture")
                                }
                            }
                        }

                        // Instant Score Card
                        lastScore?.let { score ->
                            item {
                                Card(
                                    modifier = Modifier.fillMaxWidth(),
                                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer)
                                ) {
                                    Column(
                                        modifier = Modifier.padding(16.dp),
                                        verticalArrangement = Arrangement.spacedBy(6.dp)
                                    ) {
                                        Text("Performance Analysis (Deterministic)", fontWeight = FontWeight.Bold)
                                        Text(
                                            "Notes: ${(score.noteAccuracy * 100).roundToInt()}%  •  Timing: ${(score.timingAccuracy * 100).roundToInt()}%  •  Avg Offset: ${score.avgTimingOffsetMs.roundToInt()} ms"
                                        )
                                        Text(score.summaryFeedback, style = MaterialTheme.typography.bodyMedium)
                                    }
                                }
                            }
                        }
                    }
                }

                AppTab.LEARN -> {
                    LazyColumn(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        item {
                            Text("Phase 3: Versioned Content Library", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        }
                        items(SeedContentRepository.exercises) { ex ->
                            Card(modifier = Modifier.fillMaxWidth()) {
                                Column(
                                    modifier = Modifier.padding(16.dp),
                                    verticalArrangement = Arrangement.spacedBy(6.dp)
                                ) {
                                    Text("${ex.stageTitle} • v${ex.version}", style = MaterialTheme.typography.labelSmall)
                                    Text(ex.title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                                    Text(ex.instructions, style = MaterialTheme.typography.bodySmall)
                                    Spacer(Modifier.height(4.dp))
                                    FilledTonalButton(onClick = {
                                        activeExercise = ex
                                        tempoBpm = ex.tempoBpm
                                        capturedEvents.clear()
                                        lastScore = null
                                        currentTab = AppTab.PIANO
                                    }) {
                                        Text("Practice in Piano (${ex.tempoBpm} BPM)")
                                    }
                                }
                            }
                        }
                        item {
                            Text("Public-Domain Repertoire", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        }
                        items(SeedContentRepository.repertoire) { rep ->
                            Card(modifier = Modifier.fillMaxWidth()) {
                                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                    Text(rep.title, fontWeight = FontWeight.SemiBold)
                                    Text("${rep.composer} • ${rep.keySignature} • ${rep.licensing}", style = MaterialTheme.typography.bodySmall)
                                }
                            }
                        }
                    }
                }

                AppTab.PROGRESS -> {
                    val recommendation = remember(skillStates) { LearnerIntelligenceEngine.recommendNext(skillStates) }
                    LazyColumn(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        item {
                            Card(
                                modifier = Modifier.fillMaxWidth(),
                                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer)
                            ) {
                                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Text("Adaptive Next Step (${recommendation.actionType})", fontWeight = FontWeight.Bold)
                                    Text(recommendation.exercise.title, style = MaterialTheme.typography.titleMedium)
                                    Text(recommendation.rationale, style = MaterialTheme.typography.bodySmall)
                                    Button(onClick = {
                                        activeExercise = recommendation.exercise
                                        tempoBpm = recommendation.exercise.tempoBpm
                                        currentTab = AppTab.PIANO
                                    }) {
                                        Text("Accept & Practice Now")
                                    }
                                }
                            }
                        }
                        item {
                            Text("Skill Mastery & Uncertainty (Phase 4)", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                            Text("Backend sync: $backendStatus", style = MaterialTheme.typography.labelMedium)
                        }
                        items(skillStates.values.toList()) { st ->
                            SkillProgressCard(
                                state = st,
                                onMarkConfident = {
                                    skillStates = LearnerIntelligenceEngine.applyLearnerCorrection(
                                        skillStates,
                                        st.skillId,
                                        0.85,
                                        "Learner self-reported proficiency"
                                    )
                                }
                            )
                        }
                    }
                }

                AppTab.TUTOR -> {
                    val prompt = SeedContentRepository.creativePrompts[selectedCreativeIdx]
                    LazyColumn(verticalArrangement = Arrangement.spacedBy(14.dp)) {
                        item {
                            Card(modifier = Modifier.fillMaxWidth()) {
                                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                    Text("Phase 7: Context-Aware AI Tutor", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                                    Text(tutorReply, style = MaterialTheme.typography.bodyMedium)
                                    OutlinedTextField(
                                        value = tutorQuestion,
                                        onValueChange = { tutorQuestion = it },
                                        label = { Text("Ask about scales, chords, or MIDI") },
                                        modifier = Modifier.fillMaxWidth(),
                                        singleLine = true
                                    )
                                    Button(
                                        onClick = {
                                            if (tutorQuestion.isNotBlank()) {
                                                tutorReply = LearnerIntelligenceEngine.answerTutorQuestion(tutorQuestion, skillStates)
                                                tutorQuestion = ""
                                            }
                                        }
                                    ) {
                                        Text("Ask Tutor")
                                    }
                                }
                            }
                        }
                        item {
                            Card(
                                modifier = Modifier.fillMaxWidth(),
                                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.tertiaryContainer)
                            ) {
                                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                    Text("Z.ai AI Tools — Skills, Agents & Media", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                                    Text(aiStatus, style = MaterialTheme.typography.labelSmall)
                                    if (aiBusy) LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                                    OutlinedTextField(
                                        value = aiChatInput,
                                        onValueChange = { aiChatInput = it },
                                        label = { Text("Ask Z.ai anything (LLM, research, plans)") },
                                        modifier = Modifier.fillMaxWidth(),
                                        singleLine = true
                                    )
                                    Button(
                                        enabled = !aiBusy && aiChatInput.isNotBlank(),
                                        onClick = {
                                            val question = aiChatInput
                                            aiChatInput = ""
                                            aiBusy = true
                                            scope.launch {
                                                val reply = aiClient.chat(question, learnerId = null)
                                                aiChatReply = reply?.text
                                                    ?: "Z.ai gateway offline or key missing — see docs/zai-token-qa.md. On-device tutor stays active."
                                                aiBusy = false
                                            }
                                        }
                                    ) {
                                        Text("Ask Z.ai")
                                    }
                                    if (aiChatReply.isNotBlank()) {
                                        Text(aiChatReply, style = MaterialTheme.typography.bodyMedium)
                                    }

                                    // Quick actions: one tap per Z.ai skill
                                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                        FilledTonalButton(
                                            enabled = !aiBusy,
                                            onClick = {
                                                aiBusy = true
                                                val query = "piano technique: ${aiChatInput.ifBlank { activeExercise.title }}"
                                                scope.launch {
                                                    aiSearchHits = aiClient.webSearch(query, num = 4)
                                                    aiBusy = false
                                                }
                                            }
                                        ) { Text("Research Web") }
                                        FilledTonalButton(
                                            enabled = !aiBusy && (aiChatReply.isNotBlank() || tutorReply.isNotBlank()),
                                            onClick = {
                                                aiBusy = true
                                                val text = aiChatReply.ifBlank { tutorReply }
                                                scope.launch {
                                                    val audio = aiClient.tts(text.take(300))
                                                    audio?.let { aiPlayer.value = playBase64Audio(context, it.audioBase64, aiPlayer.value) }
                                                    aiBusy = false
                                                }
                                            }
                                        ) { Text("Speak Reply (TTS)") }
                                        FilledTonalButton(
                                            enabled = !aiBusy,
                                            onClick = {
                                                aiBusy = true
                                                scope.launch {
                                                    val image = aiClient.generateImage(
                                                        "Minimal inspirational practice cover art for piano exercise '${activeExercise.title}', abstract keys, warm colors, no text"
                                                    )
                                                    aiImageBitmap = image?.let { decodeBase64Image(it.imageBase64) }
                                                    aiBusy = false
                                                }
                                            }
                                        ) { Text("Imagine Cover Art") }
                                        FilledTonalButton(
                                            enabled = !aiBusy,
                                            onClick = {
                                                aiBusy = true
                                                val weakest = skillStates.values.minByOrNull { it.mastery }?.title ?: "C major scales"
                                                scope.launch {
                                                    val run = aiClient.runAgent(
                                                        "Design a focused 4-week practice plan for a learner whose weakest skill is '$weakest'. Research one credible source first.",
                                                        maxSteps = 4
                                                    )
                                                    aiAgentResult = run?.let { r ->
                                                        r.final + "\n\nAgent steps: " + r.steps.joinToString(" → ") { "${it.tool}${if (it.ok) "" else " (failed)"}" }
                                                    } ?: "Agent unavailable — Z.ai gateway offline or key missing (docs/zai-token-qa.md)."
                                                    aiBusy = false
                                                }
                                            }
                                        ) { Text("Run Agent") }
                                    }

                                    // Skill outputs
                                    if (aiSearchHits.isNotEmpty()) {
                                        Text("Web research", style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.SemiBold)
                                        aiSearchHits.take(4).forEach { hit ->
                                            Column(modifier = Modifier.padding(vertical = 2.dp)) {
                                                Text(hit.name, style = MaterialTheme.typography.bodySmall, fontWeight = FontWeight.SemiBold)
                                                Text("${hit.url}\n${hit.snippet}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                            }
                                        }
                                    }
                                    if (aiAgentResult.isNotBlank()) {
                                        Text("Agent plan", style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.SemiBold)
                                        Text(aiAgentResult, style = MaterialTheme.typography.bodySmall)
                                    }
                                    aiImageBitmap?.let { bmp ->
                                        Image(
                                            bitmap = bmp.asImageBitmap(),
                                            contentDescription = "AI generated practice cover art",
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .height(180.dp)
                                                .clip(CircleShape),
                                            contentScale = ContentScale.Crop
                                        )
                                    }
                                }
                            }
                        }
                        item {
                            Card(modifier = Modifier.fillMaxWidth()) {
                                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                    Text("Phase 11: Creative Improv Studio", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        SeedContentRepository.creativePrompts.forEachIndexed { idx, item ->
                                            AssistChip(
                                                onClick = { selectedCreativeIdx = idx },
                                                label = { Text(item.keyName) }
                                            )
                                        }
                                    }
                                    Text("Progression: ${prompt.chordSymbols.joinToString("  →  ")}", fontWeight = FontWeight.SemiBold)
                                    Text(prompt.instruction, style = MaterialTheme.typography.bodySmall)
                                    PianoKeyboardView(
                                        baseOctaveMidi = 60,
                                        activeNotes = activeNotes,
                                        highlightedNotes = prompt.scaleMidi.toSet(),
                                        onNotePress = { midi -> midiController.emitVirtualNote(midi, true) }
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun SkillProgressCard(
    state: SkillMasteryState,
    onMarkConfident: () -> Unit
) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(state.title, fontWeight = FontWeight.SemiBold)
                Text("${(state.mastery * 100).roundToInt()}%", fontWeight = FontWeight.Bold)
            }
            LinearProgressIndicator(
                progress = { state.mastery.toFloat() },
                modifier = Modifier.fillMaxWidth()
            )
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "${state.domain} • Uncertainty ±${(state.uncertainty * 100).roundToInt()}% • ${state.evidenceCount} runs",
                    style = MaterialTheme.typography.labelSmall
                )
                OutlinedButton(onClick = onMarkConfident) {
                    Text("I know this")
                }
            }
        }
    }
}

/** Decode Z.ai TTS wav bytes to cache and start playback; releases any previous player. */
private suspend fun playBase64Audio(context: android.content.Context, base64: String, current: MediaPlayer?): MediaPlayer =
    withContext(Dispatchers.IO) {
        current?.release()
        val bytes = Base64.decode(base64, Base64.DEFAULT)
        val file = File(context.cacheDir, "zai_tts_${System.currentTimeMillis()}.wav")
        file.writeBytes(bytes)
        MediaPlayer().apply {
            setDataSource(file.absolutePath)
            prepare()
            start()
            setOnCompletionListener { player ->
                player.release()
                file.delete()
            }
        }
    }

/** Decode a base64 PNG/JPEG payload from the gateway into a displayable bitmap. */
private fun decodeBase64Image(base64: String): Bitmap? = runCatching {
    val bytes = Base64.decode(base64, Base64.DEFAULT)
    BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
}.getOrNull()
