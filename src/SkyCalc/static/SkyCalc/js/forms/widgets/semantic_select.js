// Code based on
// https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/web/static/web/js/forms/widgets/semantic_select.js
$(".semantic-select-widget.ui.dropdown").each(function () {
    const $dropdown = $(this);
    const settings = getJSONInFirstScriptInside($dropdown.next(".semantic-select-widget-json")) || {};
    $dropdown.dropdown(settings);
});
