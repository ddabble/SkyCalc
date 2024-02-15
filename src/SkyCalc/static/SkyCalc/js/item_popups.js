const $itemPopupLinks = $(".item-popup-link");

let currentViewportSize;
let lastItemPopupClickedEvent;
let $currentlyOpenItemPopupLink = null;

function updateCurrentViewportSize() {
    // Can't simply assign `window.visualViewport` to a variable, since it would be by reference, not value,
    // and the viewport object might change size later
    currentViewportSize = {
        width: window.visualViewport.width,
        height: window.visualViewport.height,
    };
}

function fixPopupPositionIfOutsideViewport($popup, $itemPopupLink) {
    const popupBoundingRect = $popup.getDOMElement().getBoundingClientRect();
    const popupIsOutsideViewport = (
        popupBoundingRect.top < 0
        || popupBoundingRect.left < 0
        || popupBoundingRect.right > currentViewportSize.width
        || popupBoundingRect.bottom > currentViewportSize.height
    );
    if (!popupIsOutsideViewport)
        return;

    // This class sets some CSS properties that constrain the width and height of the popup - among other things
    $popup.addClass("unplaceable");

    // Place the popup as close to the clicked position as possible, prioritizing placing it so that
    // the middle of the left/right side of the popup touches the click position
    function setPosition() {
        const clickX = lastItemPopupClickedEvent.clientX;
        const itemLinkBoundingRect = $itemPopupLink.getDOMElement().getBoundingClientRect();
        const itemLinkCenterY = itemLinkBoundingRect.top + itemLinkBoundingRect.height / 2;
        const fontSize_px = parseFloat(getComputedStyle($popup.getDOMElement()).fontSize);
        const minMargin_px = fontSize_px;
        const maxLeftAndRight_px = currentViewportSize.width - popupBoundingRect.width - minMargin_px;
        const maxTopAndBottom_px = currentViewportSize.height - popupBoundingRect.height - minMargin_px;
        const popupPointerMinTopAndBottomMargin_px = fontSize_px;

        function setPopupPointerPosition(popupSide) {
            const minPointerY = minMargin_px + popupPointerMinTopAndBottomMargin_px;
            const maxPointerY = currentViewportSize.height - minMargin_px - popupPointerMinTopAndBottomMargin_px;
            if (itemLinkCenterY >= minPointerY && itemLinkCenterY <= maxPointerY) {
                const popupPointerTop = `${itemLinkCenterY - top_px}px`;
                $popup.css("--popup-pointer-top", popupPointerTop);
                $popup.css("--popup-pointer-visibility", "visible");
                // Set popup classes to be `${popupSide} center`
                const popupClassList = $popup.getDOMElement().classList;
                popupClassList.replace("left", popupSide);
                popupClassList.replace("right", popupSide);
                popupClassList.replace("top", "center");
                popupClassList.replace("bottom", "center");
            }
        }

        let top, right, bottom, left;
        right = bottom = left = "auto";
        // Try placing it so that it's vertically centered on the clicked position
        const idealTop_px = itemLinkCenterY - popupBoundingRect.height / 2;
        const top_px = clamp(minMargin_px, idealTop_px, maxTopAndBottom_px);
        top = `${top_px}px`;
        // Try placing it to the right of the click position if the click was on the left half of the viewport...
        if (clickX < currentViewportSize.width / 2) {
            const idealLeft_px = clickX + minMargin_px;
            const left_px = clamp(minMargin_px, idealLeft_px, maxLeftAndRight_px);
            left = `${left_px}px`;
            if (left_px === idealLeft_px)
                setPopupPointerPosition("right");
        }
        // ...otherwise to the left of the click position
        else {
            const clickXFromRight = currentViewportSize.width - clickX;
            const idealRight_px = clickXFromRight + minMargin_px;
            const right_px = clamp(minMargin_px, idealRight_px, maxLeftAndRight_px);
            right = `${right_px}px`;
            if (right_px === idealRight_px)
                setPopupPointerPosition("left");
        }
        $popup.css("inset", `${top} ${right} ${bottom} ${left}`);
    }

    setPosition();
}

/**
 * Undoes whatever changes {@link fixPopupPositionIfOutsideViewport} has potentially done.
 */
