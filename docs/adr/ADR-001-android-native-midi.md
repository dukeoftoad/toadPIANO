# ADR-001: Native Android (Kotlin + Compose + `android.media.midi`) for Client Shell

- **Status:** Accepted (Phase 0 Baseline)
- **Date:** 2026-12-01
- **Context:** The system requires reliable USB/Bluetooth MIDI device discovery, low-latency note-on/note-off capture, an interactive multi-octave keyboard view, a responsive metronome, and offline-first practice on Android mobile devices.
- **Options Considered:**
  1. **Native Android (Kotlin + Jetpack Compose + `android.media.midi`):** Direct access to `MidiManager` and `AudioTrack`, zero bridge latency, standard Material 3 UI, and clean GitHub Actions APK builds.
  2. **Cross-Platform (Flutter / React Native):** Requires custom platform channels or third-party plugins for reliable Android MIDI callbacks, adding maintenance risk for a solo Android-only project.
  3. **Web PWA (`Web MIDI API`):** Fast prototyping, but inconsistent mobile browser MIDI support and background/audio lifecycle limitations on Android.
- **Decision:** Build the mobile client as a **native Android Kotlin + Jetpack Compose (Material 3)** app targeting Android mobile APKs (`minSdk = 26`). Include an on-screen virtual MIDI path so exercises and scoring can be tested even when a physical piano is disconnected.
- **Tradeoffs & Revisiting Triggers:** Android-only by design. Revisit adding Android NDK `AMidi` / Oboe C++ synthesis only if measured `AudioTrack` latency feels distracting during live practice.
