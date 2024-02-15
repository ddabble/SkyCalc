const $horizontallyScrollingTables = $(".horizontally-scrolling-table-container .ui.head.stuck.table");

$(".message .close").on("click", function () {
    $(this)
        .closest(".message")
        .fadeOut();
});

setUpPopupTriggers();

$horizontallyScrollingTables.each(function () {
    const $table = $(this);
    const $tableHead = $table.find("thead");
    const tableElem = $table.getDOMElement();
    // Simulate the table head being sticky, as CSS doesn't currently support sticky elements inside containers with
    // `overflow` not set to `visible` (see https://github.com/w3c/csswg-drafts/issues/865)
    $(window).on("scroll", function () {
        const tableBoundingRect = tableElem.getBoundingClientRect();
        const topOffset = Math.max(-tableBoundingRect.top, 0);
        $tableHead.css("top", topOffset);
        // Set `z-index: initial` when the table head is not sticky-positioned,
        // to prevent other elements being hidden behind it
        // (e.g. dropdown menus, for which Fomantic-UI sets `z-index: 800`)
        $tableHead.css("z-index", topOffset <= 0 ? "initial" : "");
    });
});
