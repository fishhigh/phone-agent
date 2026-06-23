package com.agent.access

import android.util.Log
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.io.InputStreamReader
import java.io.OutputStream
import java.net.ServerSocket
import java.net.Socket
import java.nio.charset.StandardCharsets

object AgentHttpServer {

    private const val TAG = "AgentHttpServer"
    private const val PORT = 8765
    private var serverThread: Thread? = null
    private var running = false

    fun start(service: AgentAccessService) {
        if (running) return
        running = true
        serverThread = Thread {
            try {
                val serverSocket = ServerSocket(PORT, 5, java.net.InetAddress.getByName("127.0.0.1"))
                Log.i(TAG, "HTTP server started on 127.0.0.1:$PORT")
                while (running) {
                    try {
                        val client = serverSocket.accept()
                        Thread { handleClient(client, service) }.start()
                    } catch (e: Exception) {
                        if (running) Log.e(TAG, "Accept error: ${e.message}")
                    }
                }
                serverSocket.close()
            } catch (e: Exception) {
                Log.e(TAG, "Failed to start HTTP server: ${e.message}")
            }
        }.apply {
            name = "AgentHttpServer"
            isDaemon = true
            start()
        }
    }

    fun stop() {
        running = false
        Log.i(TAG, "HTTP server stopping")
    }

    private fun handleClient(client: Socket, service: AgentAccessService) {
        try {
            client.soTimeout = 5000
            val input = client.getInputStream()
            val output = client.getOutputStream()

            // Parse HTTP request
            val reader = BufferedReader(InputStreamReader(input, StandardCharsets.UTF_8))
            val requestLine = reader.readLine() ?: return
            val parts = requestLine.split(" ")
            if (parts.size < 2) return
            val method = parts[0]
            val path = parts[1]

            // Read headers to find Content-Length
            var contentLength = 0
            while (true) {
                val line = reader.readLine() ?: break
                if (line.isEmpty()) break
                if (line.startsWith("Content-Length:", ignoreCase = true)) {
                    contentLength = line.substringAfter(":").trim().toIntOrNull() ?: 0
                }
            }

            // Read body
            var body = ""
            if (contentLength > 0) {
                val bodyChars = CharArray(contentLength)
                reader.read(bodyChars, 0, contentLength)
                body = String(bodyChars)
            }

            // Route
            val (code, responseJson) = when {
                path == "/status" -> handleStatus(service)
                path == "/screen" -> handleScreen(service)
                path == "/click" && method == "POST" -> handleClick(service, body)
                path == "/type" && method == "POST" -> handleType(service, body)
                path == "/swipe" && method == "POST" -> handleSwipe(service, body)
                path == "/key" && method == "POST" -> handleKey(service, body)
                else -> 404 to """{"error":"not found"}"""
            }

            val responseBytes = responseJson.toByteArray(StandardCharsets.UTF_8)
            val headers = buildString {
                append("HTTP/1.1 $code ${if (code == 200) "OK" else "Bad Request"}\r\n")
                append("Content-Type: application/json; charset=utf-8\r\n")
                append("Content-Length: ${responseBytes.size}\r\n")
                append("Connection: close\r\n")
                append("\r\n")
            }
            output.write(headers.toByteArray(StandardCharsets.UTF_8))
            output.write(responseBytes)
            output.flush()
        } catch (e: Exception) {
            Log.e(TAG, "Handle client error: ${e.message}")
        } finally {
            try { client.close() } catch (_: Exception) {}
        }
    }

    private fun handleStatus(service: AgentAccessService): Pair<Int, String> {
        val screen = service.getScreenData()
        val json = JSONObject().apply {
            put("ok", true)
            put("app", screen.app)
            put("activity", screen.activity)
        }
        return 200 to json.toString()
    }

    private fun handleScreen(service: AgentAccessService): Pair<Int, String> {
        val screen = service.getScreenData()
        val json = JSONObject().apply {
            put("app", screen.app)
            put("activity", screen.activity)
            put("elements", JSONArray().apply {
                for (el in screen.elements) {
                    put(JSONObject().apply {
                        put("id", el.id)
                        put("type", el.type)
                        if (el.text.isNotEmpty()) put("text", el.text)
                        if (el.hint.isNotEmpty()) put("hint", el.hint)
                        if (el.desc.isNotEmpty()) put("desc", el.desc)
                        put("bounds", JSONArray(el.bounds))
                        if (el.clickable) put("clickable", true)
                        if (el.editable) put("editable", true)
                        if (el.scrollable) put("scrollable", true)
                        if (el.checked) put("checked", true)
                        if (el.focused) put("focused", true)
                    })
                }
            })
        }
        return 200 to json.toString()
    }

    private fun handleClick(service: AgentAccessService, body: String): Pair<Int, String> {
        val req = JSONObject(body)
        val id = req.getInt("id")
        val result = service.performClick(id)
        val json = JSONObject().apply {
            put("success", result.success)
            if (!result.success) put("error", result.error)
        }
        return (if (result.success) 200 else 400) to json.toString()
    }

    private fun handleType(service: AgentAccessService, body: String): Pair<Int, String> {
        val req = JSONObject(body)
        val text = req.getString("text")
        val id: Int? = if (req.has("id")) req.getInt("id") else null
        val result = service.performType(text, id)
        val json = JSONObject().apply {
            put("success", result.success)
            if (!result.success) put("error", result.error)
        }
        return (if (result.success) 200 else 400) to json.toString()
    }

    private fun handleSwipe(service: AgentAccessService, body: String): Pair<Int, String> {
        val req = JSONObject(body)
        val startX = req.getDouble("start_x").toFloat()
        val startY = req.getDouble("start_y").toFloat()
        val endX = req.getDouble("end_x").toFloat()
        val endY = req.getDouble("end_y").toFloat()
        val duration = req.optLong("duration", 300)
        val result = service.performSwipe(startX, startY, endX, endY, duration)
        val json = JSONObject().apply {
            put("success", result.success)
            if (!result.success) put("error", result.error)
        }
        return (if (result.success) 200 else 400) to json.toString()
    }

    private fun handleKey(service: AgentAccessService, body: String): Pair<Int, String> {
        val req = JSONObject(body)
        val key = req.getString("key")
        val result = service.performKey(key)
        val json = JSONObject().apply {
            put("success", result.success)
            if (!result.success) put("error", result.error)
        }
        return (if (result.success) 200 else 400) to json.toString()
    }
}
