// Code based on
// https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/web/static/web/js/forms/widgets/semantic_date.js
$(".semantic-date-widget.ui.calendar").each(function () {
    const $calendar = $(this);
    const settings = getJSONInFirstScriptInside($calendar.next(".semantic-date-widget-json"));

    const calendarSettings = settings.calendarSettings;
    if (settings.startCalendarName)
        calendarSettings.startCalendar = $(`#id_${settings.startCalendarName}`).closest(".ui.calendar");
    if (settings.endCalendarName)
        calendarSettings.endCalendar = $(`#id_${settings.endCalendarName}`).closest(".ui.calendar");

    calendarSettings.minDate = calendarSettings.minDate ? new Date(calendarSettings.minDate) : null;
    calendarSettings.maxDate = calendarSettings.maxDate ? new Date(calendarSettings.maxDate) : null;

    $calendar.calendar({
        firstDayOfWeek: 1,
        monthFirst: false,
        text: {
            weekNo: "Week",
        },
        ...calendarSettings,
    });
});
