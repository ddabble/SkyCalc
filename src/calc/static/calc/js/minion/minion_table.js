$(".ui.form .checkbox.field .message").on("click", function () {
    // Prevents toggling the checkbox when clicking the (error) message, which could otherwise lead to confusing behavior,
    // like the checkbox being toggled when the user is just trying to hide the message by clicking the close icon
    // (Returning `false` should still not prevent clicking the close icon)
    return false;
});

setUpARIAAccordion($(".aria-accordion"));
