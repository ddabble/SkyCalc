/* These variables must be defined when linking this script */
// noinspection ES6ConvertVarToLetConst
var logoNumPixelCols;
// noinspection ES6ConvertVarToLetConst
var logoNumPixelRows;

const LOGO_COLORS_ANIMATION_NAME = "animate-logo-colors";
const LOGO_PIXEL_GAPS_ANIMATION_NAME = "animate-logo-pixel-gaps";

const $logoPixelGrid = $(".SkyCalc-pixel-logo .pixel-grid");

setUpARIAAccordion($(".calculator-accordion.aria-accordion"), {
    fomanticSettings: {
        exclusive: false,
    },
});

const childIndexOfTopRightPixel = logoNumPixelCols;
const childIndexOfBottomLeftPixel = logoNumPixelCols * (logoNumPixelRows - 1) + 1;
$logoPixelGrid.find(`.pixel:nth-child(${childIndexOfTopRightPixel})`).on("animationiteration", function (event) {
    if (event.originalEvent.animationName === LOGO_COLORS_ANIMATION_NAME)
        $logoPixelGrid.addClass(`${LOGO_COLORS_ANIMATION_NAME}-completed`);
});
$logoPixelGrid.find(`.pixel:nth-child(${childIndexOfBottomLeftPixel})`).on("animationend", function (event) {
    if (event.originalEvent.animationName === LOGO_PIXEL_GAPS_ANIMATION_NAME)
        $logoPixelGrid.addClass(`${LOGO_PIXEL_GAPS_ANIMATION_NAME}-completed`);
});
