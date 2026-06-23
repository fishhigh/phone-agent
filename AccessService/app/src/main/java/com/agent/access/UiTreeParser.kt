package com.agent.access

import android.graphics.Rect
import android.view.accessibility.AccessibilityNodeInfo

data class UiElement(
    val id: Int,
    val type: String,
    val text: String = "",
    val hint: String = "",
    val desc: String = "",
    val bounds: List<Int>,
    val clickable: Boolean = false,
    val editable: Boolean = false,
    val scrollable: Boolean = false,
    val checked: Boolean = false,
    val focused: Boolean = false
)

class UiTreeParser {

    private var nextId = 0
    private var count = 0
    private val maxElements = 80

    fun parse(root: AccessibilityNodeInfo?): List<UiElement> {
        if (root == null) return emptyList()
        nextId = 0
        count = 0
        val elements = mutableListOf<UiElement>()
        traverse(root, elements, 0)
        root.recycle()
        return elements
    }

    private fun traverse(node: AccessibilityNodeInfo, elements: MutableList<UiElement>, depth: Int) {
        if (count >= maxElements) return
        if (depth > 30) return

        if (matchesFilter(node)) {
            val bounds = Rect()
            node.getBoundsInScreen(bounds)
            if (bounds.left >= 0 || bounds.top >= 0) {
                elements.add(UiElement(
                    id = nextId++,
                    type = node.className?.toString()?.substringAfterLast(".") ?: "View",
                    text = node.text?.toString()?.trim()?.take(100) ?: "",
                    hint = node.hintText?.toString()?.trim()?.take(60) ?: "",
                    desc = node.contentDescription?.toString()?.trim()?.take(100) ?: "",
                    bounds = listOf(bounds.left, bounds.top, bounds.right, bounds.bottom),
                    clickable = node.isClickable,
                    editable = node.isEditable,
                    scrollable = node.isScrollable,
                    checked = node.isChecked,
                    focused = node.isFocused
                ))
                count++
            }
        }

        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            traverse(child, elements, depth + 1)
        }
    }

    companion object {
        fun matchesFilter(node: AccessibilityNodeInfo): Boolean {
            return node.isClickable || node.isEditable || node.isScrollable ||
                node.isCheckable || node.isFocusable ||
                !node.text.isNullOrBlank() ||
                !node.contentDescription.isNullOrBlank() ||
                !node.hintText.isNullOrBlank()
        }
    }
}
