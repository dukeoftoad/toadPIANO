package com.pianointelligence.app.midi

import android.content.Context
import android.media.midi.MidiDevice
import android.media.midi.MidiDeviceInfo
import android.media.midi.MidiManager
import android.media.midi.MidiOutputPort
import android.media.midi.MidiReceiver
import android.os.Handler
import android.os.Looper
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow

data class MidiNoteEvent(
    val timestampMs: Long,
    val midiNote: Int,
    val velocity: Int,
    val channel: Int = 0,
    val isNoteOn: Boolean
) {
    val noteName: String
        get() {
            val names = arrayOf("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
            val octave = (midiNote / 12) - 1
            return "${names[midiNote % 12]}$octave"
        }
}

data class MidiConnectionState(
    val connectedDeviceName: String? = null,
    val isHardwareConnected: Boolean = false,
    val statusText: String = "Virtual Keyboard (No USB/BLE MIDI detected)"
)

/**
 * Phase 2: Native Android MIDI Controller using android.media.midi.MidiManager.
 * Automatically discovers hot-plugged USB/BLE MIDI pianos, parses Note On/Off events,
 * and exposes an identical virtual input path for touch keyboard practice.
 */
class AndroidMidiController(context: Context) {
    private val midiManager: MidiManager? =
        context.getSystemService(Context.MIDI_SERVICE) as? MidiManager
    private val mainHandler = Handler(Looper.getMainLooper())

    private var openDevice: MidiDevice? = null
    private var openOutputPort: MidiOutputPort? = null

    private val _connectionState = MutableStateFlow(MidiConnectionState())
    val connectionState: StateFlow<MidiConnectionState> = _connectionState.asStateFlow()

    private val _events = MutableSharedFlow<MidiNoteEvent>(extraBufferCapacity = 128)
    val events: SharedFlow<MidiNoteEvent> = _events.asSharedFlow()

    private val receiver = object : MidiReceiver() {
        override fun onSend(msg: ByteArray, offset: Int, count: Int, timestamp: Long) {
            var idx = offset
            val end = offset + count
            while (idx + 2 < end) {
                val status = msg[idx].toInt() and 0xFF
                val command = status and 0xF0
                val channel = status and 0x0F
                if (command == 0x90 || command == 0x80) {
                    val note = msg[idx + 1].toInt() and 0x7F
                    val velocity = msg[idx + 2].toInt() and 0x7F
                    val isNoteOn = (command == 0x90) && velocity > 0
                    _events.tryEmit(
                        MidiNoteEvent(
                            timestampMs = System.currentTimeMillis(),
                            midiNote = note,
                            velocity = velocity,
                            channel = channel,
                            isNoteOn = isNoteOn
                        )
                    )
                    idx += 3
                } else {
                    idx += 1
                }
            }
        }
    }

    private val deviceCallback = object : MidiManager.DeviceCallback() {
        override fun onDeviceAdded(device: MidiDeviceInfo) {
            if (device.outputPortCount > 0 && openDevice == null) {
                connectToDevice(device)
            }
        }

        override fun onDeviceRemoved(device: MidiDeviceInfo) {
            if (openDevice?.info?.id == device.id) {
                disconnectHardware()
            }
        }
    }

    fun startDiscovery() {
        val manager = midiManager ?: return
        manager.registerDeviceCallback(deviceCallback, mainHandler)
        @Suppress("DEPRECATION")
        val existing = manager.devices
        val candidate = existing.firstOrNull { it.outputPortCount > 0 }
        if (candidate != null) {
            connectToDevice(candidate)
        }
    }

    private fun connectToDevice(info: MidiDeviceInfo) {
        val name = info.properties.getString(MidiDeviceInfo.PROPERTY_NAME) ?: "MIDI Piano"
        midiManager?.openDevice(info, { device ->
            if (device != null && info.outputPortCount > 0) {
                openDevice = device
                openOutputPort = device.openOutputPort(0)?.also { port ->
                    port.connect(receiver)
                }
                _connectionState.value = MidiConnectionState(
                    connectedDeviceName = name,
                    isHardwareConnected = true,
                    statusText = "Connected: $name"
                )
            }
        }, mainHandler)
    }

    fun emitVirtualNote(midiNote: Int, isNoteOn: Boolean, velocity: Int = 88) {
        _events.tryEmit(
            MidiNoteEvent(
                timestampMs = System.currentTimeMillis(),
                midiNote = midiNote,
                velocity = if (isNoteOn) velocity else 0,
                channel = 0,
                isNoteOn = isNoteOn
            )
        )
    }

    private fun disconnectHardware() {
        runCatching { openOutputPort?.disconnect(receiver) }
        runCatching { openOutputPort?.close() }
        runCatching { openDevice?.close() }
        openOutputPort = null
        openDevice = null
        _connectionState.value = MidiConnectionState()
    }

    fun release() {
        midiManager?.unregisterDeviceCallback(deviceCallback)
        disconnectHardware()
    }
}
