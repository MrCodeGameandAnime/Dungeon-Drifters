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
    const button = document.getElementById("sound-toggle");
    const enabled = musicStarted && !audio.muted;
    button.setAttribute("aria-pressed", String(enabled));
    button.querySelector(".utility-icon").setAttribute(
      "src", enabled ? "assets/icons/music-on.png" : "assets/icons/music-off.png",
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

  function bindVolume() {
    const audio = document.getElementById("theme-music");
    const slider = document.getElementById("music-volume");
    const output = document.getElementById("music-volume-value");

    function applyVolume() {
      audio.volume = slider.valueAsNumber / 100;
      output.value = slider.value + "%";
      slider.setAttribute("aria-valuetext", output.value);
    }

    slider.addEventListener("input", applyVolume);
    applyVolume();
  }

  window.DDAudio = { start, toggle, update, bindVolume };
})();
