package com.pianointelligence.app.data.remote

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.SocketTimeoutException
import java.net.URL

data class AiStatus(
    val ok: Boolean,
    val configured: Boolean,
    val toolCount: Int,
    val summary: String
)

data class AiChatReply(
    val text: String,
    val runId: String?,
    val latencyMs: Long
)

data class AiSearchHit(
    val name: String,
    val url: String,
    val snippet: String
)

data class AiAudio(
    val audioBase64: String,
    val contentType: String
)

data class AiImage(
    val imageBase64: String
)

data class AiAgentStep(
    val step: Int,
    val tool: String,
    val ok: Boolean
)

data class AiAgentRun(
    val goal: String,
    val final: String,
    val steps: List<AiAgentStep>
)

   
                                                       
  
                                                                            
                                                                            
                                                                             
                                                                  
                                                    
   
class AiToolsClient(
    private val baseUrl: String = "http://10.0.2.2:8000/api/v1/ai",
    private val timeoutMs: Int = 20_000
) {

    suspend fun status(): AiStatus? = withContext(Dispatchers.IO) {
        runCatching {
            val json = get("$baseUrl/tools") ?: return@runCatching null
            val configured = json.optBoolean("gateway_configured", false)
            val tools = json.optJSONArray("tools")
            AiStatus(
                ok = true,
                configured = configured,
                toolCount = tools?.length() ?: 0,
                summary = when {
                    configured -> "Z.ai online — ${tools?.length() ?: 0} skills (chat, vision, tts, search, agent…)"
                    else -> "Z.ai gateway reachable but key not configured — see docs/zai-token-qa.md"
                }
            )
        }.getOrNull()
    }

    suspend fun chat(question: String, system: String? = null, learnerId: String? = null): AiChatReply? =
        withContext(Dispatchers.IO) {
            runCatching {
                val payload = JSONObject()
                    .put("messages", JSONArray().put(JSONObject().put("role", "user").put("content", question)))
                system?.let { payload.put("system", it) }
                learnerId?.let { payload.put("learner_id", it) }
                val json = post("$baseUrl/chat", payload) ?: return@runCatching null
                AiChatReply(
                    text = json.getJSONObject("data").optString("text"),
                    runId = json.optString("run_id"),
                    latencyMs = json.optLong("latency_ms", 0)
                )
            }.getOrNull()
        }

    suspend fun tts(text: String, voice: String = "tongtong", speed: Double = 1.0): AiAudio? =
        withContext(Dispatchers.IO) {
            runCatching {
                val payload = JSONObject()
                    .put("text", text.take(1024))
                    .put("voice", voice)
                    .put("speed", speed)
                    .put("format", "wav")
                val json = post("$baseUrl/tts", payload) ?: return@runCatching null
                val data = json.getJSONObject("data")
                AiAudio(
                    audioBase64 = data.optString("audio_base64"),
                    contentType = data.optString("content_type", "audio/wav")
                )
            }.getOrNull()
        }

    suspend fun generateImage(prompt: String, size: String? = null): AiImage? =
        withContext(Dispatchers.IO) {
            runCatching {
                val payload = JSONObject().put("prompt", prompt)
                size?.let { payload.put("size", it) }
                val json = post("$baseUrl/image", payload) ?: return@runCatching null
                AiImage(imageBase64 = json.getJSONObject("data").optString("image_base64"))
            }.getOrNull()
        }

    suspend fun webSearch(query: String, num: Int = 5): List<AiSearchHit> = withContext(Dispatchers.IO) {
        runCatching {
            val payload = JSONObject().put("query", query).put("num", num)
            val json = post("$baseUrl/search", payload) ?: return@withContext emptyList()
            val results = json.getJSONObject("data").optJSONArray("results") ?: JSONArray()
            (0 until results.length()).mapNotNull { i ->
                val item = results.optJSONObject(i) ?: return@mapNotNull null
                AiSearchHit(
                    name = item.optString("name"),
                    url = item.optString("url"),
                    snippet = item.optString("snippet")
                )
            }
        }.getOrDefault(emptyList())
    }

    suspend fun runAgent(goal: String, maxSteps: Int = 6, learnerId: String? = null): AiAgentRun? =
        withContext(Dispatchers.IO) {
            runCatching {
                val payload = JSONObject().put("goal", goal).put("max_steps", maxSteps)
                learnerId?.let { payload.put("learner_id", it) }
                val json = post("$baseUrl/agent", payload, timeoutOverrideMs = 120_000) ?: return@runCatching null
                val data = json.getJSONObject("data")
                val stepsJson = data.optJSONArray("steps") ?: JSONArray()
                AiAgentRun(
                    goal = data.optString("goal", goal),
                    final = data.optString("final"),
                    steps = (0 until stepsJson.length()).mapNotNull { i ->
                        val s = stepsJson.optJSONObject(i) ?: return@mapNotNull null
                        AiAgentStep(step = s.optInt("step"), tool = s.optString("tool"), ok = s.optBoolean("ok"))
                    }
                )
            }.getOrNull()
        }

                                                                          

    private fun get(url: String): JSONObject? {
        val conn = URL(url).openConnection() as HttpURLConnection
        return try {
            conn.connectTimeout = timeoutMs
            conn.readTimeout = timeoutMs
            conn.requestMethod = "GET"
            if (conn.responseCode in 200..299) {
                JSONObject(conn.inputStream.bufferedReader().use { it.readText() })
            } else null
        } finally {
            conn.disconnect()
        }
    }

    private fun post(url: String, payload: JSONObject, timeoutOverrideMs: Int? = null): JSONObject? {
        val conn = URL(url).openConnection() as HttpURLConnection
        return try {
            conn.connectTimeout = timeoutMs
            conn.readTimeout = timeoutOverrideMs ?: timeoutMs
            conn.requestMethod = "POST"
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/json")
            conn.outputStream.use { it.write(payload.toString().toByteArray(Charsets.UTF_8)) }
            if (conn.responseCode in 200..299) {
                JSONObject(conn.inputStream.bufferedReader().use { it.readText() })
            } else null
        } finally {
            conn.disconnect()
        }
    }

    companion object {
        fun offlineSummary(error: SocketTimeoutException? = null): String =
            "Z.ai tools offline — app remains fully functional on-device intelligence"
    }
}