function undo_fixPopupPositionIfOutsideViewport($popup) {
    $popup.removeClass("unplaceable");
    $popup.css("inset", "");
    $popup.css("--popup-pointer-visibility", "");
    $popup.css("--popup-pointer-top", "");
}

const placeholderPopupContentsHTML = `
    <div class="placeholder-card item-popup-card ui inverted card">
        <div class="ui inverted placeholder">
            <div class="header">
                <div class="line"></div>
            </div>
            <div class="paragraph">
                ${`<div class="line"></div>`.repeat(6)}
            </div>
            <div class="paragraph">
                <div class="image header">
                    <div class="line"></div>
                    <div class="line"></div>
                </div>
            </div>
            <div class="paragraph">
                ${`<div class="line"></div>`.repeat(6)}
            </div>
            <div class="paragraph">
                ${`<div class="line"></div>`.repeat(4)}
            </div>
        </div>
    </div>
`;

$itemPopupLinks.popup({
    // This makes it possible to tab-focus the buttons inside the popup, and it also caches the server response
    inline: true,
    lastResort: true,
    on: "manual",
    maxSearchDepth: 100,
    onShow: function (module) {
        const $popup = $(this);
        const $itemPopupLink = $(module);
        $currentlyOpenItemPopupLink = $itemPopupLink;
        const itemURL = $itemPopupLink.data("url");

        const containsPlaceholder = $popup.find(".item-popup-card").is(".placeholder-card");
        if (!containsPlaceholder) {
            // Don't send an AJAX request to the server if the response has already been inserted into the DOM
            // (This is possible due to the `inline: true` setting)
            return;
        }
        $.ajax(itemURL, {
            success: function (data, textStatus, jqXHR) {
                $itemPopupLink.popup("change content", data);
                $itemPopupLink.popup("reposition");
                fixPopupPositionIfOutsideViewport($popup, $itemPopupLink);
            },
            error: function (jqXHR, textStatus, errorThrown) {
                const errorMessageHTML = `
                    <div class="placeholder-card item-popup-card ui inverted card">
                        <div class="ui inverted negative message">
                            <div class="header">
                                Unable to fetch item data
                            </div>
                            <p>Please try reopening this popup.</p>
                        </div>
                    </div>
                `;
                $itemPopupLink.popup("change content", errorMessageHTML);
                undo_fixPopupPositionIfOutsideViewport($popup);
                $itemPopupLink.popup("reposition");
            },
        });
    },
    onVisible: function (module) {
        const $popup = $(this);
        const $itemPopupLink = $(module);
        fixPopupPositionIfOutsideViewport($popup, $itemPopupLink);
    },
    onHide: function (module) {
        $currentlyOpenItemPopupLink = null;
    },
    onHidden: function (module) {
        const $popup = $(this);
        const $itemPopupLink = $(module);

        undo_fixPopupPositionIfOutsideViewport($popup);

        // If the popup contains an error message, replace it with the placeholder contents before hiding
        const containsErrorMessage = $popup.has(".ui.negative.message").exists();
        if (containsErrorMessage)
            $itemPopupLink.popup("change content", placeholderPopupContentsHTML);
    },
    // These will be inserted into the popup's `class` attribute - even if they're custom classes
    variation: "item-popup inverted fluid",
    html: placeholderPopupContentsHTML,
});
// Show popup when clicking an item link
$itemPopupLinks.on("click", function (event) {
    const $popup = $(this);

    lastItemPopupClickedEvent = event.originalEvent;
    // Update the viewport before showing the popup, since, in some cases, the popup might make the viewport
    // more "zoomed out" if it opens outside the right edge of the viewport (mainly happens on mobile)
    updateCurrentViewportSize();

    $popup.popup("show");
});
// Hide popups when focusing on elements outside of them
$(document).on("focusin", function (event) {
    if (!$currentlyOpenItemPopupLink)
        return;

    const $target = $(event.target);
    if (!$target.closest(".ui.popup").exists())
        $currentlyOpenItemPopupLink.popup("hide");
});
// Hide popups when pressing Escape
$(document).on("keydown", function (event) {
    if ($currentlyOpenItemPopupLink && event.code === "Escape")
        $currentlyOpenItemPopupLink.popup("hide");
});
