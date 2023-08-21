function clearInput($input) {
    $input.val("");
}

// Code based on
// https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/web/static/web/js/forms/widgets/semantic_image_file.js
$(".semantic-image-file-widget").each(function () {
    const $widget = $(this);
    const $fileInput = $widget.find('input[type="file"]');
    const $clearButton = $widget.find(".clear-button");
    const $imageSizeErrorMessage = $widget.find(".image-too-big.message");

    const settings = getJSONInFirstScriptInside($widget.next(".semantic-image-file-widget-json"));
    const FILE_MAX_SIZE = settings.fileMaxSize;

    function hideClearButton(hide) {
        $clearButton.toggleClass("display-none", hide);
    }

    $imageSizeErrorMessage.hide();

    $fileInput.on("change", function (event) {
        $imageSizeErrorMessage.fadeOut(0);

        const files = event.target.files;
        if (files.length > 0) {
            hideClearButton(false);

            // Check that the image is not too big
            if (files[0].size > FILE_MAX_SIZE) {
                clearInput($fileInput);
                hideClearButton(true);
                $imageSizeErrorMessage.fadeIn();
            }
        } else {
            hideClearButton(true);
        }
    });

    $clearButton.on("click", function () {
        clearInput($fileInput);
        hideClearButton(true);
    });
});
