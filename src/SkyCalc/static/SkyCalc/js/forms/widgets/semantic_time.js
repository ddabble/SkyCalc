// Code based on
// https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/web/static/web/js/forms/widgets/semantic_time.js
$(".semantic-time-widget.ui.calendar").each(function () {
    const $calendar = $(this);
    const settings = getJSONInFirstScriptInside($calendar.next(".semantic-time-widget-json")) || {};
    $calendar.calendar({
        type: "time",
        ...settings,
    });
});
