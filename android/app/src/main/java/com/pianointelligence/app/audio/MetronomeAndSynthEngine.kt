package com.pianointelligence.app.audio

import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlin.math.PI
import kotlin.math.exp
import kotlin.math.pow
import kotlin.math.sin

   
                                                                                    
                                                                                    
                                                    
   
class MetronomeAndSynthEngine(private val scope: CoroutineScope) {
    private val sampleRate = 44100
    private var metronomeJob: Job? = null

    private val _isRunning = MutableStateFlow(false)
    val isRunning: StateFlow<Boolean> = _isRunning.asStateFlow()

    private val _currentBeat = MutableStateFlow(0)
    val currentBeat: StateFlow<Int> = _currentBeat.asStateFlow()

    fun toggleMetronome(bpm: Int, beatsPerBar: Int = 4) {
        if (_isRunning.value) {
            stopMetronome()
        } else {
            startMetronome(bpm, beatsPerBar)
        }
    }

    fun startMetronome(bpm: Int, beatsPerBar: Int = 4) {
        stopMetronome()
        _isRunning.value = true
        val clampedBpm = bpm.coerceIn(40, 200)
        val intervalMs = (60_000L / clampedBpm)
        metronomeJob = scope.launch(Dispatchers.Default) {
            var beat = 0
            while (isActive) {
                _currentBeat.value = beat
                playTone(freqHz = if (beat == 0) 1100.0 else 780.0, durationMs = 45, volume = 0.45)
                beat = (beat + 1) % beatsPerBar
                delay(intervalMs)
            }
        }
    }

    fun stopMetronome() {
        metronomeJob?.cancel()
        metronomeJob = null
        _isRunning.value = false
        _currentBeat.value = 0
    }

    fun playMidiNote(midiNote: Int, durationMs: Int = 340) {
        val freq = 440.0 * 2.0.pow((midiNote - 69) / 12.0)
        scope.launch(Dispatchers.Default) {
            playTone(freqHz = freq, durationMs = durationMs, volume = 0.35, pianoHarmonic = true)
        }
    }

    private fun playTone(freqHz: Double, durationMs: Int, volume: Double, pianoHarmonic: Boolean = false) {
        val numSamples = (sampleRate * durationMs) / 1000
        if (numSamples <= 0) return
        val buffer = ShortArray(numSamples)
        for (i in 0 until numSamples) {
            val t = i.toDouble() / sampleRate
            val env = if (i < 180) i / 180.0 else exp(-6.5 * t)
            val fundamental = sin(2.0 * PI * freqHz * t)
            val harmonic = if (pianoHarmonic) 0.25 * sin(2.0 * PI * freqHz * 2.0 * t) else 0.0
            val sample = ((fundamental + harmonic) * env * volume * Short.MAX_VALUE).toInt()
            buffer[i] = sample.coerceIn(Short.MIN_VALUE.toInt(), Short.MAX_VALUE.toInt()).toShort()
        }

        val track = AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_MEDIA)
                    .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                    .build()
            )
            .setAudioFormat(
                AudioFormat.Builder()
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setSampleRate(sampleRate)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                    .build()
            )
            .setBufferSizeInBytes(buffer.size * 2)
            .setTransferMode(AudioTrack.MODE_STATIC)
            .build()

        try {
            track.write(buffer, 0, buffer.size)
            track.play()
            Thread.sleep(durationMs.toLong() + 30L)
        } catch (_: Exception) {
                                                                     
        } finally {
            runCatching { track.stop() }
            runCatching { track.release() }
        }
    }
}
