// Science gems: the rock pick knocks the gem open before its note shows.
// Without this script (or with reduced motion) the <details> simply opens.
(function () {
    "use strict";

    const KNOCK_MS = 700;  // matches the longest animation in main.css
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

    // One listener on the document also covers gems that HTMX swaps in later.
    document.addEventListener("click", function (event) {
        const summary = event.target.closest(".gem__summary");
        if (!summary) {
            return;
        }
        const gem = summary.parentElement;
        if (gem.open || reducedMotion.matches) {
            return;  // closing is instant, and reduced motion skips the knock
        }

        event.preventDefault();
        if (gem.classList.contains("gem--knocking")) {
            return;  // a double click doesn't restart the swing
        }
        gem.classList.add("gem--knocking");
        window.setTimeout(function () {
            gem.classList.remove("gem--knocking");
            gem.open = true;
        }, KNOCK_MS);
    });
})();

