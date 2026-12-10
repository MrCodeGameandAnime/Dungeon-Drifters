(function () {
  "use strict";

  let musicStarted = false;
  const preloadedIcons = ["music-off.png", "music-on.png"].map((name) => {
    const image = new Image();
    image.src = `assets/icons/${name}`;
    return image;
  });

  function update() {
    const audio = document.getElementById("theme-music");
    const icon = document.getElementById("sound-toggle").querySelector(".utility-icon");
    icon.setAttribute(
      "src",
      !musicStarted || audio.muted
        ? "assets/icons/music-off.png"
        : "assets/icons/music-on.png",
    );
  }

  function start() {
    const audio = document.getElementById("theme-music");
    musicStarted = true;
    update();
    let playback;
    try {
      playback = audio.play();
    } catch (error) {
      musicStarted = false;
      update();
      console.info("Background music could not start", error);
      return;
    }
    if (playback && typeof playback.catch === "function") {
      playback.catch(function (error) {
        musicStarted = false;
        update();
        console.info("Background music could not start", error);
      });
    }
  }

  function toggle() {
    const audio = document.getElementById("theme-music");
    if (!musicStarted) {
      start();
      return;
    }
    audio.muted = !audio.muted;
    update();
  }

  window.DDAudio = { start, toggle, update };
})();
