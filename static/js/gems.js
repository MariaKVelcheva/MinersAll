// Science gems: the rock pick knocks the gem open before its note shows.
// Without this script (or with reduced motion) the <details> simply opens.
(function () {
    "use strict";

    const KNOCK_MS = 700;  // matches the longest animation in main.css
    const REACH_PX = 83;   // how far the stage reaches right of the gem's centre
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

    // Mirror the scene when the pick would swing off the right of the screen.
    function fitsOnTheRight(summary) {
        const stone = summary.querySelector(".gem__stone").getBoundingClientRect();
        const centre = stone.left + stone.width / 2;
        return centre + REACH_PX <= document.documentElement.clientWidth;
    }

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
        gem.classList.toggle("gem--flipped", !fitsOnTheRight(summary));
        gem.classList.add("gem--knocking");
        window.setTimeout(function () {
            gem.classList.remove("gem--knocking");
            gem.open = true;
        }, KNOCK_MS);
    });
})();

