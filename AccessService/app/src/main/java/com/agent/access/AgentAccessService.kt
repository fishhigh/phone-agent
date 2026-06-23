package com.agent.access

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Intent
import android.graphics.Path
import android.os.Build
import android.os.Bundle
import android.util.Log
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo

class AgentAccessService : AccessibilityService() {

    companion object {
        private const val TAG = "AgentAccessService"
        private const val NOTIFICATION_ID = 1001
        private const val CHANNEL_ID = "agent_access_foreground"

        @Volatile
        var instance: AgentAccessService? = null
    }

    override fun onCreate() {
        super.onCreate()
        instance = this
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
        createNotificationChannel()
        startForeground(NOTIFICATION_ID, buildNotification())
        AgentHttpServer.start(this)
        Log.i(TAG, "Service connected, HTTP server started")
    }

    override fun onDestroy() {
        super.onDestroy()
        instance = null
        AgentHttpServer.stop()
        Log.i(TAG, "Service destroyed")
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {}
    override fun onInterrupt() {}

    fun getScreenData(): ScreenData {
        val root = rootInActiveWindow
        if (root == null) return ScreenData(app = "unknown", activity = "", elements = emptyList())

        val parser = UiTreeParser()
        val elements = parser.parse(root)

        return ScreenData(
            app = root.packageName?.toString() ?: "unknown",
            activity = root.className?.toString() ?: "",
            elements = elements
        )
    }

    fun performClick(elementId: Int): ActionResult {
        val node = findElementById(elementId)
        if (node == null) return ActionResult(success = false, error = "Element $elementId not found")
        return try {
            node.performAction(AccessibilityNodeInfo.ACTION_CLICK)
            ActionResult(success = true)
        } catch (e: Exception) {
            ActionResult(success = false, error = e.message ?: "click failed")
        }
    }

    fun performType(text: String, elementId: Int?): ActionResult {
        val target = if (elementId != null) {
            findElementById(elementId)
        } else {
            rootInActiveWindow?.findFocus(AccessibilityNodeInfo.FOCUS_INPUT)
        }
        if (target == null) return ActionResult(success = false, error = "No editable element found")
        return try {
            target.performAction(AccessibilityNodeInfo.ACTION_FOCUS)
            val args = Bundle()
            args.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text)
            target.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)
            ActionResult(success = true)
        } catch (e: Exception) {
            ActionResult(success = false, error = e.message ?: "type failed")
        }
    }

    fun performSwipe(startX: Float, startY: Float, endX: Float, endY: Float, duration: Long = 300): ActionResult {
        val path = Path().apply {
            moveTo(startX, startY)
            lineTo(endX, endY)
        }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, duration))
            .build()
        val dispatched = dispatchGesture(gesture, null, null)
        return if (dispatched) ActionResult(success = true)
        else ActionResult(success = false, error = "Gesture dispatch failed")
    }

    fun performKey(key: String): ActionResult {
        val action = when (key.lowercase()) {
            "back" -> GLOBAL_ACTION_BACK
            "home" -> GLOBAL_ACTION_HOME
            "recents" -> GLOBAL_ACTION_RECENTS
            "notifications" -> GLOBAL_ACTION_NOTIFICATIONS
            "quick_settings" -> GLOBAL_ACTION_QUICK_SETTINGS
            "power_dialog" -> GLOBAL_ACTION_POWER_DIALOG
            "lock_screen" -> GLOBAL_ACTION_LOCK_SCREEN
            "take_screenshot" -> GLOBAL_ACTION_TAKE_SCREENSHOT
            else -> return ActionResult(success = false, error = "Unknown key: $key")
        }
        return try {
            performGlobalAction(action)
            ActionResult(success = true)
        } catch (e: Exception) {
            ActionResult(success = false, error = e.message ?: "key failed")
        }
    }

    private fun findElementById(targetId: Int): AccessibilityNodeInfo? {
        val root = rootInActiveWindow ?: return null
        val result = findNodeWithId(root, 0, targetId)
        return result.second
    }

    private fun findNodeWithId(node: AccessibilityNodeInfo, startId: Int, targetId: Int): Pair<Int, AccessibilityNodeInfo?> {
        var id = startId
        if (UiTreeParser.matchesFilter(node)) {
            if (id == targetId) return id to node
            id++
        }
        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            val (nextId, found) = findNodeWithId(child, id, targetId)
            if (found != null) return nextId to found
            id = nextId
        }
        return id to null
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "Agent 无障碍服务",
                NotificationManager.IMPORTANCE_LOW
            ).apply { description = "AccessService Agent 保活通知" }
            val manager = getSystemService(NotificationManager::class.java)
            manager.createNotificationChannel(channel)
        }
    }

    private fun buildNotification(): Notification {
        val intent = Intent(this, MainActivity::class.java)
        val pendingIntent = PendingIntent.getActivity(this, 0, intent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, CHANNEL_ID)
                .setContentTitle("Agent 无障碍服务")
                .setContentText("运行中 · localhost:8765")
                .setSmallIcon(android.R.drawable.ic_menu_manage)
                .setContentIntent(pendingIntent)
                .setOngoing(true)
                .build()
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
                .setContentTitle("Agent 无障碍服务")
                .setContentText("运行中 · localhost:8765")
                .setSmallIcon(android.R.drawable.ic_menu_manage)
                .setContentIntent(pendingIntent)
                .setOngoing(true)
                .build()
        }
    }
}

data class ScreenData(
    val app: String,
    val activity: String,
    val elements: List<UiElement>
)

data class ActionResult(
    val success: Boolean,
    val error: String = ""
)
