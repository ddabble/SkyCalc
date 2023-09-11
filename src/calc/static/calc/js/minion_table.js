$(".ui.form .checkbox.field .message").on("click", function () {
    // Prevents toggling the checkbox when clicking the (error) message, which could otherwise lead to confusing behavior,
    // like the checkbox being toggled when the user is just trying to hide the message by clicking the close icon
    // (Returning `false` should still not prevent clicking the close icon)
    return false;
});

setUpARIAAccordion($(".aria-accordion"));

const $horizontallyScrollingTable = $("#horizontally-scrolling-table-container table");
const $horizontallyScrollingTableHead = $horizontallyScrollingTable.find("thead");
// Simulate the table head being sticky, as CSS doesn't currently support sticky elements inside containers with
// `overflow` not set to `visible` (see https://github.com/w3c/csswg-drafts/issues/865)
$(window).on("scroll", function () {
    const tableBoundingRect = $horizontallyScrollingTable.getDOMElement().getBoundingClientRect();
    const topOffset = Math.max(-tableBoundingRect.top, 0);
    $horizontallyScrollingTableHead.css("top", topOffset);
    // Set `z-index: initial` when the table head is not sticky-positioned,
    // to prevent the form's dropdown menus being hidden behind the table head (as Fomantic-UI sets `z-index: 800`)
    $horizontallyScrollingTableHead.css("z-index", topOffset <= 0 ? "initial" : "");
});
