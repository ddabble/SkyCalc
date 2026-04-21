// Code based partly on the source code of https://hypixelskyblock.minecraft.wiki/w/Rift_Dimension
// - specifically https://web.archive.org/web/20260420215727js_/https://hypixelskyblock.minecraft.wiki/load.php?lang=en&modules=ext.gadget.ANIReport%2CAjaxRename%2CAjaxTextureID%2CCalc%2CCodeHighlight%2CFixedWidthToggle%2CI18n%2CLuaConsole%2CLuaErrorFormatting%2CMarkBlocked%2CMcui%2CMinetip%2CModal%2CPagewiseTools%2CPartialLoadTool%2CQDmodal%2CQuickDiff%2CQuickPurge%2CResourcePacks%2CSearch%2CSearchPages%2CTimingEvents%2CUI%2ChighlightTable&skin=vector&version=1sw55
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
