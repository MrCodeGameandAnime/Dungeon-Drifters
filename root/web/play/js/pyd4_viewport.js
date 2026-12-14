(function () {
  "use strict";

  const orientationQuery = window.matchMedia("(orientation: portrait)");
  const $ = (id) => document.getElementById(id);

  function updateHeight() {
    document.documentElement.style.setProperty("--app-height", `${window.innerHeight}px`);
  }

  function updateOrientationGuidance() {
    const portrait = orientationQuery.matches;
    const guidance = $("orientation-guidance");
    guidance.hidden = !portrait;
    $("orientation-detail").textContent = portrait
      ? "If automatic rotation is unavailable, use your device's manual rotation control."
      : "";
  }

  function bind() {
    updateHeight();
    updateOrientationGuidance();
    window.addEventListener("resize", function () {
      updateHeight();
      updateOrientationGuidance();
    });
    if (orientationQuery.addEventListener) {
      orientationQuery.addEventListener("change", updateOrientationGuidance);
    } else if (orientationQuery.addListener) {
      orientationQuery.addListener(updateOrientationGuidance);
    }
  }

  async function requestImmersion() {
    try {
      if (!document.fullscreenElement && document.documentElement.requestFullscreen) {
        await document.documentElement.requestFullscreen();
      }
      if (screen.orientation && screen.orientation.lock) {
        await screen.orientation.lock("landscape");
      }
    } catch (error) {
      console.info("Fullscreen or orientation enhancement unavailable", error);
    }
  }

  function updateFullscreenButton() {
    const isFullscreen = Boolean(document.fullscreenElement);
    $("fullscreen-label").textContent = isFullscreen ? "Exit fullscreen" : "Fullscreen";
    $("immersive").querySelector(".utility-icon").setAttribute(
      "src",
      isFullscreen ? "assets/icons/exit-fullscreen.png" : "assets/icons/fullscreen.png",
    );
  }

  async function toggleImmersion() {
    try {
      if (document.fullscreenElement) {
        if (document.exitFullscreen) await document.exitFullscreen();
        if (screen.orientation && screen.orientation.unlock) screen.orientation.unlock();
      } else {
        await requestImmersion();
      }
    } catch (error) {
      console.info("Fullscreen enhancement unavailable", error);
    }
  }

  window.DDViewport = {
    bind,
    requestImmersion,
    toggleImmersion,
    updateFullscreenButton,
  };
})();
