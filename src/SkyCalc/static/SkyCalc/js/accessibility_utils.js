/*
 * This file should only contain function definitions and global constants/variables.
 */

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
 * This is mainly for disabling keyboard-focusing inside `$element`, e.g. when hiding a dropdown menu or closing
 * an accordion.
 *
 * This prevents potential confusion when quickly tabbing (forward) after hiding/closing `$element` -- which would have
 * focused on the first focusable element inside `$element`, and which would momentarily be followed by the browser
 * clearing the focus when the hiding/closing animation is finished (which usually sets `display: none`,
 * thereby clearing the focus).
 *
 * @param {jQuery} $element The jQuery element to make inert.
 * @param {boolean} inert If `true`, sets the `inert` attribute. If `false`, removes it.
 */
function makeInert($element, inert) {
    // Passing `null` is the same as calling `removeAttr()`
    $element.attr("inert", inert ? "" : null);
}

/**
 * Call this with Fomantic-UI accordions in much the same way as you would initialize them with Fomantic-UI's
 * `accordion()` method, but with settings passed as the `fomanticSettings` property of an object -- see the example
 * below.
 * This will initialize the provided `$accordions` having the `aria-accordion` class and a title that is an `<a>` tag
 * (instead of a `<div>` tag, like normally), making them focusable, as well as properly use the `aria-controls` and
 * `aria-expanded` attributes.
 *
 * _Note that a custom `id` will be set for each accordion `.content` element -- if one is not already set._
 *
 * @example
 * setUpARIAAccordion($(".aria-accordion.ui.accordion"), {
 *     fomanticSettings: {
 *         ...,
 *     },
 * });
 * @param {jQuery} $accordions The `.aria-accordion.ui.accordion` elements to be initialized.
 * @param {Object} [settings]
 * @param {Object} [settings.fomanticSettings] Settings passed to `accordion()`;
 *        see {@link https://fomantic-ui.com/modules/accordion.html#/settings}.
 */
function setUpARIAAccordion($accordions, settings = {}) {
    $accordions = $accordions.filter(".aria-accordion.ui.accordion");
    // Omit the `ui` class, as accordions that are nested inside others usually don't have that class
    const $childAccordions = $accordions.find(".aria-accordion.accordion");

    if (!$accordions.exists())
        return;

    $accordions.accordion(settings.fomanticSettings);
    $accordions.add($childAccordions).find("> a.title")
        .buttonifyLinks()
        .each(function () {
            const $title = $(this);
            const $content = $title.next(".content");
            const contentID = $content.uniqueId().attr("id");
            $title.attr("aria-controls", contentID);
            $title.attr("aria-expanded", String($title.hasClass("active")));
        })
        .onAttrChange(["class"], function (newTitleClassValue, newTitleClassArray) {
            const $title = $(this);
            const $content = $title.next(".content");
            const isOpening = newTitleClassArray.includes("active");
            $title.attr("aria-expanded", String(isOpening));
            makeInert($content, !isOpening);
        });
}
