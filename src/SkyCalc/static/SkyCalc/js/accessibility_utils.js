/*
 * This file should only contain function definitions and global constants/variables.
 */

// TODO: add Code based on <link> to all functions below
jQuery.fn.extend({
    /**
     * Makes the `<a>` elements functional buttons.
     * _Consider changing the `<a>` elements into `<button>` elements instead!_
     *
     * @returns {jQuery}
     */
    buttonifyLinks: function () {
        return $(this).filter("a")
            // Ensures that each element is perceived as a button by assistive technology, instead of a link
            .attr("role", "button")
            // Ensures that it's possible to tab-focus each button, but not middle-click to open the link in a new tab
            .attr("href", "javascript:void(0);");
    },
});

/**
 * @callback onLastKeyboardFocusedElementChangeCallback
 * @param {jQuery|null} $newLastKeyboardFocusedElement
 */
/**
 * @callback additionalSaveConditionFunc
 * @param {jQuery} $newLastKeyboardFocusedElement
 * @returns {boolean}
 */
/**
 * Calls `callback` when the last keyboard-focused element should be saved (i.e. changed to a new element),
 * or should be reset (i.e. set to `null`).
 * The last keyboard-focused element can then be saved so that its focus can be restored if the focus is expected to be
 * blurred (lose focus) or temporarily changed.
 *
 * Whenever the user presses or releases a mouse button, or the focused element does not have the `:focus-visible`
 * pseudo-class (i.e. it's not being keyboard-focused), `callback` is called with `null` as argument to reset the saved
 * last keyboard-focused element, so that mouse-users don't potentially experience that the page unexpectedly scrolls
 * after restoring the focus.
 *
 * @param {onLastKeyboardFocusedElementChangeCallback} callback
 * @param {additionalSaveConditionFunc} additionalSaveConditionFunc If given, can provide additional save conditions
 *        that determine whether the last keyboard-focused element should be saved or not.
 */
function onLastKeyboardFocusedElementChange(callback, additionalSaveConditionFunc = null) {
    $("body").on("focus", ":tabbable", function (event) { // Do event delegation, in case elements are dynamically created or removed
        const $element = $(this);
        // All keyboard-focused elements are `:focus-visible`;
        // mouse-focusing certain elements (like text inputs) also makes them `:focus-visible`, however
        let $newLastKeyboardFocusedElement = $element.is(":focus-visible") ? $element : null;
        if (additionalSaveConditionFunc && $newLastKeyboardFocusedElement) {
            if (!additionalSaveConditionFunc($newLastKeyboardFocusedElement))
                $newLastKeyboardFocusedElement = null;
        }
        callback($newLastKeyboardFocusedElement);
        // Prevent the event from bubbling up, which could trigger this same event handler again for parent elements,
        event.stopPropagation();
    }).on("mousedown mouseup", function () {
        callback(null);
    });
}

/**
 * @callback tableSelectAllCallback
 * @param {jQuery} $table
 */
/**
 * Call this with Fomantic-UI tables that are intended to be keyboard-navigable.
 * This will affect the provided `$tables` having the `aria-table` class, making the header cells of any `sortable`
 * tables and the rows of any `selectable` tables keyboard-interactable.
 *
 * If a `selectable` table supports selecting more than one row, the attribute `aria-multiselectable="true"` must be set,
 * and `aria-selected` must be set to `"true"` on each selected row and `"false"` on each unselected one (see
 * {@link https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Attributes/aria-multiselectable|the docs on `aria-multiselectable`}).
 *
 * The `$tables` should have the `aria-label` or `aria-labelledby` attribute set to a proper description of each table.
 * If none of the attributes are set, a warning will be printed to the browser console.
 *
 * Lastly, the attribute `aria-readonly="true"` should be set if the user cannot change the values displayed in
 * the table (i.e. no input tags are being used).
 *
 * @example
 * setUpARIATable($(".aria-table.ui.table"), {
 *     selectAllCallback: ...,
 * });
 * @param {jQuery} $tables The `.aria-table.ui.table` elements to be made keyboard-navigable.
 * @param {Object} [settings]
 * @param {tableSelectAllCallback} [settings.selectAllCallback] A function that will be called when the user presses
 *        a key combination for selecting all rows.
 */
