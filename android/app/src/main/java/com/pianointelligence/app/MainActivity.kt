package com.pianointelligence.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.lifecycle.lifecycleScope
import com.pianointelligence.app.audio.MetronomeAndSynthEngine
import com.pianointelligence.app.data.local.AppDatabase
import com.pianointelligence.app.data.remote.AiToolsClient
import com.pianointelligence.app.data.remote.BackendApiClient
import com.pianointelligence.app.midi.AndroidMidiController
import com.pianointelligence.app.ui.PianoIntelligenceApp

class MainActivity : ComponentActivity() {
    private lateinit var midiController: AndroidMidiController
    private lateinit var audioEngine: MetronomeAndSynthEngine

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()

        midiController = AndroidMidiController(this).apply { startDiscovery() }
        audioEngine = MetronomeAndSynthEngine(lifecycleScope)
        val dao = AppDatabase.getInstance(this).pianoDao()
        val apiClient = BackendApiClient()
        val aiClient = AiToolsClient()

        setContent {
            MaterialTheme(colorScheme = darkColorScheme()) {
                PianoIntelligenceApp(
                    midiController = midiController,
                    audioEngine = audioEngine,
                    dao = dao,
                    apiClient = apiClient,
                    aiClient = aiClient
                )
            }
        }
    }

    override fun onDestroy() {
        audioEngine.stopMetronome()
        midiController.release()
        super.onDestroy()
    }
}
