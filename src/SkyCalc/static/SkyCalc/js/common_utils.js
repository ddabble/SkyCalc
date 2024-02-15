/*
 * This file should only contain function definitions and global constants/variables.
 * Code that "actually does something" can be placed in `common_deferred_code.js .
 */

// TODO: add "Code based on <link>" to all functions below
const Direction = Object.freeze({
    // Keys are in the same order as the key codes for the arrow keys
    LEFT: Symbol("left"),
    UP: Symbol("up"),
    RIGHT: Symbol("right"),
    DOWN: Symbol("down"),
});

const ModifierKeyCheck = Object.freeze({
    ALT: keyboardEvent => keyboardEvent.altKey,
    CTRL: keyboardEvent => keyboardEvent.ctrlKey,
    SHIFT: keyboardEvent => keyboardEvent.shiftKey,
});

jQuery.fn.extend({
    /**
     * @returns {boolean} Whether `$other` has selected the same elements as `this`.
     */
    equals: function ($other) {
        // Code based on https://stackoverflow.com/a/3177083
        const $this = $(this);
        if (!$other || $other.length !== $this.length)
            return false;

        for (let i = 0; i < $this.length; i++) {
            if ($other[i] !== $this[i])
                return false;
        }
        return true;
    },
    exists: function () {
        return $(this).length > 0;
    },
    /**
     * @returns {HTMLElement}
     * @throws {Error} If the preceding selector does not contain exactly 1 element.
     *         _(If this behavior is not wanted, just use `[0]` instead of this function.)_
     */
    getDOMElement: function () {
        const $this = $(this);
        if ($this.length !== 1)
            throw new Error(
                `Expected the selector to contain 1 element, but instead got ${$this.length} elements: ${$this}`,
            );
        return $this[0];
    },
    /**
     * @returns {boolean} Whether the selected element has an attribute with the name `attrName`.
     *          If the attribute has an empty value (`""`), `true` will still be returned.
     */
    hasAttr: function (attrName) {
        return $(this).attr(attrName) !== undefined;
    },
    /**
     * @callback onAttrChangeCallback
     * @param {string} newAttrValue The newly set value of the attribute.
     * @param {string[]} newAttrValueArray Same as `newAttrValue`, but split by `" "` into an array.
     */
    /**
     * Calls the provided callback function when any of the selected elements' attributes named in `attributeFilter`
     * change.
     *
     * @param {string[]} attributeFilter An array of specific attribute names to be monitored.
     *        If `undefined`, all attributes are monitored.
     * @param {onAttrChangeCallback} callbackFunc
     * @returns {jQuery}
     */
    onAttrChange: function (attributeFilter, callbackFunc) {
        // Code based on https://stackoverflow.com/a/19401707
        return $(this).each((index, element) => {
            new MutationObserver(mutations => {
                mutations.forEach(mutation => {
                    const $element = $(element);
                    const newAttrValue = $element.attr(mutation.attributeName);
                    const newAttrValueArray = newAttrValue.split(" ");
                    // Bind `element`, so that `this` inside `callbackFunc` is set to it,
                    // like in other jQuery callback functions
                    return callbackFunc.bind(element)(newAttrValue, newAttrValueArray);
                });
            }).observe(element, {
                attributes: true,
                attributeFilter: attributeFilter,
            });
        });
    },
    /**
     * @callback onChildListChangeCallback
     * @param {MutationRecord[]} mutations
     */
    /**
     * Calls the provided callback function when the selected elements' child elements are added or removed.
     *
     * @param {boolean} subtree Whether _all_ sub-children of the selected elements should be monitored as well,
     *        or only the direct children.
     * @param {onChildListChangeCallback} callbackFunc
     * @returns {jQuery}
     */
    onChildListChange: function (subtree, callbackFunc) {
        return $(this).each((index, element) => {
            new MutationObserver(mutations => {
                // Bind `element`, so that `this` inside `callbackFunc` is set to it,
                // like in other jQuery callback functions
                return callbackFunc.bind(element)(mutations);
            }).observe(element, {
                subtree: subtree,
                childList: true, // Listen for changes to the element's list of child elements
            });
        });
    },
});

function clamp(min, num, max) {
    return Math.max(min, Math.min(num, max));
}

function chooseRandomElement(array) {
    const randomIndex = Math.floor(Math.random() * array.length);
    return array[randomIndex];
}

/**
 * Calls `callback` after the browser has done the next repaint (in graphics terms: after the next frame).
 * It won't necessarily be called at _the start_ of the next repaint, but sometime right after.
 *
 * _References: {@link https://stackoverflow.com/a/61281160} and {@link https://stackoverflow.com/a/61251154}._
 */
function afterNextRepaint(callback) {
    requestAnimationFrame(() => {
        setTimeout(() => {
            callback();
        });
    });
}

/**
 * @callback isHoldingModifierKeysCallback
 * @param {KeyboardEvent} keyboardEvent
 */
/**
 * @param {isHoldingModifierKeysCallback[]} modifierKeyChecks An array of 0 or more of the values of
 *        {@link ModifierKeyCheck}.
 * @param {KeyboardEvent} keyboardEvent
 */
function isHoldingModifierKeys(modifierKeyChecks, keyboardEvent) {
    for (const check of Object.values(ModifierKeyCheck)) {
        // If holding a modifier key and that key is not in `modifierKeyChecks`, or vice versa:
        if (check(keyboardEvent) !== modifierKeyChecks.includes(check))
            return false;
    }
    return true;
}

// This is called in `common_deferred_code.js`
function setUpPopupTriggers() {
    $(".popup-trigger").popup({
        hoverable: true,
        closable: false,
    });
}

/**
 * @param {jQuery} $element
 * @returns {any} The parsed JSON object from the first `<script>` tag found inside {@link $element}.
 */
function getJSONInFirstScriptInside($element) {
    const $JSONScript = $element.find("script").first();
    if (!$JSONScript.exists())
        return null;

    const $JSONText = $JSONScript.text().trim();
    return $JSONText ? JSON.parse($JSONText) : {};
}
