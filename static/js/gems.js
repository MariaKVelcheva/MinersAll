// Science gems: the rock pick knocks the gem open before its note shows.
// Without this script (or with reduced motion) the <details> simply opens.
// Gems opened before are remembered in this browser: they stay cracked,
// look quieter, and open without the knock.
(function () {
    "use strict";

    const KNOCK_MS = 700;  // matches the longest animation in main.css
    const REACH_PX = 83;   // how far the stage reaches right of the gem's centre
    const STORAGE_KEY = "minersAll.openedGems";
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

    // Storage can be missing or blocked (private windows, strict settings):
    // then gems simply aren't remembered, and nothing else breaks.
    function loadOpened() {
        try {
            return new Set(JSON.parse(window.localStorage.getItem(STORAGE_KEY)) || []);
        } catch (error) {
            return new Set();
        }
    }

    function saveOpened(opened) {
        try {
            window.localStorage.setItem(STORAGE_KEY, JSON.stringify([...opened]));
        } catch (error) {
            // Not remembered this time; the gem still opens.
        }
    }

    const opened = loadOpened();

    function markOpened(root) {
        root.querySelectorAll(".gem[data-gem-id]").forEach(function (gem) {
            gem.classList.toggle("gem--opened", opened.has(gem.dataset.gemId));
        });
    }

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
        if (gem.open || reducedMotion.matches || gem.classList.contains("gem--opened")) {
            return;  // closing, reduced motion and already-cracked gems: no knock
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

    // "toggle" fires however a gem opens (click, keyboard, no knock), but it
    // doesn't bubble, so it's caught on the way down (the `true` argument).
    document.addEventListener("toggle", function (event) {
        const gem = event.target;
        if (!gem.matches || !gem.matches(".gem[data-gem-id]") || !gem.open) {
            return;
        }
        opened.add(gem.dataset.gemId);
        saveOpened(opened);
        gem.classList.add("gem--opened");
    }, true);

    // Gems in the first page load, then in every piece HTMX swaps in.
    markOpened(document);
    document.addEventListener("htmx:load", function (event) {
        markOpened(event.detail.elt);
    });
})();

