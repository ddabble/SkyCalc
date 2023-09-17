$(".message .close").on("click", function () {
    $(this)
        .closest(".message")
        .fadeOut();
});

setUpPopupTriggers();

// Code based partly on the source code of https://hypixel-skyblock.fandom.com/wiki/Rift_Dimension
// - specifically https://web.archive.org/web/20230916064011js_/https://hypixel-skyblock.fandom.com/load.php?lang=en&modules=ext.fandom.ImportJs%2Csite&skin=fandomdesktop&version=1bv64
// (search for `genObfuscatedText`)
const MINECRAFT_OBFUSCATED_TEXT_CHARS = "ÀÁÂÈÊËÓÔÕÚßãõğŒŞşŴŵžȇ#$%&+-/0123456789=?ABCDEFGHJKLMNOPQRSTUVWXYZ\\^_abcdeghjmnopqrsuvwxyzÇüéâäàåçêëèîÄÅÉæÆôöòûùÿÖÜø£ØƒáóúñÑªº¿¬½¼«»│┤╡╕╛┐┘∈⌡∙·²";
const RE_OBFUSCATION_TIMEOUT_MILLIS = 70;

function reObfuscateText($text) {
    const newObfuscatedChars = new Array($text.text().length);
    for (let i = 0; i < newObfuscatedChars.length; i++)
        newObfuscatedChars[i] = chooseRandomElement(MINECRAFT_OBFUSCATED_TEXT_CHARS);

    $text.text(newObfuscatedChars.join(""));
}

$(".minecraft-obfuscated-text").each(async function () {
    const $text = $(this);
    setInterval(reObfuscateText, RE_OBFUSCATION_TIMEOUT_MILLIS, $text);
});