function setUpARIATable($tables, settings = {}) {
    const NUM_ROWS_TO_MOVE_ON_PAGE_UP_OR_DOWN = 10;
    const END_OF_TABLE = Symbol("end");

    $tables = $tables.filter(".aria-table.ui.table");
    if (!$tables.exists())
        return;

    const tableData = new WeakMap();
    const $sortableTableHeaderCells = $tables.filter(".sortable").find("thead th");
    const $selectableTables = $tables.filter(".selectable");
    const $selectableTableBodies = $selectableTables.find("tbody");

    let $lastKeyboardFocusedElementInsideTable = null;

    /**
     * @returns {boolean} Whether the table's `$lastVisibleRows` data was updated or not.
     */
    function updateLastVisibleRowsData($table) {
        const data = tableData.get($table.getDOMElement());
        const $currentlyVisibleRows = $table.find("tbody tr:visible");
        if (!data.$lastVisibleRows || !data.$lastVisibleRows.equals($currentlyVisibleRows)) {
            data.$lastVisibleRows = $currentlyVisibleRows;
            return true;
        }
        return false;
    }

    /**
     * @returns {boolean} Whether `$element` was clicked or not.
     */
    function clickIfPressingSelectionKey($element, event) {
        if (["Enter", "Space"].includes(event.code)
            // No modifier keys should be held
            && isHoldingModifierKeys([], event)
            // Only click if it's the same element and not a child of `$element`
            && event.target === $element.getDOMElement()) {
            $element.trigger("click");
            return true;
        }
        return false;
    }

    function setTabindexOfElementAndFocusableChildren($element, tabindexValue) {
        $element.add($element.find(":focusable"))
            .attr("tabindex", tabindexValue);
    }

    /**
     * @param {symbol} direction Only accepts {@link Direction.UP} or {@link Direction.DOWN}.
     * @param {jquery} $currentlySelectedRow
     * @param {number|symbol} numRows The number of rows to move focus up or down (depending on {@link direction}),
     *        or {@link END_OF_TABLE} to move focus all the way up or down.
     */
    function moveRowFocus(direction, $currentlySelectedRow, numRows = 1) {
        const prevAllOrNextAll = direction === Direction.UP ? "prevAll" : "nextAll";
        const rowSelector = numRows === END_OF_TABLE
            // Select all the previous/next rows...
            ? "tr"
            // Filter the previous/next n or fewer siblings (where n=`numRows`)...
            : `tr:lt(${numRows})`;
        // ...then select the last one
        // (`prevAll()` reverses the order the elements appear in the DOM, so calling `last()` will work as intended
        // for both `prevAll()` and `nextAll()`)
        const $rowToSelect = $currentlySelectedRow[prevAllOrNextAll](rowSelector).last();
        // If the row does for some reason not exist, give up
        if (!$rowToSelect.exists())
            return;

        setTabindexOfElementAndFocusableChildren($rowToSelect, 0);
        $rowToSelect.trigger("focus");
        setTabindexOfElementAndFocusableChildren($currentlySelectedRow, -1);
    }

    function resetTabindexOfRows($tableBody) {
        const $visibleRows = $tableBody.find("tr").filter(":visible");
        setTabindexOfElementAndFocusableChildren($visibleRows, -1);
        setTabindexOfElementAndFocusableChildren($visibleRows.first(), 0);
    }

    function possiblyChangedVisibleRowsCallback() {
        const $tableBodyOrRow = $(this); // This is either the table body or a row, depending on the callback context (see function usage below)
        const $tableBody = $tableBodyOrRow.closest("tbody");
        const $table = $tableBody.closest("table");
        // `$tableBodyOrRow` might have been removed from the DOM permanently (given that this function is called by
        // `onChildListChange()`), in which case `$tableBodyOrRow` (and its children) will evaluate that it exists,
        // but it (usually) won't have any parents
        if (!$table.exists())
            return;

        if (updateLastVisibleRowsData($table))
            resetTabindexOfRows($tableBody);

        // Regardless of whether the table's visible rows were changed, if the table changed in such a way that
        // the focus of an element inside the table was lost - which we can deduce from `activeElement` not being
        // tabbable - try to restore the focus (this can e.g. happen if the table rows were recreated, or if their
        // visibility was turned off and on again)
        if ($lastKeyboardFocusedElementInsideTable && !$(document.activeElement).is(":tabbable")) {
            const $refocusElement = $lastKeyboardFocusedElementInsideTable.is(":visible")
                ? $lastKeyboardFocusedElementInsideTable
                : $tableBody.find('tr[tabindex="0"]:visible').first();
            $refocusElement.trigger("focus");
        }
    }

    // Save the last keyboard-focused element, so that its focus can be restored in `possiblyChangedVisibleRowsCallback()`
    onLastKeyboardFocusedElementChange(function ($newLastKeyboardFocusedElement) {
        $lastKeyboardFocusedElementInsideTable = $newLastKeyboardFocusedElement;
    }, ($newLastKeyboardFocusedElement) => $selectableTableBodies.has($newLastKeyboardFocusedElement).exists());

    $tables
        .attr("role", "grid")
        .each(function () {
            const $table = $(this);
            if (!$table.hasAttr("aria-label") && !$table.hasAttr("aria-labelledby"))
                console.warn(
                    "It's highly recommended to set a proper 'aria-label' (or 'aria-labelledby') attribute"
                    + " on the table",
                    $table,
                );

            tableData.set($table.getDOMElement(), {
                $lastVisibleRows: null,
            });
            updateLastVisibleRowsData($table);
        });
    $sortableTableHeaderCells
        .attr("tabindex", 0)
        .each(function () {
            const $headerCell = $(this);
            const cellText = $headerCell.text().trim();
            const ariaLabel = `Click to sort by “${cellText}”`;
            $headerCell.attr("aria-label", ariaLabel);
        })
        .on("keydown", function (event) {
            const $headerCell = $(this);
            if (clickIfPressingSelectionKey($headerCell, event)) {
                // Prevent the default behavior of pressing the key (e.g. scrolling down when pressing Space)
                event.preventDefault();
            }
        });
    $selectableTableBodies.each(function () {
        const $tableBody = $(this);
        resetTabindexOfRows($tableBody);
    });

    $selectableTableBodies.onChildListChange(false, possiblyChangedVisibleRowsCallback);
    $selectableTableBodies.find("tr").onAttrChange(["class", "style"], possiblyChangedVisibleRowsCallback);
    // Do event delegation, as the table rows might be dynamically created and removed
    $selectableTableBodies.on("keydown", "tr", function (event) {
        const $row = $(this);
        const $table = $row.closest("table");

        const eventCode = event.code;
        const noModifierKeysAreHeld = isHoldingModifierKeys([], event);
        const ctrlIsHeld = isHoldingModifierKeys([ModifierKeyCheck.CTRL], event);
        // See the recommended keyboard interactions to implement:
        // https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Roles/grid_role#keyboard_interactions
        if (clickIfPressingSelectionKey($row, event)) {
            // Don't do anything, as `clickIfPressingSelectionKey()` has already clicked
        } else if (eventCode === "Home" && (noModifierKeysAreHeld || ctrlIsHeld))
            moveRowFocus(Direction.UP, $row, END_OF_TABLE);
        else if (eventCode === "End" && (noModifierKeysAreHeld || ctrlIsHeld))
            moveRowFocus(Direction.DOWN, $row, END_OF_TABLE);
        else if (eventCode === "KeyA" && ctrlIsHeld) {
            if (settings.selectAllCallback)
                settings.selectAllCallback($table);
            else
                return; // Return normally, without calling `event.preventDefault()`
        } else if (noModifierKeysAreHeld) {
            if (eventCode === "ArrowUp")
                moveRowFocus(Direction.UP, $row);
            else if (eventCode === "ArrowDown")
                moveRowFocus(Direction.DOWN, $row);
            else if (eventCode === "PageUp")
                moveRowFocus(Direction.UP, $row, NUM_ROWS_TO_MOVE_ON_PAGE_UP_OR_DOWN);
            else if (eventCode === "PageDown")
                moveRowFocus(Direction.DOWN, $row, NUM_ROWS_TO_MOVE_ON_PAGE_UP_OR_DOWN);
            else if (eventCode === "Home")
                moveRowFocus(Direction.UP, $row, END_OF_TABLE);
            else if (eventCode === "End")
                moveRowFocus(Direction.DOWN, $row, END_OF_TABLE);
            else
                return; // Return normally, without calling `event.preventDefault()`
        } else
            return; // Return normally, without calling `event.preventDefault()`
        // Prevent the default behavior of pressing the key (e.g. scrolling down when pressing Space)
        event.preventDefault();
    });
}
