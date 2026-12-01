package com.pianointelligence.app.data.remote

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.ConnectException
import java.net.HttpURLConnection
import java.net.SocketTimeoutException
import java.net.URL

data class BackendHealth(
    val ok: Boolean,
    val appVersion: String?,
    val summary: String
)

/**
 * Phase 1: Thin client for the optional local FastAPI intelligence backend
 * (`backend/`, default http://10.0.2.2:8000 from the Android emulator).
 *
 * The app is fully offline-first: when the backend is unreachable, every
 * feature keeps working through the on-device intelligence engine, and the
 * UI simply reports offline mode. Uses HttpURLConnection + org.json so the
 * app carries zero extra HTTP/JSON dependencies.
 */
class BackendApiClient(
    private val baseUrl: String = "http://10.0.2.2:8000/api/v1",
    private val timeoutMs: Int = 2_500
) {

    suspend fun checkHealth(): BackendHealth = withContext(Dispatchers.IO) {
        runCatching {
            val conn = URL("$baseUrl/health").openConnection() as HttpURLConnection
            conn.connectTimeout = timeoutMs
            conn.readTimeout = timeoutMs
            conn.requestMethod = "GET"
            try {
                if (conn.responseCode in 200..299) {
                    val body = conn.inputStream.bufferedReader().use { it.readText() }
                    val json = JSONObject(body)
                    val status = json.optString("status")
                    val version = json.optString("app_version").ifEmpty { "1.0.0" }
                    val database = json.optString("database").ifEmpty { "sqlite" }
                    BackendHealth(
                        ok = status == "ok",
                        appVersion = version,
                        summary = if (status == "ok") {
                            "Backend v$version connected ($database)"
                        } else {
                            "Backend responded with status '$status' — on-device intelligence active"
                        }
                    )
                } else {
                    BackendHealth(
                        ok = false,
                        appVersion = null,
                        summary = "Backend responded HTTP ${conn.responseCode} — on-device intelligence active"
                    )
                }
            } finally {
                conn.disconnect()
            }
        }.getOrElse { throwable ->
            BackendHealth(
                ok = false,
                appVersion = null,
                summary = when (throwable) {
                    is SocketTimeoutException, is ConnectException ->
                        "Offline mode — on-device intelligence active (no backend at $baseUrl)"
                    else ->
                        "Offline mode — on-device intelligence active (${throwable.javaClass.simpleName})"
                }
            )
        }
    }
}
